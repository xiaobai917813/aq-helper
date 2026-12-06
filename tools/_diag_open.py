# -*- coding: utf-8 -*-
"""量开窗耗时构成：数据加载 / 配方墙 / 芯片行 / 首次画树 / 渐变底图。"""
import os
import sys
import time
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree as A  # noqa: E402

root = tk.Tk()
root.geometry("1000x700+0+0")
acc = []


def timed(name):
    orig = getattr(A.CraftTree, name)

    def f(self, *a, **k):
        t0 = time.perf_counter()
        try:
            return orig(self, *a, **k)
        finally:
            acc.append((name, (time.perf_counter() - t0) * 1000))
    setattr(A.CraftTree, name, f)


for n in ("_build", "_build_recipe_page", "_build_research_page",
          "_render_recipe", "_recipe_card", "_render_tree",
          "_render_detail", "_bg_photo", "_prewarm_fonts"):
    timed(n)


def go():
    t0 = time.perf_counter()
    t = A.open_craft_tree(root, ROOT)
    ctor = (time.perf_counter() - t0) * 1000
    t.win.geometry("1120x780+60+40")
    t1 = time.perf_counter()
    for _ in range(60):
        t.win.update_idletasks()
        t.win.update()
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.02)
    show = (time.perf_counter() - t1) * 1000
    print("构造 %.0f ms   到窗口可见 %.0f ms   合计 %.0f ms"
          % (ctor, show, ctor + show))
    print()
    agg = {}
    for n, ms in acc:
        if n not in agg:
            agg[n] = [0, 0.0]
        agg[n][0] += 1
        agg[n][1] += ms
    for n, (cnt, ms) in sorted(agg.items(), key=lambda x: -x[1][1]):
        print("  %-22s ×%-4d %8.1f ms" % (n, cnt, ms))
    print()
    print("配方墙卡片数 =", len(getattr(t, "recipe_canvas", tk.Canvas()).winfo_children()))
    print("imgs 缓存 =", len(t.imgs), " 渐变底图 =", len(t._bgimgs))
    t.win.destroy()
    root.destroy()


root.after(400, go)
root.mainloop()