# -*- mode: python ; coding: utf-8 -*-
"""增量补丁安装助手打包配置：单文件 exe，不内嵌 payload。

由 scripts/release.py 在构建主程序之后编译，产物放入程序目录随主程序分发；
客户端在线增量更新时把它复制到更新目录，以 ``--patch patch.zip`` 静默运行。
"""
import os

SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))
name = os.environ.get("DM_PATCHER_NAME") or "DesktopManagerPatch"

exe_kwargs = {}
version_file = os.environ.get("DM_VERSION_FILE")
if version_file and os.path.exists(version_file):
    exe_kwargs["version"] = version_file
icon = os.environ.get("DM_ICON") or os.path.join(SPEC_DIR, "..", "assets", "app.ico")
if os.path.exists(icon):
    exe_kwargs["icon"] = [os.path.abspath(icon)]

a = Analysis(
    [os.path.join(SPEC_DIR, "installer_app.py")],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "tkinter.ttk", "unittest", "pydoc", "doctest",
        "setuptools", "pip", "wheel", "lib2to3", "pydoc_data",
        "email", "http", "urllib", "xml", "xmlrpc",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    **exe_kwargs
)
