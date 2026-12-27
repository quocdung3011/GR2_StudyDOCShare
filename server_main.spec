# -*- mode: python ; coding: utf-8 -*-
import os

datas = []
if os.path.exists('data/schema.sql'):
    datas.append(('data/schema.sql', 'data'))

icon_file = 'assets/app.ico' if os.path.exists('assets/app.ico') else None

a = Analysis(
    ['server/server_main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=['sqlite3'],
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
    [],
    exclude_binaries=True,
    name='server_main',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='server_main',
)
