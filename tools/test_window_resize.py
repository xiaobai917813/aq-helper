# -*- coding: utf-8 -*-
"""无边框窗口边缘拖拽缩放 验收（2026-12-29 v1.2.0 P1）

背景：overrideredirect 去掉了系统标题栏，也就没有系统边框可拉。
本测试不模拟任何键鼠输入（零模拟输入红线），只直接调用：
  · _hit_test_resize(lparam)   —— 四边/四角/中心/最大化 的命中判定
  · SendMessage(WM_NCHITTEST)  —— 确认子类化 wndproc 真的挂上了
  · _resize_begin_at/_resize_to/_resize_end —— 真实 SetWindowPos 改窗口矩形
  · SendMessage(WM_NCLBUTTONDOWN/WM_LBUTTONUP) —— 确认消息入口连通
断言：
  1) 四边四角命中对应 HT* 码，中心/外部返回 0
  2) 最大化时不响应边缘缩放
  3) 右/下边拖拽只改宽高；左/上边拖拽对边固定
  4) 最小尺寸兜底到 root.minsize()（840x600）
  5) 按下→抬起状态清空、光标不残留
"""
import ctypes
import importlib.util
import os
import sys
import time
import tkinter as tk
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "app")
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)
sys.argv = ["aq_app.py", "--ui-preview"]

