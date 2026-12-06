# -*- coding: utf-8 -*-
"""aqtwwx 全量物品图下载（按分类建目录 + 物品名命名）

原理：
  页面里的 <img> 是 blob:，但图片本身是 HTTP 资源
  （https://aqtwwx.top/images/items/<hash>.png）。
  用 CDP 无限滚动把全部卡片加载出来，同时用
  performance.getEntriesByType('resource') 收集图片 URL，
  与 DOM 卡片顺序一一配对，然后直接用 HTTP 下载。

产物：
  assets\\item_images\\<分类>\\<物品名>.png
  assets\\item_images\\index.json   {名称: {cat, sub, url, file}}

用法：
  python aq_download_all.py           全量
  python aq_download_all.py --test    只跑第一屏验证配对
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PROFILE = r"E:\deepseek6\assets\_edge_cdp_profile"
PORT = 9222
BASE = "http://127.0.0.1:%d" % PORT
ROOT = r"E:\deepseek6\assets\item_images"
IDX = os.path.join(ROOT, "index.json")
PAGE = "https://aqtwwx.top/item-list?category=all"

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
        "--window-size=1400,1200", PAGE,
    ], creationflags=0x00000008)
    for _ in range(50):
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


class CDP:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=60, max_size=256 * 1024 * 1024)
        self.mid = 0

    def send(self, m, p=None, timeout=30):
        self.mid += 1
        i = self.mid
        self.ws.send(json.dumps({"id": i, "method": m, "params": p or {}}))
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.ws.settimeout(max(1.0, timeout - (time.time() - t0)))
            msg = json.loads(self.ws.recv())
            if msg.get("id") == i:
                return msg
        raise TimeoutError(m)

    def js(self, expr, timeout=120):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                           "awaitPromise": True, "userGesture": True}, timeout)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError(json.dumps(res["exceptionDetails"], ensure_ascii=False)[:400])
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


# 抓当前 DOM 所有卡片的 (name, category, sub, 已加载图片URL列表)
GRAB = r"""
(() => {
  const cards = [...document.querySelectorAll('.item-card')];
  const items = cards.map(c => {
    const t = (c.innerText || '').trim().split('\n').map(s => s.trim()).filter(Boolean);
    return { name: t[0] || '', cat: t[1] || '', sub: t[2] || '' };
  });
  // 所有已加载的资源
  const res = performance.getEntriesByType('resource')
    .filter(e => e.name.indexOf('/images/items/') >= 0)
    .map(e => ({ url: e.name, t: e.startTime }));
  res.sort((a, b) => a.t - b.t);
  return JSON.stringify({ n: items.length, items, imgs: res.map(r => r.url) });
})()
"""


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:80] or "unnamed"


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": PAGE})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read()
    except Exception:
        return None


def main():
    test_only = "--test" in sys.argv
    os.makedirs(ROOT, exist_ok=True)
    index = {}
    if os.path.exists(IDX):
        try:
            index = json.load(open(IDX, encoding="utf-8"))
        except Exception:
            index = {}

    ensure_edge()
    t = pick()
    cdp = CDP(t["webSocketDebuggerUrl"])
    saved_total = len(index)
    try:
        cdp.send("Runtime.enable")
        cdp.send("Page.enable")
        if "aqtwwx" not in (cdp.js("location.href") or ""):
            cdp.send("Page.navigate", {"url": PAGE})
            time.sleep(7)

        # 无限滚动直到卡片不再增加
        prev = 0
        stuck = 0
        rounds = 0
        while True:
            rounds += 1
            cdp.js("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(2.0)
            n = cdp.js("[...document.querySelectorAll('.item-card')].length") or 0
            print("  [滚动 %d] 卡片 %d（已存 %d）" % (rounds, n, saved_total))
            if n == prev:
                stuck += 1
                if stuck >= 4:
                    print("  卡片数稳定，加载完成")
                    break
            else:
                stuck = 0
            prev = n
            if test_only and n >= 20:
                break
            if rounds > 60:
                break

        raw = cdp.js(GRAB, timeout=180)
        data = json.loads(raw)
        items, imgs = data["items"], data["imgs"]
        # 去重（同一图片会有多条 resource 记录），保持首次出现顺序
        imgs = list(dict.fromkeys(imgs))
        print()
        print("DOM 卡片: %d   图片 URL: %d" % (len(items), len(imgs)))
        if len(items) != len(imgs):
            print("  ⚠ 数量不等，按最小长度配对（先把能对的存下来）")
        pair = list(zip(items, imgs))

        # 先下载为「待定」目录，稍后再按分类归纳
        DOWN = os.path.join(ROOT, "_raw")
        os.makedirs(DOWN, exist_ok=True)
        ok = skip = fail = 0
        for i, (it, url) in enumerate(pair, 1):
            name = (it.get("name") or "").strip()
            if not name:
                continue
            if name in index and os.path.exists(index[name].get("file", "")):
                skip += 1
                continue
            blob = http_get(url)
            if not blob or len(blob) < 100:
                fail += 1
                print("  ✗ %-24s %s" % (name[:24], url[-40:]))
                continue
            fn = safe_name(name) + ".png"
            path = os.path.join(DOWN, fn)
            k = 1
            while os.path.exists(path) and name not in index:
                fn = "%s_%d.png" % (safe_name(name), k)
                path = os.path.join(DOWN, fn)
                k += 1
            with open(path, "wb") as f:
                f.write(blob)
            index[name] = {"cat": it.get("cat", ""), "sub": it.get("sub", ""),
                           "url": url, "file": path}
            ok += 1
            saved_total += 1
            if i % 20 == 0 or ok <= 3:
                print("  进度 %d/%d  ✅%d ⏭%d ✗%d  最新: %s"
                      % (i, len(pair), ok, skip, fail, name[:24]))
        with open(IDX, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
        print()
        print("本次：新增 %d  跳过 %d  失败 %d  累计索引 %d" % (ok, skip, fail, len(index)))
        print("临时目录：%s" % DOWN)
        print("索引：%s" % IDX)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
