# -*- coding: utf-8 -*-
"""配方墙完整性验收：每一个配方都必须真的画出卡片。

背景 bug（2026-12-03）：_render_recipe 按等级分组后，渲染循环第一句是
`if lv is None: continue`，把「未分级」整组跳过 —— 药品/战术道具全部无等级
→ 整类不显示；弹药里 3 发无等级的子弹也一起消失。25 个配方只画出 16 个。

验收：
  1) 「全部」渲染出的 formula_id 集合 == 数据里的全集，且无重复
  2) 逐个类型筛选，渲染集合 == 该类型全集（药品/战术道具不得为空）
  3) 曾经丢失的 9 个配方逐一在册
  4) 搜索过滤仍然正确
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
root = tk.Tk()
root.geometry("1000x700+0+0")     # 不能 withdraw，transient 子窗口否则不映射


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def rendered(t):
    """清点配方墙上真正创建出来的卡片 formula_id"""
    out = []

    def walk(w):
        for ch in w.winfo_children():
            fid = getattr(ch, "_fid", None)
            if fid is not None:
                out.append(fid)
            walk(ch)
    walk(t.recipe_inner)
    return out


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+60+40")
    for _ in range(40):
        t.win.update_idletasks()
        t.win.update()
        if t.recipe_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    t._switch("recipe")
    t.win.update_idletasks()
    t.win.update()

    allr = t.recipes
    allids = [r.get("formula_id") for r in allr]
    print("数据配方数 %d" % len(allr))
    print()

    # ---- 1) 全部 ----
    print("[1] 「全部」完整性")
    t._set_type("全部")
    t.win.update_idletasks()
    t.win.update()
    got = rendered(t)
    check("卡片数 == 配方数", len(got) == len(allids),
          "%d / %d" % (len(got), len(allids)))
    check("无重复卡片", len(got) == len(set(got)))
    miss = set(allids) - set(got)
    check("没有漏掉的配方", not miss, "漏 %s" % sorted(miss) if miss else "")

    # ---- 2) 逐类型 ----
    print()
    print("[2] 逐类型筛选")
    for ty in ["装备", "弹药", "药品", "战术道具"]:
        want = {r.get("formula_id") for r in allr if (r.get("type") or "") == ty}
        t._set_type(ty)
        t.win.update_idletasks()
        t.win.update()
        g = set(rendered(t))
        check("%s 全显示" % ty, g == want and len(want) > 0,
              "%d / %d" % (len(g), len(want)))

    # ---- 3) 曾经丢失的 9 个 ----
    print()
    print("[3] 曾经丢失的配方逐一在册")
    lost = [3, 46, 47, 26, 31, 48, 33, 35, 49]
    t._set_type("全部")
    t.win.update_idletasks()
    t.win.update()
    g = set(rendered(t))
    names = {r.get("formula_id"): r.get("Name") for r in allr}
    for fid in lost:
        check("%s（id %s）" % (names.get(fid, "?"), fid), fid in g)

    # ---- 4) 搜索 ----
    print()
    print("[4] 搜索过滤")
    t.search_var.set("龙息")
    t.win.update_idletasks()
    t.win.update()
    g = rendered(t)
    check("搜「龙息」命中 1 张", len(g) == 1, "实际 %d" % len(g))
    t.search_var.set("")
    t.win.update_idletasks()
    t.win.update()
    check("清空搜索恢复全量", len(rendered(t)) == len(allids),
          "%d" % len(rendered(t)))

    # ---- 5) 弹药等级（用户实测值） ----
    print()
    print("[5] 弹药穿甲等级")
    want_lv = {46: 2, 3: 3, 47: 4}     # 龙息 / PS / APWC
    byid = {r.get("formula_id"): r for r in allr}
    for fid, lv in want_lv.items():
        got_lv = byid.get(fid, {}).get("level")
        check("%s = %d 级" % (byid.get(fid, {}).get("Name", fid), lv),
              got_lv == lv, "实际 %r" % got_lv)
    ammo_none = [r.get("Name") for r in allr
                 if (r.get("type") or "") == "弹药" and r.get("level") is None]
    check("弹药已无未分级项", not ammo_none, "仍有 %s" % ammo_none)

    print()
    print("结论: %s" % ("✅ 全部 PASS" if not fails else "❌ FAIL %s" % fails))
    t.win.destroy()
    root.destroy()


root.after(700, go)
root.mainloop()