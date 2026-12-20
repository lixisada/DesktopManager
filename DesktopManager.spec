# -*- mode: python ; coding: utf-8 -*-
"""桌面管家主程序打包配置（onedir）。

scripts/release.py 会通过环境变量 DM_VERSION_FILE 传入版本资源文件，
让 exe 带有正确的文件版本号（供资源管理器 / 更新流程识别）。
"""
import os

SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))

exe_kwargs = {}
_version_file = os.environ.get("DM_VERSION_FILE")
if _version_file and os.path.exists(_version_file):
    exe_kwargs["version"] = _version_file

_icon = os.path.join(SPEC_DIR, "assets", "app.ico")

# 精简体积：排除未使用的模块与 Qt 组件 / 多语言翻译 / 软件 OpenGL 渲染库
_EXCLUDES = [
    'tkinter', 'unittest', 'pydoc', 'doctest',
    'Pythonwin', 'pywin', 'win32ui', 'win32com', 'win32comext',
    'PyQt5.QtQml', 'PyQt5.QtQuick', 'PyQt5.QtNetwork', 'PyQt5.QtSql',
    'PyQt5.QtXml', 'PyQt5.QtTest', 'PyQt5.QtMultimedia', 'PyQt5.QtOpenGL',
    'PyQt5.QtPrintSupport', 'PyQt5.QtSvg', 'PyQt5.QtWebEngineWidgets',
    'PyQt5.QtWebEngineCore', 'PyQt5.QtWebChannel', 'PyQt5.QtBluetooth',
    'PyQt5.QtDBus', 'PyQt5.QtDesigner', 'PyQt5.QtHelp', 'PyQt5.QtLocation',
    'PyQt5.QtPositioning', 'PyQt5.QtSensors', 'PyQt5.QtSerialPort',
    'PyQt5.QtWebSockets', 'PyQt5.QtX11Extras',
    'numpy', 'scipy', 'pandas', 'matplotlib', 'IPython', 'jupyter',
]
_DROP_BINARIES = {
    'opengl32sw.dll', 'libglesv2.dll', 'libegl.dll', 'd3dcompiler_47.dll',
    'qt5quick.dll', 'qt5qml.dll', 'qt5quickwidgets.dll', 'qt5network.dll',
    'qt5qmlmodels.dll', 'qt5websockets.dll',
}


def _keep_data(dest):
    name = os.path.basename(dest).lower()
    norm = dest.replace('\\', '/').lower()
    if 'qt/translations/' in norm or 'qt5/translations/' in norm:
        return 'zh' in name or name.startswith('qt_help')
    if name.startswith('qtwebengine') or name.endswith('.qm') and 'qt/' in norm:
        return False
    return True


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['win32cred', 'win32timezone'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_EXCLUDES,
    noarchive=False,
    optimize=0,
)
a.binaries = [b for b in a.binaries
              if os.path.basename(b[0]).lower() not in _DROP_BINARIES]
a.datas = [d for d in a.datas if _keep_data(d[0])]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DesktopManager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[_icon] if os.path.exists(_icon) else None,
    **exe_kwargs
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DesktopManager',
)
