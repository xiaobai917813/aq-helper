# -*- coding: utf-8 -*-
"""量「说明文字是否画出卡片外」：逐卡取 cd*_* tag 的 bbox，跟卡片矩形比"""
import os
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

print("缩放 %.3f  卡片数 %d" % (t._zoom_shown, len(t._cards)))
bad = 0
for idx, (x1, y1, x2, y2, tag, body, kcol, sh) in enumerate(t._cards):
    items = c.find_withtag(tag)
    ys = []
    for it in items:
        if c.type(it) in ("text", "image"):
            bb = c.bbox(it)
            if bb:
                ys.append(bb[3])
    if not ys:
        continue
    bottom = max(ys)
    over = bottom - y2
    if over > 0:
        bad += 1
        print("  卡#%d tag=%s 卡片高 %d  内容底 %d  超出 %+d"
              % (idx, tag, y2 - y1, bottom, over))
print("溢出卡片数：%d / %d" % (bad, len(t._cards)))

# 打印前 3 张卡的排版行长与行高
c2 = t
for bi in range(min(2, len(t._cards))):
    pass
print("\n_rich_layout 抽样：")
for txt in ["额外消耗 向量处理器 ×3，制造时间增加 1800分钟，100%概率额外产出 IND70战术头盔 ×1",
            "100%概率额外获得 IND200头盔 ×1"]:
    rows, rowh = c2._rich_layout(txt, c2._f(8), 182, 16)
    print("  行数 %d 行高 %d 宽预算 %d" % (len(rows), rowh, 182))
    for r in rows:
        print("     ", "".join(s[1] if s[0] != "i" else "[图%s]" % ("✓" if s[3] else "✗") for s in r))
print("\n图标映射抽查：")
for nm in ["IND70战术头盔", "向量处理器", "IND200头盔"]:
    im = c2.pic(nm, 16)
    print("   %-16s %s" % (nm, "有图 %dx%d" % (im.width(), im.height()) if im else "无图"))
root.destroy()
