# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = ['PyQt6.QtMultimedia', 'PyQt6.QtMultimediaWidgets']
datas += collect_data_files('soundcard')
datas += collect_data_files('rapidocr')
binaries += collect_dynamic_libs('onnxruntime')
hiddenimports += collect_submodules('rapidocr')
tmp_ret = collect_all('winrt')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['quickpaste.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['imageio_ffmpeg', 'torch', 'torchvision', 'paddle', 'openvino', 'MNN', 'tensorrt', 'tensorflow', 'numba', 'llvmlite', 'scipy', 'av', 'sklearn', 'pandas', 'matplotlib', 'IPython', 'tkinter', 'PyQt5', 'PySide6', 'PySide2', 'PyQt6.QtQuick', 'PyQt6.QtQml', 'PyQt6.QtQuickWidgets', 'PyQt6.QtPdf', 'PyQt6.QtPdfWidgets', 'PyQt6.QtDesigner', 'PyQt6.QtWebEngineCore', 'PyQt6.QtWebEngineWidgets', 'PyQt6.Qt3DCore', 'PyQt6.QtCharts', 'PyQt6.QtBluetooth', 'PyQt6.QtSql', 'PyQt6.QtTest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='QuickPaste',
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
    icon=['quickpaste.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='QuickPaste',
)
