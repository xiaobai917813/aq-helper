# -*- coding: utf-8 -*-
"""版本与更新检查回归（2026-12-06 晚）：

  1. 版本号解析 / 比较
  2. version.json 解析（含 data 包裹、缺 version、非法 JSON）
  3. 起本地 HTTP 服务端到端跑 check_update：有新版要弹、同版/更低版不弹
  4. 「跳过这个版本」生效
  5. 下载校验：太小 / 非 MZ 必须拒；正常 MZ 要过
  6. 替换脚本内容：含 move / copy / 回滚 / start
  7. 设置卡片文字含「版本与更新」「立即检查」「当前 v」
  8. 设置落盘：update_url / update_auto_check

不会真的替换 exe、不会真的重启（askyesno 被替身挡掉）。
"""
import io
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))
sys.argv = ["aq_app.py", "--ui-preview"]

import tkinter as tk  # noqa: E402

import aq_app  # noqa: E402

SP = os.path.join(ROOT, "config", "settings.json")
before = io.open(SP, encoding="utf-8").read() if os.path.exists(SP) else None

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  OK  " + name + (("  " + str(extra)) if extra else ""))
    else:
        FAIL += 1
        print("  FAIL " + name + (("  " + str(extra)) if extra else ""))


# ---------- messagebox 替身（否则 showinfo 会卡住测试） ----------
class FakeMB:
    def __init__(self):
        self.calls = []

    def _rec(self, kind, a):
        self.calls.append((kind,
                           a[0] if a else "",
                           ("\n".join(str(x) for x in a[1:]) if len(a) > 1 else "")))

    def showinfo(self, *a, **k):
        self._rec("info", a)
        return "ok"

    def showwarning(self, *a, **k):
        self._rec("warn", a)
        return "ok"

    def askyesno(self, *a, **k):
        self._rec("ask", a)
        return False       # 永远不真替换

    def showerror(self, *a, **k):
        self._rec("err", a)


fmb = FakeMB()
aq_app.messagebox = fmb

root = tk.Tk()
app = aq_app.App(root)
root.update()

print("[1] 版本号解析")
check("1.2.3 → (1,2,3)", app._ver_tuple("1.2.3") == (1, 2, 3))
check("v1.2 → (1,2)", app._ver_tuple("v1.2") == (1, 2))
check("1.2.3-beta → (1,2,3)", app._ver_tuple("1.2.3-beta") == (1, 2, 3))
check("空 → ()", app._ver_tuple("") == () and app._ver_tuple(None) == ())
check("1.10 > 1.9", app._ver_tuple("1.10") > app._ver_tuple("1.9"))
check("当前版本非空", bool(app._ver_tuple(aq_app.APP_VERSION)), aq_app.APP_VERSION)

print("[2] version.json 解析")
GOOD = {"version": "9.9.9", "url": "http://x/a.exe", "notes": "测试说明"}
WRAPPED = {"code": 0, "data": GOOD}


class H(BaseHTTPRequestHandler):
    body = b"{}"
    ctype = "application/json"
    CALLS = [0]
    FAIL_FIRST = [False]

    def do_GET(self):
        H.CALLS[0] += 1
        self.send_response(200)
        self.send_header("Content-Type", self.ctype)
        self.send_header("Content-Length", str(len(self.body)))
        self.end_headers()
        if H.FAIL_FIRST[0] and H.CALLS[0] == 1:
            # 模拟 GitHub release-assets 首次连接「握手完就不吐数据」
            # 这里用「声明 11MB 只给 2 字节就关」代替，客户端会当成半截文件
            self.wfile.write(b"MZ")
            self.close_connection = True
            return
        self.wfile.write(self.body)

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/v.json" % port


def set_body(obj_or_bytes):
    H.body = (obj_or_bytes if isinstance(obj_or_bytes, bytes)
              else json.dumps(obj_or_bytes, ensure_ascii=False).encode("utf-8"))


