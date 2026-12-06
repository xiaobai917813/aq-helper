# -*- coding: utf-8 -*-
"""aqtwwx 全量物品图下载（纯 HTTP，UUID 直拼 URL）

核心：图片地址 = https://aqtwwx.top/images/items/<物品UUID去掉横线>.png
      （已实测 5/5 命中，不需要浏览器）

产物：
  assets\\item_images\\<大类中文>\\<物品名>.png
  assets\\item_images\\index.json     {名称: {id, cat, sub, url, file, level, rarity}}
  assets\\item_images\\manifest.csv   全量表（Excel 可开）

用法：
  python aq_dl_uuid.py            下载全部（跳过已存在）
  python aq_dl_uuid.py --limit 20 只下 20 个
"""
import csv
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import urllib.request

HOST = "https://aqtwwx.top"
RAW = r"E:\deepseek6\assets\itemdb\items_raw.json"
ROOT = r"E:\deepseek6\assets\item_images"
IDX = os.path.join(ROOT, "index.json")
CSV = os.path.join(ROOT, "manifest.csv")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0")
REF = HOST + "/item-list?category=all"

# 大类中文（从样例物品名可确定）
CAT_CN = {
    "W": "武器",
    "A": "配件",
    "B": "弹药",
    "E": "装备",
    "C": "藏品",
    "K": "钥匙",
    "F": "食品",
    "M": "医疗",
}

lock = threading.Lock()


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:90] or "unnamed"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": REF})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read()
    except Exception:
        return None


def main():
    limit = None
    for i, a in enumerate(sys.argv):
        if a == "--limit" and i + 1 < len(sys.argv):
            limit = int(sys.argv[i + 1])

    items = json.load(open(RAW, encoding="utf-8"))
    if limit:
        items = items[:limit]
    total = len(items)

    os.makedirs(ROOT, exist_ok=True)
    index = {}
    if os.path.exists(IDX):
        try:
            index = json.load(open(IDX, encoding="utf-8"))
        except Exception:
            pass

    done = [0]
    ok = [0]
    skip = [0]
    fail = [0]

    def work(it):
        name = (it.get("name") or "").strip()
        uid = (it.get("id") or "").replace("-", "")
        if not name or not uid:
            with lock:
                fail[0] += 1
                done[0] += 1
            return
        cat = CAT_CN.get(it.get("categoryId"), it.get("categoryId") or "未分类")
        ddir = os.path.join(ROOT, safe_name(cat))
        path = os.path.join(ddir, safe_name(name) + ".png")

        with lock:
            if os.path.exists(path):
                skip[0] += 1
                done[0] += 1
                index[name] = {"id": it.get("id"), "cat": cat,
                               "sub": it.get("subCategoryId"), "level": it.get("level"),
                               "rarity": it.get("rarity"),
                               "url": "%s/images/items/%s.png" % (HOST, uid),
                               "file": path}
                return

        url = "%s/images/items/%s.png" % (HOST, uid)
        blob = fetch(url)
        if not blob or len(blob) < 100:
            with lock:
                fail[0] += 1
                done[0] += 1
            return
        os.makedirs(ddir, exist_ok=True)
        with open(path, "wb") as f:
            f.write(blob)
        with lock:
            ok[0] += 1
            done[0] += 1
            index[name] = {"id": it.get("id"), "cat": cat,
                           "sub": it.get("subCategoryId"), "level": it.get("level"),
                           "rarity": it.get("rarity"), "url": url, "file": path}
            if done[0] % 25 == 0 or done[0] == total:
                pct = done[0] * 100.0 / total
                bar = "#" * int(pct / 4) + "." * (25 - int(pct / 4))
                print("  [%s] %d/%d %.1f%%  ✅%d ⏭%d ✗%d"
                      % (bar, done[0], total, pct, ok[0], skip[0], fail[0]), flush=True)
                with open(IDX, "w", encoding="utf-8") as f:
                    json.dump(index, f, ensure_ascii=False, indent=1)

    print("开始下载 %d 个物品图（8 线程）…" % total, flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(work, items))

    with open(IDX, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)

    with open(CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["物品名", "大类", "子类ID", "等级", "稀有度", "UUID", "图片URL", "本地文件"])
        for name, v in sorted(index.items()):
            w.writerow([name, v.get("cat"), v.get("sub"), v.get("level"),
                        v.get("rarity"), v.get("id"), v.get("url"), v.get("file")])

    print()
    print("完成：新增 %d  跳过 %d  失败 %d  索引 %d" % (ok[0], skip[0], fail[0], len(index)))
    print("目录：%s" % ROOT)
    print("清单：%s" % CSV)


if __name__ == "__main__":
    main()
