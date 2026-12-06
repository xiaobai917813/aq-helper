# -*- coding: utf-8 -*-
"""v7 视觉增强量化验收：渐变背景 / 卡片投影 / 悬停发光 / 连线不穿字 / 深色滚动条

真起 tkinter，用真实数据渲染，靠 canvas 显示列表和 itemcget 做断言，不模拟键鼠。
（<Motion> 用 event_generate 直接投递给 canvas，属于事件注入，不是鼠标模拟）

验收项：
  1) 渐变背景只有 1 个 image item，且压在显示列表最底层
  2) 背景铺满视口（宽高都 >= canvas 视口）
  3) 每张档位卡有 3 层投影
  4) 每张卡整体打了 tag，tag 下 item 数 >= 5（本体/色条/标题/徽章/说明）
  5) 悬停：边框转橙 + 加粗 + 底色提亮 + 投影推远；移开完全还原
  6) 同一点重复 Motion 不产生累积位移（无 Enter/Leave 抖动）
  7) 连线不穿字：任何画在卡片之后的 line 都不得与该卡内部相交
  8) 居中平移只搬前景，背景坐标不动，且命中矩形同步偏移
  9) 滚动条是经典 tk.Scrollbar 且槽色为深色（不是 ttk 原生白带）
"""
import os
import sys
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

