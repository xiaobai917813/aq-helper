# -*- coding: utf-8 -*-
"""验证子窗口定位：真实起 tkinter，直接调 Python 方法打开各子窗口，量它们的屏幕坐标。

不模拟任何键鼠输入（符合零模拟输入约束），只验证 _place_child 的数学效果：
  1. 子窗口是否居中于主窗口（而不是屏幕左上角 0,0）
  2. 多个子窗口是否级联错开（而不是完全重叠）
"""
import importlib.util
import os
import sys
import tkinter as tk

ROOT = r"E:\deepseek6"
APP_DIR = os.path.join(ROOT, "app")
os.chdir(APP_DIR)
# ★ aq_app 里 import aq_theme：按路径加载模块不会把 app 目录放进 sys.path，
#   必须手动补，否则 ModuleNotFoundError（2026-12-06 主题系统上线后炸出来的）。
sys.path.insert(0, APP_DIR)
# ★ 预览模式：跳过启动 Cookie 检查（不联网）和开机任务判定，只验证窗口几何。
sys.argv = ["aq_app.py", "--ui-preview"]

spec = importlib.util.spec_from_file_location("aq_app_mod", os.path.join(APP_DIR, "aq_app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

root = tk.Tk()
app = mod.App(root)
root.update()

report = []


def probe():
    root.update()
    mx, my = root.winfo_rootx(), root.winfo_rooty()
    mw, mh = root.winfo_width(), root.winfo_height()
    report.append("主窗口: %dx%d 位置=(%d,%d)  中心=(%d,%d)"
                  % (mw, mh, mx, my, mx + mw // 2, my + mh // 2))

    for fn, label in (("show_shop", "商店"), ("show_rewards", "奖励"), ("show_tutorial", "教程")):
        try:
            getattr(app, fn)()
            root.update()
        except Exception as e:
            report.append("  %-4s 打开失败: %r" % (label, e))

    root.update()
    tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
    report.append("子窗口数量: %d" % len(tops))
    ok_center, ok_cascade = 0, 0
    prev = None
    for w in tops:
        try:
            title = w.title()
        except Exception:
            title = "?"
        gw, gh, gx, gy = w.winfo_width(), w.winfo_height(), w.winfo_rootx(), w.winfo_rooty()
        cx, cy = gx + gw // 2, gy + gh // 2
        dcx, dcy = abs(cx - (mx + mw // 2)), abs(cy - (my + mh // 2))
        cen = "居中✓" if (dcx <= 200 and dcy <= 200) else "偏离✗"
        # 是否真的不在屏幕左上角
        corner = "左上角✗" if (gx < 60 and gy < 60 and mx > 60) else "正常✓"
        if cen == "居中✓":
            ok_center += 1
        if prev is not None and (gx, gy) != prev:
            ok_cascade += 1
        prev = (gx, gy)
        report.append("  [%s] %dx%d 位置=(%d,%d) 中心偏移=(%d,%d) %s %s"
                      % (title[:16], gw, gh, gx, gy, dcx, dcy, cen, corner))

    report.append("")
    report.append("结论: 居中 %d/%d, 级联错开 %d/%d" % (ok_center, len(tops), ok_cascade, max(0, len(tops) - 1)))
    for line in report:
        print(line)
    try:
        root.destroy()
    except Exception:
        pass


root.after(1500, probe)
root.mainloop()

