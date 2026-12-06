# -*- coding: utf-8 -*-
"""把 icons_raw 里的物品方块图逐张抠成透明底，压到 96px，存 icons_cut"""
import json
import os
import subprocess
import urllib.request

from PIL import Image

RAW = r"E:\deepseek6\assets\craft\icons_raw"
CUT = r"E:\deepseek6\assets\craft\icons_cut"
MAXPX = 96


def cut(path):
    r = subprocess.run(
        ["mediakit-cli", "image", "remove-image-background",
         "--image-url", path, "--scene", "product",
         "--need-crop-background=true"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = (r.stdout or "").strip()
    i = out.find("{")
    if i < 0:
        return None, "无 JSON 输出: " + (out or r.stderr or "")[:200]
    try:
        j = json.loads(out[i:])
    except Exception as e:
        return None, "解析失败 %r" % (e,)
    if not j.get("success") or not j.get("image_url"):
        return None, "接口失败: %s" % json.dumps(j, ensure_ascii=False)[:200]
    return j["image_url"], "ok %sx%s" % (j.get("image_width"), j.get("image_height"))


def main():
    os.makedirs(CUT, exist_ok=True)
    files = sorted(f for f in os.listdir(RAW) if f.endswith(".png"))
    print("共 %d 张" % len(files))
    for f in files:
        src = os.path.join(RAW, f)
        url, msg = cut(src)
        if not url:
            print("  ✗ %-24s %s" % (f, msg))
            continue
        tmp = os.path.join(CUT, "_dl_" + f)
        try:
            urllib.request.urlretrieve(url, tmp)
        except Exception as e:
            print("  ✗ %-24s 下载失败 %r" % (f, e))
            continue
        im = Image.open(tmp).convert("RGBA")
        im.thumbnail((MAXPX, MAXPX), Image.LANCZOS)
        dst = os.path.join(CUT, f)
        im.save(dst, "PNG", optimize=True)
        os.remove(tmp)
        print("  ✓ %-24s %s → %dx%d" % (f, msg, im.width, im.height))


if __name__ == "__main__":
    main()
