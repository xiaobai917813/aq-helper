# -*- coding: utf-8 -*-
"""直接调 App.show_rewards（用最小假 self），截图看奖励窗口长什么样"""
import glob
import os
import sys
import time

sys.path.insert(0, r"E:\deepseek6\app")
import tkinter as tk
import aq_app
from PIL import ImageGrab

root = tk.Tk()
root.withdraw()


class Fake:
    root = None

    def _reuse_child(self, k):
        return False

    def _reg_child(self, k, w):
        pass

    def _place_child(self, w, a, b):
        w.geometry("%dx%d+80+60" % (a, b))

    def _account_files(self):
        return sorted(glob.glob(os.path.join(aq_app.CONFIG_DIR, "aq_cookie*.json")))

    def append(self, *a):
        pass


f = Fake()
f.root = root
aq_app.App.show_rewards(f)

# 等抓数据 + 画完
t0 = time.time()
while time.time() - t0 < 12:
    root.update_idletasks()
    root.update()
    time.sleep(0.05)

wins = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
if not wins:
    print("没找到奖励窗口")
    sys.exit(1)
w = wins[0]
w.update_idletasks()
w.lift()
time.sleep(0.4)
root.update()
x0, y0 = w.winfo_rootx(), w.winfo_rooty()
x1, y1 = x0 + w.winfo_width(), y0 + w.winfo_height()
out = r"E:\deepseek6\docs\奖励窗口.png"
ImageGrab.grab(bbox=(x0, y0, x1, y1)).save(out)
cv = None
for ch in w.winfo_children():
    for ch2 in ch.winfo_children():
        if isinstance(ch2, tk.Canvas) and ch2 is not w:
            cv = ch2
print("窗口 %dx%d  截图 %s" % (w.winfo_width(), w.winfo_height(), out))
if cv is not None:
    print("画布 item 数:", len(cv.find_all()))
root.destroy()
