# -*- coding: utf-8 -*-
"""新增两项功能的回归（2026-12-06）：

  ① 设置 → 日志清理：开关 + 保留天数 + 清理周期 + 立即清理
  ② 主题中心 → 自定义颜色：调色窗、实时预览、应用后落盘并整界面换色

★ 全部用临时日志目录跑清理，绝不动用户真实 logs；
★ settings.json 跑前存盘、跑完还原（沿用 test_sponsor.py 的做法）。
"""
import io
import json
import os
import sys
import tempfile
import time

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402

import aq_app  # noqa: E402
import aq_theme  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  FAIL ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


SP = os.path.join(ROOT, "config", "settings.json")
before = io.open(SP, encoding="utf-8").read() if os.path.exists(SP) else None

root = tk.Tk()
root.geometry("1000x700+30+30")
app = aq_app.App(root)
root.update()

# ---------------- ① 日志清理 ----------------
print("[1] 日志清理")
check("默认开启自动清理", app.log_clean_var.get() is True)
check("默认保留 30 天", app.log_keep_var.get() == "30", app.log_keep_var.get())
check("默认每 30 天清一次", app.log_every_var.get() == "30", app.log_every_var.get())
check("天数规整：坏值回默认", app._norm_days("abc", 30) == 30)
check("天数规整：越界夹住", app._norm_days("0", 30) == 1
      and app._norm_days("99999", 30) == 3650)
check("天数规整：正常值", app._norm_days("7", 30) == 7)

# 用临时目录造日志：过期的、没过期的、状态文件、无日期文件
tmp = tempfile.mkdtemp(prefix="aq_logtest_")
real_log_dir = aq_app.LOG_DIR
import datetime as _dt  # noqa: E402

today = _dt.date.today()
old = (today - _dt.timedelta(days=45)).strftime("%Y%m%d")
new = (today - _dt.timedelta(days=3)).strftime("%Y%m%d")
made = {
    "aq-run-%s.log" % old: "old",       # 应删
    "aq-shop-%s.log" % old: "old",      # 应删
    "aq-run-%s.log" % new: "new",       # 应留
    "run_history.json": "{}",           # 永远留
    "cookie_status.json": "{}",         # 永远留
    "aq-bootrun.log": "no date",        # 无日期→看 mtime（刚建，应留）
}
for n, c in made.items():
    io.open(os.path.join(tmp, n), "w", encoding="utf-8").write(c)

aq_app.LOG_DIR = tmp
app.log_keep_var.set("30")
app.log_every_var.set("30")
removed, freed = app.clean_old_logs(keep_days=30, force=True, quiet=True)
left = set(os.listdir(tmp))
check("过期日志被清掉 2 个", removed == 2, "removed=%d" % removed)
check("近期日志保留", "aq-run-%s.log" % new in left)
check("run_history.json 保留", "run_history.json" in left)
check("cookie_status.json 保留", "cookie_status.json" in left)
check("无日期的新日志保留", "aq-bootrun.log" in left)
check("清理后写回 log_clean_last",
      bool(app._load_settings().get("log_clean_last")))

# 没到周期时应跳过
removed2, _ = app.clean_old_logs(keep_days=30, force=False, quiet=True)
check("同一周期内不重复清理", removed2 == 0)

# 关掉开关后 _auto_clean_logs 不动手
app.log_clean_var.set(False)
io.open(os.path.join(tmp, "aq-task-%s.log" % old), "w", encoding="utf-8").write("x")
app._auto_clean_logs()
check("关闭开关后不清理", "aq-task-%s.log" % old in set(os.listdir(tmp)))
app.log_clean_var.set(True)

aq_app.LOG_DIR = real_log_dir
for n in os.listdir(tmp):
    os.remove(os.path.join(tmp, n))
os.rmdir(tmp)

# 设置窗里要有这张卡片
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
check("设置里有「日志清理」卡片", any("日志清理" in t for t in texts))
check("设置里有「立即清理」按钮", any("立即清理" in t for t in texts))
check("设置里说明保留天数", any("保留 30 天" in t for t in texts))
st.destroy()
root.update()

# ---------------- ② 自定义颜色 ----------------
print("[2] 自定义颜色")
app.show_theme_center()
root.update()
cards = len(app._theme_body.winfo_children())
check("主题中心卡片数 = 主题总数（%d 张，含自定义）" % len(aq_theme.THEMES),
      cards == len(aq_theme.THEMES),
      "实得 %d 张（含 custom=%s）" % (cards, aq_theme.CUSTOM_ID in aq_theme.ids()))

app.show_custom_theme()
root.update()
ct = app._child_wins.get("customtheme")
check("调色窗能打开", bool(ct and ct.winfo_exists()))
app.show_custom_theme()
root.update()
check("调色窗单例复用", app._child_wins.get("customtheme") is ct)

ct_texts = []


def walk_ct(w):
    try:
        t = w.cget("text")
        if t:
            ct_texts.append(str(t))
    except Exception:
        pass
    for ch in w.winfo_children():
        walk_ct(ch)


walk_ct(ct)
check("有三个色位", all(any(k in t for t in ct_texts)
                        for k in ("强调色", "背景色", "标题栏")))
