# -*- coding: utf-8 -*-
"""开机自动跑：先读记录核对日期，再决定跑什么。

流程（每次开机后调用一次）：
  1. 读 logs\\run_history.json
  2. 核对「今天」是否已经完整跑过
       · 没跑过  -> FULL 模式：签到 + 商店 + 任务 + 活跃度（aq-daily-run.ps1）
       · 跑过了  -> LITE 模式：只跑 任务 + 活跃度（aq-daily-run.ps1 -Lite）
  3. 执行脚本，结果写回 run_history.json

用法：
  python aq_boot_auto.py             # 正常执行
  python aq_boot_auto.py --dry       # 只看会跑什么，不真跑
  python aq_boot_auto.py --json      # 输出 JSON（给 GUI 用）
  python aq_boot_auto.py --force-full  # 强制跑全套
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(BASE, "tools")
LOGS = os.path.join(BASE, "logs")
HIST = os.path.join(LOGS, "run_history.json")
RUN_PS1 = os.path.join(TOOLS, "aq-daily-run.ps1")
KEEP_DAYS = 30

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _pwsh():
    for exe in ("pwsh", "powershell"):
        from shutil import which
        p = which(exe)
        if p:
            return p
    return "powershell"


# ---------- Cookie 失效检查（每次跑之前都做） ----------
def check_cookies():
    """调 aq_check_cookie.py，返回状态 dict；拿不到就返回 None。"""
    tool = os.path.join(TOOLS, "aq_check_cookie.py")
    if not os.path.exists(tool):
        return None
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([sys.executable, tool, "--json"],
                           capture_output=True, timeout=120,
                           creationflags=NO_WINDOW, env=env)
        out = (r.stdout or b"").decode("utf-8", "replace")
        for line in reversed(out.strip().splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except Exception:
                    continue
    except Exception:
        return None
    return None


def invalid_lines(st):
    bad = (st or {}).get("invalid") or []
    return ["- %s：%s" % (a.get("label") or a.get("file"), a.get("msg")) for a in bad]


def notify_rebind(st, open_exe=None):
    """失效时弹系统消息框提醒用户重新绑定（无 GUI 窗口也能弹）。

    返回 True = 用户点了「是」（要重新绑定）。
    """
    bad = invalid_lines(st)
    if not bad:
        return False
    txt = ("以下账号的 Cookie 已失效，今天没法签到 / 刷新商店：\n\n%s\n\n"
           "是否现在重新绑定（抓包换新 Cookie）？\n\n"
           "点「是」→ 打开程序，按「绑定教程」重新抓一次\n"
           "点「否」→ 本次跳过这些账号" % "\n".join(bad))
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        MB_YESNO = 0x04
        MB_ICONWARNING = 0x30
        MB_SETFOREGROUND = 0x10000
        MB_TOPMOST = 0x40000
        ret = ctypes.windll.user32.MessageBoxW(
            0, txt, "暗区小助手 · 账号已失效",
            MB_YESNO | MB_ICONWARNING | MB_SETFOREGROUND | MB_TOPMOST)
        return ret == 6      # 6 = IDYES
    except Exception:
        return False


def load_hist():
    try:
        with open(HIST, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return {"days": {}}
        if not isinstance(d.get("days"), dict):
            d["days"] = {}
        return d
    except Exception:
        return {"days": {}}


def save_hist(d):
    os.makedirs(LOGS, exist_ok=True)
    # 只保留最近 KEEP_DAYS 天
    days = d.get("days") or {}
    if len(days) > KEEP_DAYS:
        keys = sorted(days.keys())[-KEEP_DAYS:]
        d["days"] = {k: days[k] for k in keys}
    try:
        with open(HIST, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def decide(hist, force_full=False):
    """返回 (mode, reason, rec)
    mode: full / lite
    """
    today = dt.date.today().isoformat()
    rec = (hist.get("days") or {}).get(today) or {}
    if force_full:
        return "full", "\u5f3a\u5236\u5168\u5957", rec
    if rec.get("full_ok"):
        when = rec.get("full_at") or "?"
        return "lite", "\u4eca\u5929 %s \u5df2\u5b8c\u6210\u5b8c\u6574\u6d41\u7a0b\uff08\u53ea\u8865\u4efb\u52a1+\u6d3b\u8dc3\u5ea6\uff09" % when, rec
    if rec.get("full_at"):
        return "full", "\u4eca\u5929 %s \u8dd1\u8fc7\u4f46\u6ca1\u6210\u529f\uff0c\u91cd\u8dd1\u5168\u5957" % rec["full_at"], rec
    return "full", "\u4eca\u5929\u8fd8\u6ca1\u8dd1\u8fc7\uff0c\u8dd1\u5168\u5957", rec


def _decode(raw):
    """pwsh 往管道输出用的是系统代码页（中文 Windows = GBK），不是 UTF-8。

    ★ 2026-12-03：直接用 utf-8 解会把「轻量模式完成」变成 ?；
      而且 .ps1 最后一行常在 exit 前被截断（多字节字符砍半）→ 解出来是替换字符。
      所以：先试 utf-8 / gbk，然后丢掉末尾那条被截断的残行（只影响装饰性收尾行）。
    """
    if not raw:
        return ""
    best = None
    for enc in ("utf-8", "gbk", "cp936"):
        try:
            s = raw.decode(enc)
        except Exception:
            continue
        if "\ufffd" not in s:
            return s
        if best is None:
            best = s
    if best is None:
        best = raw.decode("utf-8", errors="replace")
    # 去掉含替换字符的行（通常是 exit 前被截断的收尾行）
    lines = [ln for ln in best.splitlines() if "\ufffd" not in ln]
    return "\n".join(lines)


def run_ps1(lite):
    """调 aq-daily-run.ps1，返回 (ok, exit_code, tail_text)"""
    if not os.path.exists(RUN_PS1):
        return False, -1, "\u627e\u4e0d\u5230 aq-daily-run.ps1"
    cmd = [_pwsh(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", RUN_PS1]
    if lite:
        cmd.append("-Lite")
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=1800, env=env,
                           creationflags=NO_WINDOW)
        out = (_decode(r.stdout or b"") + _decode(r.stderr or b"")).strip()
        tail = "\n".join(out.splitlines()[-12:])
        return (r.returncode == 0), r.returncode, tail
    except Exception as e:
        return False, -1, "\u6267\u884c\u5f02\u5e38\uff1a%r" % (e,)


def mark_full(ok=True, note=""):
    """只记账不执行：把「今天已完整跑过全套」写进 run_history。

    ★ 2026-12-03：GUI 的「一键全自动」按钮走的也是 签到+商店+任务+活跃度 这一套，
      必须同样记进 run_history，否则白天手动跑过、晚上开机还会再跑一遍全套。
    """
    hist = load_hist()
    day = hist.setdefault("days", {}).setdefault(dt.date.today().isoformat(), {})
    day["full_at"] = dt.datetime.now().strftime("%H:%M:%S")
    day["full_ok"] = bool(ok)
    day["full_by"] = note or "manual"
    day["last_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    hist["last_boot"] = hist.get("last_boot") or day["last_at"]
    save_hist(hist)
    return day


def main():
    dry = "--dry" in sys.argv
    as_json = "--json" in sys.argv
    force_full = "--force-full" in sys.argv

    # ★ 只记账：给 GUI 的「一键全自动」用，不执行 ps1
    if "--mark-full" in sys.argv:
        ok = "--fail" not in sys.argv
        rec = mark_full(ok, "gui-run-all")
        res = {"marked": True, "ok": ok, "today": dt.date.today().isoformat(),
               "full_at": rec.get("full_at")}
        print(json.dumps(res, ensure_ascii=False) if as_json else
              "\u5df2\u8bb0\u8d26\uff1a\u4eca\u5929 %s \u5df2\u5b8c\u6210\u5168\u5957\uff08ok=%s\uff09" % (
                  rec.get("full_at"), ok))
        return 0

    hist = load_hist()
    mode, reason, rec = decide(hist, force_full)
    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 记录本次开机时间
    hist["last_boot"] = ts

    if dry:
        save_hist(hist)
        res = {"ok": True, "dry": True, "mode": mode, "reason": reason,
               "today": dt.date.today().isoformat(),
               "history_days": len(hist.get("days") or {}),
               "last_boot": ts}
        print(json.dumps(res, ensure_ascii=False) if as_json else
              "\u3010\u9884\u6f14\u3011%s\n  \u4eca\u5929\uff1a%s\n  \u5c06\u8dd1\uff1a%s\n  \u5386\u53f2\uff1a%d \u5929" % (
                  reason, dt.date.today().isoformat(),
                  "\u5168\u5957\uff08\u7b7e\u5230+\u5546\u5e97+\u4efb\u52a1+\u6d3b\u8dc3\u5ea6\uff09" if mode == "full" else "\u8f7b\u91cf\uff08\u4efb\u52a1+\u6d3b\u8dc3\u5ea6\uff09",
                  len(hist.get("days") or {})))
        return 0

    # ★ 每次跑之前先查 Cookie 是否失效（用户要求：每一次跑都要检查）
    cookie_st = check_cookies()
    bad = invalid_lines(cookie_st)
    if bad:
        print("\u26a0 \u53d1\u73b0 Cookie \u5931\u6548\uff1a")
        for ln in bad:
            print("   " + ln)

    ok, code, tail = run_ps1(lite=(mode == "lite"))
    days = hist.setdefault("days", {})
    today = dt.date.today().isoformat()
    rec = days.setdefault(today, {})
    now_hm = dt.datetime.now().strftime("%H:%M:%S")
    if mode == "full":
        rec["full_at"] = now_hm
        rec["full_ok"] = bool(ok)
    else:
        rec["lite_at"] = now_hm
        rec["lite_ok"] = bool(ok)
    rec["last_at"] = ts
    rec["last_mode"] = mode
    rec["last_exit"] = code
    save_hist(hist)

    res = {"ok": bool(ok), "mode": mode, "reason": reason,
           "exit": code, "today": today, "at": ts, "tail": tail,
           "cookie_invalid": [a.get("label") or a.get("file")
                              for a in ((cookie_st or {}).get("invalid") or [])]}
    if as_json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print("\u3010%s\u3011%s" % ("\u6210\u529f" if ok else "\u5931\u8d25", reason))
        print("\u9000\u51fa\u7801\uff1a%d" % code)
        if tail:
            print("--- \u6700\u540e 12 \u884c ---")
            print(tail)

    # ★ 跑完后弹窗提醒（不占用任务时间；用户点了「是」会去重新绑定）
    if bad and "--no-popup" not in sys.argv:
        notify_rebind(cookie_st)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
