# -*- coding: utf-8 -*-
"""aqtwwx.net（暗区情报站）市场价格全量导出器
结论（2026-12-04 逆向定稿，已实测 200）：
  - 真实 base：https://aqtwwx.net/api/api/basic/v1/...（必须双 /api/ 前缀，单前缀 401）
  - 签名头：X-Abc=base64(ms), X-Xyz=8位随机, X-Qwe=RSA-PKCS1v15("ts:rand")，匿名即可
  - 物品主表：itemInfo/dzi-open/list（total=1423，pageSize 可用 50）
  - 物品详情：itemInfo/dzi-open/items?itemId=<uuid>&include_history=true&history_period=24h
  - 格子价：itemInfo/dzi-open/gridSpaceList?searchKeyword=&page=&pageSize=&sortOrder=desc

用法：
  python tools\\aq_export_market.py            # 全量 list + 首页 9 榜 → assets\\market\
  python tools\\aq_export_market.py --details   # 追加逐条 detail（断点续传，慢）
  python tools\\aq_export_market.py --list      # 不跑下载，只汇总/校验已下载产物
输出：E:\\deepseek6\\assets\\market\\{items.json, details.json, home_*.json, meta.json}
"""
import base64, json, os, random, string, sys, time, urllib.parse, urllib.request

BASE = "https://aqtwwx.net"
PUB_B64 = "MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAMAzUHyAQyn5tGxTXNiImUBiK7JGhaH3O2a3O8lzzb3w8X6M8xbbPkwZjPXU13/9DTe+paa7+txQXOfBxk+U//MCAwEAAQ=="
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "market")
RETRY = 3
TIMEOUT = 25

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

KEY = serialization.load_pem_public_key(
    f"-----BEGIN PUBLIC KEY-----\n{PUB_B64}\n-----END PUBLIC KEY-----".encode(),
    backend=default_backend())


def signed_headers():
    ts = int(time.time() * 1000)
    rand = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(8))
    cipher = KEY.encrypt(f"{ts}:{rand}".encode(), padding.PKCS1v15())
    return {
        "User-Agent": UA, "Accept": "application/json, text/plain, */*",
        "Referer": "https://aqtwwx.net/", "Origin": "https://aqtwwx.net",
        "X-Abc": base64.b64encode(str(ts).encode()).decode(),
        "X-Xyz": rand,
        "X-Qwe": base64.b64encode(cipher).decode(),
    }


def get(path, params):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(RETRY):
        try:
            req = urllib.request.Request(url, headers=signed_headers(), method="GET")
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise last


def save(name, data):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"  saved {name} ({os.path.getsize(path) / 1024:.0f} KB)")
    return path


# ---- 1. 物品主表全量分页 ----
def fetch_all_items(page_size=50):
    items, page, total = [], 1, None
    while True:
        d = get("/api/api/basic/v1/itemInfo/dzi-open/list",
                {"page": page, "pageSize": page_size, "sortBy": "name", "sortOrder": "asc"})
        if d.get("code") != 200:
            raise RuntimeError(f"list page {page} code != 200: {d}")
        pag = d["data"]["pagination"]
        items.extend(d["data"]["items"])
        total = pag["total"]
        print(f"  list page {page}/{pag['totalPages']} (+{len(d['data']['items'])}, total {len(items)})")
        if page >= pag["totalPages"]:
            break
        page += 1
        time.sleep(0.15)
    assert len(items) == total, f"list count mismatch: {len(items)} != {total}"
    return items


