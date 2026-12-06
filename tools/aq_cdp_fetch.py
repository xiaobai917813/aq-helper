# -*- coding: utf-8 -*-
"""用 Edge 的 CDP 远程调试，在真浏览器环境里 fetch aqtwwx 的 API。
WAF 会拦裸 HTTP 请求（403），但拦不住浏览器里发出的 fetch。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

import websocket  # websocket-client

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PROFILE = r"E:\deepseek6\assets\_edge_cdp_profile"
PORT = 9222
BASE = "http://127.0.0.1:%d" % PORT

API_PATH = "/api/basic/v1/itemInfo/dzi-open/list"
PAGE_URL = "https://aqtwwx.top/item-list?category=all"


def ensure_edge():
    """启动一个独立配置的 Edge，开远程调试"""
    try:
        urllib.request.urlopen(BASE + "/json/version", timeout=2)
        print("[Edge] 已在运行")
        return None
    except Exception:
        pass
    os.makedirs(PROFILE, exist_ok=True)
    args = [
        EDGE,
        "--remote-debugging-port=%d" % PORT,
        "--remote-allow-origins=*",
        "--user-data-dir=" + PROFILE,
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=msEdgeFirstRunExperience",
        "--window-size=1200,900",
        PAGE_URL,
    ]
    print("[Edge] 启动中...")
    p = subprocess.Popen(args, creationflags=0x00000008)  # DETACHED_PROCESS
    for _ in range(40):
        time.sleep(0.5)
        try:
            urllib.request.urlopen(BASE + "/json/version", timeout=2)
            print("[Edge] 已就绪")
            return p
        except Exception:
            continue
    raise RuntimeError("Edge 启动超时")


def pick_target():
    """找一个页面 target（优先 item-list）"""
    for _ in range(20):
        try:
            data = json.loads(urllib.request.urlopen(BASE + "/json", timeout=3).read().decode("utf-8"))
        except Exception:
            time.sleep(0.5)
            continue
        pages = [t for t in data if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        for t in pages:
            if "aqtwwx" in (t.get("url") or ""):
                return t
        if pages:
            return pages[0]
        time.sleep(0.5)
    raise RuntimeError("找不到可用标签页")


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, max_size=64 * 1024 * 1024)
        self.mid = 0

    def send(self, method, params=None, timeout=30):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        t0 = time.time()
        while time.time() - t0 < timeout:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                return msg
        raise TimeoutError(method)

    def eval_js(self, expr, timeout=60, await_promise=True):
        r = self.send("Runtime.evaluate", {
            "expression": expr,
            "returnByValue": True,
            "awaitPromise": await_promise,
            "userGesture": True,
        }, timeout=timeout)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError("JS 异常: %s" % json.dumps(res["exceptionDetails"], ensure_ascii=False)[:400])
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def main():
    ensure_edge()
    t = pick_target()
    print("[CDP] 目标页面:", t.get("url"))
    cdp = CDP(t["webSocketDebuggerUrl"])
    try:
        cdp.send("Runtime.enable")

        # 页面就绪状态
        ready = cdp.eval_js("document.readyState")
        print("[CDP] readyState:", ready)

        print("[CDP] origin:", cdp.eval_js("location.origin"))
        print("[CDP] href  :", cdp.eval_js("location.href"))
        # ★ 关键测试：在浏览器里 fetch 那个 403 的 API
        js = """(async () => {
            try {
                const r = await fetch(location.origin + '%s?page=1&pageSize=5&sortBy=name&sortOrder=asc', {
                    credentials: 'include',
                    headers: { 'Accept': 'application/json, text/plain, */*' }
                });
                const txt = await r.text();
                return JSON.stringify({ ok: r.ok, status: r.status, len: txt.length, head: txt.slice(0, 500) });
            } catch (e) {
                return JSON.stringify({ ok: false, error: String(e) });
            }
        })()""" % API_PATH
        out = cdp.eval_js(js, timeout=60)
        print()
        print("=== 浏览器内 fetch 结果 ===")
        print(out)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
