# -*- coding: utf-8 -*-
"""生成交付用截图：130% 科技树局部（说明行嵌图标）+ 奖励窗口已有"""
import sys
import time

sys.path.insert(0, r"E:\deepseek6\app")
import tkinter as tk
from PIL import ImageGrab
import aq_craft_tree as T

root = tk.Tk()
w = T.open_craft_tree(root, r"E:\deepseek6", on_log=lambda *a: None)
t = T._INSTANCE
t.win.geometry("1180x820+60+40")
for _ in range(40):
    t.win.update_idletasks()
    t.win.update()
    if t.tree_canvas.winfo_width() > 200:
        break
    time.sleep(0.03)
t._switch("research")
for _ in range(20):
    t.win.update_idletasks()
    t.win.update()

t._zoom = 1.25
t._zoom_shown = 1.25
t._zoom_apply(True)
t.win.attributes("-topmost", True)
for _ in range(30):
    t.win.update_idletasks()
    t.win.update()
time.sleep(0.6)
root.update()

c = t.tree_canvas
c.update_idletasks()
x0, y0 = c.winfo_rootx(), c.winfo_rooty()
x1, y1 = x0 + c.winfo_width(), y0 + c.winfo_height()
out = r"E:\deepseek6\docs\科技树-说明行图标.png"
ImageGrab.grab(bbox=(x0, y0, x1, y1)).save(out)
print("z=1.25 item=%d 截图 %s (%dx%d)" % (len(c.find_all()), out, x1 - x0, y1 - y0))
t.win.attributes("-topmost", False)
root.destroy()
