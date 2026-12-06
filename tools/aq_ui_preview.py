# -*- coding: utf-8 -*-
"""逐主题截图：真起 tkinter 渲染主界面 / 设置 / 主题中心，输出 PNG 供对比。

用法：
    python tools\\aq_ui_preview.py            # 全部主题，主界面
    python tools\\aq_ui_preview.py --quick    # 只截 3 套
截图落到 app/_shots/ 。
不联网、不写 settings.json（--ui-preview 模式）。
"""
import ctypes
import os
import sys
import time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

ROOT = r"E:\deepseek6"
APP_DIR = os.path.join(ROOT, "app")
OUT = os.path.join(APP_DIR, "_shots")
sys.path.insert(0, APP_DIR)
os.chdir(APP_DIR)
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402

from PIL import ImageGrab  # noqa: E402

import aq_app  # noqa: E402
import aq_theme  # noqa: E402


def grab(win, path):
    win.update_idletasks()
    win.update()
    time.sleep(0.25)
    win.update()
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    img.save(path)
    return img.size


def use_theme(app, tid):
    app._theme_id = tid
    app.T = aq_theme.get(tid)
    app._bind_palette()
    aq_theme.apply_ttk(app.root, app.T)
    app._rebuild_main()


def main():
    quick = "--quick" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    root = tk.Tk()
    root.geometry("1000x700+40+30")
    app = aq_app.App(root)
    root.update_idletasks()
    root.update()
    tids = aq_theme.ids()[:3] if quick else aq_theme.ids()
    for tid in tids:
        use_theme(app, tid)
        size = grab(root, os.path.join(OUT, "main_%s.png" % tid))
        print("main_%s.png %s" % (tid, size))
    # 设置窗 + 主题中心：各主题一张（用最后一套，另外单独截默认套）
    use_theme(app, "aq")
    app.show_settings()
    root.update()
    for w in root.winfo_children():
        if isinstance(w, tk.Toplevel) and "设置" in w.title():
            grab(w, os.path.join(OUT, "settings_aq.png"))
            w.destroy()
    use_theme(app, "midnight")
    app.show_settings()
    root.update()
    for w in root.winfo_children():
        if isinstance(w, tk.Toplevel) and "设置" in w.title():
            grab(w, os.path.join(OUT, "settings_midnight.png"))
            w.destroy()
    use_theme(app, "aq")
    app.show_theme_center()
    root.update()
    if app._theme_win is not None:
        grab(app._theme_win, os.path.join(OUT, "themecenter_aq.png"))
        app._theme_win.destroy()
        app._theme_win = None
    use_theme(app, "cyber")
    app.show_theme_center()
    root.update()
    if app._theme_win is not None:
        grab(app._theme_win, os.path.join(OUT, "themecenter_cyber.png"))
        app._theme_win.destroy()
        app._theme_win = None
    # 商店 / 教程：只验证窗口配色（把账号列表置空，避免联网取数）
    for tid in ("aq", "midnight"):
        use_theme(app, tid)
        real_acc = app._account_files
        app._account_files = lambda: []
        app.show_shop()
        root.update()
        for w in root.winfo_children():
            if isinstance(w, tk.Toplevel) and "商店" in w.title():
                grab(w, os.path.join(OUT, "shop_%s.png" % tid))
                w.destroy()
        app._account_files = real_acc
        app.show_tutorial()
        root.update()
        for w in root.winfo_children():
            if isinstance(w, tk.Toplevel) and "教程" in w.title():
                grab(w, os.path.join(OUT, "tutorial_%s.png" % tid))
                w.destroy()
    root.destroy()
    print("DONE ->", OUT)


if __name__ == "__main__":
    main()
