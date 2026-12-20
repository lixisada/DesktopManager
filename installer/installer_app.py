# -*- coding: utf-8 -*-
"""桌面管家安装程序（自解压单文件）。由 scripts/release.py 用 PyInstaller 打包生成。

安装包内嵌 payload.zip（桌面管家 program 目录的完整内容 + install_info.json）。

用法::

    DesktopManager_Setup_vX.Y.Z.exe                     图形界面安装
    DesktopManager_Setup_vX.Y.Z.exe --silent --restart --dir "C:\\...\\DesktopManager"
                                                        静默安装（客户端在线更新调用）
    DesktopManager_Setup_vX.Y.Z.exe --silent --restart --patch patch.zip --dir "..."
                                                        应用增量补丁（补丁助手调用）
    DesktopManager_Setup_vX.Y.Z.exe --uninstall          卸载
    DesktopManager_Setup_vX.Y.Z.exe --uninstall --purge-data   卸载并删除个人配置

静默安装失败时会把新目录整体回退到安装前的状态，并弹出提示，然后再启动旧版本。
"""
import argparse
import ctypes
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import winreg
import zipfile

APP_ID = "DesktopManager"
APP_NAME = "桌面管家"
PUBLISHER = "DesktopManager"
MAIN_EXE = "DesktopManager.exe"
SHORTCUT_NAME = "桌面管家.lnk"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s" % APP_ID
CREATE_NO_WINDOW = 0x08000000
DETACHED = 0x00000008 | 0x00000200
PATCH_FORMAT = 1


# ---------------------------------------------------------------- 基础工具
class InstallerLog:
    def __init__(self, path=None):
        base = (os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP")
                or os.path.expanduser("~"))
        self.path = path or os.path.join(base, APP_ID, "installer.log")
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        except Exception:
            pass

    def write(self, msg):
        line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        try:
            print(line)
        except Exception:
            pass


def message_box(text, title=APP_NAME, flags=0x40):
    """0x40 信息 / 0x10 错误 / 0x04 是/否"""
    try:
        return ctypes.windll.user32.MessageBoxW(0, text, title, flags)
    except Exception:
        return 0


def payload_path():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "payload.zip")


def read_payload_info(zip_path):
    try:
        with zipfile.ZipFile(zip_path) as z:
            with z.open("install_info.json") as f:
                return json.loads(f.read().decode("utf-8-sig"))
    except Exception:
        return {}


def safe_rel_path(rel):
    """校验补丁中的相对路径，禁止绝对路径与 .. 穿越。"""
    rel = str(rel or "").replace("\\", "/").strip()
    if not rel or rel.startswith("/") or ":" in rel:
        raise ValueError("非法文件路径：%s" % rel)
    parts = []
    for part in rel.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("非法文件路径：%s" % rel)
        parts.append(part)
    if not parts:
        raise ValueError("非法文件路径：%s" % rel)
    return "/".join(parts)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_patch_meta(patch_path):
    """读取并校验增量补丁包的 patch.json。"""
    if not os.path.isfile(patch_path):
        raise ValueError("补丁文件不存在：%s" % patch_path)
    try:
        with zipfile.ZipFile(patch_path) as z:
            raw = z.read("patch.json")
    except KeyError:
        raise ValueError("补丁文件缺少 patch.json")
    except Exception as e:
        raise ValueError("补丁文件不是有效的 zip：%s" % e)
    try:
        meta = json.loads(raw.decode("utf-8-sig"))
    except Exception:
        raise ValueError("补丁元数据不是合法的 JSON")
    if not isinstance(meta, dict):
        raise ValueError("补丁元数据格式不正确")
    try:
        fmt = int(meta.get("format") or 0)
    except Exception:
        fmt = 0
    if fmt != PATCH_FORMAT:
        raise ValueError("不支持的补丁格式：%s" % fmt)
    if meta.get("app") and meta.get("app") != APP_ID:
        raise ValueError("补丁不属于本应用")
    for key in ("from_version", "to_version"):
        if not meta.get(key):
            raise ValueError("补丁元数据缺少 %s" % key)
    if not isinstance(meta.get("files"), list):
        raise ValueError("补丁元数据缺少 files 列表")
    return meta


def known_folder(guid_str, fallback):
    import uuid

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

    u = uuid.UUID(guid_str)
    g = GUID(u.fields[0], u.fields[1], u.fields[2],
             (ctypes.c_ubyte * 8)(*u.bytes[8:]))
    try:
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32
        shell32.SHGetKnownFolderPath.argtypes = [
            ctypes.POINTER(GUID), ctypes.c_ulong, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_wchar_p)]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        buf = ctypes.c_wchar_p()
        if shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None,
                                        ctypes.byref(buf)) == 0 and buf.value:
            path = buf.value
            ole32.CoTaskMemFree(buf)
            return path
    except Exception:
        pass
    return fallback


