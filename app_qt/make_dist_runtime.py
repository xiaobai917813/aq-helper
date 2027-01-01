# -*- coding: utf-8 -*-
"""生成随包分发的精简 Python 运行时 → dist_runtime/runtime。

为什么需要它：主程序是 PyInstaller 单文件 exe，但它只承载界面；真正干活的
tools/*.py（签到 / 刷新商店 / 领取任务 / 活跃度 / 查价 …）是用子进程跑的，
需要一个独立的解释器。旧发布包没带，落到没装 Python 的电脑上这些功能全废。

解释器改名成 aq-helper.exe：游戏加加会把 python.exe 当游戏弹悬浮窗。
核心脚本全是纯标准库，所以不需要 site-packages。

用法：.venv_qt\\Scripts\\python.exe app_qt\\make_dist_runtime.py
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, "dist_runtime", "runtime")

# Lib 下与本项目无关的大件，剔掉省体积（核心脚本只用标准库网络/JSON/加密哈希）
SKIP_LIB = {
    "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip",
    "lib2to3", "distutils", "pydoc_data", "curses", "msilib", "venv",
    "site-packages", "__pycache__", "config", "config-3",
}
SKIP_ANY = {"__pycache__", "test", "tests", "idle_test"}


def _ignore(dirpath, names):
    base = os.path.basename(dirpath)
    drop = set()
    for n in names:
        if n in SKIP_ANY:
            drop.add(n)
        elif base == "Lib" and (n in SKIP_LIB or n.startswith("config-")):
            drop.add(n)
    return drop


def main():
    base = sys.base_prefix
    if not os.path.isfile(os.path.join(base, "python.exe")):
        print("[ERR] 找不到基础 Python：%s" % base)
        return 1
    if os.path.isdir(DST):
        shutil.rmtree(DST)
    os.makedirs(DST)

    # 解释器 + 必需 DLL
    # ★ 同时带一份 GUI 子系统的启动器 aq-helperw.exe：
    #   aq-helper.exe 是控制台版（给 tools 子进程用，stdout 要能捕获），
    #   而 Run 键 / 通知协议 / 计划任务必须用 GUI 版，否则会多弹一个黑窗。
    for f in ("python.exe", "pythonw.exe", "python3.dll",
              "vcruntime140.dll", "vcruntime140_1.dll"):
        src = os.path.join(base, f)
        if os.path.isfile(src):
            name = {"python.exe": "aq-helper.exe",
                    "pythonw.exe": "aq-helperw.exe"}.get(f, f)
            shutil.copy2(src, os.path.join(DST, name))
    for f in sorted(os.listdir(base)):
        if f.startswith("python3") and f.endswith(".dll") and f != "python3.dll":
            shutil.copy2(os.path.join(base, f), os.path.join(DST, f))

    for sub in ("DLLs", "Lib"):
        src = os.path.join(base, sub)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(DST, sub), ignore=_ignore)

    total = sum(os.path.getsize(os.path.join(d, f))
                for d, _, fs in os.walk(DST) for f in fs)
    n = sum(len(fs) for _, _, fs in os.walk(DST))
    print("[OK] %s" % DST)
    print("     %d 个文件, %.2f MB" % (n, total / 1048576))
    return 0


if __name__ == "__main__":
    sys.exit(main())