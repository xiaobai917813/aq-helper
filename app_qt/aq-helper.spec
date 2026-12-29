# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec —— 暗区突围无限小助手 Qt 液态玻璃版（单文件 exe）
# 用法：.venv_qt\Scripts\python.exe -m PyInstaller app_qt\aq-helper.spec --noconfirm
# 产物：dist\aq-helper.exe（自带运行时，无需装 Python）
import os
from PyInstaller.utils.hooks import collect_dynamic_libs

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
VENV = os.path.join(ROOT, ".venv_qt", "Lib", "site-packages")

datas = [
    (os.path.join(ROOT, "assets"), "assets"),
    (os.path.join(ROOT, "tools"), "tools"),
    (os.path.join(ROOT, "version.json"), "."),
    (os.path.join(ROOT, "config", "settings.example.json"), "config"),
    (os.path.join(ROOT, "app", "app.ico"), "."),
    (os.path.join(ROOT, "app", "app_icon.png"), "."),
    (os.path.join(ROOT, "app", "app_icon_38.png"), "."),
    (os.path.join(ROOT, "app", "app_icon_76.png"), "."),
    # liquidglass 原生后端 dll + 着色器
    (os.path.join(VENV, "liquidglass", "lgwin.dll"), "liquidglass"),
    (os.path.join(VENV, "liquidglass", "liquidglass.frag"), "liquidglass"),
]
binaries = []
for src, dst in collect_dynamic_libs("liquidglass"):
    binaries.append((src, dst or "liquidglass"))

a = Analysis(
    [os.path.join(ROOT, "app_qt", "main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        "app_qt", "app_qt.core", "app_qt.theme",
        "liquidglass", "liquidglass_qt", "liquidglass_win",
        "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "PySide6.QtWebEngineCore",
              "PySide6.Qt3DCore", "PySide6.QtMultimedia"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="aq-helper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "app", "app.ico"),
    version=None,
)
