# -*- coding: utf-8 -*-
"""用感知哈希（pHash）把「商店数字 ID」和「图鉴站图片（按名字）」对上。

思路：同一件物品，图鉴站的图与腾讯官方 CDN 的图是同一张（可能尺寸不同），
     缩到 16x16 灰度后比较 256 位签名，汉明距离小的就是同一件。

产物：
  assets\\itemdb\\id_name_map.json     {数字ID: {name, dist, file}}
  assets\\itemdb\\image_phash.json     {物品名: phash}

用法：
  python aq_build_map.py --build        重建图鉴站 pHash 库
  python aq_build_map.py --match        对商店里出现过的数字 ID 做匹配
  python aq_build_map.py --match 401030204 104030001   指定 ID 匹配
"""
import hashlib
import io
import json
import os
import sys
import urllib.request

from PIL import Image

BASE = r"E:\deepseek6"
IMGDIR = os.path.join(BASE, "assets", "item_images")
DBDIR = os.path.join(BASE, "assets", "itemdb")
PHASH_FILE = os.path.join(DBDIR, "image_phash.json")
MAP_FILE = os.path.join(DBDIR, "id_name_map.json")
SHOP = os.path.join(DBDIR, "shop_raw.json")
OFFICIAL_CACHE = os.path.join(BASE, "assets", "_cdn_cache")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0")
OFFICIAL_TPL = ("https://game.gtimg.cn/images/aqwx/a20250116station_img/%s/%s/default.png")
SUBS = ("dick_prop", "dick_sundries")


def phash(img, size=16):
    """感知哈希：灰度 -> size×size -> 与均值比较 -> 0/1 串"""
    g = img.convert("L").resize((size, size), Image.LANCZOS)
    px = list(g.getdata())
    avg = sum(px) / float(len(px))
    return "".join("1" if p > avg else "0" for p in px)


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def build():
    """给 item_images 下所有 png 建 pHash"""
    os.makedirs(DBDIR, exist_ok=True)
    old = {}
    if os.path.exists(PHASH_FILE):
        try:
            old = json.load(open(PHASH_FILE, encoding="utf-8"))
        except Exception:
            old = {}
    files = [f for f in os.listdir(IMGDIR) if f.lower().endswith(".png")]
    print("图片数: %d（已有 hash %d）" % (len(files), len(old)))
    out = dict(old)
    n = 0
    for i, fn in enumerate(files):
        name = fn[:-4]
        if name in out:
            continue
        try:
            with Image.open(os.path.join(IMGDIR, fn)) as im:
                out[name] = phash(im)
            n += 1
        except Exception as e:
            print("  跳过 %s: %r" % (fn, e))
        if (i + 1) % 200 == 0:
            print("  进度 %d/%d，新增 %d" % (i + 1, len(files), n))
    with open(PHASH_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("已保存 %d 条 -> %s" % (len(out), PHASH_FILE))


def get_official(nid):
    """取官方图片字节，带本地缓存"""
    os.makedirs(OFFICIAL_CACHE, exist_ok=True)
    cache = os.path.join(OFFICIAL_CACHE, "official_%s.png" % nid)
    if os.path.exists(cache) and os.path.getsize(cache) > 100:
        return open(cache, "rb").read()
    for sub in SUBS:
        url = OFFICIAL_TPL % (sub, nid)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
            if len(data) > 100:
                with open(cache, "wb") as f:
                    f.write(data)
                return data
        except Exception:
            continue
    return None


def match(ids=None):
    if not os.path.exists(PHASH_FILE):
        print("先跑 --build")
        return
    lib = json.load(open(PHASH_FILE, encoding="utf-8"))
    print("pHash 库: %d 条" % len(lib))

    if not ids:
        # 从商店历史里收集所有出现过的数字 ID
        ids = []
        if os.path.exists(SHOP):
            shop = json.load(open(SHOP, encoding="utf-8"))
            for t in shop.get("trades", []):
                si = t.get("sell_item") or {}
                if si.get("sell_item_id"):
                    ids.append(int(si["sell_item_id"]))
                for ex in (t.get("exchange_items") or []):
                    if ex.get("exchange_item_id"):
                        ids.append(int(ex["exchange_item_id"]))
        ids = sorted(set(ids))

    old = {}
    if os.path.exists(MAP_FILE):
        try:
            old = json.load(open(MAP_FILE, encoding="utf-8"))
        except Exception:
            old = {}

    print("待匹配 %d 个数字 ID" % len(ids))
    hit = 0
    for nid in ids:
        data = get_official(nid)
        if not data:
            print("  %s  取图失败" % nid)
            continue
        try:
            with Image.open(io.BytesIO(data)) as im:
                ph = phash(im)
                size = im.size
        except Exception as e:
            print("  %s  读图失败 %r" % (nid, e))
            continue
        best = None
        for name, lib_ph in lib.items():
            d = hamming(ph, lib_ph)
            if best is None or d < best[1]:
                best = (name, d)
        if best:
            name, d = best
            flag = "★" if d <= 40 else ("?" if d <= 70 else "×")
            print("  %s  %s  dist=%-3d  %s" % (nid, flag, d, name))
            if d <= 70:
                old[str(nid)] = {"name": name, "dist": d, "size": list(size)}
                hit += 1
    with open(MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, indent=1)
    print()
    print("匹配成功 %d / %d -> %s" % (hit, len(ids), MAP_FILE))


def main():
    if "--build" in sys.argv:
        build()
    elif "--match" in sys.argv:
        idx = sys.argv.index("--match")
        extra = [int(x) for x in sys.argv[idx + 1:] if x.isdigit()]
        match(extra or None)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
