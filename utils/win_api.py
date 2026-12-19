# -*- coding: utf-8 -*-
"""Windows API 封装：桌面路径、软件列表、启动程序、自启、壁纸等。"""
import os
import winreg


def _known_folder(guid_str):
    """用 SHGetKnownFolderPath 取系统真实路径（能正确处理桌面重定向）。"""
    import ctypes
    import uuid

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong),
                    ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort),
                    ("Data4", ctypes.c_ubyte * 8)]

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
        hr = shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None,
                                          ctypes.byref(buf))
        if hr == 0 and buf.value:
            path = buf.value
            ole32.CoTaskMemFree(buf)
            return path
    except Exception:
        pass
    return None


FOLDER_DESKTOP = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
FOLDER_PUBLIC_DESKTOP = "{C4AA340D-F20F-4863-AFEF-F87EF2E6BA25}"


def _registry_desktop():
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        val, _ = winreg.QueryValueEx(key, "Desktop")
        winreg.CloseKey(key)
        return os.path.expandvars(val)
    except Exception:
        return None


def get_desktop_dirs():
    """当前用户桌面 + 公共桌面（支持桌面被重定向到其他盘）。"""
    dirs = []
    user = _known_folder(FOLDER_DESKTOP) or _registry_desktop() or \
        os.path.join(os.path.expanduser("~"), "Desktop")
    if user and os.path.isdir(user):
        dirs.append(user)
    public = _known_folder(FOLDER_PUBLIC_DESKTOP) or \
        os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop")
    if public and os.path.isdir(public) and public not in dirs:
        dirs.append(public)
    return dirs


def get_start_menu_dirs():
    dirs = []
    for base in (os.environ.get("APPDATA"), os.environ.get("ProgramData")):
        if base:
            p = os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")
            if os.path.isdir(p):
                dirs.append(p)
    return dirs


def list_shortcuts(root):
    out = []
    if not os.path.isdir(root):
        return out
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(".lnk"):
                out.append(os.path.join(dirpath, fn))
    return out


def extract_exe_from_icon(icon_val):
    """DisplayIcon 形如 'C:\\x\\y.exe,0'，返回 exe 路径。"""
    if not icon_val:
        return None
    if "," in icon_val:
        icon_val = icon_val.split(",")[0]
    icon_val = icon_val.strip().strip('"')
    if icon_val.lower().endswith(".exe") and os.path.isfile(icon_val):
        return icon_val
    return None


_SOFTWARE_CACHE = None


def get_installed_software(force=False):
    """返回 [{name, path, type}]，开始菜单 .lnk + 注册表卸载项。"""
    global _SOFTWARE_CACHE
    if _SOFTWARE_CACHE is not None and not force:
        return _SOFTWARE_CACHE
    items = {}
    for d in get_start_menu_dirs():
        for lnk in list_shortcuts(d):
            name = os.path.splitext(os.path.basename(lnk))[0]
            if not name:
                continue
            low = name.lower()
            if any(k in low for k in ("卸载", "uninstall", "帮助", "help",
                                      "手册", "manual", "readme", "文档")):
                continue
            if name not in items:
                items[name] = {"name": name, "path": lnk, "type": "app"}
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, sub in reg_paths:
        try:
            with winreg.OpenKey(hive, sub) as key:
                i = 0
                while True:
                    try:
                        kname = winreg.EnumKey(key, i)
                        i += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(key, kname) as sk:
                            name = _query(sk, "DisplayName")
                            if not name:
                                continue
                            exe = extract_exe_from_icon(_query(sk, "DisplayIcon"))
                            if not exe:
                                loc = _query(sk, "InstallLocation")
                                if loc and os.path.isdir(loc):
                                    exe = _find_main_exe(loc, name)
                            if exe and name not in items:
                                items[name] = {"name": name, "path": exe,
                                               "type": "app"}
                    except OSError:
                        continue
        except OSError:
            continue
    _SOFTWARE_CACHE = list(items.values())
    return _SOFTWARE_CACHE


def _query(key, name):
    try:
        v, _ = winreg.QueryValueEx(key, name)
        return v
    except OSError:
        return None


