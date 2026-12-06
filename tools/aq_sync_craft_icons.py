# -*- coding: utf-8 -*-
"""把研究成果说明里出现的物资名，全量对到本地小图标

数据源：
  研究成果文本  assets\\craft\\recipes.json
  图标映射      assets\\craft\\icons\\icon_map.json（名 -> 文件名）
  全量物品图库  assets\\item_images\\index.json（1339 条，名 -> {file,url}）

流程：
  1. 用与主程序一致的 RE_ITEM 解析全部说明文本，得到物资名集合
  2. 已在 icon_map 且有文件的直接跳过
  3. 缺的到全量图库里找：精确 -> 去空格/统一下划线斜杠 -> 前4字包含
  4. --apply 时复制图片进 assets\\craft\\icons 与 app\\craft_data\\icons，并回写 icon_map.json

用法：
  python aq_sync_craft_icons.py           只看报告
  python aq_sync_craft_icons.py --apply   真正落盘
"""
import json
import os
import re
import shutil
import sys

ROOT = r"E:\deepseek6"
CRAFT = os.path.join(ROOT, "assets", "craft")
ICONS = os.path.join(CRAFT, "icons")
CRAFT_DATA = os.path.join(ROOT, "app", "craft_data")
ITEMDB = os.path.join(ROOT, "assets", "item_images", "index.json")

RE_ITEM = re.compile(r"(?:减少消耗|额外获得|额外消耗|额外产出)\s*([^，,。]+?)\s*[×x]\s*(\d+)\s*(?=[，,。；;\n]|$)")

# 说明文本用的展示名 -> 图库基础名
# 图库的命名是「物品基础名」，说明文本带修饰词或型号，靠模糊匹配会误配
# （例：'.45口径 APWC子弹' 会撞上 '.45口径 AP子弹'、'12×70毫米 龙息弹' 会撞上 '双头弹'），
# 所以只保留人工确认过的这几条。
ALIAS = {
    "非线性节点探测器": "非线性探测器",
    "便携燃料扁气罐": "扁气罐",
    "拱形波纹钢板": "波纹钢板",
    "T-147单兵通讯装置": "单兵通讯装置",
    "7.62×25毫米PS子弹": "7.62×25毫米 Pst子弹",
}


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:80] or "unnamed"


def norm(s):
    """归一化：去空格、斜杠与下划线视为等价、全角括号转半角"""
    s = (s or "").replace("（", "(").replace("）", ")")
    s = re.sub(r"\s+", "", s)
    return s.replace("/", "_").replace("\\", "_")


def collect_names():
    d = json.load(open(os.path.join(CRAFT, "recipes.json"), encoding="utf-8"))
    names, hits = set(), []
    for r in d["recipes"]:
        # 配方产物本身也会出现在别的配方的「额外产出」里，一并补图
        if r.get("Name"):
            names.add(r["Name"])
        for a in r.get("affixList") or []:
            for node in [a] + list(a.get("childrens") or []):
                t = node.get("effect_text") or ""
                for m in RE_ITEM.finditer(t):
                    nm = m.group(1).strip()
                    names.add(nm)
                    hits.append((nm, int(m.group(2)), t))
    return sorted(names), hits


def main():
    apply = "--apply" in sys.argv
    names, hits = collect_names()
    imap = json.load(open(os.path.join(ICONS, "icon_map.json"), encoding="utf-8"))
    itemdb = json.load(open(ITEMDB, encoding="utf-8"))

    # 图库候选：norm 名 -> 文件路径
    db = {}
    for k, v in itemdb.items():
        f = v.get("file") if isinstance(v, dict) else v
        if f and os.path.exists(f):
            db.setdefault(norm(k), (k, f))

    have, fixed, missing = [], {}, []
    alias_n = {norm(k): v for k, v in ALIAS.items()}
    for nm in names:
        fn = imap.get(nm)
        if fn and os.path.exists(os.path.join(ICONS, fn)):
            have.append(nm)
            continue
        # 1) 归一化精确（空格/斜杠差异）
        cand = db.get(norm(nm))
        # 2) 人工白名单（去修饰词的基础名）
        if not cand:
            alt = alias_n.get(norm(nm))
            if alt:
                cand = db.get(norm(alt))
        if cand:
            fixed[nm] = cand[1]
        else:
            missing.append(nm)

    print("说明文本提到物资 %d 种" % len(names))
    print("  已有图标 %d" % len(have))
    print("  本次可补 %d" % len(fixed))
    print("  仍缺图 %d" % len(missing))
    if fixed:
        print("\n【可补清单】")
        for nm, f in fixed.items():
            print("   %-24s <- %s" % (nm, os.path.basename(f)))
    if missing:
        print("\n【仍缺图】")
        for nm in missing:
            print("   " + nm)

    # 校验正则：数量应等于文本里的真实个数（口径 ×28 不应再出现 28 这种离谱值）
    weird = [(nm, n, t) for nm, n, t in hits if n > 2000]
    if weird:
        print("\n⚠ 数量异常（>2000）%d 条，示例：" % len(weird))
        for nm, n, t in weird[:3]:
            print("   ", nm, n, "|", t[:60])

    if not apply:
        print("\n（只报告，未落盘；加 --apply 执行）")
        return 0

    # 落盘：复制图片 + 回写 icon_map（两份）
    copied = 0
    for nm, src in fixed.items():
        fn = safe_name(nm) + ".png"
        for base in (ICONS, os.path.join(CRAFT_DATA, "icons")):
            os.makedirs(base, exist_ok=True)
            dst = os.path.join(base, fn)
            if not os.path.exists(dst):
                shutil.copy2(src, dst)
                copied += 1
        imap[nm] = fn
    for base in (ICONS, os.path.join(CRAFT_DATA, "icons")):
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, "icon_map.json"), "w", encoding="utf-8") as f:
            json.dump(imap, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("\n已写入：新增图片文件 %d 个，icon_map 现有 %d 条" % (copied, len(imap)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
