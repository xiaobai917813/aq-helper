# 用 pHash（DCT 感知哈希）重新匹配物品名 —— 比 dHash 准
import io, json, math, os, sys, urllib.request

BASE = r"E:\deepseek6"
ITEM_DIR = os.path.join(BASE, "assets", "items")
CACHE_DIR = os.path.join(BASE, "assets", "_cdn_cache")
MAP_FILE = os.path.join(BASE, "assets", "item_names.json")
STATION = "https://game.gtimg.cn/images/aqwx/a20250116station_img/%s/%d/default.png"
N = 32   # 缩放到 32x32 做 DCT


def _dct_matrix(n):
    m = [[0.0] * n for _ in range(n)]
    for k in range(n):
        c = math.sqrt(1.0 / n) if k == 0 else math.sqrt(2.0 / n)
        for i in range(n):
            m[k][i] = c * math.cos(math.pi * (2 * i + 1) * k / (2.0 * n))
    return m


_DCT = _dct_matrix(N)


def _dct2(mat):
    """二维 DCT（先行后列）"""
    tmp = [[sum(_DCT[k][i] * mat[i][j] for i in range(N)) for j in range(N)] for k in range(N)]
    out = [[sum(_DCT[l][j] * tmp[k][j] for j in range(N)) for l in range(N)] for k in range(N)]
    return out


def phash(img):
    """返回 64 位列表（低频 8x8 与中位数比较）"""
    im = img.convert("L").resize((N, N), 1)
    px = list(im.getdata())
    mat = [[px[r * N + c] for c in range(N)] for r in range(N)]
    d = _dct2(mat)
    low = []
    for r in range(8):
        for c in range(8):
            low.append(d[r][c])
    med = sorted(low)[len(low) // 2]
    return [1 if v > med else 0 for v in low]


def ham(a, b):
    return sum(x ^ y for x, y in zip(a, b))


def flat_hash(img):
    from PIL import Image
    im = img.convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return phash(bg.convert("RGB"))


def load_local():
    from PIL import Image
    out = []
    for cat in os.listdir(ITEM_DIR):
        d = os.path.join(ITEM_DIR, cat)
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.lower().endswith(".png"):
                continue
            try:
                im = Image.open(os.path.join(d, fn))
                out.append((fn[:-4], cat, flat_hash(im)))
            except Exception:
                continue
    return out


def fetch(oid):
    for kind in ("dick_prop", "dick_sundries"):
        p = os.path.join(CACHE_DIR, "%s_%s.png" % (kind, oid))
        if os.path.exists(p) and os.path.getsize(p) > 0:
            return p
    for kind in ("dick_prop", "dick_sundries"):
        try:
            req = urllib.request.Request(STATION % (kind, oid), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read()
            p = os.path.join(CACHE_DIR, "%s_%s.png" % (kind, oid))
            open(p, "wb").write(data)
            return p
        except Exception:
            continue
    return None


def main():
    from PIL import Image
    local = load_local()
    print("本地库 %d 张" % len(local))
    old = {}
    if os.path.exists(MAP_FILE):
        try:
            old = json.load(open(MAP_FILE, encoding="utf-8"))
        except Exception:
            old = {}
    ids = list(old.keys())
    print("待重算 %d 个 ID" % len(ids))
    mapping = {}
    ok = 0
    for key in ids:
        p = fetch(int(key))
        if not p:
            continue
        try:
            h = flat_hash(Image.open(p))
        except Exception:
            continue
        scored = sorted(((ham(h, lh), name, cat) for name, cat, lh in local), key=lambda x: x[0])
        best = scored[0]
        # 第二名差距（越大越可信）
        margin = (scored[1][0] - best[0]) if len(scored) > 1 else 99
        if best[0] <= 8:
            mapping[key] = {"name": best[1], "cat": best[2], "dist": best[0], "margin": margin}
            ok += 1
        else:
            mapping[key] = {"name": "", "cat": "", "dist": best[0], "margin": margin,
                            "guess": {"name": best[1], "cat": best[2]}}
    json.dump(mapping, open(MAP_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("pHash 重算：确定 %d / %d" % (ok, len(mapping)))
    for k, v in mapping.items():
        nm = v.get("name") or ("?" + (v.get("guess") or {}).get("name", ""))
        print("  %-12s %-24s dist=%-3s margin=%s" % (k, nm, v.get("dist"), v.get("margin")))


if __name__ == "__main__":
    main()
