# -*- coding: utf-8 -*-
"""缩放锚点稳定性（2026-12-04，用户："每次滚动会小幅度抖动"）

背景：旧实现是「先画一帧没对正的 → 35ms 后 moveto 跳到对正位置」，
每格肉眼可见 4~5px 抖动；且中间帧不做补偿，连滚会累积漂移。
现在：render → 锚点补偿 → 画布重绘，一帧到位。
2026-12-05 起缩放带过渡动画（一格摊成 ~3 帧），每一帧都必须补偿到位。

断言：
  1) 内容中间位置连续滚 8 格，每一帧（含动画中间帧）锚点误差 < 1.5px
  2) 动画确实在逐帧过渡（每格 ≥ 2 帧），不是一步跳到目标
  3) 连发不按格数逐帧画（单格成本 < 6ms）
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
# 滚到内容中间：贴左上角时原点会被 0 夹住，锚点物理上无法保持
c.yview_moveto(0.45)
c.xview_moveto(0.15)
for _ in range(30):
    t.win.update(); time.sleep(0.005)

ex, ey = c.winfo_width() // 2, c.winfo_height() // 2


def probe():
    return dict(ax=c.canvasx(ex), ay=c.canvasy(ey), z=t._zoom_shown,
                dx=t._dx_shown)


def err(a, b):
    r = b["z"] / a["z"]
    return ((b["ax"] - b["dx"]) / r - (a["ax"] - a["dx"]),
            b["ay"] / r - a["ay"])


print("[1] 连续 8 格：每一帧（含动画中间帧）锚点误差")
# ★ 2026-12-05 缩放改为过渡动画：一格 1% 会被摊成 ~3 帧（30ms/帧），
#   每一帧都必须做锚点补偿且误差 < 1.5px。老的「中间帧 vs 尾帧位移」
#   判据随节流一起退役，改成「逐帧误差 + 帧数下限」。
worst_err = 0.0
frames_total = 0
for i in range(8):
    time.sleep(0.13)
    a = probe()
    prev = a["z"]
    c.event_generate("<MouseWheel>", delta=120, x=ex, y=ey,
                     rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
    dl = time.perf_counter() + 1.0
    while time.perf_counter() < dl:
        t.win.update()
        time.sleep(0.002)
        if t._zoom_shown != prev:          # 出现了一个新渲染帧
            b = probe()
            e = err(a, b)
            worst_err = max(worst_err, (e[0] ** 2 + e[1] ** 2) ** 0.5)
            frames_total += 1
            prev = b["z"]
        if t._zoom_job is None:            # 动画收敛（收尾帧已画）
            break
    d = probe()
    e = err(a, d)
    m = (e[0] ** 2 + e[1] ** 2) ** 0.5
    worst_err = max(worst_err, m)
    print("    第%d格 %d 帧 → z=%.3f 误差(%5.2f,%5.2f)"
          % (i + 1, frames_total, d["z"], e[0], e[1]))

check("动画确实在逐帧过渡（8 格合计 ≥ 16 帧）", frames_total >= 16,
      "%d 帧 / 8 格" % frames_total)
check("任意帧锚点误差 < 1.5px", worst_err < 1.5, "最大 %.2f px" % worst_err)

print()
print("[2] 连发 20 格：单格成本")
t._zoom_reset()
for _ in range(30):
    t.win.update(); time.sleep(0.005)
a = time.perf_counter()
for _ in range(20):
    c.event_generate("<MouseWheel>", delta=120, x=ex, y=ey,
                     rootx=c.winfo_rootx() + ex, rooty=c.winfo_rooty() + ey)
burst = (time.perf_counter() - a) * 1000
t.win.update(); time.sleep(0.1); t.win.update()
check("连发单格成本 < 6ms", burst / 20.0 < 6.0, "%.2f ms/格" % (burst / 20.0))

t.win.destroy()
root.destroy()

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
