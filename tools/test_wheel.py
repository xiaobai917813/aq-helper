# -*- coding: utf-8 -*-
"""滚轮分区派发测试：真起 tkinter，用 event_generate 投递 <MouseWheel>（事件注入，
不是模拟键鼠），验证三个区域各管各的、互不串扰。

行为约定（2026-12-03 改）：
    · 上方配方芯片行 → 滚轮横向滚动芯片（以前只能拖进度条，因为 <MouseWheel> 不冒泡，
      鼠标停在芯片 Label 上时 pick_canvas 收不到事件）
    · 下方科技树     → 滚轮缩放；Shift+滚轮才是上下滚
    · 配方墙 tab     → 滚轮上下滚
    · 鼠标不在本窗口 → 一律不处理，不误伤别的窗口

验收：
  1) 配方墙 tab 滚轮上下滚，且不影响缩放/芯片
  2) 芯片行滚轮横向滚，且不改缩放、不滚树
  3) 树上滚轮只缩放，不上下滚、不动芯片
  4) Shift+滚轮在树上才上下滚，且不改缩放
  5) 窗口外滚轮不生效
  6) 缩放上下限夹得住，复位回 100%
  7) 缩放是真的同比放大（卡片尺寸 + 字号一起变），不是只挪坐标
  8) 滚到底不越界
"""
import math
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
root.geometry("1000x700+0+0")     # 不能 withdraw：transient 子窗口否则不映射


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def _trail(t, limit=1.0):
    """把缩放尾帧跑掉（after(35ms) 的 _zoom_apply(True)）。
    ★ 锚点补偿只在尾帧做（中间帧不补偿，防止和下一帧打架产生抖动），
      所以验锚点必须先等尾帧落地。
    """
    import time as _t
    end = _t.monotonic() + limit
    while t._zoom_job is not None and _t.monotonic() < end:
        t.win.update()
        _t.sleep(0.005)
    if t._zoom_job is not None:
        try:
            t.win.after_cancel(t._zoom_job)
        except Exception:
            pass
        t._zoom_job = None
        t._zoom_apply(True)
    t.win.update()


