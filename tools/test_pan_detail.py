# -*- coding: utf-8 -*-
"""拖动平移 + 左卡跟随缩放 验收（2026-12-03）

本轮用户诉求：
  ·「下面鼠标不可以随意滑动」→ 滚轮改缩放后，树区要能按住左键拖着自由走
  ·「把左边跟右边一样可以放大缩小」→ 左侧配方详情卡必须跟着科技树同比缩放

验收：
  1) 按住左键拖动 → 树横竖都能平移，方向跟手一致
  2) 松手后再动鼠标不再平移；拖动不越界
  3) 平移后渐变背景仍钉在视口左上角（横竖都要钉）
  4) 横向进度条存在且跟随 xview
  5) 滚轮放大 → 左卡宽度/字号/图片同比变大（走真实滚轮路径，验的是钩子）
  6) 点缩放标签复位 → 左卡回到原尺寸
  7) _fit_img 有理数逼近精度（原图 104/48，放大也要能到位）
  8) 缩放后左卡→主干的连接线仍然接得上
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
root.geometry("1000x700+0+0")     # 不能 withdraw：transient 子窗口否则不映射


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def pump(t, n=3):
    for _ in range(n):
        t.win.update_idletasks()
        t.win.update()


def settle(t, limit=6.0):
    """等缩放动画跑完。★ 2026-12-05 起缩放是过渡动画：滚轮只登记目标值，
    渲染值逐帧逼近（30ms/帧），收尾帧才连左卡一起画。
    所以量左卡必须等 _zoom_job 清空，这等价于动画收敛、用户停手。
    ★ 2026-12-29：收尾帧清空 job 后，Tk 还要再跑几轮 idle 才把几何/字号同步到
    查询接口；原先立刻返回偶尔量到上一帧（偶发抖动），这里多泵几轮再交差。
    """
    a = time.perf_counter()
    while time.perf_counter() - a < limit:
        t.win.update_idletasks()
        t.win.update()
        if t._zoom_job is None and t._rr_job is None:
            for _ in range(3):
                t.win.update_idletasks()
                t.win.update()
                time.sleep(0.01)
            return True
        time.sleep(0.01)
    return False


def ev(w, kind, sx, sy, state=None):
    """把鼠标事件投给 w，(sx,sy) 是**屏幕**坐标。

    ★ B1-Motion 必须带 Button1Mask(0x100)：显式传 state=0 会把它降级成普通
      MotionNotify，绑定根本收不到（第一版就是这么静默失败的）。
    """
    if state is None:
        state = 0x0100 if kind == "<B1-Motion>" else 0
    w.event_generate(kind, x=int(sx - w.winfo_rootx()), y=int(sy - w.winfo_rooty()),
                     rootx=int(sx), rooty=int(sy), state=state)


def wheel(w, delta, shift=False):
    w.event_generate("<MouseWheel>", delta=delta,
                     x=w.winfo_width() // 2, y=w.winfo_height() // 2,
                     rootx=w.winfo_rootx() + w.winfo_width() // 2,
                     rooty=w.winfo_rooty() + w.winfo_height() // 2,
                     state=0x0001 if shift else 0)


def kids(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(kids(c))
    return out


def detail_parts(t):
    """返回 (名称Label, 图片Label)"""
    name = img = None
    for w in kids(t.detail):
        if not isinstance(w, tk.Label):
            continue
        try:
            if w.cget("image"):
                img = w
            elif str(w.cget("fg")) == "#ffffff":
                name = w
        except Exception:
            pass
    return name, img


def fontsize(w):
    return int(w.tk.splitlist(w.cget("font"))[1])


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+60+40")
    for _ in range(40):
        pump(t, 1)
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    pump(t)
    t._switch("research")
    pump(t)
    tc = t.tree_canvas
    print("视口 tree %dx%d   左卡 %dx%d"
          % (tc.winfo_width(), tc.winfo_height(),
             t.detail.winfo_width(), t.detail.winfo_height()))
    print()

    # 放大到内容超出视口，才谈得上平移
    for _ in range(6):
        wheel(tc, 120)
    settle(t)
    z = t._zoom
    sr = [float(v) for v in tc.cget("scrollregion").split()]
    print("[0] 放大到 %.0f%%  内容 %dx%d  视口 %dx%d"
          % (z * 100, sr[2], sr[3], tc.winfo_width(), tc.winfo_height()))
    check("内容已超出视口（可平移）",
          sr[3] > tc.winfo_height() and sr[2] > tc.winfo_width())
    print()

    # ---- 1) 拖动平移 ----
    print("[1] 按住左键拖动：横竖都能走")
    tc.xview_moveto(0.0)
    tc.yview_moveto(0.0)
    pump(t)
    cx = tc.winfo_rootx() + tc.winfo_width() // 2
    cy = tc.winfo_rooty() + tc.winfo_height() // 2
    ev(tc, "<ButtonPress-1>", cx, cy)
    check("按下已记录起点", t._pan is not None)
    ev(tc, "<B1-Motion>", cx - 100, cy - 150)
    pump(t)
    x1, y1 = tc.xview()[0], tc.yview()[0]
    check("向上拖 → 内容上移（yview 增大）", y1 > 0.01, "yview=%.4f" % y1)
    check("向左拖 → 内容左移（xview 增大）", x1 > 0.01, "xview=%.4f" % x1)
    # 往回拖，方向要反过来
    ev(tc, "<B1-Motion>", cx + 40, cy + 60)
    pump(t)
    x2, y2 = tc.xview()[0], tc.yview()[0]
    check("回拖 → 视图往回走", x2 < x1 and y2 < y1,
          "x %.4f→%.4f  y %.4f→%.4f" % (x1, x2, y1, y2))
    print()

    # ---- 2) 松手 & 不越界 ----
    print("[2] 松手后不再平移；拖过头不越界")
    ev(tc, "<ButtonRelease-1>", cx + 40, cy + 60)
    check("松手清空拖动状态", t._pan is None)
    before = (tc.xview()[0], tc.yview()[0])
    ev(tc, "<B1-Motion>", cx - 300, cy - 300)
    pump(t)
    check("松手后移动鼠标不再平移", (tc.xview()[0], tc.yview()[0]) == before)
    ev(tc, "<ButtonPress-1>", cx, cy)
    ev(tc, "<B1-Motion>", cx + 9999, cy + 9999)
    pump(t)
    check("拖到左上尽头不越界", tc.xview()[0] >= 0 and tc.yview()[0] >= 0
          and tc.canvasx(0) >= -0.5 and tc.canvasy(0) >= -0.5,
          "canvas原点=(%.1f,%.1f)" % (tc.canvasx(0), tc.canvasy(0)))
    ev(tc, "<B1-Motion>", cx - 9999, cy - 9999)
    pump(t)
    check("拖到右下尽头不越界", tc.xview()[0] <= 1.0 and tc.yview()[0] <= 1.0,
          "xview=%.3f yview=%.3f" % (tc.xview()[0], tc.yview()[0]))
    ev(tc, "<ButtonRelease-1>", cx - 9999, cy - 9999)
    print()

    # ---- 3) 背景钉视口 ----
    print("[3] 平移后渐变背景仍钉在视口左上角")
    bx, by = tc.coords(t._bg_item)[:2]
    check("背景 x 跟随横向平移", abs(bx - tc.canvasx(0)) < 1.5,
          "bg.x=%.1f canvasx=%.1f" % (bx, tc.canvasx(0)))
    check("背景 y 跟随纵向平移", abs(by - tc.canvasy(0)) < 1.5,
          "bg.y=%.1f canvasy=%.1f" % (by, tc.canvasy(0)))
    print()

    # ---- 4) 横向进度条 ----
    print("[4] 横向进度条")
    hsb = getattr(t, "tree_hsb", None)
    check("树区有横向进度条", hsb is not None and hsb.winfo_exists())
    if hsb is not None:
        check("横向条 orientation 正确", hsb.orient == "horizontal")
        check("横向条与 xview 同步",
              abs(hsb.lo - tc.xview()[0]) < 0.02 and abs(hsb.hi - tc.xview()[1]) < 0.02,
              "条=(%.3f,%.3f) 视图=(%.3f,%.3f)"
              % (hsb.lo, hsb.hi, tc.xview()[0], tc.xview()[1]))
        check("横向条是深色自绘（非系统白）", hsb.C_TROUGH != "#ffffff")
    print()

    # ---- 5) 左卡跟随缩放 ----
    print("[5] 左卡跟着滚轮一起放大")
    t._zoom_reset()
    settle(t)                   # ★ 复位也走过渡动画：等滑回 100% 再量基准
    w0 = t.detail.winfo_width()
    h0 = t.detail.winfo_height()          # ★ 缩放前的高度（基准）
    n0, i0 = detail_parts(t)
    f0 = fontsize(n0) if n0 else 0
    p0 = i0.image.width() if i0 else 0
    check("100% 时左卡宽 184", abs(w0 - 184) <= 2, "实测 %d" % w0)
    for _ in range(6):
        wheel(tc, 120)
    settle(t)
    z = t._zoom
    w1 = t.detail.winfo_width()
    n1, i1 = detail_parts(t)
    f1 = fontsize(n1) if n1 else 0
    p1 = i1.image.width() if i1 else 0
    print("    z=%.3f  宽 %d→%d  字号 %d→%d  图 %d→%d" % (z, w0, w1, f0, f1, p0, p1))
    # ★ 2026-12-04 改：左卡外框宽度【固定 184】不跟缩放（固定才能让右树宽度恒定、
    #   消除缩放抖动）。内部字号/图片仍同比放大，所以下面两条继续验。
    check("左卡宽度固定 184（不跟缩放，防抖动）", abs(w1 - 184) <= 2,
          "实测 %d（z=%.3f）" % (w1, z))
    check("左卡标题字号同比放大", f1 == max(6, int(round(11 * z))), "实测 %d" % f1)
    check("左卡图片同比放大", abs(p1 - 68 * z) <= 8, "期望 %.0f 实测 %d" % (68 * z, p1))
    # ★ 判据要跟着实际缩放走：写死 >200 只在「6 格能到 1.03^6=1.19」时成立；
    #   1% 一格时 6 格只有 1.06，高度自然不到 200。真正要验的是「变高了」。
    check("左卡高度也变高", t.detail.winfo_height() > h0,
          "%d → %d（z=%.3f）" % (h0, t.detail.winfo_height(), z))
    # ★ 内容不能被裁：框高必须 ≥ 橙条 + 上下留白 + 内层自然高
    pad = [w for w in t.detail.winfo_children() if w is not t.detail_bar][0]
    need = (t.detail_bar.winfo_reqheight() + 2 * int(round(14 * z))
            + pad.winfo_reqheight())
    check("放大后左卡内容不被裁", t.detail.winfo_height() >= need - 1,
          "框高 %d 需要 %d" % (t.detail.winfo_height(), need))
    print()

    # ---- 6) 复位 ----
    print("[6] 点缩放标签复位，左卡跟着回原尺寸")
    t.zlabel.event_generate("<Button-1>")
    settle(t)                   # ★ 复位动画滑回 100% 后，左卡才回原尺寸
    check("缩放回 100%", abs(t._zoom - 1.0) < 1e-6)
    check("左卡宽度回到 184", abs(t.detail.winfo_width() - 184) <= 2,
          "实测 %d" % t.detail.winfo_width())
    n2, i2 = detail_parts(t)
    check("字号回到 11", fontsize(n2) == 11 if n2 else False)
    check("图片回到 68 档", abs((i2.image.width() if i2 else 0) - p0) <= 2)
    print()

    # ---- 7) 图片缩放精度 ----
    print("[7] _fit_img 有理数逼近（原图 104 / 48）")
    for native, want, tol in ((104, 68, 4), (104, 134, 6), (104, 170, 8),
                              (48, 18, 2), (48, 29, 3), (48, 45, 3)):
        src = tk.PhotoImage(width=native, height=native)
        got = aq_craft_tree.CraftTree._fit_img(src, want).width()
        check("%d→%d" % (native, want), abs(got - want) <= tol,
              "实得 %d（容差 %d）" % (got, tol))
    print()

    # ---- 8) 连接线 ----
    print("[8] 缩放后左卡→主干连接线仍接得上")
    for _ in range(4):
        wheel(tc, 120)
    settle(t)
    ln = tc.find_withtag("link")
    check("连接线存在", len(ln) == 1)
    if ln:
        lx1, ly1, lx2, _ly2 = tc.coords(ln[0])
        mid = t.detail.winfo_rooty() + t.detail.winfo_height() / 2.0
        want = mid - tc.winfo_rooty() + tc.canvasy(0)
        check("线左端贴视口左边", abs(lx1 - tc.canvasx(0)) < 1.5)
        check("线右端落在主干上", abs(lx2 - t._trunk_x) < 1.5,
              "线端 %.1f 主干 %.1f" % (lx2, t._trunk_x))
        check("线与左卡中线齐平", abs(ly1 - want) < 3,
              "线 y=%.1f 期望 %.1f" % (ly1, want))
    print()

    t.win.destroy()


try:
    go()
except Exception as e:
    import traceback
    traceback.print_exc()
    fails.append("运行异常:%r" % e)

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
root.destroy()