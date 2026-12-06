# -*- coding: utf-8 -*-
"""统一配方图尺寸：裁掉透明边 → 等比缩到统一画布 → 居中

问题：原始配方图尺寸差异很大
    弹药  78×92 ~ 111×98（宽约 100）
    装备  56×92 ~ 87×103
    药品  66×100 ~ 69×96   ← 很窄
    战术道具 63×94 ~ 67×103 ← 很窄
tkinter 里按 `subsample(round(w/46))` 缩放，宽度 <92 的图算出来 f=1（不缩），
于是药品/战术道具显示成 66px 宽，而弹药只有 50px → 视觉上药品「模型更大」。

修法：统一裁掉透明边后等比放进 104×104 画布（居中，透明背景）。
    显示时一律 subsample(2) = 52px，所有品类大小完全一致。

用法：python tools\\aq_norm_imgs.py
"""
import glob
import io
import os
import shutil

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "craft", "img")
DST1 = SRC                                        # 覆盖原目录（HTML 版共用）
DST2 = os.path.join(ROOT, "app", "craft_data", "img")   # 打包用

TARGET = 104      # 画布边长（显示时 subsample(2) → 52px）
PAD = 2           # 画布内留白，避免贴边


def norm(src_path, dst_path):
    im = Image.open(src_path).convert("RGBA")
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)          # ★ 先裁透明边，保证内容占比一致
    box = TARGET - PAD * 2
    im.thumbnail((box, box), Image.LANCZOS)
    canvas = Image.new("RGBA", (TARGET, TARGET), (0, 0, 0, 0))
    canvas.paste(im, ((TARGET - im.width) // 2, (TARGET - im.height) // 2), im)
    canvas.save(dst_path, "PNG", optimize=True)


def main():
    files = sorted(glob.glob(os.path.join(SRC, "img_*.png")))
    if not files:
        print("没找到 img_*.png")
        return
    os.makedirs(DST2, exist_ok=True)
    total = 0
    for p in files:
        norm(p, p)                                   # 原地规范化
        dst = os.path.join(DST2, os.path.basename(p))
        shutil.copy2(p, dst)
        total += os.path.getsize(dst)
    print("已统一 %d 张 → %dx%d 画布，共 %.0f KB" % (len(files), TARGET, TARGET, total / 1024.0))

    # 复核：随机抽 4 张量 bbox
    print()
    print("复核（应全部撑满画布、内容占比接近）：")
    for p in (files[0], files[len(files) // 3], files[len(files) * 2 // 3], files[-1]):
        im = Image.open(p).convert("RGBA")
        bb = im.getbbox()
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        print("  %-28s %s  内容 %dx%d 占比 %.0f%%"
              % (os.path.basename(p), "%dx%d" % im.size, bw, bh,
                 100.0 * max(bw, bh) / TARGET))


if __name__ == "__main__":
    main()
