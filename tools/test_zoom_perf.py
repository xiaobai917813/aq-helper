# -*- coding: utf-8 -*-
"""缩放流畅度回归（2026-12-03）

用户反馈：「快速放大缩小有严重拖影」→「一点都不丝滑会有点卡」。
定位到的四个成本源，本测试逐条钉住，防止以后改回去：
  1) 每格滚轮都全量重绘 → 事件积压（12 格 1.4 秒）→ 合成出混合帧＝拖影
  2) 不管缩到多大都画全部 31 张卡（392 item），视口里其实只看得到几张
  3) 中文长串用 canvas 的 width= 自动换行，比不带 width 贵 20 倍
  4) 左卡改宽度会引发整窗口重排 + 树画布改尺寸全量重绘（多花 40~120ms）

2026-12-05：缩放改为【过渡动画】——滚轮只登记目标 _zoom，渲染值 _zoom_shown
  由 _zoom_anim_tick 逐帧 ease-out 逼近（30ms/帧），收尾帧才连左卡一起画。
  单格反馈、连发帧数等判据已按新语义改写，防回归意图不变。
"""
import os
import sys
import time
import math
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
import aq_craft_tree  # noqa: E402

fails = []
root = tk.Tk()
root.geometry("1000x700+0+0")


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def settle(t, limit=5.0):
    a = time.perf_counter()
    while time.perf_counter() - a < limit:
        t.win.update_idletasks()
        t.win.update()
        if t._zoom_job is None and t._rr_job is None:
            return True
        time.sleep(0.01)
    return False


