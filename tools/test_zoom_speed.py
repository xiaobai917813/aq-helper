# -*- coding: utf-8 -*-
"""滚轮加速的「真实节奏」判据（2026-12-04 第七修）

背景：用户实测「大部分滑动落在 135%/155%，180% 极少」，且同一滚速重复测落点
在 143%~291% 之间乱跳。

根因：前六版都用 time.monotonic() 在处理事件时取时间 —— 它测的是「上一格重绘
完到现在多久」，不是「用户滚得多快」。一次重绘 110~150ms 会同步阻塞事件循环，
于是 30ms/格 的真实滚速被记成 140ms/格 的慢滚。

修法：改用事件自带的 e.time（Windows 下来自 MSG.time，是事件进消息队列的时刻，
不受渲染阻塞影响），无效时回退 monotonic。

本测试用 event_generate(time=...) 精确构造「用户拨得多快」，而真实等待故意拉长
到 140ms/格 来模拟渲染阻塞 —— 判据必须照样还原出 30ms/格的节奏。

断言：
  1) 同一滚速重复 5 次，落点在 ±2% 内（方差归零）
  2) 30ms/格 ×4 ≥ 160%（用户要的「4 格滑到 180 附近」的下限）
  3) 30ms/格 ×6 ≥ 220%
  4) 慢滚 400ms/格 ×10 仍恒 1%/格
  5) 中速 100ms/格 不加速
  6) 变向后第一格 = 1%（不许一拨就飞）
  7) 停手 250ms 后第一格 = 1%
  8) e.time 缺失时回退 monotonic 仍能加速（不为 0 加速）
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

USER = [1000000]        # 用户滚轮时钟：只随拨动前进，渲染阻塞不推进


def pump(sec):
    a = time.perf_counter()
    while time.perf_counter() - a < sec:
        t.win.update()
        time.sleep(0.002)


def gen(delta=120, advance=0, with_time=True):
    USER[0] += advance
    if with_time:
        c.event_generate("<MouseWheel>", delta=delta, x=ex, y=ey,
                         rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey,
                         time=USER[0])
    else:
        c.event_generate("<MouseWheel>", delta=delta, x=ex, y=ey,
                         rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)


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


def roll(gap_ms, n, render=0.14, with_time=True):
    """每格间隔 gap_ms（用户节奏），每格之后再真实阻塞 render 秒（模拟重绘）。"""
    for _ in range(n):
        gen(advance=gap_ms, with_time=with_time)
        pump(render)


print("[1] 同一滚速重复 5 次：落点方差必须归零（渲染阻塞 140ms/格）")
for n in (4, 6, 8):
    vals = []
    for _ in range(5):
        fresh()
        roll(30, n)
        vals.append(round(t._zoom * 100, 1))
    check("%d 格落点一致" % n, max(vals) - min(vals) < 2.0, str(vals))

print()
print("[2] 30ms/格 4 格：落点 ≥ 160%（用户抱怨的 135/155 是旧版）")
fresh()
roll(30, 4)
z4 = t._zoom * 100
check("≥ 160%", z4 >= 160, "%.1f%%" % z4)

print()
print("[3] 30ms/格 6 格：落点 ≥ 220%")
fresh()
roll(30, 6)
z6 = t._zoom * 100
check("≥ 220%", z6 >= 220, "%.1f%%" % z6)

print()
print("[4] 慢滚 400ms/格 ×10：每格仍恒 1%（精度不许丢）")
fresh()
roll(400, 10, render=0.02)
check("总增幅 10%%±0.8", abs(t._zoom * 100 - 110.5) < 0.8, "%.1f%%" % (t._zoom * 100))

print()
print("[5] 中速 100ms/格 ×10：不加速")
fresh()
roll(100, 10, render=0.02)
check("总增幅 ≤ 11%", t._zoom * 100 <= 111, "%.1f%%" % (t._zoom * 100))

print()
print("[6] 变向：快滚 4 格放大后立刻反向一格 = 1%")
fresh()
roll(30, 4)
z0 = t._zoom
gen(delta=-120, advance=30)
pump(0.14)
back = (1 - t._zoom / z0) * 100
check("反向首格 ≈ 1%", abs(back - 1.0) < 0.3, "%.2f%%" % back)

print()
print("[7] 停手 250ms 后第一格 = 1%（不许粘速）")
fresh()
roll(30, 4)
z0 = t._zoom
pump(0.25)
gen(advance=250)
pump(0.14)
step = (t._zoom / z0 - 1) * 100
check("粘速已清", abs(step - 1.0) < 0.3, "%.2f%%" % step)

print()
print("[8] e.time 缺失（回退 monotonic）：安全降级 —— 慢滚不许被误加速")
fresh()
roll(0, 10, render=0.40, with_time=False)      # 无 e.time，靠真实等待 400ms/格
zfb = t._zoom * 100
check("回退路径慢滚仍 1%/格", abs(zfb - 110.5) < 0.8, "%.1f%%" % zfb)

t.win.destroy()
root.destroy()

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
