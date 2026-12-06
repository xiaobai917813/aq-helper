# -*- coding: utf-8 -*-
"""多档缩放截图：验证说明行内小图在各档都不挤、不溢出"""
import sys
import time

sys.path.insert(0, r"E:\deepseek6\app")
import tkinter as tk
from PIL import ImageGrab
import aq_craft_tree as T

root = tk.Tk()
w = T.open_craft_tree(root, r"E:\deepseek6", on_log=lambda *a: None)
t = T._INSTANCE
t.win.geometry("1120x780+40+40")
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

shot = t.tree_canvas
for z in (1.0, 1.6, 0.7, 0.45):
    t._zoom = z
    t._zoom_shown = z
    t._zoom_apply(True)
    for _ in range(25):
        t.win.update_idletasks()
        t.win.update()
    c = t.tree_canvas
    c.update_idletasks()
    x0 = c.winfo_rootx()
    y0 = c.winfo_rooty()
    x1 = x0 + c.winfo_width()
    y1 = y0 + c.winfo_height()
    out = r"E:\deepseek6\assets\craft\_zoom_%03d.png" % int(z * 100)
    ImageGrab.grab(bbox=(x0, y0, x1, y1)).save(out)
    items = len(c.find_all())
    print("z=%.2f  item=%d  截图=%s" % (z, items, out))
root.destroy()
