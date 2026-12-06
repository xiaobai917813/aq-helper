# -*- coding: utf-8 -*-
"""aqtwwx 图鉴站全量抓取（本地复现 RSA 签名，不需要浏览器）

签名算法（从前端 index-Dm5xa_Gj.js 逆向得出）：
    t = Date.now()                      # 毫秒时间戳
    r = 8 位随机 [A-Za-z0-9]            # X-Xyz
    X-Abc = base64(str(t))              # 时间戳
    X-Qwe = base64(RSA_PKCS1v15_encrypt(f"{t}:{r}", PUBKEY))
请求地址前缀是 /api/api/...（双层 api）

用法：
    python aq_itemdb_fetch.py --probe        只测一页
    python aq_itemdb_fetch.py --all          抓全部（自动翻页）
"""
import base64
import json
import os
import random
import string
import sys
import time
import urllib.error
import urllib.request

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

BASE_DIR = r"E:\deepseek6"
OUT_DIR = os.path.join(BASE_DIR, "assets", "itemdb")
HOSTS = ["https://aqtwwx.top", "https://aqtwwx.net"]

PUBKEY_B64 = ("MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAMAzUHyAQyn5tGxTXNiImUBiK7JGhaH3"
              "O2a3O8lzzb3w8X6M8xbbPkwZjPXU13/9DTe+paa7+txQXOfBxk+U//MCAwEAAQ==")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0")

_PUB = None


def pubkey():
    global _PUB
    if _PUB is None:
        der = base64.b64decode(PUBKEY_B64)
        _PUB = serialization.load_der_public_key(der)
    return _PUB


def rand8():
    alpha = string.ascii_letters + string.digits
    return "".join(random.choice(alpha) for _ in range(8))


def sign_headers(referer):
    """生成 X-Abc / X-Xyz / X-Qwe 三个签名头"""
    t = int(time.time() * 1000)
    r = rand8()
    plain = ("%d:%s" % (t, r)).encode("utf-8")
    ct = pubkey().encrypt(plain, padding.PKCS1v15())
    qwe = base64.b64encode(ct).decode("ascii")
    abc = base64.b64encode(str(t).encode("ascii")).decode("ascii")
    return {
        "X-Abc": abc,
        "X-Xyz": r,
        "X-Qwe": qwe,
        "Accept": "application/json, text/plain, */*",
        "Referer": referer,
        "User-Agent": UA,
    }


def api_get(path, params, host, referer):
    qs = "&".join("%s=%s" % (k, v) for k, v in params.items())
    url = "%s%s?%s" % (host, path, qs)
    req = urllib.request.Request(url, headers=sign_headers(referer))
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, body
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, repr(e)


LIST_PATH = "/api/api/basic/v1/itemInfo/dzi-open/list"


def list_params(page, size, sort_by="name", order="asc"):
    return {
        "page": page, "pageSize": size,
        "sortBy": sort_by, "sortOrder": order,
        "minLevel": 0, "maxLevel": 7, "minPrice": 0,
    }


def probe():
    for host in HOSTS:
        referer = host + "/item-list?category=all"
        st, body = api_get(LIST_PATH, list_params(1, 20), host, referer)
        print("=== %s ===" % host)
        print("  HTTP %s  len=%d" % (st, len(body)))
        print("  head:", body[:400].replace("\n", " "))
        print()
        if st == 200:
            return host
    return None


def pick_host():
    for host in HOSTS:
        referer = host + "/item-list?category=all"
        st, body = api_get(LIST_PATH, list_params(1, 5), host, referer)
        if st == 200 and '"code":200' in body.replace(" ", ""):
            return host
    return None


def fetch_all(host):
    referer = host + "/item-list?category=all"
    os.makedirs(OUT_DIR, exist_ok=True)
    all_items = []
    seen = set()
    page = 1
    total = None
    while True:
        st, body = api_get(LIST_PATH, list_params(page, 100), host, referer)
        if st != 200:
            print("  [page %d] HTTP %s -> %s" % (page, st, body[:150]))
            break
        try:
            j = json.loads(body)
        except Exception:
            print("  [page %d] 非 JSON: %s" % (page, body[:150]))
            break
        if j.get("code") != 200:
            print("  [page %d] code=%s msg=%s" % (page, j.get("code"), j.get("msg")))
            break
        d = j.get("data") or {}
        rows = d.get("list") or d.get("records") or d.get("items") or []
        if total is None:
            total = d.get("total") or d.get("totalCount")
            print("  总数: %s   本页: %d" % (total, len(rows)))
        if not rows:
            break
        new = 0
        for it in rows:
            iid = str(it.get("id") or it.get("itemId") or it.get("goodsId") or "")
            key = iid or json.dumps(it, sort_keys=True)[:80]
            if key in seen:
                continue
            seen.add(key)
            all_items.append(it)
            new += 1
        print("  page %-3d 拿到 %3d 条（新增 %3d，累计 %d）" % (page, len(rows), new, len(all_items)))
        if new == 0:
            break
        if total and len(all_items) >= int(total):
            break
        page += 1
        if page > 500:
            break
        time.sleep(0.15)

    out = os.path.join(OUT_DIR, "items_raw.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_items, f, ensure_ascii=False, indent=1)
    print()
    print("已保存 %d 条 -> %s" % (len(all_items), out))
    if all_items:
        print("字段样例:", list(all_items[0].keys()))
        print("首条:", json.dumps(all_items[0], ensure_ascii=False)[:400])
    return all_items


def main():
    if "--probe" in sys.argv or not sys.argv[1:]:
        host = probe()
        if not host:
            print("两个域名都没通")
            return 1
        print("可用域名:", host)
        return 0
    if "--all" in sys.argv:
        host = pick_host()
        if not host:
            print("拿不到可用域名（签名失败？）")
            return 1
        print("使用域名:", host)
        fetch_all(host)
        return 0
    print("用法: --probe | --all")
    return 2


if __name__ == "__main__":
    sys.exit(main())
