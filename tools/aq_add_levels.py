# -*- coding: utf-8 -*-
"""给 recipes.json 补上物品等级（弹药穿透等级 / 装备防护等级 / 背包=0）

数据来源：assets\\itemdb\\items_raw.json 的 `level` 字段
    - 弹药：1~6 级（穿甲等级，6 最高）
    - 装备：1~6 级（防护等级），背包/杂物为 0
    - 查不到的物品：level = None（界面归入「未分类」）

用法：python tools\\aq_add_levels.py
"""
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "itemdb", "items_raw.json")
OUT = os.path.join(ROOT, "assets", "craft", "recipes.json")

# ★ 用户实测补充（2026-12-03）：这三发弹在 items_raw.json 快照里查无此名
#   （龙息弹 / APWC 完全没有条目，7.62×25 只有 Pst/AKBS/PT，没有 PS），
#   靠名字匹配永远补不上 → 显式指定穿甲等级。
#   用 formula_id 做键，比名字稳定（改名不影响）。
LEVEL_OVERRIDE = {
    46: 2,   # 12×70毫米 龙息弹      → 2 级
    3:  3,   # 7.62×25毫米 PS子弹    → 3 级
    47: 4,   # .45口径 APWC子弹      → 4 级
}


def main():
    raw = json.load(io.open(RAW, encoding="utf-8"))
    name2 = {}
    for it in raw:
        n = it.get("name")
        if n and n not in name2:
            name2[n] = it

    d = json.load(io.open(OUT, encoding="utf-8"))
    recs = d.get("recipes") or []
    hit, miss = 0, []
    over = []
    for r in recs:
        nm = r.get("Name")
        it = name2.get(nm)
        if it is not None:
            lv = it.get("level")
            # level=0 表示该物品没有等级（背包之类）
            r["level"] = lv if isinstance(lv, int) else None
            r["rarity"] = it.get("rarity")
            hit += 1
        else:
            r["level"] = None
            r["rarity"] = None
            miss.append("%s/%s" % (r.get("type"), nm))
        # 显式覆盖优先级最高（实测值 > 物品库快照）
        fid = r.get("formula_id")
        if fid in LEVEL_OVERRIDE:
            r["level"] = LEVEL_OVERRIDE[fid]
            over.append("%s → %d 级" % (nm, r["level"]))
            if "%s/%s" % (r.get("type"), nm) in miss:
                miss.remove("%s/%s" % (r.get("type"), nm))

    d["meta"] = d.get("meta") or {}
    d["meta"]["level_source"] = "items_raw.json:level"
    d["meta"]["level_override"] = {str(k): v for k, v in LEVEL_OVERRIDE.items()}
    io.open(OUT, "w", encoding="utf-8").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("已补等级：%d / %d" % (hit, len(recs)))
    if over:
        print("实测覆盖：%d 个" % len(over))
        for o in over:
            print("   ", o)
    if miss:
        print("查不到等级（归入未分类）：%d 个" % len(miss))
        for m in miss:
            print("   ", m)

    # 打印分组结果
    import collections
    by = collections.defaultdict(list)
    for r in recs:
        by[(r.get("type"), r.get("level"))].append(r.get("ShortName") or r.get("Name"))
    print()
    for (t, lv) in sorted(by, key=lambda x: (x[0], -(x[1] if x[1] is not None else -1))):
        tag = ("%d 级" % lv) if lv else ("无等级" if lv == 0 else "未分类")
        print("  %-6s %-6s %s" % (t, tag, " / ".join(by[(t, lv)])))


if __name__ == "__main__":
    main()
