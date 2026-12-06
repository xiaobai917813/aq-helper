# -*- coding: utf-8 -*-
"""诊断：一次自然滑动（约 0.3~0.5s）能滚到多少 %

用户实测落点：大部分 135% / 155%，180% 极少；90%→60% 的小幅精调很常见。
本脚本按「一次滑动的格数」扫描，看当前参数下每种滑动长度的落点。
"""
import os
import sys
import time
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

root = tk.Tk()
root.geometry("1000x700+0+0")
root.update()
t = aq_craft_tree.open_craft_tree(root, ROOT)
for _ in range(30):
    t.win.update(); time.sleep(0.005)
t._switch("research")
for _ in range(40):
    t.win.update(); time.sleep(0.005)
c = t.tree_canvas
ex, ey = c.winfo_width() // 2, c.winfo_height() // 2


def pump(gap):
    a = time.perf_counter()
    while time.perf_counter() - a < gap:
        t.win.update()
        time.sleep(0.002)


def fresh():
    t._zoom = 1.0
    t._zoom_shown = 1.0
    t._z_gaps = []
    t._z_last = 0.0
    t._z_boost = 1.0
    t._wacc.clear()
    t._zoom_anchor = None
    t._zoom_cancel()
    t._render_detail()
    t._render_tree()
    pump(0.12)


def burst(gap, n):
    fresh()
    seq = []
    for _ in range(n):
        z0 = t._zoom
        c.event_generate("<MouseWheel>", delta=120, x=ex, y=ey,
                         rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
        seq.append((t._zoom / z0 - 1) * 100)
        pump(gap)
    return seq, t._zoom


print("参数 START=%.0fms FAST=%.0fms SAMPLES=%d MAX=%.0f"
      % (t.Z_BOOST_START * 1000, t.Z_BOOST_FAST * 1000,
         t.Z_BOOST_SAMPLES, t.Z_BOOST_MAX))
print()
print("一次滑动（30ms/格）不同格数的落点：")
for n in (4, 6, 8, 10, 12, 14, 16, 20):
    seq, z = burst(0.030, n)
    print("  %2d 格（%.2fs）→ %5.1f%%   序列 %s"
          % (n, n * 0.03, z * 100, " ".join("%.1f" % v for v in seq)))
print()
print("一次滑动（20ms/格）：")
for n in (6, 10, 14, 20):
    seq, z = burst(0.020, n)
    print("  %2d 格（%.2fs）→ %5.1f%%" % (n, n * 0.02, z * 100))
print()
print("小幅精调（慢滚 1%/格）从 100% 缩到 60% 需要几格：")
fresh()
n = 0
while t._zoom > 0.60 and n < 200:
    c.event_generate("<MouseWheel>", delta=-120, x=ex, y=ey,
                     rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
    n += 1
    pump(0.12)
print("  %d 格 → %.1f%%" % (n, t._zoom * 100))

t.win.destroy()
root.destroy()
