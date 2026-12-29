# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec —— 暗区突围无限小助手 Qt 液态玻璃版（单文件 exe）
# 用法：.venv_qt\Scripts\python.exe -m PyInstaller app_qt\aq-helper.spec --noconfirm
# 产物：dist\aq-helper.exe（自带运行时，无需装 Python）
import glob
import os
from PyInstaller.utils.hooks import collect_dynamic_libs

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
VENV = os.path.join(ROOT, ".venv_qt", "Lib", "site-packages")

# 只带运行必需的数据：物品库/制造台/名字表 + 顶层工具脚本。
# 排除：item_images(101M 图库，运行时走 CDN 缓存)、market/shop_cache(缓存)、
#       tools/aq_app_extracted(反编译产物，版权不属于本项目)、shots 等。
datas = [
    (os.path.join(ROOT, "assets", "itemdb"), "assets/itemdb"),
    (os.path.join(ROOT, "assets", "craft"), "assets/craft"),
    (os.path.join(ROOT, "assets", "item_names.json"), "assets"),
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
for _py in sorted(glob.glob(os.path.join(ROOT, "tools", "*.py"))):
    datas.append((_py, "tools"))

# 随包精简 Python 运行时：tools/*.py 是子进程跑的，需要独立解释器。
# 由 app_qt\make_dist_runtime.py 生成；首次运行时释放到 exe 目录的 runtime\。
_rt = os.path.join(ROOT, "dist_runtime", "runtime")
if os.path.isdir(_rt):
    datas.append((_rt, "runtime"))
else:
    print("[WARN] 未找到 dist_runtime/runtime，打出来的包在没装 Python 的电脑上跑不了业务脚本。"
          "先跑：.venv_qt\\Scripts\\python.exe app_qt\\make_dist_runtime.py")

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