captured = []
app.show_update_win = lambda info: captured.append(info)


def run_check(manual=False, timeout=8.0):
    """跑一次 check_update 并把 root.after 的回调泵完

    ★ 必须 _inline=True：测试进程没有 mainloop，跨线程 root.after 会抛
      RuntimeError: main thread is not in main loop
    """
    captured.clear()
    fmb.calls.clear()
    app.check_update(manual=manual, _inline=True)
    t0 = time.time()
    while time.time() - t0 < timeout:
        root.update()
        if not getattr(app, "_checking_update", False):
            break
        time.sleep(0.05)
    for _ in range(20):
        root.update()
        time.sleep(0.01)


def set_url(u):
    d = app._load_settings()
    d["update_url"] = u
    d["update_auto_check"] = True
    d.pop("update_skip_version", None)
    io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))


print("[3] 端到端：本地 HTTP 拉 version.json")
set_body(GOOD)
set_url(BASE)
run_check(manual=True)
check("有新版 → 弹更新窗一次", len(captured) == 1, captured[:1])
check("弹窗数据版本对", captured and captured[0].get("version") == "9.9.9")

set_body(dict(GOOD, version=aq_app.APP_VERSION))
set_url(BASE)
run_check(manual=True)
check("同版本 → 不弹窗", len(captured) == 0)
check("同版本 → 有「已是最新」提示",
      any("最新" in c[2] for c in fmb.calls), fmb.calls)

set_body(dict(GOOD, version="0.0.1"))
set_url(BASE)
run_check(manual=True)
check("更低版本 → 不弹窗", len(captured) == 0)

set_body(WRAPPED)
set_url(BASE)
set_url(BASE)
d = app._load_settings()
d["update_url"] = BASE
io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
run_check(manual=True)
check("data 包裹也能解析", len(captured) == 1, captured[:1])

set_body(b"<html>not json</html>")
d = app._load_settings()
d["update_url"] = BASE
io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
run_check(manual=True)
check("非法 JSON → 不弹窗 + 有失败提示",
      len(captured) == 0 and any("失败" in c[2] for c in fmb.calls),
      fmb.calls)

set_body({"version": "9.9.9"})
d = app._load_settings()
d["update_url"] = "http://127.0.0.1:1/nothere.json"    # 连不上
io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
run_check(manual=True, timeout=12)
check("连不上 → 不弹窗 + 有失败提示", len(captured) == 0 and bool(fmb.calls), fmb.calls)

print("[4] 跳过这个版本")
set_body(GOOD)
d = app._load_settings()
d["update_url"] = BASE
d["update_skip_version"] = "9.9.9"
io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
run_check(manual=False)
check("跳过 9.9.9 后静默检查不再弹", len(captured) == 0)
run_check(manual=True)
check("手动检查无视跳过", len(captured) == 1)

print("[5] 下载 + 校验")
tmp = os.path.join(ROOT, "updates", "_test_dl.exe")
os.makedirs(os.path.dirname(tmp), exist_ok=True)
H.ctype = "application/octet-stream"

set_body(b"MZ" + b"\0" * (11 * 1024 * 1024))       # 11MB 真 PE 头
ok, msg = app._download_update(BASE, tmp, min_mb=10)
check("正常 exe → 通过", ok and os.path.exists(tmp), msg)
if os.path.exists(tmp):
    os.remove(tmp)

set_body(b"<html>" + b"x" * 200)                    # 太小 + 非 MZ
ok, msg = app._download_update(BASE, tmp, min_mb=10)
check("太小 → 拒绝", (not ok) and "太小" in msg, msg)
check("拒绝后不留半截文件", not os.path.exists(tmp))

set_body(b"<html>" + b"x" * (11 * 1024 * 1024))     # 够大但不是 PE
ok, msg = app._download_update(BASE, tmp, min_mb=10)
check("非 MZ 头 → 拒绝", (not ok) and "MZ" in msg, msg)
check("拒绝后不留半截文件", not os.path.exists(tmp))