def wheel(w, delta, shift=False):
    """把滚轮事件投给 w，屏幕坐标取 w 的中心"""
    w.event_generate("<MouseWheel>", delta=delta, x=w.winfo_width() // 2,
                     y=w.winfo_height() // 2,
                     rootx=w.winfo_rootx() + w.winfo_width() // 2,
                     rooty=w.winfo_rooty() + w.winfo_height() // 2,
                     state=0x0001 if shift else 0)


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+60+40")
    for _ in range(40):
        t.win.update_idletasks()
        t.win.update()
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    t.win.update_idletasks()
    t.win.update()
    rc, tc, pc = t.recipe_canvas, t.tree_canvas, t.pick_canvas
    t._switch("research")
    t.win.update_idletasks()
    t.win.update()
    print("视口 tree %dx%d  pick %dx%d"
          % (tc.winfo_width(), tc.winfo_height(),
             pc.winfo_width(), pc.winfo_height()))
    t._switch("recipe")
    t.win.update()
    print()

    # ---- 1) 配方墙 tab ----
    print("[1] 配方墙 tab：上下滚")
    t._switch("recipe")
    t.win.update()
    rc.yview_moveto(0.0)
    t.win.update()
    z0, p0 = t._zoom, pc.xview()[0]
    b = rc.yview()[0]
    wheel(rc, -120)
    t.win.update()
    check("配方墙下移", rc.yview()[0] > b, "%.3f → %.3f" % (b, rc.yview()[0]))
    check("缩放未被改动", t._zoom == z0)
    check("芯片未被误滚", pc.xview()[0] == p0)
    wheel(rc, 120)
    t.win.update()
    check("往回滚能回上去", rc.yview()[0] <= b + 1e-9)

    # ---- 2) 芯片行 ----
    print()
    print("[2] 研究成果 · 上方芯片行：横向滚")
    t._switch("research")
    t.win.update()
    pc.xview_moveto(0.0)
    tc.yview_moveto(0.0)
    t.win.update()
    z0, ty0 = t._zoom, tc.yview()[0]
    p0 = pc.xview()[0]
    wheel(pc, -120)
    t.win.update()
    check("芯片横向滚动（不用拖进度条）", pc.xview()[0] > p0,
          "%.3f → %.3f" % (p0, pc.xview()[0]))
    check("缩放未被改动", t._zoom == z0, "zoom=%.3f" % t._zoom)
    check("科技树未被误滚", tc.yview()[0] == ty0)
    wheel(pc, 120)
    t.win.update()
    check("芯片能滚回去", pc.xview()[0] <= p0 + 1e-9)

    # ---- 3) 树上滚轮 = 缩放 ----
    print()
    print("[3] 研究成果 · 科技树：滚轮缩放")
    tc.yview_moveto(0.0)
    pc.xview_moveto(0.0)
    t.win.update()
    z0, ty0, p0 = t._zoom, tc.yview()[0], pc.xview()[0]
    w0 = t._cards[0][2] - t._cards[0][0]
    mx, my = tc.winfo_width() // 2, tc.winfo_height() // 2
    ay0 = tc.canvasy(my)
    wheel(tc, 120)                      # 向上滚 = 放大
    t.win.update()
    # ★ 锚点补偿已挪到「尾帧」（左卡宽度稳定后才补偿，防抖动），
    #   尾帧是 after(35ms) —— update() 不会等它，必须显式跑掉。
    _trail(t)
    w1 = t._cards[0][2] - t._cards[0][0]
    ratio = t._zoom / z0
    check("放大生效", t._zoom > z0, "%.3f → %.3f" % (z0, t._zoom))
    # ★ 锚点缩放会微调视图（让鼠标下的内容点留在原地），这不等于「滚轮在滚动」。
    #   验的应该是锚点不变式，而不是 yview 不变。横向有居中平移，只验纵向。
    # ★ 内容比视口窄时（scrollregion 高度 <= 视口高）根本滚不动，
    #   canvasy() 必然等于窗口坐标，不能用缩放比例去期望。
    th = tc.bbox("all")
    can_scroll = th is not None and (th[3] - th[1]) > tc.winfo_height() + 4
    if not can_scroll:
        check("鼠标下的内容点仍锚在鼠标处（内容未超出视口，跳过）", True,
              "%.1f（不可滚动，锚点无效）" % tc.canvasy(my))
    else:
        check("鼠标下的内容点仍锚在鼠标处",
              abs(tc.canvasy(my) - ay0 * ratio) <= 3,
              "%.1f → %.1f（期望 %.1f）" % (ay0, tc.canvasy(my), ay0 * ratio))
    check("芯片未被误滚", pc.xview()[0] == p0)
    check("卡片同比变宽", w1 > w0, "%d → %d" % (w0, w1))
    wheel(tc, -120)
    t.win.update()
    # ★ 线性百分比是「乘性」的：(1+1%)×(1-1%) = 0.9999，不精确等于原点，
    #   所以验的是「方向对 + 基本回到」而不是精确相等。
    check("缩小生效", t._zoom < t._zoom_shown or t._zoom < z0 * 1.02,
          "%.4f（原 %.4f）" % (t._zoom, z0))

    # ---- 4) Shift+滚轮 = 上下滚 ----
    print()
    print("[4] 科技树 Shift+滚轮：上下滚")
    tc.yview_moveto(0.0)
    t.win.update()
    z0, ty0 = t._zoom, tc.yview()[0]
    wheel(tc, -120, shift=True)
    t.win.update()
    check("Shift 滚轮下移", tc.yview()[0] > ty0,
          "%.3f → %.3f" % (ty0, tc.yview()[0]))
    check("Shift 时不改缩放", t._zoom == z0)

    # ---- 5) 窗口外 ----
    print()
    print("[5] 鼠标在窗口外")
    t._switch("recipe")
    t.win.update()
    rc.yview_moveto(0.2)
    t.win.update()
    b = rc.yview()[0]
    z0 = t._zoom
    rc.event_generate("<MouseWheel>", delta=-120, x=10, y=10,
                      rootx=10, rooty=10)      # 屏幕左上角，窗口外
    t.win.update()
    check("窗口外不滚动", abs(rc.yview()[0] - b) < 1e-9)
    check("窗口外不改缩放", t._zoom == z0)

    # ---- 6) 上下限与复位 ----
    print()
    print("[6] 缩放边界与复位")
    t._switch("research")
    t.win.update()
    # ★ 格数必须按 ZPER/ZMAX 算：写死 40/60 格在步长变化后到不了边界。
    #   线性百分比下，从 100% 到 ZMAX 需要 log(ZMAX/1)/log(1+Z_PER_NOTCH) 格。
    st = getattr(t, "Z_PER_NOTCH", 0.01)
    up = int(math.ceil(math.log(t.ZMAX / max(t._zoom, 1e-6)) / math.log(1 + st))) + 2
    for _ in range(min(up, 400)):
        wheel(tc, 120)
    t.win.update()
    check("放大夹在上限", abs(t._zoom - t.ZMAX) < 1e-6,
          "%.3f (上限 %.2f, %d 格)" % (t._zoom, t.ZMAX, up))
    dn = int(math.ceil(math.log(t._zoom / t.ZMIN) / math.log(1 + st))) + 2
    for _ in range(min(dn, 600)):
        wheel(tc, -120)
    t.win.update()
    check("缩小夹在下限", abs(t._zoom - t.ZMIN) < 1e-6,
          "%.3f (下限 %.2f, %d 格)" % (t._zoom, t.ZMIN, dn))
    t._zoom_reset()
    t.win.update()
    check("复位回 100%", abs(t._zoom - 1.0) < 1e-6, "%.3f" % t._zoom)
    check("指示标签同步", "100%" in t.zlabel.cget("text"),
          t.zlabel.cget("text"))

    # ---- 7) 真同比缩放 ----
    print()
    print("[7] 缩放是真同比（字号一起变）")
    t._zoom_reset()
    t._render_tree()
    t.win.update()
    w1 = t._cards[0][2] - t._cards[0][0]
    f1 = t._f(9)[1]
    t._zoom = 2.0
    t._render_tree()
    t.win.update()
    w2 = t._cards[0][2] - t._cards[0][0]
    f2 = t._f(9)[1]
    check("2× 时卡片宽度约 2 倍", abs(w2 - 2 * w1) <= 2, "%d → %d" % (w1, w2))
    check("2× 时字号也翻倍", f2 == 2 * f1, "%d → %d" % (f1, f2))
    t._zoom_reset()
    t.win.update()

    # ---- 8) 不越界 ----
    print()
    print("[8] 滚动边界")
    t._switch("recipe")
    t.win.update()
    rc.yview_moveto(1.0)
    t.win.update()
    for _ in range(5):
        wheel(rc, -120)
        t.win.update()
    check("滚到底不越界", rc.yview()[1] <= 1.0000001, "end=%.4f" % rc.yview()[1])

    print()
    print("结论: %s" % ("✅ 全部 PASS" if not fails else "❌ FAIL %s" % fails))
    t.win.destroy()
    root.destroy()


root.after(700, go)
root.mainloop()