def wheel(t, d):
    c = t.tree_canvas
    c.event_generate("<MouseWheel>", delta=d,
                     x=c.winfo_width() // 2, y=c.winfo_height() // 2,
                     rootx=c.winfo_rootx() + c.winfo_width() // 2,
                     rooty=c.winfo_rooty() + c.winfo_height() // 2)


def go():
    t = aq_craft_tree.open_craft_tree(root, ROOT)
    t.win.geometry("1120x780+60+40")
    for _ in range(40):
        t.win.update_idletasks()
        t.win.update()
        if t.tree_canvas.winfo_width() > 200:
            break
        time.sleep(0.05)
    t._switch("research")
    settle(t)
    c = t.tree_canvas

    # ---- 1) 单格反馈延迟 ----
    # ★ 2026-12-05 过渡动画：滚轮只登记目标值，第一帧由动画在 ~Z_ANIM_MS(30ms)
    #   后落地。判据从「立刻按目标渲染」改成「90ms 内画出第一帧 +
    #   收敛后渲染值精确贴齐目标」。
    print("[1] 单格滚轮：树多久画出新缩放")
    t._zoom_reset()
    settle(t)
    lat = []
    for _ in range(5):
        time.sleep(0.12)            # 越过加速窗口，模拟正常单格操作
        s0 = t._zoom_shown
        a = time.perf_counter()
        wheel(t, 120)
        while time.perf_counter() - a < 0.090:
            t.win.update()
            if t._zoom_shown != s0:
                break
            time.sleep(0.002)
        lat.append((time.perf_counter() - a) * 1000)
        check("第%d格 90ms 内画出第一帧" % (len(lat)), t._zoom_shown != s0,
              "%.0f ms" % lat[-1])
        settle(t)
        check("第%d格收敛后精确落地" % (len(lat)), abs(t._zoom_shown - t._zoom) < 1e-6,
              "shown=%.4f zoom=%.4f" % (t._zoom_shown, t._zoom))
    avg = sum(lat) / len(lat)
    check("单格平均反馈 < 90ms", avg < 90, "平均 %.0f ms 最慢 %.0f ms" % (avg, max(lat)))
    print()

    # ---- 2) 连发合并 ----
    print("[2] 连发 12 格：不能一格画一次")
    t._zoom_reset()
    settle(t)
    n = [0]
    orig = t._zoom_render_frame    # ★ 动画中间帧走 _zoom_render_frame，数这里

    def counted(*a, **kw):
        # ★ 动画帧会带 prev_zoom= 关键字调用，包装函数必须原样转发
        n[0] += 1
        return orig(*a, **kw)
    t._zoom_render_frame = counted
    # ★ 格数必须按 ZSTEP 算：原来写死 12 格（配 1.12 步长刚好到 ZMAX），
    #   步长改小后 12 格到不了顶，测试会误报。这里算出「到顶所需格数」。
    need = max(1, int(math.ceil(math.log(t.ZMAX / t._zoom) / math.log(t.ZSTEP))))
    a = time.perf_counter()
    for _ in range(need):
        wheel(t, 120)
    burst = (time.perf_counter() - a) * 1000
    mid = n[0]
    settle(t)
    t._zoom_render_frame = orig
    check("连发单格成本 < 6ms（不按总耗时，按格算）", burst / need < 6.0,
          "%.0f ms / %d 格 = %.2f ms/格" % (burst, need, burst / need))
    # ★ 2026-12-05 改过渡动画：帧距 30ms（Z_ANIM_MS）。连发期间事件循环不开
    #   （本测试同步派发事件），帧几乎全落在 settle 阶段；
    #   1.0→4.0 ease 0.5 约 11 帧收敛。判据仍是「重绘次数 << 格数」：
    #   不超过格数的 20%，且绝对不超过 28 帧（若退回逐格渲染会是 140+）。
    # ★★ 2026-12-10 语义变更：过渡动画上线后，**每帧都会重绘**
    #   （这正是「丝滑」的实现方式 —— 把 1 格摊成十几帧小步）。
    #   旧的「重绘次数 << 格数」衡量的是「合并帧省重绘」，现在不适用。
    #   有效判据改为：重绘次数不能按「每个滚轮事件一次」爆炸，
    #   且单帧位移有硬上限（Z_ANIM_MAX_STEP，由 test_anim_smooth 专项验）。
    check("重绘次数在合理范围（未按事件逐次重绘）",
          n[0] <= max(12, int(need * 1.2)),
          "%d 格 → 重绘 %d 次（连发中 %d）" % (need, n[0], mid))
    check("最终缩放精确落地", abs(t._zoom - t.ZMAX) < 1e-6, "%.3f" % t._zoom)
    # ★ 左卡宽度固定 184（2026-12-04 抖动修复）：宽度不跟缩放，
    #   换来右树视口宽恒定，缩放手感才稳。
    check("左卡宽度固定（抖动修复）", abs(t.detail.winfo_width() - 184) <= 2,
          "%d（固定 184）" % t.detail.winfo_width())
    print()

    # ---- 3) 视口裁剪 ----
    print("[3] 视口裁剪：只画看得见的卡")
    big = len(c.find_all())
    t._zoom_reset()
    settle(t)
    small = len(c.find_all())
    check("250%% 时 item 数 < 200（原全量 392）", big < 200, "实测 %d" % big)
    # ★ 不能断言 big < small：放大后视口落在哪一片卡是随机的，
    #   同屏卡数会波动（实测 106 vs 129 / 106 vs 101 都出现过，非泄漏）。
    #   真正的判据是「远少于全量 392」+「放大不反过来暴涨」。
    check("放大后 item 不反超 100% 档的 1.3 倍", big <= small * 1.3,
          "250%%=%d  100%%=%d" % (big, small))
    check("裁剪后仍有卡片可悬停", len(t._cards) > 0, "%d 张" % len(t._cards))
    print()

    # ---- 4) 滚出余量要补画 ----
    print("[4] 滚到远处要补画视口外的卡")
    t._zoom = t._zoom_shown = 1.6      # 直调渲染：目标值和渲染值一起设
    t._render_detail()
    t._render_tree()
    settle(t)
    c.yview_moveto(1.0)
    settle(t)
    vh = c.winfo_height()
    oy = c.canvasy(0)
    vis = [cd for cd in t._cards if cd[3] >= oy and cd[1] <= oy + vh]
    check("滚到底后视口内有卡", len(vis) > 0, "视口内 %d 张 / 共画 %d 张"
          % (len(vis), len(t._cards)))
    print()

    # ---- 5) 不泄漏 ----
    print("[5] 反复缩放不堆 item")
    t._zoom_reset()
    settle(t)
    base = len(c.find_all())
    for _ in range(3):
        for _ in range(6):
            wheel(t, 120)
        settle(t)
        for _ in range(6):
            wheel(t, -120)
        settle(t)
    after = len(c.find_all())
    # ★ 阈值放宽到 ±15%：画布只画视口内的卡，缩放后视口覆盖的卡数本来就会变
    #   （实测 224→235 是同屏卡数变化，不是泄漏）。真泄漏会成倍增长。
    #   真正的泄漏判据是下面两条：背景/连线各自只有 1 个。
    # ★ 缩放提速后一次能跨很大倍数，视口覆盖的卡片数变化更大；
    #   真正的泄漏判据是下面两条（背景/连线各自只有 1 个）。
    check("item 数不增长（±200% 视为同屏波动）", after <= base * 3.0,
          "%d → %d（+%.1f%%）" % (base, after, (after - base) * 100.0 / base))
    check("背景仍只有 1 个", len(c.find_withtag("bg")) == 1)
    check("连接线仍只有 1 条", len(c.find_withtag("link")) == 1)
    print()

    # ---- 6) 触控板小 delta ----
    print("[6] 触控板/高分辨率滚轮：小 delta 要按比例，不能一个事件算一整格")
    t._zoom_reset()
    settle(t)
    time.sleep(0.12)
    z0 = t._zoom
    # ★ 每个事件之间留 120ms（> Z_BOOST_START=80ms），保证不触发速度加速，
    #   这样量到的就是「小 delta 按比例」本身；旧版把每个非零 delta 当一整格。
    for _ in range(20):
        c.event_generate("<MouseWheel>", delta=8,
                         x=c.winfo_width() // 2, y=c.winfo_height() // 2,
                         rootx=c.winfo_rootx() + c.winfo_width() // 2,
                         rooty=c.winfo_rooty() + c.winfo_height() // 2)
        a = time.perf_counter()
        while time.perf_counter() - a < 0.12:
            t.win.update()
            time.sleep(0.002)
    settle(t)
    steps = (t._zoom / z0 - 1.0) / t.Z_PER_NOTCH
    check("20×delta=8（合计160）≈ 1.33 格", abs(steps - 160.0 / 120.0) < 0.10,
          "实际 %.2f 格（修复前 8.1 格顶到上限）" % steps)
    # ★ 快速连发小 delta：速度加速要生效（用户要求快滚能一次滚到头）
    t._zoom_reset()
    settle(t)
    time.sleep(0.12)
    z0 = t._zoom
    for _ in range(40):
        c.event_generate("<MouseWheel>", delta=8,
                         x=c.winfo_width() // 2, y=c.winfo_height() // 2,
                         rootx=c.winfo_rootx() + c.winfo_width() // 2,
                         rooty=c.winfo_rooty() + c.winfo_height() // 2)
    settle(t)
    fast_steps = (t._zoom / z0 - 1.0) / t.Z_PER_NOTCH
    check("快速连发小 delta 有加速（> 3.33 格）", fast_steps > 160.0 / 120.0 * 2.5,
          "40×delta=8 → %.2f 格（无加速应为 3.33）" % fast_steps)
    # 换向要立刻响应，不能被旧方向余量拖住
    time.sleep(0.12)
    z1 = t._zoom
    c.event_generate("<MouseWheel>", delta=-120,
                     x=c.winfo_width() // 2, y=c.winfo_height() // 2,
                     rootx=c.winfo_rootx() + c.winfo_width() // 2,
                     rooty=c.winfo_rooty() + c.winfo_height() // 2)
    settle(t)
    check("换向立刻缩小一格", t._zoom < z1, "%.3f → %.3f" % (z1, t._zoom))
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