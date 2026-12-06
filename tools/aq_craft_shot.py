# -*- coding: utf-8 -*-
"""科技树窗口截图（自己开窗口自己截，绝不按模糊标题去动别人的窗口）

产出：
    docs\科技树预览-v7.png   常态
    docs\科技树悬停-v7.png   鼠标悬停在某张档位卡上
"""
import ctypes
import os
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk  # noqa: E402
from PIL import ImageGrab  # noqa: E402

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

root = tk.Tk()
root.geometry("1000x700+0+0")


def shot(win, path):
    # 只把自己开的窗口提到前台，绝不去动别人的窗口
    win.lift()
    win.attributes("-topmost", True)
    win.update_idletasks()
    win.update()
    time.sleep(0.35)
    win.update()
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    img.save(path)
    win.attributes("-topmost", False)
    print("OK %s  %dx%d" % (path, img.size[0], img.size[1]))


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+60+40")
    t._switch("research")
    for _ in range(40):
        t.win.update_idletasks()
        t.win.update()
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    t._render_tree()
    t.win.update_idletasks()
    t.win.update()
    time.sleep(0.4)
    t.win.update()

    shot(t.win, os.path.join(ROOT, "docs", "科技树预览-v7.png"))

    # 悬停：挑一张视口内的卡，投递 Motion
    c = t.tree_canvas
    vh, vw = c.winfo_height(), c.winfo_width()
    for (x1, y1, x2, y2, tag, body, kcol, sh) in t._cards:
        if y2 < vh and x2 < vw:
            c.event_generate("<Motion>", x=int((x1 + x2) // 2),
                             y=int((y1 + y2) // 2))
            break
    t.win.update_idletasks()
    t.win.update()
    time.sleep(0.3)
    t.win.update()
    shot(t.win, os.path.join(ROOT, "docs", "科技树悬停-v7.png"))

    # 滚轮放大态（160%）：左卡必须跟着一起放大
    t._zoom = 1.6
    t._render_detail()
    t._render_tree()
    t._update_zoom_label()
    t.win.update_idletasks()
    t.win.update()
    time.sleep(0.3)
    shot(t.win, os.path.join(ROOT, "docs", "科技树-放大.png"))

    # 拖动平移态：按住左键拖到画面中部，横竖进度条都不在起点
    c = t.tree_canvas
    cx = c.winfo_rootx() + c.winfo_width() // 2
    cy = c.winfo_rooty() + c.winfo_height() // 2
    c.event_generate("<ButtonPress-1>", x=c.winfo_width() // 2,
                     y=c.winfo_height() // 2, rootx=cx, rooty=cy)
    c.event_generate("<B1-Motion>", x=c.winfo_width() // 2 - 260,
                     y=c.winfo_height() // 2 - 190,
                     rootx=cx - 260, rooty=cy - 190, state=0x0100)
    c.event_generate("<ButtonRelease-1>", x=c.winfo_width() // 2 - 260,
                     y=c.winfo_height() // 2 - 190,
                     rootx=cx - 260, rooty=cy - 190)
    t.win.update_idletasks()
    t.win.update()
    time.sleep(0.3)
    shot(t.win, os.path.join(ROOT, "docs", "科技树-拖动.png"))
    print("    拖动后 xview=%.3f yview=%.3f" % (c.xview()[0], c.yview()[0]))

    t._zoom_reset()
    t.win.update()

    # 配方墙：顶部（装备/弹药）+ 底部（药品/战术道具，原来整类不显示）
    t._switch("recipe")
    t._set_type("全部")
    t.win.update_idletasks()
    t.win.update()
    t.recipe_canvas.yview_moveto(0.0)
    t.win.update()
    time.sleep(0.3)
    shot(t.win, os.path.join(ROOT, "docs", "配方墙-上.png"))
    t.recipe_canvas.yview_moveto(1.0)
    t.win.update_idletasks()
    t.win.update()
    time.sleep(0.3)
    shot(t.win, os.path.join(ROOT, "docs", "配方墙-下.png"))

    t.win.destroy()
    root.destroy()


root.after(700, go)
root.mainloop()