# -*- coding: utf-8 -*-
"""用捕获到的真实请求头，在页面里复现请求（验证签名头能否复用 + 能否翻页）。"""
import base64
import json
import os
import subprocess
import time
import urllib.request

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PROFILE = r"E:\deepseek6\assets\_edge_cdp_profile"
PORT = 9222
BASE = "http://127.0.0.1:%d" % PORT
CAP = r"E:\deepseek6\assets\_api_req_captured.json"


def ensure_edge():
    try:
        urllib.request.urlopen(BASE + "/json/version", timeout=2)
        return
    except Exception:
        pass
    os.makedirs(PROFILE, exist_ok=True)
    subprocess.Popen([
        EDGE, "--remote-debugging-port=%d" % PORT, "--remote-allow-origins=*",
        "--user-data-dir=" + PROFILE, "--no-first-run", "--no-default-browser-check",
        "--window-size=1200,900", "https://aqtwwx.top/item-list?category=all",
    ], creationflags=0x00000008)
    for _ in range(40):
        time.sleep(0.5)
        try:
            urllib.request.urlopen(BASE + "/json/version", timeout=2)
            return
        except Exception:
            pass
    raise RuntimeError("Edge 启动超时")


def pick_target():
    for _ in range(20):
        try:
            data = json.loads(urllib.request.urlopen(BASE + "/json", timeout=3).read().decode())
        except Exception:
            time.sleep(0.5)
            continue
        for t in data:
            if t.get("type") == "page" and t.get("webSocketDebuggerUrl") and "aqtwwx" in (t.get("url") or ""):
                return t
        pages = [t for t in data if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        if pages:
            return pages[0]
        time.sleep(0.5)
    raise RuntimeError("找不到标签页")


class CDP:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=40, max_size=64 * 1024 * 1024)
        self.mid = 0

    def send(self, method, params=None, timeout=30):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.ws.settimeout(max(1.0, timeout - (time.time() - t0)))
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                return msg
        raise TimeoutError(method)

    def js(self, expr, timeout=90):
        r = self.send("Runtime.evaluate", {
            "expression": expr, "returnByValue": True,
            "awaitPromise": True, "userGesture": True,
        }, timeout=timeout)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError(json.dumps(res["exceptionDetails"], ensure_ascii=False)[:500])
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def main():
    if not os.path.exists(CAP):
        print("先跑 aq_cdp_sniff.py 捕获请求")
        return
    caps = json.load(open(CAP, encoding="utf-8"))
    # 找物品列表那条
    target = None
    for c in caps:
        if "itemInfo" in c["url"] and "list" in c["url"]:
            target = c
            break
    if not target:
        print("捕获里没有 itemInfo/list")
        return

    hs = target.get("headers") or {}
    # 只保留需要的（去掉 Host/长度类）
    keep = {}
    for k, v in hs.items():
        kl = k.lower()
        if kl in ("host", "content-length", "connection", "accept-encoding"):
            continue
        keep[k] = v
    print("复用请求头:")
    for k, v in keep.items():
        print("   %s: %s" % (k, str(v)[:90]))
    print()
    print("X-Abc 解码:", base64.b64decode(keep.get("X-Abc", "")).decode("utf-8", "replace")
          if keep.get("X-Abc") else "?")

    ensure_edge()
    t = pick_target()
    cdp = CDP(t["webSocketDebuggerUrl"])
    try:
        cdp.send("Runtime.enable")
        hdr_json = json.dumps(keep, ensure_ascii=False)

        # 测三个 URL：原样、page=2、去掉 X-Qwe
        tests = [
            ("原样 page=1", "https://aqtwwx.top/api/api/basic/v1/itemInfo/dzi-open/list?page=1&pageSize=20&sortBy=currentPrice&sortOrder=desc&minLevel=0&maxLevel=7&minPrice=0", "full"),
            ("换 page=2", "https://aqtwwx.top/api/api/basic/v1/itemInfo/dzi-open/list?page=2&pageSize=20&sortBy=currentPrice&sortOrder=desc&minLevel=0&maxLevel=7&minPrice=0", "full"),
            ("page=1 去掉X-Qwe", "https://aqtwwx.top/api/api/basic/v1/itemInfo/dzi-open/list?page=1&pageSize=20&sortBy=currentPrice&sortOrder=desc&minLevel=0&maxLevel=7&minPrice=0", "noxqwe"),
        ]
        for label, url, mode in tests:
            if mode == "noxqwe":
                h = {k: v for k, v in keep.items() if k.lower() != "x-qwe"}
            else:
                h = keep
            js = """(async () => {
                try {
                    const r = await fetch(%s, { credentials:'include', headers: %s });
                    const txt = await r.text();
                    let n = -1;
                    try { const j = JSON.parse(txt); n = (j.data && (j.data.list || j.data.records || j.data.items)) ? (j.data.list||j.data.records||j.data.items).length : -1; } catch(e){}
                    return JSON.stringify({ status:r.status, len:txt.length, items:n, head:txt.slice(0,300) });
                } catch(e) { return JSON.stringify({ error:String(e) }); }
            })()""" % (json.dumps(url), json.dumps(h, ensure_ascii=False))
            try:
                out = cdp.js(js)
            except Exception as e:
                out = "JS_ERROR: %r" % (e,)
            print("=== %s ===" % label)
            print("   ", out[:500])
            print()
            time.sleep(0.4)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
