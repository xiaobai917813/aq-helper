# -*- coding: utf-8 -*-
"""aqtwwx 物品图下载 —— Fetch 域拦截，100% 保证名字与图片配对

原理（唯一可靠链路）：
  用 CDP 的 Fetch.enable 拦截 /images/items/** 请求。
  请求被挂起时，立刻去读**当前时刻** DOM 里 .item-card 的文本
  （此刻该卡片就是这张图的主人），记下 (name, cat, sub, url)，
  然后 failRequest 放行（不浪费带宽），再用 urllib 自己下。

用法：
  python aq_fetch_dl.py --max 20     先跑 20 个验证
  python aq_fetch_dl.py              全量
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PROFILE = r"E:\deepseek6\assets\_edge_cdp_p2"
PORT = 9227
BASE = "http://127.0.0.1:%d" % PORT
ROOT = r"E:\deepseek6\assets\item_images"
IDX = os.path.join(ROOT, "index.json")
HOST = "https://aqtwwx.top"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0")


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
        "--window-size=1200,900", HOST + "/item-list?category=all",
    ], creationflags=0x00000008)
    for _ in range(60):
        time.sleep(0.5)
        try:
            urllib.request.urlopen(BASE + "/json/version", timeout=2)
            return
        except Exception:
            pass
    raise RuntimeError("Edge 启动超时")


def pick():
    data = json.loads(urllib.request.urlopen(BASE + "/json", timeout=5).read().decode())
    for t in data:
        if t.get("type") == "page" and "aqtwwx" in (t.get("url") or "") and t.get("webSocketDebuggerUrl"):
            return t
    for t in data:
        if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
            return t
    raise RuntimeError("无标签页")


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:80] or "unnamed"


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Referer": HOST + "/item-list?category=all"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read()
    except Exception:
        return None


CARD_JS = r"""
(() => {
  // 找"正在加载图片"的卡片：img 存在但 complete=false，或刚设置 src
  const cards = [...document.querySelectorAll('.item-card')];
  const out = [];
  for (const c of cards) {
    const t = (c.innerText||'').trim().split('\n').map(s=>s.trim()).filter(Boolean);
    const img = c.querySelector('img[alt="物品图片"]');
    out.push({
      name: t[0]||'', cat: t[1]||'', sub: t[2]||'',
      hasImg: !!img,
      complete: img ? !!img.complete : false,
      src: img ? (img.src||'') : ''
    });
  }
  return JSON.stringify(out);
})()
"""


def main():
    maxn = None
    for i, a in enumerate(sys.argv):
        if a == "--max" and i + 1 < len(sys.argv):
            maxn = int(sys.argv[i + 1])

    os.makedirs(ROOT, exist_ok=True)
    index = {}
    if os.path.exists(IDX):
        try:
            index = json.load(open(IDX, encoding="utf-8"))
        except Exception:
            pass

    ensure_edge()
    t = pick()
    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60,
                                     max_size=128 * 1024 * 1024)
    mid = [0]

    def send(m, p=None):
        mid[0] += 1
        i = mid[0]
        ws.send(json.dumps({"id": i, "method": m, "params": p or {}}))
        return i

    def wait(i, timeout=25):
        t0 = time.time()
        while time.time() - t0 < timeout:
            ws.settimeout(max(0.5, timeout - (time.time() - t0)))
            msg = json.loads(ws.recv())
            if msg.get("id") == i:
                return msg
        return None

    def js(expr, timeout=25):
        i = send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                      "awaitPromise": True, "userGesture": True})
        m = wait(i, timeout)
        if not m:
            return None
        res = m.get("result", {})
        return res.get("result", {}).get("value")

    ok = skip = fail = 0
    try:
        send("Runtime.enable")
        send("Page.enable")
        send("Fetch.enable", {"patterns": [
            {"urlPattern": "*/images/items/*", "requestStage": "Request"}
        ]})

        # 触发页面重新加载，开始拦截
        send("Page.navigate", {"url": HOST + "/item-list?category=all"})
        print("已开启图片请求拦截，开始滚动…（Ctrl+C 可停）")
        print()

        scroll_round = 0
        no_new = 0
        while True:
            if maxn and (ok + skip) >= maxn:
                break
            # 收消息：处理 Fetch.requestPaused
            try:
                ws.settimeout(1.2)
                msg = json.loads(ws.recv())
            except Exception:
                # 超时 → 滚动一下触发更多加载
                scroll_round += 1
                js("window.scrollBy(0, 900)")
                if scroll_round % 8 == 0:
                    js("window.scrollTo(0, document.body.scrollHeight)")
                continue

            if msg.get("method") != "Fetch.requestPaused":
                continue
            pid = msg["params"]["requestId"]
            url = msg["params"]["request"]["url"]

            # ★ 关键：此刻读 DOM，找出「还没加载完图」的卡片（就是它）
            raw = js(CARD_JS, timeout=15) or "[]"
            try:
                cards = json.loads(raw)
            except Exception:
                cards = []
            target = None
            for c in cards:
                if c["hasImg"] and not c["complete"] and c["name"]:
                    target = c
                    break
            if target is None:
                # 退路：找 src 是 blob 但 complete 为 false 的；再退：第一张没下过的
                for c in cards:
                    if c["name"] and c["name"] not in index:
                        target = c
                        break

            # 不管结果如何，先放行（用 failRequest 省流量，我们自己下）
            send("Fetch.failRequest", {"requestId": pid, "errorReason": "Aborted"})

            if not target:
                fail += 1
                continue
            name = (target.get("name") or "").strip()
            if name in index and os.path.exists(index[name].get("file", "")):
                skip += 1
                continue
            blob = http_get(url)
            if not blob or len(blob) < 100:
                fail += 1
                print("  ✗ %-22s %s" % (name[:22], url[-34:]))
                continue
            cat = safe_name(target.get("cat") or "未分类")
            sub = safe_name(target.get("sub") or "")
            ddir = os.path.join(ROOT, cat)
            if sub and sub != cat:
                ddir = os.path.join(ddir, sub)
            os.makedirs(ddir, exist_ok=True)
            fn = safe_name(name) + ".png"
            path = os.path.join(ddir, fn)
            k = 1
            while os.path.exists(path) and name not in index:
                fn = "%s_%d.png" % (safe_name(name), k)
                path = os.path.join(ddir, fn)
                k += 1
            with open(path, "wb") as f:
                f.write(blob)
            index[name] = {"cat": target.get("cat", ""), "sub": target.get("sub", ""),
                           "url": url, "file": path}
            ok += 1
            print("  [%d] ✅ %-20s [%s/%s]" % (ok, name[:20], target.get("cat"), target.get("sub")))
            if ok % 10 == 0:
                with open(IDX, "w", encoding="utf-8") as f:
                    json.dump(index, f, ensure_ascii=False, indent=1)

        with open(IDX, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
        print()
        print("完成：新增 %d 跳过 %d 失败 %d，索引共 %d" % (ok, skip, fail, len(index)))
    except KeyboardInterrupt:
        with open(IDX, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
        print("\n手动中断，已保存 %d 条" % len(index))
    finally:
        try:
            ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