ACCENT = "#e8722a"
fails = []
root = tk.Tk()
# ★ 不能 withdraw：科技树窗口是 transient(root)，父窗口一隐藏，
#   Windows 就不会真正映射子窗口，winfo_width 恒为 1，量不到真实布局。
root.geometry("1000x700+0+0")


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+40+40")
    t.win.update_idletasks()
    t.win.update()
    t._switch("research")
    t.win.update_idletasks()
    t.win.update()
    # 等窗口真正映射完（拿到真实视口尺寸）再量
    import time
    for _ in range(40):
        t.win.update_idletasks()
        t.win.update()
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    t._render_tree()
    t.win.update_idletasks()
    t.win.update()

    c = t.tree_canvas
    order = list(c.find_all())
    vw, vh = c.winfo_width(), c.winfo_height()
    print("视口 %dx%d  卡片 %d 张  canvas item 总数 %d"
          % (vw, vh, len(t._cards), len(order)))
    print()

    # ---- 1) 背景 ----
    print("[1] 渐变背景")
    bg = c.find_withtag("bg")
    check("背景只有 1 个 item", len(bg) == 1, "实际 %d" % len(bg))
    check("背景是 image 类型", bool(bg) and c.type(bg[0]) == "image")
    check("背景压在最底层", bool(bg) and order and order[0] == bg[0])

    # ---- 2) 铺满 ----
    print()
    print("[2] 背景覆盖")
    if bg:
        bx1, by1, bx2, by2 = c.bbox(bg[0])
        check("背景宽 >= 视口宽", (bx2 - bx1) >= vw, "%d >= %d" % (bx2 - bx1, vw))
        check("背景高 >= 视口高", (by2 - by1) >= vh, "%d >= %d" % (by2 - by1, vh))
        check("背景左上角在原点", bx1 <= 0 and by1 <= 0, "(%d,%d)" % (bx1, by1))

    # ---- 3) 投影 ----
    print()
    print("[3] 卡片投影")
    counts = [len(c.find_withtag(sh)) for (_a, _b, _c2, _d, _t, _e, _f, sh) in t._cards]
    check("每张卡 3 层投影", bool(counts) and all(n == 3 for n in counts),
          "张数 %d，层数集合 %s" % (len(counts), sorted(set(counts))))

    # ---- 4) 整卡 tag ----
    print()
    print("[4] 卡片 tag 体系")
    tagcnt = [len(c.find_withtag(tag)) for (_a, _b, _c2, _d, tag, _e, _f, _g) in t._cards]
    check("每张卡 tag 下 >= 5 个 item",
          bool(tagcnt) and all(n >= 5 for n in tagcnt),
          "最少 %s 个" % (min(tagcnt) if tagcnt else "-"))

    # ---- 5) 悬停 ----
    print()
    print("[5] 悬停发光")
    pick = None
    for i, (x1, y1, x2, y2, tag, body, kcol, sh) in enumerate(t._cards):
        if y2 < vh and x2 < vw:
            pick = i
            break
    if pick is None:
        check("找到视口内的卡片", False)
    else:
        x1, y1, x2, y2, tag, body, kcol, sh = t._cards[pick]
        mx, my = int((x1 + x2) // 2), int((y1 + y2) // 2)
        sh_before = c.bbox(sh)
        body_before = c.bbox(body)
        o0 = c.itemcget(body, "outline")
        f0 = c.itemcget(body, "fill")
        c.event_generate("<Motion>", x=mx, y=my)
        t.win.update()
        o1 = c.itemcget(body, "outline")
        w1 = c.itemcget(body, "width")
        f1 = c.itemcget(body, "fill")
        sh_after = c.bbox(sh)
        check("悬停边框转橙", o1.lower() == ACCENT, "%s → %s" % (o0, o1))
        check("悬停边框加粗到 2", str(w1) in ("2", "2.0"), "width=%s" % w1)
        check("悬停底色提亮", f1 != f0, "%s → %s" % (f0, f1))
        check("投影推远 (+1,+3)",
              sh_after[0] - sh_before[0] == 1 and sh_after[1] - sh_before[1] == 3,
              "位移 (%d,%d)" % (sh_after[0] - sh_before[0],
                              sh_after[1] - sh_before[1]))
        bb1 = c.bbox(body)
        # 边框 1→2px 会让 bbox 对称外扩，所以比中心点而不是比左上角
        cx0 = (body_before[0] + body_before[2]) / 2.0
        cy0 = (body_before[1] + body_before[3]) / 2.0
        cx1 = (bb1[0] + bb1[2]) / 2.0
        cy1 = (bb1[1] + bb1[3]) / 2.0
        check("卡片本体不位移（防抖动）",
              abs(cx1 - cx0) <= 1 and abs(cy1 - cy0) <= 1,
              "中心位移 (%.1f,%.1f)" % (cx1 - cx0, cy1 - cy0))

        # ---- 6) 重复 Motion 幂等 ----
        print()
        print("[6] 重复 Motion 幂等")
        for _ in range(4):
            c.event_generate("<Motion>", x=mx, y=my)
            t.win.update()
        sh_rep = c.bbox(sh)
        check("重复悬停投影不累积位移", sh_rep == sh_after,
              "%s vs %s" % (sh_rep, sh_after))

        # 移到空白处
        c.event_generate("<Motion>", x=2, y=2)
        t.win.update()
        check("移开后边框还原", c.itemcget(body, "outline").lower() == str(kcol).lower(),
              "%s" % c.itemcget(body, "outline"))
        check("移开后底色还原", c.itemcget(body, "fill") == f0)
        check("移开后投影归位", c.bbox(sh) == sh_before)

    # ---- 7) 连线不穿字 ----
    print()
    print("[7] 连线不穿卡面")
    idx = {it: i for i, it in enumerate(c.find_all())}
    lines = [it for it in c.find_all() if c.type(it) == "line"]
    bad = 0
    for (x1, y1, x2, y2, tag, body, kcol, sh) in t._cards:
        for ln in lines:
            if idx[ln] <= idx[body]:
                continue          # 画在卡片之前 → 会被卡面盖住，没问题
            lb = c.bbox(ln)
            if lb is None:
                continue
            # 与卡片内部（去掉 2px 边框）相交即为穿字
            if lb[0] < x2 - 2 and lb[2] > x1 + 2 and lb[1] < y2 - 2 and lb[3] > y1 + 2:
                bad += 1
    check("没有连线压在卡面上", bad == 0, "违规 %d 处（line 共 %d 条）" % (bad, len(lines)))

    # ---- 8) 居中平移 ----
    print()
    print("[8] 居中平移只搬前景")
    bg_before = c.bbox("bg")
    body0_before = c.bbox(t._cards[0][5])
    rect0_before = t._cards[0][:2]
    c.move("fg", 17, 0)
    t._cards = [(a + 17, b, cc + 17, d, tg, bd, kc, s)
                for (a, b, cc, d, tg, bd, kc, s) in t._cards]
    t.win.update()
    check("背景坐标不动", c.bbox("bg") == bg_before)
    body0_after = c.bbox(t._cards[0][5])
    # bbox 含描边外扩，不能直接等于几何坐标；验「位移量一致」才是真同步
    check("卡面实际平移 +17",
          body0_after[0] - body0_before[0] == 17
          and body0_after[1] == body0_before[1],
          "位移 (%d,%d)" % (body0_after[0] - body0_before[0],
                          body0_after[1] - body0_before[1]))
    check("命中矩形同步 +17",
          t._cards[0][0] - rect0_before[0] == 17
          and t._cards[0][1] == rect0_before[1],
          "%d → %d" % (rect0_before[0], t._cards[0][0]))
    c.move("fg", -17, 0)
    t._cards = [(a - 17, b, cc - 17, d, tg, bd, kc, s)
                for (a, b, cc, d, tg, bd, kc, s) in t._cards]

    # ---- 9) 深色滚动条 ----
    print()
    print("[9] 深色滚动条")
    sbs = []

    def walk(w):
        for ch in w.winfo_children():
            if isinstance(ch, aq_craft_tree._DarkSB):
                sbs.append(ch)
            walk(ch)
    walk(t.win)
    check("找到自绘滚动条", len(sbs) >= 2, "共 %d 个" % len(sbs))
    check("槽色为深色",
          all(str(s.cget("bg")).lower() == "#0d131c" for s in sbs),
          "槽色 %s" % sorted({str(s.cget("bg")) for s in sbs}))
    check("滑块色为深色",
          all(s.itemcget(s._thumb, "fill").lower() in ("#2b3542", "#3d4d61")
              for s in sbs),
          "滑块 %s" % sorted({s.itemcget(s._thumb, "fill") for s in sbs}))
    # 真的能拖着滚：往槽下方点一下，视图应当下移
    vs = t.tree_vsb
    c.yview_moveto(0.0)
    t.win.update()
    y0 = c.yview()[0]
    vs.event_generate("<Button-1>", x=5, y=max(1, int(vs.winfo_height() * 0.8)))
    t.win.update()
    check("点滚动槽能滚动视图", c.yview()[0] > y0,
          "%.3f → %.3f" % (y0, c.yview()[0]))

    # ---- 10) 背景钉视口 ----
    print()
    print("[10] 背景钉在视口")
    c.yview_moveto(0.0)
    t.win.update()
    top0 = c.bbox("bg")[1]
    c.yview_scroll(6, "units")
    t.win.update()
    bx1, by1, _bx2, _by2 = c.bbox("bg")
    check("滚动后背景跟着视口走",
          abs(bx1 - c.canvasx(0)) <= 1 and abs(by1 - c.canvasy(0)) <= 1,
          "bg(%d,%d) vs view(%.0f,%.0f)" % (bx1, by1, c.canvasx(0), c.canvasy(0)))
    check("背景确实相对内容移动了", c.bbox("bg")[1] != top0,
          "%d → %d" % (top0, c.bbox("bg")[1]))
    c.yview_moveto(0.0)
    t.win.update()

    # ---- 11) 左侧配方卡是紧凑方块 ----
    print()
    print("[11] 左侧配方卡紧凑")
    dw, dh = t.detail.winfo_width(), t.detail.winfo_height()
    wh = t.win.winfo_height()
    print("    左卡 %dx%d，窗口高 %d" % (dw, dh, wh))
    check("宽度仍是 184", dw == 184, "实际 %d" % dw)
    check("高度贴合内容（<= 260）", dh <= 260, "实际 %d" % dh)
    check("不再撑满窗口（< 窗口高一半）", dh < wh * 0.5,
          "%d < %.0f" % (dh, wh * 0.5))
    check("内容没被裁掉", dh >= t.detail.winfo_reqheight() - 2,
          "高 %d vs 需要 %d" % (dh, t.detail.winfo_reqheight()))

    # ---- 12) 垂直居中 + 连接线 ----
    print()
    print("[12] 左卡居中并连到主干")
    body = t.detail.master
    dmid = t.detail.winfo_rooty() + dh / 2.0
    bmid = body.winfo_rooty() + body.winfo_height() / 2.0
    check("左卡垂直居中", abs(dmid - bmid) <= 3,
          "卡中线 %.1f vs 容器中线 %.1f" % (dmid, bmid))
    gl = t.link_gap.find_all()
    check("空隙段有连接线", len(gl) == 1 and t.link_gap.type(gl[0]) == "line",
          "item %d" % len(gl))
    lk = c.find_withtag("link")
    check("树内有连接线", len(lk) == 1 and c.type(lk[0]) == "line",
          "item %d" % len(lk))
    if lk:
        x1, y1, x2, y2 = c.coords(lk[0])
        check("连接线接到主干 x", abs(x2 - t._trunk_x) <= 1,
              "%.1f vs %s" % (x2, t._trunk_x))
        check("连接线与左卡中线齐平",
              abs((y1 - c.canvasy(0)) - (dmid - c.winfo_rooty())) <= 2,
              "线 y%.1f vs 卡中线 %.1f" % (y1 - c.canvasy(0),
                                        dmid - c.winfo_rooty()))
        # 滚动后仍钉在视口
        c.yview_scroll(6, "units")
        t.win.update()
        _x1, y1b, _x2, _y2 = c.coords(c.find_withtag("link")[0])
        check("滚动后连接线不跟着跑",
              abs((y1b - c.canvasy(0)) - (dmid - c.winfo_rooty())) <= 2,
              "视口内 y %.1f" % (y1b - c.canvasy(0)))
        c.yview_moveto(0.0)
        t.win.update()

    print()
    print("结论: %s" % ("✅ 全部 PASS" if not fails else "❌ FAIL %s" % fails))
    t.win.destroy()
    root.destroy()


if __name__ == "__main__":
    root.after(700, go)
    root.mainloop()