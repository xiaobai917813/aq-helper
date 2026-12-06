# -*- coding: utf-8 -*-
"""验证换肤落盘：调用 _apply_theme 后 settings.json 的 theme_id 变了，再原样还原。"""
import io
import json
import os
import sys

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402

import aq_app  # noqa: E402

SP = os.path.join(ROOT, "config", "settings.json")
before = io.open(SP, encoding="utf-8").read() if os.path.exists(SP) else None
print("before theme_id:", json.loads(before).get("theme_id") if before else None)

root = tk.Tk()
root.geometry("1000x700+30+30")
app = aq_app.App(root)
root.update()
app.show_settings()
root.update()
print("settings before:", "settings" in app._child_wins)
app._apply_theme("cyber")
root.update()
data = json.loads(io.open(SP, encoding="utf-8").read())
print("after theme_id:", data.get("theme_id"), "| app theme:", app._theme_id,
      "| accent:", app.C_ACCENT, "| header:", app.C_HEAD_BG)
# 主题中心 + 设置窗都应当被异步重开
import time
for _ in range(20):
    root.update()
    time.sleep(0.03)
print("theme center alive:", bool(app._theme_win and app._theme_win.winfo_exists()))
print("settings reopened:", "settings" in app._child_wins
      and app._child_wins["settings"].winfo_exists())
root.destroy()

if before is not None:
    io.open(SP, "w", encoding="utf-8").write(before)
    print("settings restored:", json.loads(io.open(SP, encoding="utf-8").read()).get("theme_id"))
print("APPLY OK")
