# -*- coding: utf-8 -*-
"""aqtwwx 物品图下载 —— 逐条抓取（绝不配错）

思路：
  用 ?pageSize=1 & page=N 让页面**一次只渲染 1 个物品**。
  此时 performance 里只会有 1 个新图片 URL → 名字与图片 100% 对应。

  再用 HTTP 直下（图片是公开静态资源），按「分类/物品名.png」保存。

用法：
  python aq_dl_one.py            从上次的进度继续
  python aq_dl_one.py --fresh    从头开始
  python aq_dl_one.py --max 30   只跑 30 个（测试）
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
PROFILE = r"E:\deepseek6\assets\_edge_cdp_p1"
PORT = 9225          # 换端口，避免和老实例冲突
BASE = "http://127.0.0.1:%d" % PORT
ROOT = r"E:\deepseek6\assets\item_images"
IDX = os.path.join(ROOT, "index.json")
HOST = "https://aqtwwx.top"
RAW = r"E:\deepseek6\assets\itemdb\items_raw.json"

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
        "--window-size=1200,900",
        HOST + "/item-list?category=all&page=1&pageSize=1",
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


class CDP:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=60, max_size=64 * 1024 * 1024)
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

    def js(self, expr, timeout=60):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                           "awaitPromise": True, "userGesture": True}, timeout)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError(json.dumps(res["exceptionDetails"], ensure_ascii=False)[:300])
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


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


GRAB1 = r"""
(() => {
  const c = document.querySelector('.item-card');
  if (!c) return JSON.stringify({err:'no card'});
  const t = (c.innerText||'').trim().split('\n').map(s=>s.trim()).filter(Boolean);
  const res = performance.getEntriesByType('resource')
    .filter(e => e.name.indexOf('/images/items/') >= 0)
    .map(e => e.name);
  return JSON.stringify({ name: t[0]||'', cat: t[1]||'', sub: t[2]||'',
                          imgs: [...new Set(res)] });
})()
"""


def main():
    fresh = "--fresh" in sys.argv
    maxn = None
    for i, a in enumerate(sys.argv):
        if a == "--max" and i + 1 < len(sys.argv):
            maxn = int(sys.argv[i + 1])

    os.makedirs(ROOT, exist_ok=True)
    if fresh and os.path.exists(IDX):
        os.remove(IDX)
    index = {}
    if os.path.exists(IDX):
        try:
            index = json.load(open(IDX, encoding="utf-8"))
        except Exception:
            index = {}

    # 拿总页数（用 API，走签名）
    sys.path.insert(0, r"E:\deepseek6\tools")
    from aq_itemdb_fetch import api_get  # noqa
    st, body = api_get("/api/api/basic/v1/itemInfo/dzi-open/list",
                       {"page": 1, "pageSize": 1, "sortBy": "name", "sortOrder": "asc",
                        "minLevel": 0, "maxLevel": 7, "minPrice": 0}, HOST,
                       HOST + "/item-list?category=all")
    total = 1417
    if st == 200:
        try:
            total = json.loads(body)["data"]["pagination"]["total"]
        except Exception:
            pass
    print("总数：%d  已有索引：%d" % (total, len(index)))
    print()

    ensure_edge()
    t = pick()
    cdp = CDP(t["webSocketDebuggerUrl"])
    ok = skip = fail = 0
    t0 = time.time()
    try:
        cdp.send("Runtime.enable")
        cdp.send("Page.enable")
        for page in range(1, total + 1):
            if maxn and (ok + skip) >= maxn:
                break
            url = "%s/item-list?category=all&page=%d&pageSize=1" % (HOST, page)
            try:
                cdp.send("Page.navigate", {"url": url}, timeout=40)
            except Exception:
                pass
            time.sleep(1.6)

            raw = cdp.js(GRAB1, timeout=40)
            try:
                d = json.loads(raw)
            except Exception:
                fail += 1
                continue
            name = (d.get("name") or "").strip()
            imgs = d.get("imgs") or []
            if name in index and os.path.exists(index[name].get("file", "")):
                skip += 1
            else:
                # 取最后一张（新加载的）
                img = imgs[-1] if imgs else None
                if not img or not name:
                    fail += 1
                else:
                    blob = http_get(img)
                    if not blob or len(blob) < 100:
                        fail += 1
                    else:
                        cat = safe_name(d.get("cat") or "未分类")
                        sub = safe_name(d.get("sub") or "")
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
                        index[name] = {"cat": d.get("cat", ""), "sub": d.get("sub", ""),
                                       "url": img, "file": path}
                        ok += 1

            done = ok + skip + fail
            if done % 10 == 0 or done <= 3:
                el = time.time() - t0
                speed = done / el if el > 0 else 0
                eta = (total - done) / speed / 60 if speed > 0 else 0
                with open(IDX, "w", encoding="utf-8") as f:
                    json.dump(index, f, ensure_ascii=False, indent=1)
                print("  [%d/%d] %.1f%%  ✅%d ⏭%d ✗%d  速度%.1f/s  剩余约%.0f分  当前:%s"
                      % (done, total, done * 100.0 / total, ok, skip, fail,
                         speed, eta, name[:18]))
        with open(IDX, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
        print()
        print("完成：新增 %d  跳过 %d  失败 %d  索引共 %d" % (ok, skip, fail, len(index)))
        print("目录：%s" % ROOT)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
