# -*- coding: utf-8 -*-
"""冒烟：主界面 7 套主题 + 各子窗口能正常建出来（不联网）。"""
import os
import sys

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402

import aq_app  # noqa: E402
import aq_theme  # noqa: E402

root = tk.Tk()
root.geometry("1000x700+20+20")
app = aq_app.App(root)
root.update_idletasks()
root.update()
print("theme:", app._theme_id, app.T["name"], "ui_top:", len(app._ui_top))
print("clock item:", app._head_cv.itemcget("clock", "text"))

orig_theme = app._theme_id

for tid in aq_theme.ids():
    app._theme_id = tid
    app.T = aq_theme.get(tid)
    app._bind_palette()
    aq_theme.apply_ttk(root, app.T)
    app._rebuild_main()
    root.update_idletasks()
    root.update()
    print("  main ok", tid, "log lines", app.log.get("1.0", "end-1c").count("\n"))

# ★ 还原内存里的主题 id：本脚本只该改内存，但后面的测试会调 save_settings()，
#   它会把 self._theme_id 一起写进 settings.json —— 不还原就把用户主题写坏
#   （2026-12-06 实际踩过：用户「暖樱」被本脚本改成 tactical）
app._theme_id = orig_theme
app.T = aq_theme.get(orig_theme)
app._bind_palette()

# 子窗口
app.show_settings()
root.update()
print("settings ok:", "settings" in app._child_wins)
app.show_tutorial()
root.update()
print("tutorial ok:", "tutorial" in app._child_wins)
app.show_shop()
root.update()
print("shop ok:", "shop" in app._child_wins)
app.paste_cookie()
root.update()
print("pastecookie ok")
app.rename_account()
root.update()
print("rename ok")
app.delete_account()
root.update()
print("delete ok")
app.show_theme_center()
root.update()
print("theme center cards:", len(app._theme_body.winfo_children()))
root.destroy()
print("SMOKE OK")
