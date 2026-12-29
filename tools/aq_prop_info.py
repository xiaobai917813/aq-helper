# -*- coding: utf-8 -*-
r"""物品资料查询（数字ID → 中文名/描述/图标）

数据源（小程序自己的静态资源，无需登录）：
  出售物：https://aqtwwx.qq.com/act/ca_station_manage_json/dick_prop/<ID>.json
          字段 sPropName / sPropShortName / sWeight / defaultImg
  兑换物：https://aqtwwx.qq.com/act/ca_station_manage_json/dick_sundries/<ID>.json
          字段 sSundriesName / sCommonTitle / defaultImg
  两者都是 JSONP 壳 getDetail({...})，需剥壳。

统一后缓存为 {name, short, desc, weight, icon, kind, id} 到 assets\itemdb\prop\<ID>.json

用法：
  python aq_prop_info.py 401030204 201060327
  python aq_prop_info.py --shop             拉当前商店全部 ID
  python aq_prop_info.py --rebuild          从缓存重建 id_name_map.json
"""
import glob
import json
import os
import sys
import time
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(_HERE)
if not os.path.isdir(os.path.join(BASE, "assets")) and os.path.isdir(os.path.join(BASE, "..", "assets")):
    BASE = os.path.abspath(os.path.join(BASE, ".."))
CACHE = os.path.join(BASE, "assets", "itemdb", "prop")
IDMAP = os.path.join(BASE, "assets", "itemdb", "id_name_map.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0")
REF = "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html"
DIRS = [
    ("dick_prop", "出售物"),
    ("dick_sundries", "兑换物"),
]
URL = "https://aqtwwx.qq.com/act/ca_station_manage_json/%s/%s.json"


def _strip(raw):
    s = raw.strip()
    i = s.find("(")
    if i > 0 and s.endswith(")"):
        s = s[i + 1:-1]
    return s


def _norm(d, kind, iid):
    """把两种字段名统一成一个结构"""
    if not isinstance(d, dict):
        return None
    name = d.get("sPropName") or d.get("sSundriesName") or d.get("sCommonTitle")
    if not name:
        return None
    return {
        "id": str(d.get("sPropId") or d.get("sSundriesId") or iid),
        "name": name,
        "short": d.get("sPropShortName") or d.get("sCommonTitle") or name,
        "desc": d.get("sDescribe") or "",
        "weight": d.get("sWeight") or "",
        "icon": d.get("defaultImg") or "",
        "kind": kind,
        "iId": d.get("iId") or "",
    }


def fetch(iid, retries=1):
    """取单个物品资料（带缓存），返回统一 dict 或 None"""
    iid = str(iid).strip()
    if not iid:
        return None
    path = os.path.join(CACHE, iid + ".json")
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    for kind, _ in DIRS:
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(URL % (kind, iid),
                                             headers={"User-Agent": UA, "Referer": REF})
                with urllib.request.urlopen(req, timeout=18) as r:
                    raw = r.read().decode("utf-8", "replace")
                d = json.loads(_strip(raw))
                if isinstance(d, list):
                    d = d[0] if d else {}
                rec = _norm(d, kind, iid)
                if rec:
                    os.makedirs(CACHE, exist_ok=True)
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(rec, f, ensure_ascii=False, indent=1)
                    return rec
                break  # 该目录存在但字段不符 → 换下一个目录
            except Exception:
                if attempt < retries:
                    time.sleep(0.6)
    return None


_ALIASES = None


def name_aliases():
    """名称修正表：{ID 或 原名: 正确名字}。内置缺省 + assets 表 + config 用户表（后者优先）。"""
    global _ALIASES
    if _ALIASES is not None:
        return _ALIASES
    m = {"891019801": "AMB-17突击步枪", "801050101": "RPK16轻机枪",
         "AMB17": "AMB-17突击步枪", "RPK16": "RPK16轻机枪"}
    for p in (os.path.join(BASE, "assets", "itemdb", "name_aliases.json"),
              os.path.join(BASE, "config", "item_name_aliases.json")):
        try:
            if os.path.exists(p):
                d = json.load(open(p, encoding="utf-8"))
                if isinstance(d, dict):
                    for k, v in d.items():
                        if str(k).strip() and isinstance(v, str) and v.strip():
                            m[str(k).strip()] = v.strip()
        except Exception:
            pass
    _ALIASES = m
    return m


