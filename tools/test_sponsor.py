# -*- coding: utf-8 -*-
"""赞助弹窗 + 设置入口冒烟：开/关/复用、换肤时自动关闭、主题入口只剩设置。"""
import os
import sys

sys.path.insert(0, r"E:\deepseek6\app")
os.chdir(r"E:\deepseek6\app")
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402
import time  # noqa: E402

import aq_app  # noqa: E402

root = tk.Tk()
app = aq_app.App(root)
root.update()

# 1) 设置里必须有 ❤ 赞助 按钮、不能有 ①②③④⑤
app.show_settings()
root.update()
st = app._child_wins["settings"]
texts = []


def walk(w):
    try:
        t = w.cget("text")
        if t:
            texts.append(str(t))
    except Exception:
        pass
    for ch in w.winfo_children():
        walk(ch)


walk(st)
joined = " | ".join(texts)
print("has sponsor btn:", any("赞助" in t for t in texts))
print("has numbered title:", any(t[:1] in "①②③④⑤" for t in texts))
print("theme card:", [t for t in texts if "界面主题" in t])
print("main has 主题 btn:", any(t.strip() == "🎨 主题" for t in texts))

# 2) 赞助两步
app.show_sponsor()
root.update()
sp = app._child_wins.get("sponsor")
print("sponsor opened:", bool(sp and sp.winfo_exists()))
app.show_sponsor()
root.update()
print("sponsor reused:", app._child_wins.get("sponsor") is sp)
app._sponsor_step(app._sponsor_body, 2)
root.update()
step2 = []


def walk2(w):
    try:
        t = w.cget("text")
        if t:
            step2.append(str(t))
    except Exception:
        pass
    for ch in w.winfo_children():
        walk2(ch)


walk2(app._sponsor_body)
print("step2 has follow:", any("关注" in t for t in step2))

# 3) 换肤时赞助窗应被关掉，设置窗重开
# ★ _apply_theme 会把 theme_id 写进 settings.json：先存盘、跑完还原，
#   否则会把用户选的主题覆盖掉（2026-12-06 实测把 paper 覆盖成了 sakura）。
import io as _io  # noqa: E402
import json as _json  # noqa: E402

SP = r"E:\deepseek6\config\settings.json"
sp_before = _io.open(SP, encoding="utf-8").read()
print("theme before apply:", app._theme_id, "| children:", list(app._child_wins))
app._apply_theme("sakura" if app._theme_id != "sakura" else "midnight")
for _ in range(30):
    root.update()
    time.sleep(0.03)
print("children after:", list(app._child_wins))
print("sp alive:", sp.winfo_exists())
print("sponsor closed after theme:", not (sp and sp.winfo_exists()))

# 4) 主题中心仍能从设置进
app.show_theme_center()
root.update()
print("theme center:", bool(app._theme_win and app._theme_win.winfo_exists()))

_io.open(SP, "w", encoding="utf-8").write(sp_before)
print("settings restored:", _json.loads(_io.open(SP, encoding="utf-8").read()).get("theme_id"))
root.destroy()
print("SPONSOR SMOKE OK")
