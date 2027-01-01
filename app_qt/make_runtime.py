# -*- coding: utf-8 -*-
"""把基础 Python 运行时复制到 .venv_qt\\runtime 并把解释器改名为 aq-helper.exe。

为什么要改名：游戏加加把 python.exe 当成游戏，会弹游戏内监控/悬浮窗；
真实解释器进程名变成 aq-helper.exe 后就不再命中它的游戏库。
用法：.venv_qt\\Scripts\\python.exe app_qt\\make_runtime.py
"""
import os
import shutil
import sys

BASE = sys.base_prefix
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, ".venv_qt", "runtime")


def main():
    if not os.path.isfile(os.path.join(BASE, "python.exe")):
        print("找不到基础 Python 运行时：%s" % BASE)
        return 1
    if os.path.isdir(DST):
        shutil.rmtree(DST)
    os.makedirs(DST)
    for f in ("python.exe", "python3.dll", "python314.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        src = os.path.join(BASE, f)
        if not os.path.isfile(src):
            # 版本号可能变化，按实际存在的 python3*.dll 兜底
            if f.startswith("python3") and f.endswith(".dll") and f != "python3.dll":
                cand = sorted(x for x in os.listdir(BASE)
                              if x.startswith("python3") and x.endswith(".dll") and x != "python3.dll")
                if cand:
                    src = os.path.join(BASE, cand[0])
        if not os.path.isfile(src):
            continue
        dst_name = "aq-helper.exe" if f == "python.exe" else os.path.basename(src)
        shutil.copy2(src, os.path.join(DST, dst_name))
    dlls = os.path.join(BASE, "DLLs")
    if os.path.isdir(dlls):
        shutil.copytree(dlls, os.path.join(DST, "DLLs"))
    lib = os.path.join(BASE, "Lib")
    if os.path.isdir(lib):
        shutil.copytree(lib, os.path.join(DST, "Lib"),
                        ignore=lambda d, names: [n for n in names if n in ("site-packages", "__pycache__")])
    # ★ 再放一份 GUI 子系统的启动器 aq-helperw.exe。
    #   aq-helper.exe 是控制台版（给 tools 子进程用），Run 键 / 通知协议 / 计划任务
    #   必须用 GUI 版，否则每次拉起都多弹一个黑窗。
    #   这里优先复制 venv 里的 pythonw.exe：它自带 venv 定位，不依赖 PYTHONPATH，
    #   被注册表直接拉起时也能 import 到 PySide6。
    gui_src = os.path.join(ROOT, ".venv_qt", "Scripts", "pythonw.exe")
    if not os.path.isfile(gui_src):
        gui_src = os.path.join(BASE, "pythonw.exe")
    if os.path.isfile(gui_src):
        shutil.copy2(gui_src, os.path.join(DST, "aq-helperw.exe"))
        print("GUI 启动器已生成：%s" % os.path.join(DST, "aq-helperw.exe"))
    else:
        print("[WARN] 找不到 pythonw.exe，开机跑/点通知仍可能弹黑窗")
    print("运行时已生成：%s" % os.path.join(DST, "aq-helper.exe"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
