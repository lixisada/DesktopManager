# -*- coding: utf-8 -*-
"""卸载入口：删除程序目录、快捷方式与卸载注册表项。

由 `DesktopManager.exe --uninstall` 调用（安装包会把该命令写进卸载注册表）。
默认保留个人配置（%APPDATA%\\DesktopManager），加 --purge-data 才一并删除。
"""
import ctypes
import os
import shutil
import subprocess
import sys
import time
import winreg

APP_ID = "DesktopManager"
SHORTCUT_NAME = "桌面管家.lnk"
UNINSTALL_KEY = (r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s"
                 % APP_ID)
DETACHED = 0x00000008 | 0x00000200
CREATE_NO_WINDOW = 0x08000000


def _msgbox(text, title, flags):
    try:
        return ctypes.windll.user32.MessageBoxW(0, text, title, flags)
    except Exception:
        return 0


def _known_folder(guid_str, fallback):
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


def _shortcut_dirs():
    desktop = _known_folder("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
                            os.path.join(os.path.expanduser("~"), "Desktop"))
    start_menu = os.path.join(os.environ.get("APPDATA") or
                              os.path.expanduser("~"),
                              "Microsoft", "Windows", "Start Menu", "Programs")
    return [desktop, start_menu]


def _remove_shortcuts():
    for d in _shortcut_dirs():
        p = os.path.join(d, SHORTCUT_NAME)
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass


def _remove_registry():
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            winreg.DeleteKey(hive, UNINSTALL_KEY)
        except OSError:
            pass


def _remove_autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                            0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP_ID)
    except OSError:
        pass


def _stop_other_instance():
    """关闭其它正在运行的实例（不能误杀自己，否则卸载流程中断）。"""
    subprocess.run(["taskkill", "/f", "/fi",
                    "PID ne %d" % os.getpid(), "/im", "%s.exe" % APP_ID],
                   capture_output=True, creationflags=CREATE_NO_WINDOW)
    time.sleep(0.5)


def run_uninstall(silent=False, purge=False):
    if getattr(sys, "frozen", False):
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    if not silent:
        rc = _msgbox("确定要卸载桌面管家吗？\n\n个人设置与便签会保留在\n"
                     "%%APPDATA%%\\%s" % APP_ID, "桌面管家", 0x04 | 0x40)
        if rc != 6:
            return 0

    _stop_other_instance()
    _remove_autostart()
    _remove_shortcuts()
    _remove_registry()
    if purge:
        for d in (os.path.join(os.environ.get("APPDATA", ""), APP_ID),
                  os.path.join(os.environ.get("LOCALAPPDATA", ""), APP_ID)):
            if d and os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)

    if getattr(sys, "frozen", False):
        # 进程自己所在的目录无法立即删除：退出后由后台命令清理
        # （cwd 必须切到别处，否则安装目录会因被占用而删不掉）
        cmd = 'ping -n 3 127.0.0.1 >nul & rmdir /s /q "%s"' % base
        try:
            subprocess.Popen(cmd, shell=True, close_fds=True,
                             cwd=os.environ.get("TEMP") or "C:\\",
                             creationflags=DETACHED)
        except Exception:
            pass
    if not silent:
        _msgbox("桌面管家已卸载。", "桌面管家", 0x40)
    return 0