def fix_name(name, iid=None):
    """官方资料里少量物品只有代号（AMB17 / RPK16），在这里换成游戏内全称。"""
    try:
        m = name_aliases()
        v = m.get(str(iid)) if iid is not None else None
        if not v:
            v = m.get(str(name or "").strip())
        return v or name
    except Exception:
        return name


def name_of(iid):
    """GUI 用：返回 (显示名, 短名, 描述)，查不到给 (None, None, None)"""
    d = fetch(iid)
    if not d:
        return None, None, None
    return fix_name(d.get("name"), iid), d.get("short"), d.get("desc")


def icon_url(iid, kind_hint=None):
    """优先用资料里的 defaultImg，否则按约定拼"""
    d = fetch(iid)
    if d and d.get("icon"):
        return d["icon"]
    iid = str(iid)
    order = ["dick_prop", "dick_sundries"] if kind_hint != "兑换物" else ["dick_sundries", "dick_prop"]
    return ["https://game.gtimg.cn/images/aqwx/a20250116station_img/%s/%s/default.png" % (k, iid)
            for k in order]


def shop_ids():
    """当前商店全部物品 ID（出售物 + 兑换物）"""
    sys.path.insert(0, os.path.join(BASE, "tools"))
    from aq_shop_view import call as S_call
    cfgs = [f for f in glob.glob(os.path.join(BASE, "config", "aq_cookie_*.json")) if "_tmp_" not in os.path.basename(f)]
    if not cfgs:
        return []
    ck = json.load(open(cfgs[0], encoding="utf-8")).get("cookie")
    ids = []
    for chart in ("373023",):
        try:
            jd, _ = S_call(ck, chart, "INJHgL", "Shop.FindShopGoods")
        except Exception:
            continue
        for t in (jd.get("trades") or []):
            si = (t.get("sell_item") or {}).get("sell_item_id")
            if si:
                ids.append(str(si))
            for ex in (t.get("exchange_items") or []):
                ei = ex.get("exchange_item_id")
                if ei:
                    ids.append(str(ei))
    return list(dict.fromkeys(ids))


def rebuild_map():
    """把缓存汇总成 id_name_map.json: {ID: {name, short, kind, icon}}"""
    m = {}
    if os.path.isdir(CACHE):
        for fn in os.listdir(CACHE):
            if not fn.endswith(".json"):
                continue
            try:
                d = json.load(open(os.path.join(CACHE, fn), encoding="utf-8"))
            except Exception:
                continue
            if d.get("name"):
                m[d.get("id") or fn[:-5]] = {
                    "name": d["name"], "short": d.get("short") or d["name"],
                    "kind": d.get("kind") or "", "icon": d.get("icon") or "",
                    "desc": d.get("desc") or "", "weight": d.get("weight") or "",
                }
    with open(IDMAP, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    return len(m)


def main():
    if "--rebuild" in sys.argv:
        n = rebuild_map()
        print("重建 id_name_map.json：%d 条 → %s" % (n, IDMAP))
        return
    ids = shop_ids() if "--shop" in sys.argv else \
        [a for a in sys.argv[1:] if not a.startswith("--")]
    if not ids:
        print("用法: python aq_prop_info.py <id...> | --shop | --rebuild")
        return
    ok = 0
    miss = []
    for i, iid in enumerate(ids, 1):
        d = fetch(iid)
        if d:
            ok += 1
            print("  [%2d/%2d] %-11s %-22s %-12s [%s]"
                  % (i, len(ids), iid, d["name"][:22], (d["short"] or "")[:12], d["kind"]))
        else:
            miss.append(iid)
            print("  [%2d/%2d] %-11s ✗ 取不到" % (i, len(ids), iid))
    n = rebuild_map()
    print()
    print("成功 %d / %d   缺 %d   索引 %d 条 → %s" % (ok, len(ids), len(miss), n, IDMAP))
    if miss:
        print("缺失：%s" % ", ".join(miss[:20]))


if __name__ == "__main__":
    main()
