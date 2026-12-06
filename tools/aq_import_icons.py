# -*- coding: utf-8 -*-
"""把手工补的物资图标一键并入科技树

用法：
  1. 把图丢进 assets\\craft\\icons_new\\，文件名 = 物资名（.png，透明底最好 96~512px 都行）
  2. python aq_import_icons.py            看匹配报告
     python aq_import_icons.py --apply    真正导入

规则：
  · 文件名去扩展名后与「说明文本里出现的物资名」做归一化比对（空格/斜杠/全半角括号不计）
  · 名字带「（改）」的变体如果没有独立图，会退而用不带（改）的那张
  · 导入时统一压到 ≤96px（主程序 _fit_img 只能整数缩放，大图在 16px 槽里缩不下去）
  · 同时写 assets\\craft\\icons 与 app\\craft_data\\icons（打包副本），两份 icon_map 保持一致
"""
import json
import os
import re
import shutil
import sys

ROOT = r"E:\deepseek6"
CRAFT = os.path.join(ROOT, "assets", "craft")
ICONS = os.path.join(CRAFT, "icons")
NEW = os.path.join(CRAFT, "icons_new")
CRAFT_DATA = os.path.join(ROOT, "app", "craft_data")
SPEC = os.path.join(ROOT, "app", "暗区小助手.spec")
MAXPX = 96

RE_ITEM = re.compile(r"(?:减少消耗|额外获得|额外消耗|额外产出)\s*([^，,。]+?)\s*[×x]\s*(\d+)\s*(?=[，,。；;\n]|$)")


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:80] or "unnamed"


def norm(s):
    s = (s or "").replace("（", "(").replace("）", ")")
    s = re.sub(r"\s+", "", s)
    return s.replace("/", "_").replace("\\", "_")


def all_names():
    """说明文本 + 配方产物名，全部可能出现在卡片里的名字"""
    names = set()
    d = json.load(open(os.path.join(CRAFT, "recipes.json"), encoding="utf-8"))
    for r in d["recipes"]:
        if r.get("Name"):
            names.add(r["Name"])
        for a in r.get("affixList") or []:
            for node in [a] + list(a.get("childrens") or []):
                for m in RE_ITEM.finditer(node.get("effect_text") or ""):
                    names.add(m.group(1).strip())
    return names


def main():
    apply = "--apply" in sys.argv
    if not os.path.isdir(NEW):
        os.makedirs(NEW, exist_ok=True)
        print("已建好目录：%s" % NEW)
        print("把图放进去（文件名=物资名），再跑一次。")
        return 0

    files = [f for f in os.listdir(NEW) if f.lower().endswith(".png")]
    print("icons_new 里有 %d 张图" % len(files))
    if not files:
        print("（空目录，没有可导入的）")
        return 0

    names = all_names()
    by_norm = {}
    for n in names:
        by_norm.setdefault(norm(n), []).append(n)

    matched, unmatched = {}, []
    for f in files:
        stem = os.path.splitext(f)[0]
        hit = by_norm.get(norm(stem))
        if hit:
            for n in hit:
                matched[n] = os.path.join(NEW, f)
        else:
            # 「XX（改）」退而用「XX」的图
            base = re.sub(r"[（(]改[）)]$", "", stem)
            hit = by_norm.get(norm(base))
            if hit:
                for n in hit:
                    matched[n] = os.path.join(NEW, f)
                print("   ~ %-24s 用 %s 的图（改版共用）" % (stem, base))
            else:
                unmatched.append(f)

    print("\n可导入 %d 个物资：" % len(matched))
    for n, p in sorted(matched.items()):
        print("   %-26s <- %s" % (n, os.path.basename(p)))
    if unmatched:
        print("\n对不上名字的 %d 张（文件名要和说明里的物资名一致）：" % len(unmatched))
        for f in unmatched:
            print("   " + f)

    if not apply:
        print("\n（只报告，加 --apply 导入）")
        return 0

    try:
        from PIL import Image
    except Exception:
        Image = None

    imap = json.load(open(os.path.join(ICONS, "icon_map.json"), encoding="utf-8"))
    n = 0
    for nm, src in matched.items():
        fn = safe_name(nm) + ".png"
        for base in (ICONS, os.path.join(CRAFT_DATA, "icons")):
            os.makedirs(base, exist_ok=True)
            dst = os.path.join(base, fn)
            shutil.copy2(src, dst)
            if Image is not None:
                try:
                    im = Image.open(dst)
                    if im.mode not in ("RGBA", "LA"):
                        im = im.convert("RGBA")
                    if max(im.size) > MAXPX:
                        im.thumbnail((MAXPX, MAXPX), Image.LANCZOS)
                        im.save(dst, "PNG", optimize=True)
                except Exception as e:
                    print("   ⚠ 压缩失败 %s: %r" % (fn, e))
            n += 1
        imap[nm] = fn
    # 「XX（改）」没有自己的图时，直接复用 XX 的图（同一件东西的改版）
    for nm in sorted(names):
        if re.search(r"[（(]改[）)]$", nm) and nm not in imap:
            base = re.sub(r"[（(]改[）)]$", "", nm)
            if base in imap:
                imap[nm] = imap[base]
                print("   = %-24s 复用「%s」的图" % (nm, base))
    for base in (ICONS, os.path.join(CRAFT_DATA, "icons")):
        with open(os.path.join(base, "icon_map.json"), "w", encoding="utf-8") as f:
            json.dump(imap, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("\n已导入 %d 个物资（写了两份 icons 与 icon_map），现在共 %d 条"
          % (len(matched), len(imap)))
    print("下一步：重新打包 EXE 才会生效 —— cd app; python -m PyInstaller 暗区小助手.spec --noconfirm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
