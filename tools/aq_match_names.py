# 用感知哈希把「商店物品 ID」和「本地图片库的中文名」对应起来
# 用法：python aq_match_names.py [--rebuild]
import io, json, os, sys, urllib.request

BASE = r"E:\deepseek6"
ITEM_DIR = os.path.join(BASE, "assets", "items")
CACHE_DIR = os.path.join(BASE, "assets", "_cdn_cache")
MAP_FILE = os.path.join(BASE, "assets", "item_names.json")
STATION = "https://game.gtimg.cn/images/aqwx/a20250116station_img/%s/%d/default.png"

os.makedirs(CACHE_DIR, exist_ok=True)


def dhash(img, size=8):
    """dHash：转灰度、缩到 (size+1)x size、逐行比较相邻像素"""
    im = img.convert("L").resize((size + 1, size), 1)  # 1 = LANCZOS? PIL: use Image.LANCZOS
    px = list(im.getdata())
    bits = []
    for row in range(size):
        for col in range(size):
            a = px[row * (size + 1) + col]
            b = px[row * (size + 1) + col + 1]
            bits.append(1 if a > b else 0)
    return bits


def ham(a, b):
    return sum(x ^ y for x, y in zip(a, b))


def load_local_hashes():
    """本地图片库：{分类/文件名 → 哈希}"""
    from PIL import Image
    out = []
    for cat in os.listdir(ITEM_DIR):
        d = os.path.join(ITEM_DIR, cat)
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.lower().endswith(".png"):
                continue
            p = os.path.join(d, fn)
            try:
                im = Image.open(p)
                # 贴到白底（CDN 图是透明背景）
                bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
                im2 = im.convert("RGBA")
                bg.alpha_composite(im2)
                out.append((fn[:-4], cat, dhash(bg.convert("RGB"))))
            except Exception:
                continue
    return out


def fetch_cdn(oid, kind):
    """下载 CDN 图（缓存）。kind: dick_prop / dick_sundries"""
    path = os.path.join(CACHE_DIR, "%s_%s.png" % (kind, oid))
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    url = STATION % (kind, oid)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
        return path
    except Exception:
        return None


def cdn_hash(path):
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return dhash(bg.convert("RGB"))


def build_map(ids):
    """对一批物品 ID 猜名字，写进 item_names.json"""
    from PIL import Image
    local = load_local_hashes()
    print("本地图片库：%d 张" % len(local))
    mapping = {}
    if os.path.exists(MAP_FILE):
        try:
            mapping = json.load(open(MAP_FILE, encoding="utf-8"))
        except Exception:
            mapping = {}
    for oid, kind in ids:
        key = str(oid)
        if key in mapping and mapping[key].get("name") and not mapping[key].get("guess"):
            continue
        p = fetch_cdn(oid, kind)
        if not p:
            # 换另一个目录试
            p = fetch_cdn(oid, "dick_sundries" if kind == "dick_prop" else "dick_prop")
        if not p:
            continue
        try:
            h = cdn_hash(p)
        except Exception:
            continue
        best = None
        for name, cat, lh in local:
            dist = ham(h, lh)
            if best is None or dist < best[0]:
                best = (dist, name, cat)
        if best and best[0] <= 6:       # ← 收紧到 6：只保留高置信度，避免误导
            mapping[key] = {"name": best[1], "cat": best[2], "dist": best[0]}
        else:
            mapping[key] = {"name": "", "cat": "", "dist": best[0] if best else -1,
                            "guess": {"name": best[1], "cat": best[2]} if best else None}
    json.dump(mapping, open(MAP_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    ok = sum(1 for v in mapping.values() if v.get("name"))
    print("映射表已写 %s：%d 条（其中确定 %d 条）" % (MAP_FILE, len(mapping), ok))
    return mapping


if __name__ == "__main__":
    # 测试：当前商店 12 件的 sell + exchange
    import subprocess
    import glob as _g
    _files = sorted([f for f in _g.glob(os.path.join(BASE, "config", "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
    if not _files:
        print("没有账号配置")
        sys.exit(1)
    cfg = _files[0]
    print("用配置:", os.path.basename(cfg))
    out = subprocess.run([sys.executable, os.path.join(BASE, "tools", "aq_shop_view.py"), cfg, "--json"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    data = None
    for line in reversed((out.stdout or "").splitlines()):
        if line.strip().startswith("{"):
            data = json.loads(line)
            break
    ids = []
    for t in (data or {}).get("trades") or []:
        if t.get("sell_id"):
            ids.append((t["sell_id"], "dick_prop"))
        for e in t.get("exchange") or []:
            if e.get("id"):
                ids.append((e["id"], "dick_sundries"))
    # 去重
    seen = set()
    uniq = []
    for i, k in ids:
        if i in seen:
            continue
        seen.add(i)
        uniq.append((i, k))
    print("待匹配 %d 个物品 ID" % len(uniq))
    m = build_map(uniq)
    print()
    for oid, kind in uniq:
        v = m.get(str(oid)) or {}
        nm = v.get("name") or ("?" + str((v.get("guess") or {}).get("name") or ""))
        print("  %-14s %-12s dist=%s" % (oid, nm or "(未匹配)", v.get("dist")))
