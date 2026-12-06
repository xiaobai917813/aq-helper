# -*- coding: utf-8 -*-
"""逐个 item 打印 bbox，定位「内容底」到底由哪一项撑出来的"""
import sys

sys.path.insert(0, r"E:\deepseek6\app")
import tkinter as tk
import aq_craft_tree as T

root = tk.Tk()
root.geometry("1240x820")
w = T.open_craft_tree(root, r"E:\deepseek6", on_log=lambda *a: None)
root.update()
for _ in range(30):
    root.update_idletasks()
    root.update()
t = T._INSTANCE
t._switch("research")
for _ in range(30):
    root.update_idletasks()
    root.update()
c = t.tree_canvas

x1, y1, x2, y2, tag, body, kcol, sh = t._cards[0]
print("卡#0 矩形: (%d,%d)-(%d,%d)  高 %d" % (x1, y1, x2, y2, y2 - y1))
print("说明起点 y = %d" % (y1 + 29))
for it in c.find_withtag(tag):
    tp = c.type(it)
    bb = c.bbox(it)
    txt = c.itemcget(it, "text") if tp == "text" else ""
    if tp in ("text", "image"):
        print("  %-8s bbox=%-28s %s" % (tp, str(bb), txt[:34]))
    else:
        print("  %-8s bbox=%-28s" % (tp, str(bb)))

# 复算这一条的排版
r = t.cur_recipe
kid = (r.get("affixList") or [])[0].get("childrens")[0]
txt = kid.get("effect_text") or ""
rows, rowh = t._rich_layout(txt, t._f(8), 200 - 18, max(9, 16))
print("\n复算：行数 %d  行高 %d" % (len(rows), rowh))
print("文本:", txt)
root.destroy()
