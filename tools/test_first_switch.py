# -*- coding: utf-8 -*-
"""首次点「研究成果」要按真实视口裁剪（2026-12-04）

回归的 bug：窗口刚开时 page_research 还没 pack，树画布尺寸是 1x1。
此时 _switch("research") 立刻 _render_tree()，裁剪逻辑看到的视口是 1x1，
判断"整屏都看不见"→ 反而退回全量绘制：392 个 item / 230ms。
修法：画布宽度 <= 1 时先 update_idletasks() 拿到真实尺寸再画。

断言：
  1) 切换后画布拿到真实宽度（> 200）
  2) 首次绘制是裁剪过的（item < 300，远少于全量 392）
  3) 反复切页不重建（第二次切换 < 60ms，item 数不变）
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


def pump(w, n=25, gap=0.005):
    for _ in range(n):
        w.win.update()
        time.sleep(gap)


root = tk.Tk()
root.geometry("1000x700+0+0")
root.update()

tree = aq_craft_tree.open_craft_tree(root, ROOT)
pump(tree)
check("开窗后默认在配方页", tree._cur_tab == "recipe")

t0 = time.perf_counter()
tree._switch("research")
first_ms = (time.perf_counter() - t0) * 1000
pump(tree)
c = tree.tree_canvas
items = len(c.find_all())

check("切换后画布拿到真实宽度", c.winfo_width() > 200,
      "%dx%d" % (c.winfo_width(), c.winfo_height()))
check("首次绘制已裁剪（< 300 item，全量 392）", items < 300, "%d 个" % items)
check("首次切换耗时可接受（< 400ms）", first_ms < 400, "%.0f ms" % first_ms)

t0 = time.perf_counter()
tree._switch("recipe")
tree._switch("research")
again_ms = (time.perf_counter() - t0) * 1000
pump(tree, 5)
check("二次切换复用不重建（< 60ms）", again_ms < 60, "%.1f ms" % again_ms)
check("二次切换 item 数不变", len(c.find_all()) == items,
      "%d → %d" % (items, len(c.find_all())))

tree.win.destroy()
root.destroy()

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