def desktop_dir():
    return known_folder("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
                        os.path.join(os.path.expanduser("~"), "Desktop"))


def start_menu_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")


def default_install_dir():
    """优先沿用已安装目录（注册表），否则装到当前用户的程序目录（免管理员）。"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            loc, _ = winreg.QueryValueEx(k, "InstallLocation")
            if loc and os.path.isdir(loc):
                return loc
    except OSError:
        pass
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(
                    hive,
                    r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s" % APP_ID) as k:
                loc, _ = winreg.QueryValueEx(k, "InstallLocation")
                if loc and os.path.isdir(loc):
                    return loc
        except OSError:
            continue
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_ID)


def normalize_install_dir(text):
    """规范化用户输入的安装目录（支持环境变量、~ 与引号）。"""
    value = os.path.expanduser(os.path.expandvars(str(text or "").strip().strip('"')))
    if not value:
        raise ValueError("请填写安装目录")
    return os.path.abspath(value)


def validate_install_dir(target):
    """校验安装目录是否安全可用；合法返回空字符串。"""
    target = os.path.abspath(target)
    _drive, tail = os.path.splitdrive(target)
    if not tail.strip("\\/"):
        return "不能直接安装到磁盘根目录，请选择子目录"
    win = (os.environ.get("SystemRoot") or r"C:\Windows").rstrip("\\/").lower()
    low = target.rstrip("\\/").lower()
    for forbidden in (win, os.path.join(win, "system32"),
                      os.path.join(win, "syswow64")):
        if low == forbidden or low.startswith(forbidden + "\\"):
            return "不能安装到系统目录，请选择其他路径"
    if os.path.exists(target):
        if not os.path.isdir(target):
            return "目标路径不是文件夹，请重新选择"
        try:
            items = os.listdir(target)
        except OSError as e:
            return "无法访问安装目录：%s" % e
        looks_ours = (os.path.isfile(os.path.join(target, MAIN_EXE))
                      or os.path.isfile(os.path.join(target,
                                                     "install_info.json")))
        if items and not looks_ours:
            return "目标目录不是空目录，也不是桌面管家安装目录，请选择其他路径"
    return ""


def _list_pids(image_name):
    try:
        out = subprocess.run(
            ["tasklist", "/fi", "imagename eq %s" % image_name, "/fo", "csv", "/nh"],
            capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)
        pids = []
        for line in (out.stdout or "").splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 2 and parts[0].lower() == image_name.lower():
                try:
                    pids.append(int(parts[1]))
                except ValueError:
                    pass
        return pids
    except Exception:
        return []


def _pid_path(pid):
    try:
        from ctypes import wintypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = ctypes.c_void_p
        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(handle, 0, buf,
                                              ctypes.byref(size)):
                return buf.value
            return ""
        finally:
            k32.CloseHandle(handle)
    except Exception:
        return ""


def running_paths(image_name=MAIN_EXE):
    return [p for p in (_pid_path(pid) for pid in _list_pids(image_name)) if p]


def app_running(target=None):
    """target 为空时判断任意实例；否则只判断安装目录里的那个实例。"""
    paths = running_paths()
    if target is None:
        return bool(paths)
    main = os.path.join(target, MAIN_EXE).lower()
    return any(p.lower() == main for p in paths)


def close_app_in(target, timeout=12):
    """只结束 target 目录里的实例，别的安装目录不受影响。"""
    main = os.path.join(target, MAIN_EXE).lower()
    pids = [pid for pid in _list_pids(MAIN_EXE)
            if (_pid_path(pid) or "").lower() == main]
    if not pids:
        return True
    for pid in pids:
        subprocess.run(["taskkill", "/pid", str(pid)], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not app_running(target):
            return True
        time.sleep(0.4)
    for pid in pids:
        subprocess.run(["taskkill", "/f", "/pid", str(pid)], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    deadline = time.time() + 6
    while time.time() < deadline:
        if not app_running(target):
            return True
        time.sleep(0.3)
    return not app_running(target)


def is_dir_writable(path):
    probe = os.path.join(path, ".dm_write_test")
    try:
        os.makedirs(path, exist_ok=True)
        with open(probe, "w") as f:
            f.write("1")
        os.remove(probe)
        return True
    except Exception:
        return False


def elevate(dir_path=None):
    """当前目录不可写时以管理员身份重新启动自身。"""
    try:
        argv = list(sys.argv[1:])
        if dir_path:
            out = []
            i = 0
            while i < len(argv):
                if argv[i] == "--dir":
                    i += 2
                    continue
                if argv[i].startswith("--dir="):
                    i += 1
                    continue
                out.append(argv[i])
                i += 1
            argv = out + ["--dir", os.path.abspath(dir_path)]
        exe = sys.executable
        if not getattr(sys, "frozen", False):
            argv = [os.path.abspath(sys.argv[0])] + argv
        params = subprocess.list2cmdline(argv)
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe,
                                                 params, None, 1)
        return rc > 32
    except Exception:
        return False


def make_shortcut(lnk_path, target, workdir, icon):
    ps = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
        "$s.TargetPath='%s';$s.WorkingDirectory='%s';"
        "$s.IconLocation='%s,0';$s.Description='%s';$s.Save()"
        % (lnk_path.replace("'", "''"), target.replace("'", "''"),
           workdir.replace("'", "''"), icon.replace("'", "''"), APP_NAME)
    )
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-Command", ps], capture_output=True,
                       creationflags=CREATE_NO_WINDOW, timeout=40)
    except Exception:
        pass


def remove_shortcuts():
    for d in (desktop_dir(), start_menu_dir()):
        p = os.path.join(d, SHORTCUT_NAME)
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass


def write_uninstall_entry(target, version, size_kb):
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, version)
            winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
            winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, target)
            winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ,
                              os.path.join(target, MAIN_EXE))
            winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ,
                              '"%s" --uninstall' % os.path.join(target, MAIN_EXE))
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD,
                              max(1, int(size_kb)))
    except Exception as e:
        return str(e)
    return ""


def remove_uninstall_entry():
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            winreg.DeleteKey(hive, UNINSTALL_KEY)
        except OSError:
            pass


def launch_app(target):
    exe = os.path.join(target, MAIN_EXE)
    if not os.path.isfile(exe):
        return False
    try:
        subprocess.Popen([exe], cwd=target, close_fds=True, creationflags=DETACHED)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- 安装流程
class Installer:
    def __init__(self, args):
        self.args = args
        self.log = InstallerLog(args.log)
        self.patch_path = (os.path.abspath(args.patch)
                           if getattr(args, "patch", "") else "")
        self.patch_meta = {}
        self.patch_error = ""
        self.zip_path = ""
        self.info = {}
        self.version = "0.0.0"
        self.target = os.path.abspath(args.dir or default_install_dir())
        if self.patch_path:
            try:
                self.patch_meta = load_patch_meta(self.patch_path)
            except Exception as e:
                self.patch_error = str(e)
            self.info = self.patch_meta.get("install_info") or {}
            self.version = str(self.patch_meta.get("to_version")
                               or self.info.get("version") or "0.0.0")
        else:
            self.zip_path = payload_path()
            self.info = read_payload_info(self.zip_path)
            self.version = self.info.get("version") or "0.0.0"

    # -- 各阶段：progress 回调为 (百分比, 文案)
    def uninstall(self):
        self.log.write("卸载开始：%s" % self.target)
        if not close_app_in(self.target):
            return self._fail("桌面管家正在运行，关闭后重试卸载")
        remove_shortcuts()
        remove_uninstall_entry()
        # 清掉开机自启
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                                0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, APP_ID)
        except OSError:
            pass
        err = ""
        if os.path.isdir(self.target):
            for _ in range(3):
                try:
                    shutil.rmtree(self.target, ignore_errors=False)
                    err = ""
                    break
                except Exception as e:
                    err = str(e)
                    time.sleep(1)
        if self.args.purge_data:
            for d in (os.path.join(os.environ.get("APPDATA", ""), APP_ID),
                      os.path.join(os.environ.get("LOCALAPPDATA", ""), APP_ID)):
                if d and os.path.isdir(d):
                    shutil.rmtree(d, ignore_errors=True)
        if err:
            self.log.write("卸载未完全成功：%s" % err)
            return self._fail("卸载未完成：%s" % err, not self.args.silent)
        self.log.write("卸载完成")
        if not self.args.silent:
            message_box("桌面管家已卸载。", APP_NAME, 0x40)
        return 0

    def old_version(self):
        try:
            with open(os.path.join(self.target, "install_info.json"), "r",
                      encoding="utf-8") as f:
                return (json.load(f) or {}).get("version", "")
        except Exception:
            return ""

    def install(self, progress):
        if self.patch_path:
            return self._install_patch(progress)
        target = self.target
        self.prev_version = self.old_version()
        self.log.write("安装开始：version=%s target=%s" % (self.version, target))
        progress(3, "正在准备安装…")

        if not os.path.isfile(self.zip_path):
            return self._fail("安装包数据缺失（payload.zip 不存在）")
        dir_err = validate_install_dir(target)
        if dir_err:
            return self._fail(dir_err + "：\n%s" % target)
        if not is_dir_writable(target) or not is_dir_writable(os.path.dirname(target)):
            return self._fail("没有权限写入安装目录：\n%s" % target)

        parent = os.path.dirname(target)
        stage = os.path.join(parent, ".%s_new" % APP_ID)
        backup = os.path.join(parent, ".%s_old" % APP_ID)
        shutil.rmtree(stage, ignore_errors=True)
        shutil.rmtree(backup, ignore_errors=True)

        progress(12, "正在解压安装文件…")
        try:
            with zipfile.ZipFile(self.zip_path) as z:
                z.extractall(stage)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("解压安装文件失败：%s" % e)

        progress(68, "正在写入程序文件…")
        ok, err = self._swap(stage, target, backup)
        if not ok and os.path.isfile(os.path.join(target, MAIN_EXE)):
            # 目标目录的程序还在运行：只关闭该目录的实例后重试
            progress(72, "正在关闭正在运行的桌面管家…")
            if close_app_in(target) and self._wait_target_unlocked(target):
                ok, err = self._swap(stage, target, backup)
        if not ok:
            self.log.write("目录交换失败：%s" % err)
            progress(74, "正在原地覆盖程序文件…")
            try:
                if not close_app_in(target) or not self._wait_target_unlocked(target):
                    raise RuntimeError("桌面管家仍在运行或目标文件被占用")
                self._replace_tree_in_place(stage, target, backup)
                ok, err = True, ""
            except Exception as e2:
                ok, err = False, "%s；原地覆盖失败：%s" % (err, e2)
        if not ok:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("写入程序目录失败：%s\n请关闭桌面管家或安全软件后重试" % err)
        shutil.rmtree(stage, ignore_errors=True)

        progress(82, "正在创建快捷方式…")
        exe = os.path.join(target, MAIN_EXE)
        icon = exe
        if not self.args.no_shortcuts:
            make_shortcut(os.path.join(desktop_dir(), SHORTCUT_NAME), exe,
                          target, icon)
            make_shortcut(os.path.join(start_menu_dir(), SHORTCUT_NAME), exe,
                          target, icon)

        progress(92, "正在登记安装信息…")
        try:
            info = dict(self.info)
            info.update({"version": self.version,
                         "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "install_dir": target,
                         "previous_version": getattr(self, "prev_version", "")})
            with open(os.path.join(target, "install_info.json"), "w",
                      encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.log.write("写入 install_info.json 失败：%s" % e)

        size_kb = 0
        try:
            for root, _dirs, files in os.walk(target):
                for fn in files:
                    try:
                        size_kb += os.path.getsize(os.path.join(root, fn)) // 1024
                    except OSError:
                        pass
        except Exception:
            pass
        err = write_uninstall_entry(target, self.version, size_kb)
        if err:
            self.log.write("写入卸载注册表失败：%s" % err)

        if os.path.isdir(backup):
            shutil.rmtree(backup, ignore_errors=True)

        progress(100, "安装完成")
        self.log.write("安装完成：%s -> %s" % (self.version, target))
        return 0

    def _install_patch(self, progress):
        """增量安装：校验基线 → 复制当前目录 → 覆盖变更文件 → 整体交换。"""
        target = self.target
        silent = bool(getattr(self.args, "silent", False))
        if self.patch_error:
            return self._fail(self.patch_error, not silent)
        meta = self.patch_meta
        self.prev_version = self.old_version()
        self.log.write("增量安装开始：version=%s from=%s target=%s（补丁 %s）"
                       % (self.version, meta.get("from_version"), target,
                          self.patch_path))
        progress(2, "正在校验当前版本…")
        if not os.path.isdir(target):
            return self._fail("安装目录不存在：%s" % target, not silent)
        if str(meta.get("from_version")) != str(self.prev_version):
            return self._fail(
                "补丁与当前版本不匹配：需要 v%s，当前为 v%s"
                % (meta.get("from_version"), self.prev_version or "未知"),
                not silent)
        if str(meta.get("to_version")) != str(self.version):
            return self._fail("补丁目标版本不一致：%s" % self.version, not silent)
        if not is_dir_writable(target) or not is_dir_writable(os.path.dirname(target)):
            return self._fail("没有权限写入安装目录：\n%s" % target, not silent)
        if not close_app_in(target):
            return self._fail("桌面管家正在运行，关闭后重试更新", not silent)

        parent = os.path.dirname(target)
        stage = os.path.join(parent, ".%s_new" % APP_ID)
        backup = os.path.join(parent, ".%s_old" % APP_ID)
        shutil.rmtree(stage, ignore_errors=True)
        shutil.rmtree(backup, ignore_errors=True)

        entries = []
        removed = []
        try:
            with zipfile.ZipFile(self.patch_path) as zf:
                names = set(zf.namelist())
                for item in meta.get("files") or []:
                    if not isinstance(item, dict):
                        raise ValueError("补丁文件列表格式不正确")
                    rel = safe_rel_path(item.get("path"))
                    base_sha = (item.get("base_sha256") or "").lower()
                    if base_sha:
                        cur = os.path.join(target, *rel.split("/"))
                        if not os.path.isfile(cur) or sha256_file(cur) != base_sha:
                            raise ValueError("当前文件与补丁基线不一致：%s" % rel)
                    arc = "files/" + rel
                    if arc not in names:
                        raise ValueError("补丁缺少文件内容：%s" % rel)
                    entries.append({
                        "path": rel,
                        "arc": arc,
                        "size": int(item.get("size") or 0),
                        "sha256": (item.get("sha256") or "").lower(),
                    })
                for item in meta.get("removed") or []:
                    if not isinstance(item, dict):
                        raise ValueError("补丁删除列表格式不正确")
                    rel = safe_rel_path(item.get("path"))
                    base_sha = (item.get("base_sha256") or "").lower()
                    cur = os.path.join(target, *rel.split("/"))
                    if base_sha and (not os.path.isfile(cur)
                                     or sha256_file(cur) != base_sha):
                        raise ValueError("待删除文件与补丁基线不一致：%s" % rel)
                    removed.append(rel)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("补丁校验失败：%s" % e, not silent)

        progress(22, "正在复制当前版本…")
        try:
            shutil.copytree(target, stage)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("复制当前程序文件失败：%s" % e, not silent)

        progress(55, "正在应用增量补丁…")
        try:
            with zipfile.ZipFile(self.patch_path) as zf:
                for ent in entries:
                    dest = os.path.join(stage, *ent["path"].split("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    h = hashlib.sha256()
                    written = 0
                    with zf.open(ent["arc"]) as src, open(dest, "wb") as dst:
                        while True:
                            buf = src.read(1024 * 1024)
                            if not buf:
                                break
                            dst.write(buf)
                            h.update(buf)
                            written += len(buf)
                    if ent["sha256"] and h.hexdigest() != ent["sha256"]:
                        raise ValueError("补丁文件校验失败：%s" % ent["path"])
                    if ent["size"] and written != ent["size"]:
                        raise ValueError("补丁文件大小不符：%s" % ent["path"])
                for rel in removed:
                    dest = os.path.join(stage, *rel.split("/"))
                    if os.path.isfile(dest):
                        os.remove(dest)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("应用增量补丁失败：%s" % e, not silent)

        progress(76, "正在更新安装信息…")
        try:
            info = dict(self.info)
            info.update({
                "app": APP_ID,
                "app_name": APP_NAME,
                "version": self.version,
                "channel": meta.get("channel") or info.get("channel") or "stable",
                "built_at": meta.get("built_at") or info.get("built_at", ""),
                "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "install_dir": target,
                "previous_version": self.prev_version,
            })
            with open(os.path.join(stage, "install_info.json"), "w",
                      encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail("写入安装信息失败：%s" % e, not silent)

        progress(82, "正在写入程序文件…")
        if not close_app_in(target) or not self._wait_target_unlocked(target):
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail(
                "桌面管家正在运行或目标文件被占用，请关闭后重试更新", not silent)
        try:
            changed_rels = [e["path"] for e in entries] + ["install_info.json"]
            self._replace_files_in_place(stage, target, backup,
                                         changed_rels, removed)
        except Exception as e:
            self.log.write("增量文件替换失败：%s" % e)
            shutil.rmtree(stage, ignore_errors=True)
            return self._fail(
                "写入程序目录失败：%s\n请关闭桌面管家或安全软件后重试" % e,
                not silent)
        shutil.rmtree(stage, ignore_errors=True)

        progress(90, "正在创建快捷方式…")
        exe = os.path.join(target, MAIN_EXE)
        if not getattr(self.args, "no_shortcuts", False):
            try:
                make_shortcut(os.path.join(desktop_dir(), SHORTCUT_NAME),
                              exe, target, exe)
                make_shortcut(os.path.join(start_menu_dir(), SHORTCUT_NAME),
                              exe, target, exe)
            except Exception as e:
                self.log.write("创建快捷方式失败：%s" % e)

        size_kb = 0
        try:
            for root, _dirs, files in os.walk(target):
                for fn in files:
                    try:
                        size_kb += os.path.getsize(os.path.join(root, fn)) // 1024
                    except OSError:
                        pass
        except Exception:
            pass
        err = write_uninstall_entry(target, self.version, size_kb)
        if err:
            self.log.write("写入卸载注册表失败：%s" % err)

        shutil.rmtree(backup, ignore_errors=True)
        progress(100, "安装完成")
        self.log.write("增量安装完成：%s -> %s" % (self.version, target))
        return 0

    def _swap(self, stage, target, backup):
        """用暂存目录整体替换程序目录；失败时把旧目录放回原位。"""
        try:
            if os.path.isdir(target):
                os.rename(target, backup)
            try:
                os.rename(stage, target)
            except Exception:
                if os.path.isdir(backup) and not os.path.isdir(target):
                    try:
                        os.rename(backup, target)
                    except Exception:
                        pass
                raise
            return True, ""
        except Exception as e:
            return False, str(e)

    def _wait_target_unlocked(self, target, timeout=10):
        """等待主程序文件不再被占用（以能否临时改名作为探测）。"""
        exe = os.path.join(target, MAIN_EXE)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not os.path.isfile(exe):
                return True
            probe = exe + ".dm_lock_probe"
            try:
                os.rename(exe, probe)
                os.rename(probe, exe)
                return True
            except FileNotFoundError:
                return True
            except OSError:
                close_app_in(target, timeout=2)
                time.sleep(0.3)
        return False

    def _replace_one_file(self, src, dst, target, retries=12):
        """复制到目标同目录临时文件后原子替换；占用时短暂重试。"""
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".dm_new"
        shutil.copy2(src, tmp)
        last = None
        for attempt in range(retries):
            try:
                os.replace(tmp, dst)
                return
            except OSError as e:
                last = e
                if attempt == retries - 1:
                    break
                if attempt % 3 == 2:
                    close_app_in(target, timeout=2)
                time.sleep(0.25)
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise last

    def _remove_one_file(self, path, retries=8):
        last = None
        for attempt in range(retries):
            try:
                if os.path.isfile(path):
                    os.remove(path)
                return
            except OSError as e:
                last = e
                if attempt == retries - 1:
                    break
                time.sleep(0.25)
        raise last

    def _backup_files(self, target, backup, rels):
        for rel in rels:
            src = os.path.join(target, *rel.split("/"))
            if not os.path.isfile(src):
                continue
            dst = os.path.join(backup, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)

    def _restore_backup(self, target, backup, rels):
        for rel in rels:
            src = os.path.join(backup, *rel.split("/"))
            if not os.path.isfile(src):
                continue
            dst = os.path.join(target, *rel.split("/"))
            try:
                self._replace_one_file(src, dst, target, retries=6)
            except Exception as e:
                self.log.write("回滚文件失败：%s（%s）" % (rel, e))

    def _replace_files_in_place(self, stage, target, backup, changed_rels,
                                removed_rels):
        """原地替换变更文件（不重命名目录，规避目录句柄占用）。"""
        changed = []
        for rel in list(changed_rels) + list(removed_rels):
            rel = str(rel).replace("\\", "/").lstrip("/")
            if rel and rel not in changed:
                changed.append(rel)
        existed = {rel for rel in changed
                   if os.path.isfile(os.path.join(target, *rel.split("/")))}
        shutil.rmtree(backup, ignore_errors=True)
        os.makedirs(backup, exist_ok=True)
        self._backup_files(target, backup, changed)
        done = []
        try:
            for rel in changed_rels:
                rel = str(rel).replace("\\", "/").lstrip("/")
                src = os.path.join(stage, *rel.split("/"))
                if not os.path.isfile(src):
                    continue
                dst = os.path.join(target, *rel.split("/"))
                self._replace_one_file(src, dst, target)
                done.append(rel)
            for rel in removed_rels:
                rel = str(rel).replace("\\", "/").lstrip("/")
                self._remove_one_file(os.path.join(target, *rel.split("/")))
                done.append(rel)
        except Exception:
            # 回滚：先移除新增文件，再恢复原有备份
            for rel in done:
                if rel not in existed:
                    try:
                        p = os.path.join(target, *rel.split("/"))
                        if os.path.isfile(p):
                            os.remove(p)
                    except OSError:
                        pass
            self._restore_backup(target, backup, changed)
            raise

    def _replace_tree_in_place(self, stage, target, backup):
        """用暂存目录原地覆盖完整安装（不重命名整个目录）。"""
        stage_files = []
        for root, _dirs, files in os.walk(stage):
            for fn in files:
                rel = os.path.relpath(os.path.join(root, fn), stage)
                stage_files.append(rel.replace("\\", "/"))
        target_files = []
        if os.path.isdir(target):
            for root, _dirs, files in os.walk(target):
                for fn in files:
                    rel = os.path.relpath(os.path.join(root, fn), target)
                    target_files.append(rel.replace("\\", "/"))
        stage_set = set(stage_files)
        # install_info.json 由安装流程最后重写，原地覆盖时保留
        removed = [rel for rel in target_files
                   if rel not in stage_set and rel != "install_info.json"]
        changed = [rel for rel in stage_files
                   if os.path.isfile(os.path.join(target, *rel.split("/")))]
        all_backup = list(dict.fromkeys(changed + removed))
        existed = set(changed)
        shutil.rmtree(backup, ignore_errors=True)
        os.makedirs(backup, exist_ok=True)
        self._backup_files(target, backup, all_backup)
        done = []
        try:
            for rel in stage_files:
                src = os.path.join(stage, *rel.split("/"))
                dst = os.path.join(target, *rel.split("/"))
                self._replace_one_file(src, dst, target)
                done.append(rel)
            for rel in removed:
                self._remove_one_file(os.path.join(target, *rel.split("/")))
                done.append(rel)
        except Exception:
            for rel in done:
                if rel not in existed:
                    try:
                        p = os.path.join(target, *rel.split("/"))
                        if os.path.isfile(p):
                            os.remove(p)
                    except OSError:
                        pass
            self._restore_backup(target, backup, all_backup)
            raise

    def _fail(self, msg, show_box=True):
        self.log.write("失败：%s" % msg)
        if show_box:
            message_box(msg, APP_NAME + " 安装程序", 0x10)
        return 1


# ---------------------------------------------------------------- 图形界面
class InstallerUI:
    def __init__(self, installer):
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        self.tk = tk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self.installer = installer
        self.root = tk.Tk()
        self.root.title("%s %s 安装程序" % (APP_NAME, installer.version))
        self.root.resizable(False, False)
        self.root.configure(bg="#0f0f0f")

        tk.Label(self.root, text="%s  %s" % (APP_NAME, installer.version),
                 fg="#ededed", bg="#0f0f0f",
                 font=("Microsoft YaHei UI", 14, "bold")).pack(pady=(18, 4))
        self.status = tk.Label(self.root, text="请确认安装目录后点击安装", fg="#9a9a9a",
                               bg="#0f0f0f", wraplength=500,
                               font=("Microsoft YaHei UI", 9))
        self.status.pack()

        dir_row = tk.Frame(self.root, bg="#0f0f0f")
        dir_row.pack(fill="x", padx=28, pady=(12, 4))
        tk.Label(dir_row, text="安装目录", fg="#c8c8c8", bg="#0f0f0f",
                 font=("Microsoft YaHei UI", 9)).pack(side="left")
        self.dir_var = tk.StringVar(value=installer.target)
        self.entry = tk.Entry(dir_row, textvariable=self.dir_var,
                              bg="#141414", fg="#ededed", insertbackground="#ededed",
                              relief="flat", highlightthickness=1,
                              highlightbackground="#303030",
                              highlightcolor="#E2231A",
                              font=("Microsoft YaHei UI", 9))
        self.entry.pack(side="left", fill="x", expand=True, padx=(8, 6), ipady=4)
        self.entry.bind("<Return>", lambda _e: self._begin_install())
        self.btn_browse = tk.Button(dir_row, text="浏览…", command=self._browse,
                                    bg="#1c1c1c", fg="#ededed",
                                    activebackground="#2a2a2a", activeforeground="#ffffff",
                                    relief="flat", padx=10, cursor="hand2",
                                    font=("Microsoft YaHei UI", 9))
        self.btn_browse.pack(side="left")

        self.hint = tk.Label(self.root,
                             text="「浏览…」可自定义安装位置；覆盖升级会保留个人配置",
                             fg="#6a6a6a", bg="#0f0f0f", wraplength=500,
                             font=("Microsoft YaHei UI", 8))
        self.hint.pack()

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("dm.Horizontal.TProgressbar", troughcolor="#1c1c1c",
                        background="#E2231A", bordercolor="#1c1c1c",
                        lightcolor="#E2231A", darkcolor="#E2231A")
        self.bar = ttk.Progressbar(self.root, style="dm.Horizontal.TProgressbar",
                                   orient="horizontal", length=500,
                                   mode="determinate", maximum=100)
        self.bar.pack(pady=(12, 8))

        btns = tk.Frame(self.root, bg="#0f0f0f")
        btns.pack(pady=(0, 10))
        self.btn_cancel = tk.Button(btns, text="取消", command=self._cancel,
                                    bg="#1c1c1c", fg="#ededed",
                                    activebackground="#2a2a2a", activeforeground="#ffffff",
                                    relief="flat", width=10, cursor="hand2",
                                    font=("Microsoft YaHei UI", 9))
        self.btn_cancel.pack(side="left", padx=6)
        self.btn_install = tk.Button(btns, text="安装", command=self._begin_install,
                                     bg="#E2231A", fg="#ffffff",
                                     activebackground="#ff3b30", activeforeground="#ffffff",
                                     relief="flat", width=12, cursor="hand2",
                                     font=("Microsoft YaHei UI", 9, "bold"))
        self.btn_install.pack(side="left", padx=6)

        self.queue = queue.Queue()
        self.done = False
        self._started = False
        self.rc = 2
        self.root.update_idletasks()
        self.root.geometry("%dx%d" % (max(560, self.root.winfo_reqwidth()),
                                      max(300, self.root.winfo_reqheight() + 12)))
        self.root.protocol("WM_DELETE_WINDOW", self._cancel)

    def _set_error(self, text):
        self.status.config(text=text, fg="#E2231A")

    def _browse(self):
        cur = self.dir_var.get().strip()
        initial = cur if os.path.isdir(cur) else os.path.dirname(cur)
        if not initial or not os.path.isdir(initial):
            initial = os.path.expanduser("~")
        chosen = self.filedialog.askdirectory(
            parent=self.root, title="选择安装目录", initialdir=initial,
            mustexist=False)
        if chosen:
            self.dir_var.set(os.path.normpath(chosen))
            self.status.config(text="请确认安装目录后点击安装", fg="#9a9a9a")

    def _cancel(self):
        if self._started:
            return
        self.rc = 2
        self.root.destroy()

    def _begin_install(self):
        if self._started:
            return
        try:
            target = normalize_install_dir(self.dir_var.get())
        except ValueError as e:
            self._set_error(str(e))
            return
        err = validate_install_dir(target)
        if err:
            self._set_error(err)
            return
        self.dir_var.set(target)
        self.installer.target = target
        if not is_dir_writable(target) or not is_dir_writable(os.path.dirname(target)):
            if self.messagebox.askokcancel(
                    "需要管理员权限",
                    "所选目录需要管理员权限：\n%s\n\n是否以管理员身份继续安装？" % target,
                    parent=self.root):
                if elevate(target):
                    self.rc = 2
                    self.root.destroy()
                    return
                self._set_error("未获得管理员权限，请更换目录或以管理员身份运行安装包")
                return
            return
        self._started = True
        self.entry.config(state="disabled")
        self.btn_browse.config(state="disabled")
        self.btn_cancel.config(state="disabled")
        self.btn_install.config(state="disabled")
        self.status.config(text="准备安装…", fg="#9a9a9a")
        t = threading.Thread(target=self._work, daemon=True)
        t.start()
        self.root.after(80, self._poll)

    def _work(self):
        try:
            rc = self.installer.install(
                lambda pct, text: self.queue.put(("p", pct, text)))
        except Exception as e:
            self.installer.log.write("安装异常：%s" % e)
            rc = 1
            self.queue.put(("e", 0, "安装失败：%s" % e))
        self.queue.put(("done", rc, ""))

    def _poll(self):
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "p":
                    self.bar["value"] = item[1]
                    self.status.config(text=item[2], fg="#9a9a9a")
                elif item[0] == "e":
                    self.status.config(text=item[2], fg="#E2231A")
                elif item[0] == "done":
                    self.done = True
                    self.rc = item[1]
        except queue.Empty:
            pass
        if self.done:
            if self.rc == 0:
                self.status.config(text="安装完成，正在启动桌面管家…", fg="#9a9a9a")
                self.bar["value"] = 100
                self.root.after(700, self._finish)
            else:
                self.status.config(text="安装失败，旧版本未受影响", fg="#E2231A")
                self.root.after(1200, self.root.destroy)
            return
        self.root.after(80, self._poll)

    def _finish(self):
        launch_app(self.installer.target)
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.rc


# ---------------------------------------------------------------- 入口
def parse_args(argv):
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--silent", action="store_true")
    p.add_argument("--restart", action="store_true")
    p.add_argument("--dir", default="")
    p.add_argument("--log", default="")
    p.add_argument("--from-update", default="")
    p.add_argument("--patch", default="", help="增量补丁 zip 路径")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--purge-data", action="store_true")
    p.add_argument("--no-shortcuts", action="store_true")
    args, _unknown = p.parse_known_args(argv)
    return args


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    inst = Installer(args)
    inst.log.write("启动安装器 version=%s silent=%s args=%s"
                   % (inst.version, args.silent, " ".join(sys.argv[1:])))

    if args.uninstall:
        return inst.uninstall()

    # 安装目录不可写（如 Program Files）→ 以管理员身份重新启动自身
    if not is_dir_writable(inst.target) or not is_dir_writable(
            os.path.dirname(inst.target)):
        inst.log.write("安装目录不可写，请求管理员权限")
        if elevate():
            return 0
        inst.log.write("用户取消了管理员授权")
        return 1

    if args.silent:
        was_running = app_running(inst.target)
        rc = inst.install(lambda pct, text: None)
        # 成功时按需重启新版本；失败时回退后拉起旧版本，避免“程序没了”
        if rc == 0:
            if args.restart:
                launch_app(inst.target)
        elif was_running or args.restart:
            launch_app(inst.target)
        return rc

    rc = InstallerUI(inst).run()
    if rc not in (0, 2):
        launch_app(inst.target)
    return rc


if __name__ == "__main__":
    sys.exit(main())