# ---- 2. 逐条详情（断点续传）----
def fetch_details(item_ids):
    done_path = os.path.join(OUT_DIR, "details.json")
    done = {}
    if os.path.exists(done_path):
        with open(done_path, encoding="utf-8") as f:
            arr = json.load(f)
        if isinstance(arr, list):
            done = {it.get("id"): it for it in arr if isinstance(it, dict) and it.get("id")}
    todo = [i for i in item_ids if i not in done]
    print(f"details: {len(done)} done, {len(todo)} todo")
    for idx, iid in enumerate(todo, 1):
        for attempt in range(RETRY):
            try:
                d = get("/api/api/basic/v1/itemInfo/dzi-open/items",
                        {"itemId": iid, "include_history": "true", "history_period": "24h"})
                if d.get("code") != 200:
                    raise RuntimeError(f"detail {iid} code != 200")
                done[iid] = d["data"]["item"]
                break
            except Exception as e:
                if attempt == RETRY - 1:
                    print(f"  [FAIL] {iid}: {e}")
                    done[iid] = {"id": iid, "error": str(e)}
                else:
                    time.sleep(1.5 * (attempt + 1))
        if idx % 50 == 0 or idx == len(todo):
            save("details.json", list(done.values()))
            print(f"  detail {idx}/{len(todo)}")
        time.sleep(0.08)


# ---- 3. 首页 9 榜 ----
HOME_ENDPOINTS = [
    ("home_price_ranking.json", "/api/api/basic/v1/homeViews/dzi-open/price-ranking", {"limit": 3}),
    ("home_price_changes.json", "/api/api/basic/v1/homeViews/dzi-open/price-changes", {"period": "24h"}),
    ("home_key_volatility.json", "/api/api/basic/v1/homeViews/dzi-open/key-volatility", {"period": "24h", "limit": 10}),
    ("home_trending_items.json", "/api/api/basic/v1/homeViews/dzi-open/trending-items",
     {"itemIds": "b31937af0e4e4d929f7b5c9ed4fec3e0,14b853d88cff41dbae130df13e3a6f1f,cf6f45350a3b4bee9be99f51d1baa4ed,1dec7f8081b54b34b9abfa79b63205a9,303855f59e3c40dcad7f978496b04e9a,3dc874e39d51480ba1f06af7bec7d322,58e19f619f68410783b86aa7bbdebb96,36b1e48dbf684103a66b1c0da4f87288,e984a57f7ef047ac8fceb575ffbd8d1f,84cd707c9cd446e08cf0cc56984259a1,4e8676d14f6f4b949f231c87f2e6404b", "period": "24h", "limit": 10}),
    ("home_bullet_stats.json", "/api/api/basic/v1/homeViews/dzi-open/bullet-stats", {}),
    ("home_workbench_profits.json", "/api/api/basic/v1/workbench/dzi-open/profitsRanking", {"limit": 6}),
    ("home_market_news.json", "/api/api/basic/v1/homeViews/dzi-open/market-news", {}),
    ("home_predict.json", "/api/api/basic/v1/homeViews/dzi-open/predict", {}),
    ("home_online_stats.json", "/api/api/basic/v1/user/dzi-open/onlineStatistics", {}),
]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode == "--list":
        return summarize()
    print(f"== aqtwwx market export ==")
    t0 = time.time()
    if mode in ("all", "--all"):
        items = fetch_all_items()
        save("items.json", items)
        for name, path, params in HOME_ENDPOINTS:
            try:
                save(name, get(path, params)["data"])
                time.sleep(0.1)
            except Exception as e:
                print(f"  [warn] {name}: {e}")
        meta = {"exportedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
                "base": BASE, "count": len(items)}
        save("meta.json", meta)
    if mode in ("all", "--all", "--details"):
        items_path = os.path.join(OUT_DIR, "items.json")
        if not os.path.exists(items_path):
            items = fetch_all_items()
            save("items.json", items)
        else:
            with open(items_path, encoding="utf-8") as f:
                items = json.load(f)
        fetch_details([it["id"] for it in items])
    print(f"== done in {time.time() - t0:.0f}s ==")
    summarize()


def summarize():
    print("== market export summary ==")
    if not os.path.isdir(OUT_DIR):
        print("  no output yet")
        return
    for name in sorted(os.listdir(OUT_DIR)):
        p = os.path.join(OUT_DIR, name)
        try:
            with open(p, encoding="utf-8") as f:
                n = len(json.load(f))
            print(f"  {name}: {n} records, {os.path.getsize(p) / 1024:.0f} KB")
        except Exception:
            print(f"  {name}: {os.path.getsize(p) / 1024:.0f} KB (unparsed)")


if __name__ == "__main__":
    main()