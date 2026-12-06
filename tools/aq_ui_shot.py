# -*- coding: utf-8 -*-
"""抓取「暗区小助手」窗口截图（DPI-aware，绕开坐标虚拟化）"""
import ctypes
import os
import sys
from ctypes import wintypes

# 必须最先做：声明进程 DPI 感知，否则 GetWindowRect 返回被虚拟化的逻辑坐标
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from PIL import ImageGrab  # noqa: E402

user32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

hits = []


def _cb(hwnd, _lp):
    if not user32.IsWindowVisible(hwnd):
        return True
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return True
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    t = buf.value
    if " Â· " in t or t.endswith("自动签到"):
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        hits.append((t, hwnd, r.left, r.top, r.right, r.bottom))
    return True


user32.EnumWindows(EnumWindowsProc(_cb), 0)

if not hits:
    print("NOTFOUND")
    sys.exit(2)

title, hwnd, l, t, r, b = hits[0]
# 提到前台（截图前必须，否则可能抓到被遮挡内容）
user32.ShowWindow(hwnd, 9)
user32.SetForegroundWindow(hwnd)
import time  # noqa: E402
time.sleep(0.9)

out = r"E:\deepseek6\_ui_shot.png"
img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
img.save(out)
print("OK title=%s rect=(%d,%d)-(%d,%d) size=%dx%d file=%s"
      % (title, l, t, r, b, img.size[0], img.size[1], out))
