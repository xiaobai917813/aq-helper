# -*- coding: utf-8 -*-
"""把 craft 图标统一压到 ≤96px（LANCZOS），修「补进来的大图在 16px 槽里缩不下去」

背景：
  assets\\item_images 里的原图 256~1145px，直接拷进 craft\\icons 后，
  主程序的 _fit_img 只能整数 zoom/subsample（sd 上限 8），512px 图最好只能缩到 64px，
  插到说明行里会变成一个 64px 的大方块把文字盖住。
  这里统一预缩到 96px（16px 用 sd=6、18px 用 sd=5 都能精确到位），
  顺便把目录从 3.5MB 压到 1MB 左右，打包体积也小。

用法：
  python aq_norm_craft_icons.py           只报告
  python aq_norm_craft_icons.py --apply   真正改写（原图备份到 icons_bak_big/）
"""
import json
import os
import shutil
import sys

ROOT = r"E:\deepseek6"
ICONS = os.path.join(ROOT, "assets", "craft", "icons")
CRAFT_DATA = os.path.join(ROOT, "app", "craft_data", "icons")
BAK = os.path.join(ROOT, "assets", "craft", "icons_bak_big")
TARGET = 96

from PIL import Image


def shrink(path):
    im = Image.open(path)
    if im.mode not in ("RGBA", "LA"):
        im = im.convert("RGBA")
    w, h = im.size
    if max(w, h) <= TARGET:
        return None
    k = TARGET / float(max(w, h))
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    out = im.resize((nw, nh), Image.LANCZOS)
    out.save(path, "PNG", optimize=True)
    return (w, h), (nw, nh), os.path.getsize(path)


def main():
    apply = "--apply" in sys.argv
    files = sorted(f for f in os.listdir(ICONS) if f.lower().endswith(".png"))
    todo = []
    for f in files:
        p = os.path.join(ICONS, f)
        try:
            im = Image.open(p)
            if max(im.size) > TARGET:
                todo.append((f, im.size))
        except Exception as e:
            print("  坏图 %s: %r" % (f, e))
    print("图标共 %d 张，需要压缩 %d 张" % (len(files), len(todo)))
    for f, sz in todo[:10]:
        print("   %-28s %s" % (f, sz))
    if len(todo) > 10:
        print("   …")
    if not apply:
        print("（只报告，加 --apply 执行）")
        return 0

    os.makedirs(BAK, exist_ok=True)
    done = 0
    for f, _sz in todo:
        p = os.path.join(ICONS, f)
        bak = os.path.join(BAK, f)
        if not os.path.exists(bak):
            shutil.copy2(p, bak)
        r = shrink(p)
        if r:
            done += 1
            if done <= 5:
                print("   %-28s %s -> %s" % (f, r[0], r[1]))
    # 内容有变的同步到打包副本
    for f in files:
        src = os.path.join(ICONS, f)
        dst = os.path.join(CRAFT_DATA, f)
        if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src):
            continue
        if any(f == t[0] for t in todo):
            shutil.copy2(src, dst)
    total = sum(os.path.getsize(os.path.join(ICONS, f)) for f in files)
    print("\n已压缩 %d 张，目录现在 %.1f MB" % (done, total / 1048576.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
