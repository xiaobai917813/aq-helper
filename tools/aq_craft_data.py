# -*- coding: utf-8 -*-
"""制造台配方 / 研究成果 数据抓取与查询

数据源（纯静态，不需要登录、不需要抓包、不需要 Cookie）：
    https://aqtwwx.qq.com/cp/a20260909ca/index.html   ← 小程序「图鉴」里的制造台页面
    https://aqtwwx.qq.com/cp/a20260909ca/js/data.js   ← 全部数据就在这个文件里（557 KB）
       内容形如：var RecipeData = [ {affix_id, formula_id, Name, ShortName, type, affixList:[...]}, ... ]

用法：
    python tools\\aq_craft_data.py --update        从线上重新下载并解析（推荐，源站更新后跑一次）
    python tools\\aq_craft_data.py --list          列出全部配方（名称 / 类型 / 研究成果数）
    python tools\\aq_craft_data.py --type 装备     只看某一类
    python tools\\aq_craft_data.py IND70           查某个配方的完整研究成果（模糊匹配名称）
    python tools\\aq_craft_data.py --stats         数据统计
    python tools\\aq_craft_data.py --json          输出完整 JSON（给程序读）
"""
import io
import json
import os
import re
import sys
import urllib.request

BASE = "https://aqtwwx.qq.com/cp/a20260909ca"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "craft")
RAW = os.path.join(OUT_DIR, "recipes_raw.js")
JSON_PATH = os.path.join(OUT_DIR, "recipes.json")


def fetch(url, referer=None):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": referer or (BASE + "/index.html"),
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse_js(text):
    """从 `var RecipeData = [...]` 里抠出 JSON 数组（JS 允许尾逗号，先清掉）"""
    i = text.find("[")
    if i < 0:
        raise ValueError("没找到数组起始")
    depth, end = 0, -1
    in_str, esc = False, False
    for k in range(i, len(text)):
        c = text[k]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                end = k
                break
    if end < 0:
        raise ValueError("数组没有闭合")
    body = text[i:end + 1]
    body = re.sub(r",(\s*[\]\}])", r"\1", body)   # 去尾逗号
    return json.loads(body)


def update():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("下载 data.js ...")
    raw = fetch(BASE + "/js/data.js")
    io.open(RAW, "wb").write(raw)
    print("  已存 %s（%.1f KB）" % (RAW, len(raw) / 1024.0))
    text = raw.decode("utf-8", "replace")
    data = parse_js(text)
    meta = {
        "source": BASE + "/js/data.js",
        "page": BASE + "/index.html",
        "count": len(data),
    }
    io.open(JSON_PATH, "w", encoding="utf-8").write(
        json.dumps({"meta": meta, "recipes": data}, ensure_ascii=False, indent=1))
    print("  解析 %d 个配方 → %s" % (len(data), JSON_PATH))
    return data


def load():
    if not os.path.exists(JSON_PATH):
        return update()
    d = json.load(io.open(JSON_PATH, encoding="utf-8"))
    return d.get("recipes") or []


def fmt_affix(a, indent=2):
    """格式化一条研究成果（含子条目）"""
    pad = " " * indent
    q = a.get("qualitys") or []
    stars = "".join("●" for _ in q) or "-"
    lines = ["%s[%s] %s" % (pad, stars, a.get("note") or a.get("affix_id"))]
    if a.get("effect_name"):
        lines.append("%s    效果：%s" % (pad, a["effect_name"]))
    if a.get("score") is not None:
        lines.append("%s    参考研究分：%s（品质 %s）" % (pad, a["score"], a.get("quality")))
    if a.get("effect_text"):
        lines.append("%s    说明：%s" % (pad, a["effect_text"]))
    for c in (a.get("childrens") or []):
        lines.extend(fmt_affix(c, indent + 4))
    return lines


def show(recs, keyword):
    kw = keyword.lower()
    hit = [r for r in recs if kw in (r.get("Name") or "").lower()
           or kw in (r.get("ShortName") or "").lower()]
    if not hit:
        # 配方名没匹配上 → 退一步按「研究成果名」搜（比如搜「饱和投入」能列出所有带它的配方）
        hit = [r for r in recs
               if kw in json.dumps(r.get("affixList") or [], ensure_ascii=False).lower()]
    if not hit:
        print("没找到匹配「%s」的配方" % keyword)
        return 1
    for r in hit:
        print("=" * 60)
        print("%s  （%s，formula_id=%s）" % (r.get("Name"), r.get("type"), r.get("formula_id")))
        al = r.get("affixList") or []
        print("  可获得研究成果 %d 种：" % len(al))
        for a in al:
            print("\n".join(fmt_affix(a)))
    return 0


def main():
    args = sys.argv[1:]
    if not args or "--help" in args:
        print(__doc__)
        return 0
    if "--update" in args:
        update()
        return 0
    recs = load()
    if "--json" in args:
        print(json.dumps(recs, ensure_ascii=False))
        return 0
    if "--stats" in args:
        import collections
        t = collections.Counter(r.get("type") for r in recs)
        affix = sum(len(r.get("affixList") or []) for r in recs)
        print("配方 %d 个，研究成果 %d 条" % (len(recs), affix))
        for k, v in t.most_common():
            print("  %-8s %d" % (k, v))
        return 0
    if "--type" in args:
        i = args.index("--type")
        want = args[i + 1] if len(args) > i + 1 else ""
        recs = [r for r in recs if want in (r.get("type") or "")]
    if "--list" in args or "--type" in args:
        for r in sorted(recs, key=lambda x: (x.get("type") or "", x.get("Name") or "")):
            print("  %-6s %-18s 研究成果 %d 种"
                  % (r.get("type"), r.get("Name"), len(r.get("affixList") or [])))
        print("共 %d 个" % len(recs))
        return 0
    # 剩下的当关键词
    kw = " ".join(a for a in args if not a.startswith("--"))
    if kw:
        return show(recs, kw)
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
