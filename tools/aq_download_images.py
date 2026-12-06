# -*- coding: utf-8 -*-
"""下载 aqtwwx 图鉴站全部物品图片，按「物品名.png」命名保存。

图鉴站的物品图是 blob:，不能直接 HTTP 下载，必须在页面里用 fetch(blobUrl) 读成
DataURL 再回传给 Python 落盘。这样「名字↔图片」天然一一对应，不会错配。

产物：
  E:\\deepseek6\\assets\\item_images\\<物品名>.png
  E:\\deepseek6\\assets\\item_images\\index.json   {名称: {uuid, file, category, rarity, price}}

用法：
  python aq_download_images.py             全量（1417 张）
  python aq_download_images.py --limit 20  只抓 20 张试跑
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

OUT_DIR = r"E:\deepseek6\assets\item_images"
IDX = os.path.join(OUT_DIR, "index.json")
RAW = r"E:\deepseek6\assets\itemdb\items_raw.json"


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
        "--window-size=1400,1200", "about:blank",
    ], creationflags=0x00000008)
    for _ in range(40):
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

    def js(self, expr, timeout=180):
        r = self.send("Runtime.evaluate", {
            "expression": expr, "returnByValue": True,
            "awaitPromise": True, "userGesture": True,
        }, timeout=timeout)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError(json.dumps(res["exceptionDetails"], ensure_ascii=False)[:400])
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


# 在页面里抓 [start, end) 区间的卡片：名称 + 图片 DataURL
GRAB_JS = r"""
(async (start, end) => {
  const cards = [...document.querySelectorAll('.item-card')].slice(start, end);
  const out = [];
  for (const c of cards) {
    const img = c.querySelector('img[alt="物品图片"]');
    const txt = (c.innerText || '').trim();
    const name = txt.split('\n')[0].trim();
    let b64 = null, err = null;
    if (img && img.src && img.src.startsWith('blob:')) {
      try {
        const resp = await fetch(img.src);
        const blob = await resp.blob();
        b64 = await new Promise((res, rej) => {
          const fr = new FileReader();
          fr.onload = () => res(fr.result);
          fr.onerror = () => rej('FileReader error');
          fr.readAsDataURL(blob);
        });
      } catch (e) { err = String(e); }
    } else {
      err = img ? ('src=' + (img.src||'').slice(0,20)) : 'no img';
    }
    out.push({ name, b64, err, text: txt.replace(/\n+/g, ' | ').slice(0, 200) });
  }
  return JSON.stringify(out);
})
"""


def safe_name(name):
    """文件名安全化"""
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:80] or "unnamed"


def main():
    limit = None
    for i, a in enumerate(sys.argv):
        if a == "--limit" and i + 1 < len(sys.argv):
            limit = int(sys.argv[i + 1])

    os.makedirs(OUT_DIR, exist_ok=True)
    # 读已有 index，支持断点续传
    index = {}
    if os.path.exists(IDX):
        try:
            index = json.load(open(IDX, encoding="utf-8"))
        except Exception:
            index = {}

    ensure_edge()
    t = pick()
    cdp = CDP(t["webSocketDebuggerUrl"])
    saved = 0
    try:
        cdp.send("Runtime.enable")
        href = cdp.js("location.href") or ""
        if "aqtwwx" not in href:
            cdp.send("Page.navigate", {"url": "https://aqtwwx.top/item-list?category=all"})
            time.sleep(6)

        page = 1
        total_cards = 0
        while True:
            if limit and saved >= limit:
                break
            # 用页面路由翻页（前端会重新拉数据）
            cdp.js("""(() => {
                const u = new URL(location.href);
                u.searchParams.set('page', '%d');
                u.searchParams.set('pageSize', '100');
                u.searchParams.set('category', 'all');
                if (location.href.indexOf('page=%d') < 0) { location.href = u.toString(); return 'nav'; }
                return 'same';
            })()""" % (page, page))
            time.sleep(5)

            n = cdp.js("[...document.querySelectorAll('.item-card')].length") or 0
            # 滚动到底触发懒加载
            for _ in range(4):
                cdp.js("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(1.2)
                n2 = cdp.js("[...document.querySelectorAll('.item-card')].length") or 0
                if n2 == n:
                    break
                n = n2
            print("[page %d] 卡片数 %d（累计已存 %d）" % (page, n, saved))
            if n == 0:
                print("  没有卡片，停止")
                break

            total_cards += n
            for start in range(0, n, 20):
                if limit and saved >= limit:
                    break
                end = min(start + 20, n)
                try:
                    raw = cdp.js("%s(%d, %d)" % (GRAB_JS, start, end), timeout=180)
                    rows = json.loads(raw)
                except Exception as e:
                    print("  [%d-%d] 抓取失败: %r" % (start, end, e))
                    continue
                for r in rows:
                    name = (r.get("name") or "").strip()
                    b64 = r.get("b64")
                    if not b64 or not b64.startswith("data:image"):
                        continue
                    if name in index and os.path.exists(index[name]["file"]):
                        continue  # 已有，跳过
                    fn = safe_name(name) + ".png"
                    path = os.path.join(OUT_DIR, fn)
                    k = 1
                    while os.path.exists(path) and name not in index:
                        fn = "%s_%d.png" % (safe_name(name), k)
                        path = os.path.join(OUT_DIR, fn)
                        k += 1
                    try:
                        data = b64.split(",", 1)[1]
                        import base64
                        with open(path, "wb") as f:
                            f.write(base64.b64decode(data))
                    except Exception as e:
                        print("   写盘失败 %s: %r" % (name, e))
                        continue
                    index[name] = {"file": fn, "text": r.get("text", "")}
                    saved += 1
                # 每批都落盘 index，防中断丢失
                with open(IDX, "w", encoding="utf-8") as f:
                    json.dump(index, f, ensure_ascii=False, indent=1)
                print("   [%d-%d] 已存 %d / 目标 %s" % (start, end, saved, limit or "全部"))

            page += 1
            if page > 20:
                break

        print()
        print("完成：共保存 %d 张 -> %s" % (saved, OUT_DIR))
        print("索引：%s" % IDX)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