print("[5.1] 首次连接被截断 → 自动重试")
H.CALLS[0] = 0
H.FAIL_FIRST[0] = True
set_body(b"MZ" + b"\0" * (11 * 1024 * 1024))
ok, msg = app._download_update(BASE, tmp, min_mb=10)
check("首次半截后自动重试成功", ok, msg)
check("确实发了两次请求", H.CALLS[0] == 2, H.CALLS[0])
H.FAIL_FIRST[0] = False
if os.path.exists(tmp):
    os.remove(tmp)

print("[6] 替换脚本")
fake_new = os.path.join(ROOT, "updates", "_fake_new.exe")
io.open(fake_new, "wb").write(b"MZ" + b"\0" * 1024)
old_exe = os.path.join(ROOT, "app", "dist", "暗区小助手.exe")
try:
    txt = app._build_update_bat(old_exe, fake_new)
except Exception as e:
    txt = ""
    check("_build_update_bat 不抛异常", False, repr(e))

check("脚本非空", bool(txt))
check("中文路径原样在（GBK 写盘才不会乱）", "暗区小助手" in txt)
check("脚本含 wait 循环", ":wait" in txt and "tasklist" in txt)
check("脚本含 move 旧文件", "move /y" in txt)
check("脚本含 copy 新文件", "copy /y" in txt)
check("脚本含回滚分支", "rollback" in txt)
check("脚本最后会 start 程序", 'start ""' in txt)
check("走的是备份→替换，不是直接覆盖", ".new" in txt)
check("脚本能 GBK 编码（cmd 代码页 936）", bool(txt.encode("gbk", "replace")))
try:
    os.remove(fake_new)
except Exception:
    pass

print("[7] 设置卡片")
app.show_settings()
for _ in range(30):
    root.update()
    time.sleep(0.02)
st = app._child_wins.get("settings")
check("设置窗能开", st is not None)


def walk(w, out):
    try:
        t = w.cget("text")
        if t:
            out.append(str(t))
    except Exception:
        pass
    for c in w.winfo_children():
        walk(c, out)
    return out


texts = walk(st, []) if st else []
joined = " | ".join(texts)
check("有「版本与更新」卡片", "版本与更新" in joined)
check("有「立即检查」按钮", "立即检查" in joined)
check("有「启动时自动检查」勾选", "启动时自动检查" in joined)
check("状态行含当前版本", ("当前 v" + aq_app.APP_VERSION) in joined, aq_app.APP_VERSION)
check("底部按钮仍在（保存/取消）", "保存" in joined and "取消" in joined)
check("上一张卡（界面主题）也还在", "界面主题" in joined)
if st:
    st.destroy()

print("[8] 设置落盘")
d = app._load_settings()
d["update_url"] = "https://example.com/v.json"
d["update_auto_check"] = False
io.open(SP, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
app.update_url_var.set("https://example.com/v.json")
app.update_auto_var.set(False)
app.save_settings()
d2 = app._load_settings()
check("update_url 落盘", d2.get("update_url") == "https://example.com/v.json",
      d2.get("update_url"))
check("update_auto_check 落盘", d2.get("update_auto_check") is False)

print("[9] 卡片侧文案")
check("状态文字含上次检查", "上次检查" in app._update_status_text()
      or "还没检查过" in app._update_status_text(), app._update_status_text())

srv.shutdown()
root.destroy()

# 清理 & 还原
for p in (fake_new, tmp, os.path.join(ROOT, 'updates', '_apply_update.bat')):
    try:
        if os.path.exists(p):
            os.remove(p)
    except Exception:
        pass
if before is not None:
    io.open(SP, "w", encoding="utf-8").write(before)
    print("settings restored")

print("=" * 50)
print("PASS %d / FAIL %d" % (PASS, FAIL))
if FAIL:
    sys.exit(1)
print("ALL PASS")
