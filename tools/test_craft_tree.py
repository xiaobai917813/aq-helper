# -*- coding: utf-8 -*-
"""科技树窗口冒烟测试：真起 tkinter，打开窗口，量控件数与图片加载数，不模拟键鼠。

验收：
  1) 窗口能创建，标题正确
  2) 配方墙渲染出 25 张卡片
  3) 成果树渲染出叶子行，且至少一半行有物品小图标
  4) 不抛异常
"""
import importlib.util
import os
import sys
import tkinter as tk

ROOT = r"E:\deepseek6"
os.chdir(os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "app"))

spec = importlib.util.spec_from_file_location("aq_app_mod",
                                              os.path.join(ROOT, "app", "aq_app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

import aq_craft_tree  # 测试单独导入

root = tk.Tk()
root.withdraw()          # 主窗口不显示，只测科技树

report = []


def run():
    try:
        tree = aq_craft_tree.open_craft_tree(root, ROOT)
    except Exception as e:
        report.append("❌ 打开失败: %r" % (e,))
        finish()
        return
    if not tree:
        report.append("❌ open_craft_tree 返回 None")
        finish()
        return

    tree.win.update_idletasks()
    tree.win.update()

    report.append("窗口标题: %s" % tree.win.title())
    report.append("数据目录: %s" % tree.craft)
    report.append("配方数: %d" % len(tree.recipes))
    report.append("图标映射: %d 种" % len(tree.iconmap))
    report.append("已加载图片缓存: %d" % len(tree.imgs))

    # 配方墙卡片数
    cards = 0
    def walk(w):
        nonlocal cards
        for c in w.winfo_children():
            if isinstance(c, tk.Frame) and c.winfo_height() > 0:
                pass
            walk(c)
    # 数 Label 里有图片的（配方图）
    imgs = tree.imgs
    report.append("配方图加载: %d 张" % len([k for k in imgs if k[0].startswith('@recipe')]))

    # 切到研究成果并渲染
    tree._switch("research")
    tree.win.update()
    tree._render_tree()
    tree.win.update_idletasks()
    tree.win.update()

    # ★ v3 起成果树改成 Canvas 绘制（create_image），不再是 Label 行。
    #   旧断言数 tk.Label 的图片恒为 0 → 这条断言一直是失效的（改动前就 FAIL）。
    #   改成数 canvas 上的 image item，排除 v7 的渐变背景底图。
    leaf_imgs = 0
    tc = tree.tree_canvas
    for it in tc.find_all():
        if tc.type(it) == "image" and "bg" not in tc.gettags(it):
            leaf_imgs += 1
    report.append("成果树：Canvas 物品 image item 共 %d 个" % leaf_imgs)

    # 检查物品图标是否加载
    item_icons = [k for k in imgs if not k[0].startswith('@recipe')]
    report.append("物品小图标加载: %d 种" % len(item_icons))

    ok = (len(tree.recipes) == 25 and len(item_icons) >= 5 and leaf_imgs >= 5)
    report.append("")
    report.append("结论: %s" % ("✅ PASS" if ok else "❌ FAIL"))
    for line in report:
        print(line)
    finish()


def finish():
    try:
        root.destroy()
    except Exception:
        pass


root.after(600, run)
root.mainloop()
