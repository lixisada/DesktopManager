# -*- coding: utf-8 -*-
"""桌面管家入口。"""
import sys
import os
import ctypes
import traceback

# 确保项目根目录在导入路径中（源码运行 & 打包后均适用）
_BASE = os.path.dirname(os.path.abspath(__file__))
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)
if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from app import DesktopManagerApp

# 高 DPI 自适应：必须在创建 QApplication 之前设置，
# 否则在高分屏/缩放下窗口和字体都会缩成一小块。
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)


def _install_crash_log():
    def _hook(t, v, tb):
        try:
            d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                             "DesktopManager")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "error.log"), "a", encoding="utf-8") as f:
                f.write("\n".join(traceback.format_exception(t, v, tb)))
                f.write("\n" + "-" * 60 + "\n")
        except Exception:
            pass
        sys.__excepthook__(t, v, tb)

    sys.excepthook = _hook


# 单实例：用 Win32 命名互斥量（进程退出/崩溃时系统自动释放，不留残留锁）
_mutex_handle = None


def _acquire_single_instance():
    global _mutex_handle
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool,
                                          ctypes.c_wchar_p]
        _mutex_handle = kernel32.CreateMutexW(
            None, False, "Local\\DesktopManager_SingleInstance_Mutex")
        if kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
            return False
        return True
    except Exception:
        return True


def main():
    _install_crash_log()
    # 卸载入口（安装包把它写进系统「应用和功能」）
    if "--uninstall" in sys.argv[1:]:
        from utils.uninstall import run_uninstall
        sys.exit(run_uninstall(silent="--silent" in sys.argv[1:],
                               purge="--purge-data" in sys.argv[1:]))
    if not _acquire_single_instance():
        ctypes.windll.user32.MessageBoxW(
            0, "桌面管家已在运行中，请查看屏幕顶部工具条或右下角托盘区。",
            "桌面管家", 0x40)
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setApplicationName("桌面管家")
    dm = DesktopManagerApp(app)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
