# -*- coding: utf-8 -*-
"""用 CDP 的 Network 域监听页面自己发出的请求，反推出 API 需要的完整参数/头。"""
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
PAGE = "https://aqtwwx.top/item-list?category=all"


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
        "--window-size=1200,900", PAGE,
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


def main():
    ensure_edge()
    t = pick_target()
    print("[CDP] 页面:", t.get("url"))
    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=40, max_size=64 * 1024 * 1024)
    mid = [0]

    def send(method, params=None):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": method, "params": params or {}}))
        return mid[0]

    send("Network.enable", {"maxTotalBufferSize": 100 * 1024 * 1024})
    send("Page.enable")
    time.sleep(0.3)
    # 刷新，让它自己发请求
    send("Page.reload", {"ignoreCache": True})
    print("[CDP] 已刷新，开始监听请求...")

    hits = []
    t0 = time.time()
    while time.time() - t0 < 25:
        try:
            ws.settimeout(1.5)
            msg = json.loads(ws.recv())
        except Exception:
            continue
        m = msg.get("method")
        if m == "Network.requestWillBeSent":
            p = msg.get("params", {})
            req = p.get("request", {})
            url = req.get("url") or ""
            if "aqtwwx" in url and "/api/" in url:
                hits.append({
                    "url": url,
                    "method": req.get("method"),
                    "headers": req.get("headers"),
                    "postData": req.get("postData"),
                })
                print()
                print("=== 捕获 API 请求 #%d ===" % len(hits))
                print("  URL:", url)
                print("  Method:", req.get("method"))
                hs = req.get("headers") or {}
                for k, v in hs.items():
                    print("    %s: %s" % (k, str(v)[:160]))
                if req.get("postData"):
                    print("  Body:", str(req["postData"])[:400])
                if len(hits) >= 3:
                    break

    ws.close()
    if not hits:
        print("\n(25 秒内没捕获到 /api/ 请求，可能页面用了缓存)")
        return
    out = r"E:\deepseek6\assets\_api_req_captured.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(hits, f, ensure_ascii=False, indent=2)
    print("\n已保存:", out, "共 %d 条" % len(hits))


if __name__ == "__main__":
    main()
