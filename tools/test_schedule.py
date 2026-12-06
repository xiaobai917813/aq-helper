# -*- coding: utf-8 -*-
"""定时自动跑（2026-12-06，计划任务版）回归：
   默认值 / 规整 / XML 生成 / 真实任务建·停·还原 / 落盘 / 设置卡片 / 单实例 mutex。
   ★ 真实任务只在「未来时间段」上试（避免建完立即触发真跑），跑完还原原始 XML。
   ★ settings.json 跑前备份跑完还原。
"""
import datetime as _dt
import io
import json
import os
import sys
import time

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk

import aq_app

SP = os.path.join(ROOT, "config", "settings.json")
before = io.open(SP, encoding="utf-8").read() if os.path.exists(SP) else None

fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not cond:
        fails.append(name)


root = tk.Tk()
app = aq_app.App(root)
root.update()

print("[1] 默认值（现状节奏）")
check("默认模式 default", app.sched_mode_var.get() == "default", app.sched_mode_var.get())
check("默认间隔 60", app.sched_min_var.get() == "60")
check("默认自定义段 08:00–23:00",
      app.sched_start_var.get() == "08:00" and app.sched_end_var.get() == "23:00")
check("默认静默跑", app.sched_popup_var.get() is False)

print("[2] 规整")
check("间隔坏值回 60", app._norm_minutes("abc") == 60)
check("间隔 5~1440", app._norm_minutes("1") == 5 and app._norm_minutes("99999") == 1440)
check("8:5 → 08:05", app._norm_hhmm("8:5", "x") == "08:05")
check("全角冒号", app._norm_hhmm("22：30", "x") == "22:30")
check("24:00 合法 / 24:01 回默认",
      app._norm_hhmm("24:00", "x") == "24:00" and app._norm_hhmm("24:01", "d") == "d")
check("时长 240→PT4H", app._iso_dur(240) == "PT4H")
check("时长 90→PT1H30M", app._iso_dur(90) == "PT1H30M")
check("时长 30→PT30M", app._iso_dur(30) == "PT30M")

print("[3] XML 生成")
app.sched_popup_var.set(False)
x, desc = app._sched_build_xml("default")
check("默认=12:30 起", x and "T12:30:00" in x)
check("默认=PT4H 间隔 PT8H 窗口", x and "<Interval>PT4H</Interval>" in x
      and "<Duration>PT8H</Duration>" in x)
check("默认静默动作=--bootrun", x and "--bootrun" in x and "--schedrun" not in x)
app.sched_mode_var.set("custom")
app.sched_min_var.set("90")
app.sched_start_var.set("08:30")
app.sched_end_var.set("22:00")
x, desc = app._sched_build_xml("custom")
check("自定义 90 分 → PT1H30M", x and "<Interval>PT1H30M</Interval>" in x)
check("自定义窗口 13.5h → PT13H30M", x and "<Duration>PT13H30M</Duration>" in x)
check("自定义起点 08:30", x and "T08:30:00" in x)
app.sched_popup_var.set(True)
x, _ = app._sched_build_xml("custom")
check("弹窗动作=--schedrun", x and "--schedrun" in x)
app.sched_popup_var.set(False)
app.sched_end_var.set("08:00")
x, err = app._sched_build_xml("custom")
check("结束早于开始 → 拒绝", x is None and "晚于" in err, err)
app.sched_start_var.set("08:00")
app.sched_end_var.set("08:30")
app.sched_min_var.set("60")
x, err = app._sched_build_xml("custom")
check("窗口比间隔短 → 拒绝", x is None and "一次都跑不到" in err, err)

print("[4] 真实计划任务：建 → 查 → 停 → 还原")
orig_xml = app._sched_query_xml()
check("能读到现有任务 XML", orig_xml is not None)


def _action_of(xml):
    """从任务 XML 里取「动作特征」：原版是 ps1，新版是 exe --bootrun"""
    if not xml:
        return ""
    if "aq-timed-run.ps1" in xml:
        return "ps1"
    if "--bootrun" in xml:
        return "bootrun"
    if "--schedrun" in xml:
        return "schedrun"
    return "other"


