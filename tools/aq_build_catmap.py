# -*- coding: utf-8 -*-
"""一次性建立「categoryId/subCategoryId → 中文分类名」权威映射

做法：把图鉴站翻 15 页（pageSize=100），读每张卡片的 (名字, 大类, 子类)，
再和 items_raw.json 按名字 join，得到 categoryId/subCategoryId 对应的中文。
输出 assets/itemdb/category_map.json
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PROFILE = r"E:\deepseek6\assets\_edge_cdp_p3"
PORT = 9229
BASE = "http://127.0.0.1:%d" % PORT
HOST = "https://aqtwwx.top"
RAW = r"E:\deepseek6\assets\itemdb\items_raw.json"
OUT = r"E:\deepseek6\assets\itemdb\category_map.json"


def ensure_edge():
    try:
        urllib.request.urlopen(BASE + "/json/version", timeout=2)
        return
    except Exception:
        pass
    os.makedirs(PROFILE, exist_ok=True)
    subprocess.Popen([EDGE, "--remote-debugging-port=%d" % PORT,
                      "--remote-allow-origins=*", "--user-data-dir=" + PROFILE,
                      "--no-first-run", "--no-default-browser-check",
                      "--window-size=1200,900", HOST + "/item-list?category=all"],
                     creationflags=0x00000008)
    for _ in range(60):
        time.sleep(0.5)
        try:
            urllib.request.urlopen(BASE + "/json/version", timeout=2)
            return
        except Exception:
            pass
    raise RuntimeError("Edge 超时")


def pick():
    data = json.loads(urllib.request.urlopen(BASE + "/json", timeout=5).read().decode())
    for t in data:
        if t.get("type") == "page" and "aqtwwx" in (t.get("url") or "") and t.get("webSocketDebuggerUrl"):
            return t
    for t in data:
        if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
            return t
    raise RuntimeError("无标签页")


JS = r"""
(() => {
  const cards = [...document.querySelectorAll('.item-card')];
  return JSON.stringify(cards.map(c => {
    const t = (c.innerText||'').trim().split('\n').map(s=>s.trim()).filter(Boolean);
    return [t[0]||'', t[1]||'', t[2]||''];
  }));
})()
"""


def main():
    ensure_edge()
    t = pick()
    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60,
                                     max_size=64 * 1024 * 1024)
    mid = [0]

    def send(m, p=None):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": m, "params": p or {}}))
        return mid[0]

    def wait(i, timeout=60):
        t0 = time.time()
        while time.time() - t0 < timeout:
            ws.settimeout(max(0.5, timeout - (time.time() - t0)))
            msg = json.loads(ws.recv())
            if msg.get("id") == i:
                return msg
        return None

    def js(expr, timeout=60):
        i = send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                      "awaitPromise": True, "userGesture": True})
        m = wait(i, timeout)
        if not m:
            return None
        return m.get("result", {}).get("result", {}).get("value")

    send("Runtime.enable")
    send("Page.enable")
    pairs = {}   # name -> (cat, sub)
    for page in range(1, 17):
        url = "%s/item-list?category=all&page=%d&pageSize=100" % (HOST, page)
        send("Page.navigate", {"url": url})
        time.sleep(2.6)
        js("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1.4)
        raw = js(JS, timeout=40) or "[]"
        try:
            cards = json.loads(raw)
        except Exception:
            cards = []
        new = 0
        for name, cat, sub in cards:
            name = (name or "").strip()
            if name and name not in pairs:
                pairs[name] = (cat or "", sub or "")
                new += 1
        print("  [page %2d] 卡片 %3d  新增 %3d  累计 %4d" % (page, len(cards), new, len(pairs)))
        if new == 0:
            break
    ws.close()

    items = json.load(open(RAW, encoding="utf-8"))
    by_name = {}
    for it in items:
        by_name.setdefault(it.get("name", ""), it)

    cat_votes = {}
    sub_votes = {}
    hit = 0
    for name, (cat, sub) in pairs.items():
        it = by_name.get(name)
        if not it:
            continue
        hit += 1
        cid, sid = it.get("categoryId"), it.get("subCategoryId")
        cat_votes.setdefault(cid, {}).setdefault(cat, 0)
        cat_votes[cid][cat] += 1
        sub_votes.setdefault(sid, {}).setdefault(sub, 0)
        sub_votes[sid][sub] += 1

    cat_cn = {cid: max(v, key=v.get) for cid, v in cat_votes.items()}
    sub_cn = {sid: max(v, key=v.get) for sid, v in sub_votes.items()}
    out = {"category": cat_cn, "subCategory": sub_cn,
           "samples": hit, "total_cards": len(pairs)}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print()
    print("join 命中 %d / %d 张卡片" % (hit, len(pairs)))
    print()
    print("=== categoryId → 中文 ===")
    for k in sorted(cat_cn):
        print("  %-3s -> %s" % (k, cat_cn[k]))
    print()
    print("=== subCategoryId → 中文（已确认 %d 个）===" % len(sub_cn))
    for k in sorted(sub_cn):
        print("  %-5s -> %s" % (k, sub_cn[k]))
    print()
    print("写入：%s" % OUT)


if __name__ == "__main__":
    main()
