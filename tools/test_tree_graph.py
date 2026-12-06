# -*- coding: utf-8 -*-
"""科技树图形化验收：真起窗口 → 切到研究成果 → 统计 canvas 图元 → 截图

验收点（现行布局：左卡详情 + 右侧单向树，档位横向并排卡片）：
  1) 画布有内容（图元数远超空树）
  2) 连线是 line 图元，且每张画出来的档位卡都有自己的连线
  3) 卡片是圆角多边形，带物品图标和文字
  4) 有滚动区域
  5) 截图落盘供人眼确认

★ 2026-12-05：原第 2 条写的是「连线数 ≥ 全部类型 + 全部档位」，
  自 2026-12-03 画布改成只画视口内的卡（视口裁剪）之后就一直 FAIL
  （实测 line=23，要求 ≥41），属于过期断言而非产品 Bug，已按裁剪后的语义改写。
"""
import os
import sys
import tkinter as tk
from collections import Counter

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

from PIL import ImageGrab  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


root = tk.Tk()
root.geometry("320x220+40+40")


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+120+80")
    t._switch("research")
    t.win.update_idletasks()
    t.win.update()
    root.update()

    c = t.tree_canvas
    items = c.find_all()
    kinds = Counter(c.type(i) for i in items)
    print("画布图元：%s  共 %d 个" % (dict(kinds), len(items)))
    print("当前配方：%s（%d 类成果）"
          % (t.cur_recipe.get("Name"),
             len(t.cur_recipe.get("affixList") or [])))
    print("scrollregion:", c.cget("scrollregion"))
    print()

    nb = len(t.cur_recipe.get("affixList") or [])
    nkids = sum(len(a.get("childrens") or [])
                for a in t.cur_recipe.get("affixList") or [])
    print("[验收]")
    check("画布有内容", len(items) > 20, "%d 个图元" % len(items))
    # ★ 画布只画视口内的卡（2026-12-03 视口裁剪），连线数随可见卡数变化。
    #   连线构成 = 主干 + 左卡连接线 + 每个可见类型块 2 条 + 每张可见卡 1 条，
    #   所以判据是「每张画出来的卡都有连线」，不能再按全量写死。
    check("有连线（line，每张可见卡都有）",
          kinds.get("line", 0) >= len(t._cards) + 4,
          "line=%d  可见卡 %d 张（全量 %d 类 + %d 档）"
          % (kinds.get("line", 0), len(t._cards), nb, nkids))
    check("有圆角节点（polygon）", kinds.get("polygon", 0) >= nb + nb,
          "polygon=%d" % kinds.get("polygon", 0))
    check("有图片（image）", kinds.get("image", 0) >= 1,
          "image=%d" % kinds.get("image", 0))
    check("有文字（text）", kinds.get("text", 0) >= nb + 2,
          "text=%d" % kinds.get("text", 0))
    check("有滚动区域", str(c.cget("scrollregion")) != "", c.cget("scrollregion"))

    # 截图（先置顶，避免被别的窗口挡住）
    try:
        t.win.attributes("-topmost", True)
        t.win.lift()
        t.win.focus_force()
        for _ in range(6):
            t.win.update()
            root.update()
            root.after(50)
    except Exception:
        pass
    try:
        x, y = t.win.winfo_rootx() - 8, t.win.winfo_rooty() - 34
        w, h = t.win.winfo_width() + 16, t.win.winfo_height() + 42
        shot = os.path.join(ROOT, "assets", "craft", "_科技树预览.png")
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(shot)
        print()
        print("截图: %s" % shot)
        check("截图已生成", os.path.getsize(shot) > 5000,
              "%.0f KB" % (os.path.getsize(shot) / 1024.0))
    except Exception as e:
        check("截图", False, repr(e))

    print()
    print("结论: %s" % ("✅ 全部 PASS" if not fails else "❌ FAIL %s" % fails))
    root.after(300, root.destroy)


root.after(700, go)
root.mainloop()
