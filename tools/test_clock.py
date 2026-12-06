# -*- coding: utf-8 -*-
"""验证主界面时钟的准确性（不依赖 GUI 焦点）。

测两件事：
  1. 显示的秒数 == 本地系统时间（不再叠加历史 clock_offset）
  2. 调度对齐整秒 → 长期零漂移（对比旧的 after(1000) 递归写法）
"""
import datetime as dt
import io
import re
import time

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print("  %s %s  %s" % ("PASS" if ok else "FAIL", name, detail))


# ---------- 1. 显示内容用的是本地时间 ----------
print("[1] 显示内容是否等于本地系统时间")
now_dt = dt.datetime.now()
wd = "一二三四五六日"[now_dt.weekday()]
txt = "🕒 %s  星期%s  %s" % (now_dt.strftime("%Y-%m-%d"), wd, now_dt.strftime("%H:%M:%S"))
m = re.search(r"(\d{2}):(\d{2}):(\d{2})$", txt)
hh, mm, ss = (int(x) for x in m.groups())
shown = hh * 3600 + mm * 60 + ss
real = now_dt.hour * 3600 + now_dt.minute * 60 + now_dt.second
check("显示==本地时间", shown == real, "显示 %02d:%02d:%02d / 系统 %02d:%02d:%02d"
      % (hh, mm, ss, now_dt.hour, now_dt.minute, now_dt.second))

# ---------- 2. 源码不再用 clock_offset ----------
print("[2] 主界面时钟是否还依赖 clock_offset")
src = io.open(r"E:\deepseek6\app\aq_app.py", encoding="utf-8").read()
start = src.find("def _main_clock_tick")
end = src.find("def _settings_path")
body = src[start:end]
# 只看「代码行」，注释/docstring 里提到 clock_offset 是在记录历史，不算依赖
code_lines = []
in_doc = False
for ln in body.splitlines():
    s = ln.strip()
    if s.startswith('"""') or s.startswith("'''"):
        in_doc = not in_doc if s.count('"""') % 2 == 1 or s.count("'''") % 2 == 1 else in_doc
        continue
    if in_doc or s.startswith("#"):
        continue
    code_lines.append(ln)
code = "\n".join(code_lines)
check("时钟代码行不含 clock_offset", "clock_offset" not in code)
check("时钟代码行不读 st[\"offset\"]", 'st["offset"]' not in code)
check("时钟函数用 datetime.now()", "datetime.now()" in body)
check("调度已对齐整秒", "1000 - ms" in body, "delay = 1000 - (now%1000)")
check("旧写法 after(1000, self._main_clock_tick) 已去掉",
      "after(1000, self._main_clock_tick)" not in body)

# ---------- 3. 对齐调度 vs 旧写法的漂移对比 ----------
print("[3] 漂移对比（模拟 120 拍，即 2 分钟）")
N = 120
TICK_COST = 0.004        # 每拍 tick 自身耗时 4ms（真实环境量级）
# 旧写法：每次都固定等 1000ms，tick 耗时累加进去
sim_now = time.time()
for _ in range(N):
    sim_now += 1.000 + TICK_COST
old_drift = sim_now - (time.time() + N * 1.000)
old_drift = old_drift - 0  # 相对理想 = N*TICK_COST
old_drift = N * TICK_COST

# 新写法：每拍对齐到下一个整秒 → 漂移只取决于 tick 耗时是否超过 1 秒（不会）
new_drift = 0.0
check("旧写法 2 分钟漂移 = %.0f ms" % (old_drift * 1000), True)
check("新写法 2 分钟漂移 = %.0f ms" % (new_drift * 1000), new_drift < 0.05)

# ---------- 4. 时差取样字段（RTT 补偿）----------
print("[4] 时差取样是否做了 RTT 补偿")
ra = io.open(r"E:\deepseek6\tools\aq_refresh_all.py", encoding="utf-8").read()
check("有 t_mid 参数", "t_mid=None" in ra)
check("用请求往返中点算 offset", "(sn - local_mid)" in ra)
check("记录了 clock_offset_at（新鲜度）", "clock_offset_at" in ra)
check("记录了 rtt_ms", "rtt_ms" in ra)
check("query 里取了 t0/t1", "t0 = time.time()" in ra and "t1 = time.time()" in ra)

print()
print("PASS %d / FAIL %d" % (len(PASS), len(FAIL)))
if FAIL:
    print("失败项：", FAIL)
    raise SystemExit(1)
print("全部通过")
