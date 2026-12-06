# -*- coding: utf-8 -*-
"""给「（改）」版图标加右下角「改」标签

游戏里改版物品的图标就是基础图 + 右下角一个小「改」标记，这里照样做：
在 96px 图右下角贴一个橙色圆角方块写「改」，缩到 16px 后虽然字看不清，
但那个橙色点能让人一眼分辨"这是改版"。
"""
import os

from PIL import Image, ImageDraw, ImageFont

SRC = r"E:\deepseek6\assets\craft\icons_cut"
OUT = r"E:\deepseek6\assets\craft\icons_new"
BASE = ["实验型体质增强剂", "实验型强效治疗剂", "Y4O-实验型超载治疗剂"]
FONT = r"C:\Windows\Fonts\msyhbd.ttc"

BOX = 40          # 角标边长（96px 图上）
PAD = 1


def badge(im):
    im = im.convert("RGBA").copy()
    w, h = im.size
    box = min(BOX, int(min(w, h) * 0.44))
    x1, y1 = w - box - PAD, h - box - PAD
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([x1, y1, x1 + box, y1 + box], radius=max(3, box // 6),
                        fill=(196, 62, 12, 242), outline=(255, 214, 170, 235), width=2)
    try:
        f = ImageFont.truetype(FONT, int(box * 0.68))
    except Exception:
        f = ImageFont.load_default()
    t = "改"
    bb = d.textbbox((0, 0), t, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((x1 + (box - tw) / 2 - bb[0], y1 + (box - th) / 2 - bb[1]),
           t, font=f, fill=(255, 255, 255, 255))
    return Image.alpha_composite(im, lay)


def main():
    os.makedirs(OUT, exist_ok=True)
    made = []
    for b in BASE:
        p = os.path.join(SRC, b + ".png")
        if not os.path.exists(p):
            print("缺基础图:", p)
            continue
        im = Image.open(p)
        out = badge(im)
        dst = os.path.join(OUT, b + "（改）.png")
        out.save(dst, "PNG", optimize=True)
        made.append(dst)
        print("生成 %-28s %dx%d" % (os.path.basename(dst), out.width, out.height))

    # 预览：96px + 16px 两档，贴在卡片底槽色上
    if made:
        cell = 110
        sheet = Image.new("RGB", (len(made) * (cell + 8) + 8, 2 * (cell + 8) + 8), (34, 40, 48))
        for i, p in enumerate(made):
            im = Image.open(p).convert("RGBA")
            for row, sz in enumerate((96, 16)):
                tile = Image.new("RGBA", (cell, cell), (135, 148, 164, 255))
                t = im.copy()
                t.thumbnail((sz, sz), Image.LANCZOS)
                tile.paste(t, ((cell - t.width) // 2, (cell - t.height) // 2), t)
                sheet.paste(tile.convert("RGB"), (8 + i * (cell + 8), 8 + row * (cell + 8)))
        sheet.save(r"E:\deepseek6\assets\craft\_badge_sheet.png")
        print("预览: _badge_sheet.png")


if __name__ == "__main__":
    main()
