# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['aq_app.py'],
    pathex=[],
    binaries=[],
    datas=[('E:\\deepseek6\\app\\app.ico', '.'), ('E:\\deepseek6\\app\\app_icon_38.png', '.'), ('E:\\deepseek6\\app\\tutorial', 'tutorial'), ('E:\\deepseek6\\app\\craft_data', 'craft_data'), ('E:\\deepseek6\\assets\\rewards', 'rewards')],
    hiddenimports=['aq_craft_tree', 'aq_splash'],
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
    name='暗区小助手',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['E:\\deepseek6\\app\\app.ico'],
)
