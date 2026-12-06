# -*- coding: utf-8 -*-
"""验证「自定义配色应用后必落盘」（2026-12-06 根因修复）
   settings.json 跑前备份、跑完还原。
"""
import io
import json
import os
import sys

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk

import aq_app
import aq_theme

SP = os.path.join(ROOT, "config", "settings.json")
before = io.open(SP, encoding="utf-8").read()

fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not cond:
        fails.append(name)


root = tk.Tk()
app = aq_app.App(root)
root.update()

# ---- 场景 1：全新自定义三色 → _apply_theme 必落盘 ----
app._custom_cfg = {"accent": "#2f8f4e", "bg": "#101820",
                   "head_bg": "#060b10", "name": "测试绿"}
aq_theme.register_custom(app._custom_cfg)
app._theme_id = ""
app._apply_theme(aq_theme.CUSTOM_ID)
for _ in range(25):
    root.update()

d = json.loads(io.open(SP, encoding="utf-8").read())
check("theme_id 落盘为 custom", d.get("theme_id") == "custom", d.get("theme_id"))
check("★ custom_theme 不再为 null", isinstance(d.get("custom_theme"), dict),
      d.get("custom_theme"))
check("custom_theme.accent 正确", (d.get("custom_theme") or {}).get("accent") == "#2f8f4e",
      (d.get("custom_theme") or {}).get("accent"))
check("界面确实是绿的", app.C_ACCENT == "#2f8f4e", app.C_ACCENT)

# ---- 场景 2：只在用 custom 时再改色（最容易漏的路径）----
app._custom_cfg = {"accent": "#c04080", "bg": "#fdf6f9",
                   "head_bg": "#2a1d25", "name": "测试粉"}
aq_theme.register_custom(app._custom_cfg)
app._theme_id = ""
app._apply_theme(aq_theme.CUSTOM_ID)
for _ in range(20):
    root.update()
d = json.loads(io.open(SP, encoding="utf-8").read())
check("二次改色也落盘", (d.get("custom_theme") or {}).get("accent") == "#c04080",
      (d.get("custom_theme") or {}).get("accent"))

# ---- 场景 3：save_settings 不再写 null ----
app._custom_cfg = None
app.save_settings()
d = json.loads(io.open(SP, encoding="utf-8").read())
check("★ _custom_cfg=None 时 save 不写 null", isinstance(d.get("custom_theme"), dict),
      d.get("custom_theme"))
check("回退成默认三色", (d.get("custom_theme") or {}).get("accent") == "#e8722a",
      (d.get("custom_theme") or {}).get("accent"))

# ---- 场景 4：模拟坏配置重启 → 自愈 ----
app._theme_id = aq_theme.CUSTOM_ID
app.save_settings()
raw = json.loads(io.open(SP, encoding="utf-8").read())
raw["custom_theme"] = None                      # 人为写坏
raw["custom_schemes"] = [{"name": "旧绿", "accent": "#3fb950",
                          "bg": "#0d1117", "head_bg": "#080d14",
                          "saved_at": "2026-12-06 10:00:00"}]
io.open(SP, "w", encoding="utf-8").write(
    json.dumps(raw, ensure_ascii=False, indent=2))
root.destroy()

root2 = tk.Tk()
app2 = aq_app.App(root2)
root2.update()
check("★ 坏配置重启后自愈为方案色", app2._custom_cfg.get("accent") == "#3fb950",
      app2._custom_cfg.get("accent"))
check("自愈结果已写回文件",
      (json.loads(io.open(SP, encoding="utf-8").read()).get("custom_theme") or {}
       ).get("accent") == "#3fb950")
root2.destroy()

io.open(SP, "w", encoding="utf-8").write(before)
print("settings restored:", json.loads(io.open(SP, encoding="utf-8").read()).get("theme_id"))
print("=" * 50)
print("FAIL %d 项：%s" % (len(fails), fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