check("有应用按钮", any("应用并保存" in t for t in ct_texts))

# 走真实保存路径：改配置 → save_settings 落盘 → 注册 → 换肤
app._custom_cfg = {"accent": "#2f8f4e", "bg": "#101820", "head_bg": "#060b10",
                   "name": "自定义"}
app.save_settings()
aq_theme.register_custom(app._custom_cfg)
app._theme_id = ""
app._apply_theme(aq_theme.CUSTOM_ID)
for _ in range(25):
    root.update()
    time.sleep(0.02)

data = json.loads(io.open(SP, encoding="utf-8").read())
check("theme_id 落盘为 custom", data.get("theme_id") == "custom", str(data.get("theme_id")))
check("三色落盘", data.get("custom_theme", {}).get("accent") == "#2f8f4e")
check("界面强调色已换", app.C_ACCENT == "#2f8f4e", app.C_ACCENT)
check("背景色已换", app.C_BG == "#101820", app.C_BG)
check("root 底色跟着换（防白边）", str(root.cget("bg")) == "#101820",
      str(root.cget("bg")))
check("深色判定正确", app.T["dark"] is True)

# 再改一次颜色（id 不变的情况）——这是最容易漏刷新的路径
app._custom_cfg = {"accent": "#c04080", "bg": "#fdf6f9", "head_bg": "#2a1d25",
                   "name": "自定义"}
aq_theme.register_custom(app._custom_cfg)
app._theme_id = ""
app._apply_theme(aq_theme.CUSTOM_ID)
for _ in range(20):
    root.update()
    time.sleep(0.02)
check("二次改色也生效", app.C_ACCENT == "#c04080", app.C_ACCENT)
check("浅色判定正确", app.T["dark"] is False)

# 重启后能认回 custom（normalize 前必须已注册）
check("custom 可被 normalize", aq_theme.normalize("custom") == "custom")

# ---------------- ③ 配色方案库 ----------------
print("[3] 配色方案保存/载入/删除")
import tkinter.messagebox as mb  # noqa: E402

base_schemes = app._custom_schemes()          # 跑完还原，不动用户真实方案
saved_yes = mb.askyesno
mb.askyesno = lambda *a, **k: True           # 测试里自动确认

cfg_a = {"accent": "#112233", "bg": "#f5f5f5", "head_bg": "#223344", "name": "甲"}
cfg_b = {"accent": "#445566", "bg": "#101010", "head_bg": "#000000", "name": "乙"}
check("保存方案甲", app._save_custom_scheme("甲", cfg_a) is True)
check("保存方案乙", app._save_custom_scheme("乙", cfg_b) is True)
names = [s["name"] for s in app._custom_schemes()]
check("方案列表含甲乙", names[-2:] == ["甲", "乙"], str(names))

# 落盘持久化：直接读 settings.json
raw = json.loads(io.open(SP, encoding="utf-8").read()).get("custom_schemes", [])
check("方案写进 settings.json", any(s.get("name") == "甲" for s in raw))

# 同名覆盖
cfg_a2 = dict(cfg_a, accent="#998877")
check("同名覆盖保存", app._save_custom_scheme("甲", cfg_a2) is True)
got = next(s for s in app._custom_schemes() if s["name"] == "甲")
check("覆盖后三色更新", got["accent"] == "#998877", got["accent"])
check("覆盖不产生重复", sum(s["name"] == "甲" for s in app._custom_schemes()) == 1)

# 调色窗里能看到方案行 + 保存按钮
app.show_custom_theme()
root.update()
ct2 = app._child_wins.get("customtheme")
ct2_texts = []


def walk2(w):
    try:
        t = w.cget("text")
        if t:
            ct2_texts.append(str(t))
    except Exception:
        pass
    for ch in w.winfo_children():
        walk2(ch)


walk2(ct2)
check("调色窗有方案区", any("我的配色方案" in t for t in ct2_texts))
check("调色窗有保存按钮", any("保存当前为方案" in t for t in ct2_texts))
check("方案行显示甲", any(t == "甲" for t in ct2_texts))
check("方案行有载入/删除", any(t == "载入" for t in ct2_texts)
      and any(t == "删除" for t in ct2_texts))

# 删除乙
check("删除方案乙", app._delete_custom_scheme("乙") is True)
check("乙已不在列表", all(s["name"] != "乙" for s in app._custom_schemes()))
check("删方案不影响当前配色", app.C_ACCENT == "#c04080", app.C_ACCENT)

# 拒绝确认时不覆盖 / 不删除
mb.askyesno = lambda *a, **k: False
check("拒绝覆盖则不保存", app._save_custom_scheme("甲", cfg_b) is False)
check("拒绝删除则保留", app._delete_custom_scheme("甲") is False)
mb.askyesno = saved_yes

# 还原用户真实方案库
app._write_custom_schemes(base_schemes)
ct2.destroy()
root.update()

root.destroy()

if before is not None:
    io.open(SP, "w", encoding="utf-8").write(before)
    print("settings restored:",
          json.loads(io.open(SP, encoding="utf-8").read()).get("theme_id"))

print("=" * 52)
if fails:
    print("FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("ALL PASS")