orig_action = _action_of(orig_xml)
print("  跑前的动作：%s" % (orig_action or "?"))
now = _dt.datetime.now()
live_ok = now.hour < 23 or (now.hour == 23 and now.minute < 30)
if orig_xml and live_ok:
    # 用「未来时间段」试建，避免 StartWhenAvailable 立即补跑真任务
    app.sched_mode_var.set("custom")
    app.sched_start_var.set("23:45")
    app.sched_end_var.set("23:59")
    app.sched_min_var.set("5")
    app.sched_popup_var.set(False)
    ok, msg = app._sched_apply()
    check("自定义任务建成", ok, msg)
    q = app._sched_query_xml() or ""
    check("任务里是 23:45 / PT5M", "T23:45:00" in q and "<Interval>PT5M</Interval>" in q)
    check("任务动作是 --bootrun", "--bootrun" in q)
    st = app._sched_status_text()
    check("现状文字可读", "23:45" in st and "静默跑" in st, st)
    app.sched_mode_var.set("off")
    ok, msg = app._sched_apply()
    check("停用成功", ok, msg)
    q = app._sched_query_xml() or ""
    check("任务已停用但保留", "<Enabled>false</Enabled>" in q)
    # 还原原始任务
    tmp = os.path.join(ROOT, "logs", "_sched_restore.xml")
    io.open(tmp, "w", encoding="utf-16").write(orig_xml)
    ok, out = app._schtasks(["/Create", "/TN", app.SCHED_TASK, "/XML", tmp, "/F"])
    os.remove(tmp)
    check("原始任务已还原", ok, out[:120])
    q = app._sched_query_xml() or ""
    check("还原后=12:30/PT4H/PT8H", "T12:30:00" in q and "PT4H" in q and "PT8H" in q)
    # 断言「和跑前一致」而不是硬编码 ps1：任务可能在之前的某次保存里
    # 已经被新版逻辑接管成 exe --bootrun（这是 default 模式的正常形态）
    check("还原后动作与跑前一致（%s）" % orig_action,
          _action_of(q) == orig_action, "现在是 %s" % _action_of(q))
else:
    print("  SKIP 真实任务段（太晚，避免跨天边界）")

print("[5] 落盘")
app.sched_mode_var.set("custom")
app.sched_min_var.set("90")
app.sched_start_var.set("08:30")
app.sched_end_var.set("22:00")
app.sched_popup_var.set(True)
app.save_settings()
d = json.loads(io.open(SP, encoding="utf-8").read())
check("mode 落盘", d.get("schedule_mode") == "custom")
check("interval 落盘 90", d.get("schedule_interval_min") == 90)
check("start/end 落盘", d.get("schedule_start") == "08:30" and d.get("schedule_end") == "22:00")
check("popup 落盘", d.get("schedule_popup") is True)

print("[6] 设置卡片")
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
check("有「定时自动跑」卡片", any("定时自动跑" in t for t in texts))
check("三种模式都在", any("默认节奏" in t for t in texts)
      and any(t == "自定义" for t in texts) and any("关闭定时跑" in t for t in texts))
check("静默/弹窗都在", any("静默跑" in t for t in texts) and any("弹窗跑" in t for t in texts))
check("快捷间隔按钮", any(t == "1小时" for t in texts) and any(t == "30分" for t in texts))
check("底部按钮还在", any(t == "保存" for t in texts) and any(t == "取消" for t in texts))
st.destroy()
root.update()

print("[7] 单实例 mutex")
h1 = aq_app._acquire_instance_mutex()
h2 = aq_app._acquire_instance_mutex()
check("第一次拿到（无别的实例）", h1 is False)
check("第二次判定已持有", h2 is True)

root.destroy()
if before is not None:
    io.open(SP, "w", encoding="utf-8").write(before)
print("=" * 50)
if fails:
    print("FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("ALL PASS")