def _find_main_exe(folder, name):
    """在目录中找名字最匹配的 exe。"""
    best = None
    try:
        name_low = name.lower().replace(" ", "")
        for fn in os.listdir(folder):
            if fn.lower().endswith(".exe"):
                if best is None:
                    best = fn
                if fn.lower().replace(" ", "") in name_low or \
                        name_low in fn.lower().replace(" ", ""):
                    best = fn
                    break
    except Exception:
        return None
    if best:
        return os.path.join(folder, best)
    return None


def launch(path):
    """启动程序 / 打开快捷方式、文件、文件夹或网址（多级兜底，避免静默失败）。"""
    if not path:
        return False
    target = os.path.expandvars(str(path).strip().strip('"'))
    if not target:
        return False
    low = target.lower()
    if low.startswith(("http://", "https://", "ms-settings:", "mailto:")):
        try:
            from PyQt5.QtGui import QDesktopServices
            from PyQt5.QtCore import QUrl
            if QDesktopServices.openUrl(QUrl(target)):
                return True
        except Exception:
            pass
    try:
        os.startfile(target)
        return True
    except Exception:
        pass
    # 兜底 1：Win32 ShellExecuteW（.lnk / .url / 文档关联均可处理）
    try:
        import ctypes
        workdir = os.path.dirname(target) if os.path.exists(target) else None
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "open", target, None, workdir, 1)
        if rc > 32:
            return True
    except Exception:
        pass
    # 兜底 2：Qt 桌面服务
    try:
        from PyQt5.QtGui import QDesktopServices
        from PyQt5.QtCore import QUrl
        if os.path.exists(target):
            return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(target)))
        return bool(QDesktopServices.openUrl(QUrl(target)))
    except Exception:
        return False


def set_autostart(enable, exe_path, name="DesktopManager"):
    key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, '"%s"' % exe_path)
            else:
                try:
                    winreg.DeleteValue(k, name)
                except OSError:
                    pass
        return True
    except Exception:
        return False


def is_autostart(name="DesktopManager"):
    key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return bool(v)
    except OSError:
        return False


def refresh_desktop():
    """刷新桌面图标（归档 / 还原文件后调用）。"""
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass


def ensure_desktop_icons(restart_if_hidden=True):
    """确保 Windows 桌面图标处于显示状态（HideIcons=0）。

    有些桌面整理 / 误操作会把 HKCU\\...\\Explorer\\Advanced\\HideIcons 置 1，
    导致退出桌面管家后整个桌面一片空白。检测到被隐藏时自动改回并刷新资源管理器。
    返回是否做了修复。
    """
    changed = False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
            0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
        try:
            val, _ = winreg.QueryValueEx(key, "HideIcons")
        except Exception:
            val = 0
        try:
            hidden = int(val) != 0
        except Exception:
            hidden = False
        if hidden:
            winreg.SetValueEx(key, "HideIcons", 0, winreg.REG_DWORD, 0)
            changed = True
        winreg.CloseKey(key)
    except Exception:
        pass
    # 桌面视图缓存（Bags\1\Desktop\FFlags）里的 FWF_NOICONS(0x1000) 也会让图标消失，
    # 且资源管理器重启时会用它覆盖 HideIcons，必须一起清掉。
    try:
        import winreg
        bag = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\Shell\Bags\1\Desktop",
            0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
        try:
            fflags, ftype = winreg.QueryValueEx(bag, "FFlags")
        except Exception:
            fflags, ftype = 0, winreg.REG_DWORD
        try:
            fflags = int(fflags)
        except Exception:
            fflags = 0
        if fflags and (fflags & 0x1000):
            winreg.SetValueEx(bag, "FFlags", 0, ftype or winreg.REG_DWORD,
                              fflags & ~0x1000)
            changed = True
        winreg.CloseKey(bag)
    except Exception:
        pass
    if changed:
        if restart_if_hidden:
            try:
                import subprocess
                subprocess.Popen(
                    'cmd.exe /c taskkill /f /im explorer.exe & '
                    'ping -n 2 127.0.0.1 >nul & start "" explorer.exe',
                    shell=True, creationflags=0x08000000)
            except Exception:
                pass
        else:
            refresh_desktop()
    return changed