spec = importlib.util.spec_from_file_location("aq_app_mod", os.path.join(APP_DIR, "aq_app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

u = ctypes.windll.user32
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u.SendMessageW.restype = ctypes.c_ssize_t

fails = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def lparam(x, y):
    return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)


def pump(root, n=4):
    for _ in range(n):
        root.update_idletasks()
        root.update()
        time.sleep(0.02)


root = tk.Tk()
app = mod.App(root)
pump(root)

try:
    print("[1] 子类化与命中判定")
    check("窗口无边框", bool(app._frameless))
    check("wndproc 已子类化", bool(app._old_wndproc and app._wndproc_ref))
    check("初始尺寸 1000x700", root.winfo_width() == 1000 and root.winfo_height() == 700,
          "%dx%d" % (root.winfo_width(), root.winfo_height()))

    L, T, R, B = app._window_rect()
    midx, midy = (L + R) // 2, (T + B) // 2
    cases = [
        ("左边", (L + 2, midy), mod._HT_LEFT),
        ("右边", (R - 2, midy), mod._HT_RIGHT),
        ("上边", (midx, T + 2), mod._HT_TOP),
        ("下边", (midx, B - 2), mod._HT_BOTTOM),
        ("左上角", (L + 1, T + 1), mod._HT_TOPLEFT),
        ("右上角", (R - 2, T + 2), mod._HT_TOPRIGHT),
        ("左下角", (L + 2, B - 2), mod._HT_BOTTOMLEFT),
        ("右下角", (R - 2, B - 2), mod._HT_BOTTOMRIGHT),
    ]
    for name, (x, y), want in cases:
        got = app._hit_test_resize(lparam(x, y))
        check("%s → HT=%d" % (name, want), got == want, "实得 %d" % got)
    check("中心区域不命中", app._hit_test_resize(lparam(midx, midy)) == 0)
    check("窗口外不命中", app._hit_test_resize(lparam(L - 50, midy)) == 0)

    # 真走一遍窗口过程（SendMessage 不进消息队列，不涉及模拟输入）
    sm = u.SendMessageW(app._hwnd, mod._WM_NCHITTEST, 0, lparam(R - 2, midy))
    check("SendMessage(WM_NCHITTEST) 右边 → 11", sm == mod._HT_RIGHT, "实得 %r" % sm)
    sm2 = u.SendMessageW(app._hwnd, mod._WM_NCHITTEST, 0, lparam(midx, midy))
    check("SendMessage(WM_NCHITTEST) 中心 → HTCLIENT(1)", sm2 in (0, 1), "实得 %r" % sm2)

    app._win_max = True
    check("最大化时边缘不响应", app._hit_test_resize(lparam(R - 2, midy)) == 0)
    app._win_max = False
    print()

    print("[2] 右边 / 下边拖拽：只改宽高")
    x0, y0 = 500, 500
    app._resize_begin_at(mod._HT_RIGHT, x0, y0)
    app._resize_to(x0 + 60, y0 + 30)
    pump(root)
    r1 = app._window_rect()
    check("右边 +60 → 宽 +60、高不变、位置不变",
          r1 == (L, T, R + 60, B) and root.winfo_width() == 1060,
          "%r geo=%s" % (r1, root.geometry()))
    app._resize_begin_at(mod._HT_BOTTOM, x0, y0)
    app._resize_to(x0, y0 + 40)
    pump(root)
    r2 = app._window_rect()
    check("下边 +40 → 高 +40",
          r2[3] == r1[3] + 40 and r2[0] == L and r2[2] == R + 60,
          "%r" % (r2,))
    app._resize_end()
    check("抬笔后缩放状态清空", app._win_resizing is None)
    print()

    print("[3] 左边 / 上边拖拽：对边固定")
    L2, T2, R2, B2 = app._window_rect()
    app._resize_begin_at(mod._HT_LEFT, x0, y0)
    app._resize_to(x0 + 25, y0)
    pump(root)
    r3 = app._window_rect()
    check("左边 +25 → 左边右移 25、右边不动",
          r3 == (L2 + 25, T2, R2, B2),
          "%r 期望 %r" % (r3, (L2 + 25, T2, R2, B2)))
    app._resize_begin_at(mod._HT_TOP, x0, y0)
    app._resize_to(x0, y0 + 15)
    pump(root)
    r4 = app._window_rect()
    check("上边 +15 → 上边下移 15、下边不动",
          r4 == (L2 + 25, T2 + 15, R2, B2),
          "%r" % (r4,))
    app._resize_end()
    print()

    print("[4] 最小尺寸兜底 840x600")
    app._resize_begin_at(mod._HT_BOTTOMRIGHT, x0, y0)
    app._resize_to(x0 - 5000, y0 - 5000)
    pump(root)
    r5 = app._window_rect()
    check("往小拖被夹到 840x600",
          r5[2] - r5[0] == 840 and r5[3] - r5[1] == 600,
          "实得 %dx%d" % (r5[2] - r5[0], r5[3] - r5[1]))
    check("Tk 侧尺寸同步 840x600",
          root.winfo_width() == 840 and root.winfo_height() == 600,
          "%dx%d" % (root.winfo_width(), root.winfo_height()))
    app._resize_begin_at(mod._HT_TOPLEFT, x0, y0)
    app._resize_to(x0 + 5000, y0 + 5000)
    pump(root)
    r6 = app._window_rect()
    check("从左上往大拖也被夹到 840x600",
          r6[2] - r6[0] == 840 and r6[3] - r6[1] == 600,
          "实得 %dx%d" % (r6[2] - r6[0], r6[3] - r6[1]))
    app._resize_end()
    print()

    print("[5] 消息入口连通（不涉及光标移动）")
    u.SendMessageW(app._hwnd, mod._WM_NCLBUTTONDOWN, mod._HT_RIGHT, 0)
    check("WM_NCLBUTTONDOWN 进入缩放态", app._win_resizing is not None)
    u.SendMessageW(app._hwnd, mod._WM_LBUTTONUP, 0, 0)
    check("WM_LBUTTONUP 退出缩放态", app._win_resizing is None)
    smc = u.SendMessageW(app._hwnd, mod._WM_SETCURSOR, app._hwnd, mod._HT_RIGHT)
    check("WM_SETCURSOR 识别右边缩放光标", smc == 1, "实得 %r" % smc)
    # 还原系统箭头，别把光标留在缩放形状
    try:
        u.SetCursor(u.LoadCursorW(None, ctypes.c_void_p(32512)))
    except Exception:
        pass
    print()
finally:
    try:
        root.destroy()
    except Exception:
        pass

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部通过")
