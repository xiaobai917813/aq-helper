# -*- coding: utf-8 -*-
"""滚轮速度分档（2026-12-04，用户实测三档：慢滚恒1%、快滚峰值2.5%、极速5.5%，一次最多180%）

要求：慢滚 1% 不变；快滚要能一次滚到头。
判速度用「最近几格的最短间隔」，对重绘造成的偶发卡顿免疫。

断言：
  1) 慢滚（≥120ms/格）每格恒 1%
  2) 快滚（30ms/格）峰值 ≥ 8%，14 格总增幅 ≥ 150%
  3) 极速（10ms/格）峰值 ≥ 11%，14 格能到 ZMAX
  4) 停手 0.6s 后下一格回到 1%
  5) 上限/下限夹得住
"""
import os
import sys
import time
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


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
USER = [1000000]        # 用户滚轮时钟（e.time 语义：只随拨动前进）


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
    t._z_raw_ms = 0
    t._z_boost = 1.0
    t._z_step = 0
    t._z_fresh = False
    t._wacc.clear()
    t._zoom_anchor = None
    t._zoom_cancel()
    t._render_detail()
    t._render_tree()
    pump(0.1)


def roll(gap, n):
    """gap 秒/格。★ 用 e.time 传「用户节奏」：实机鼠标事件自带 MSG.time，
    而 event_generate 默认 time=0 会走 monotonic 回退路径（判据看到的是
    「用户间隔 + 渲染耗时」，测不出真实手感）。"""
    seq = []
    for _ in range(n):
        USER[0] += int(gap * 1000)
        z0 = t._zoom
        c.event_generate("<MouseWheel>", delta=120, x=ex, y=ey,
                         rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey,
                         time=USER[0])
        seq.append((t._zoom / z0 - 1) * 100)
        pump(gap)
    return seq


print("[1] 慢滚 400ms/格：恒 1%")
fresh()
s = roll(0.40, 8)
check("每格都是 1%", all(abs(v - 1.0) < 0.05 for v in s),
      " ".join("%.1f" % v for v in s))

print()
print("[2] 快滚 30ms/格：峰值 ≥ 8%，14 格 ≥ +150%")
fresh()
s = roll(0.030, 14)
total = (t._zoom - 1) * 100
check("峰值 ≥ 8%", max(s) >= 8.0, "峰值 %.1f%%" % max(s))
check("14 格总增幅 ≥ 150%", total >= 150, "+%.0f%%（1.00→%.2f）" % (total, t._zoom))

print()
print("[3] 极速 10ms/格：峰值 ≥ 11%，能到上限")
fresh()
s = roll(0.010, 16)
check("峰值 ≥ 11%", max(s) >= 11.0, "峰值 %.1f%%" % max(s))
check("到 ZMAX", abs(t._zoom - t.ZMAX) < 1e-6, "%.2f（上限 %.2f）" % (t._zoom, t.ZMAX))

print()
print("[4] 停手 0.6s 后回到 1%")
pump(0.65)
z0 = t._zoom
c.event_generate("<MouseWheel>", delta=-120, x=ex, y=ey,
                 rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
step = (1 - t._zoom / z0) * 100
check("停手后一格 ≈ 1%", abs(step - 1.0) < 0.15, "%.2f%%" % step)

print()
print("[5] 边界")
fresh()
roll(0.005, 60)
check("放大夹在上限", abs(t._zoom - t.ZMAX) < 1e-6, "%.2f" % t._zoom)
for _ in range(80):
    c.event_generate("<MouseWheel>", delta=-120, x=ex, y=ey,
                     rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
    pump(0.005)
check("缩小夹在下限", abs(t._zoom - t.ZMIN) < 1e-6, "%.2f（下限 %.2f）" % (t._zoom, t.ZMIN))

t.win.destroy()
root.destroy()

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
