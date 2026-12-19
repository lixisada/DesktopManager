# -*- mode: python ; coding: utf-8 -*-
"""安装程序打包配置：单文件自解压 exe（内嵌 payload.zip）。

由 scripts/release.py 调用，通过环境变量传入：
    DM_PAYLOAD_ZIP     要内嵌的程序目录压缩包
    DM_APP_VERSION     版本号（用于输出文件名）
    DM_INSTALLER_NAME  输出文件名（不含扩展名）
    DM_VERSION_FILE    PyInstaller 版本资源文件（可选）
    DM_ICON            安装程序图标（可选）
"""
import os

SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))
payload = os.environ.get("DM_PAYLOAD_ZIP") or os.path.join(SPEC_DIR, "payload.zip")
app_version = os.environ.get("DM_APP_VERSION", "0.0.0")
name = os.environ.get("DM_INSTALLER_NAME") or ("DesktopManager_Setup_v%s" % app_version)

exe_kwargs = {}
version_file = os.environ.get("DM_VERSION_FILE")
if version_file and os.path.exists(version_file):
    exe_kwargs["version"] = version_file
icon = os.environ.get("DM_ICON") or os.path.join(SPEC_DIR, "..", "assets", "app.ico")
if os.path.exists(icon):
    exe_kwargs["icon"] = [os.path.abspath(icon)]

if not os.path.exists(payload):
    raise SystemExit("payload.zip 不存在：%s" % payload)

a = Analysis(
    [os.path.join(SPEC_DIR, "installer_app.py")],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=[(payload, ".")],
    hiddenimports=["tkinter", "tkinter.ttk"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
