# 暗区小助手 · 查看每日商店商品（含每日商店 + 赛季商店）
# 用法：python aq_shop_view.py [cookie文件]
# 输出：每个商品的「卖出物 ×数量 ⇄ 兑换物 ×数量 | 剩余/限购」

import glob
import json
import os
import sys
import urllib.request
import urllib.parse

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(_HERE)
if not os.path.isdir(os.path.join(BASE_DIR, "config")) and os.path.isdir(os.path.join(BASE_DIR, "..", "config")):
    BASE_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
CONFIG_DIR = os.path.join(BASE_DIR, "config")
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
IMG_BASE = "https://game.gtimg.cn/images/aqwx/a20250116station_img/dick_sundries/%d/default.png"
STATION = "https://game.gtimg.cn/images/aqwx/a20250116station_img/%s/%d/default.png"


def local_shop_state(path):
    """读 config 里的本地记忆（上次刷新时间/剩余次数）"""
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return None
    st = d.get("shop_refresh")
    return st if isinstance(st, dict) else None


def reconcile(local, jd):
    """本地记忆 vs 云端实测：以云端为准，返回 (state, diff_list)"""
    out = {"remain": -1, "next_allowed_ts": 0, "server_now_ts": 0, "has_refreshed": None}
    diffs = []
    if isinstance(jd, dict):
        for k_src, k_dst in (("all_refresh_num", "remain"),
                             ("next_time", "next_allowed_ts"),
                             ("now_time", "server_now_ts"),
                             ("has_refreshed", "has_refreshed")):
            v = jd.get(k_src)
            if v is not None:
                try:
                    out[k_dst] = int(v) if k_dst != "has_refreshed" else bool(v)
                except Exception:
                    pass
    if isinstance(local, dict):
        for k, label in (("remain", "剩余次数"),
                         ("next_allowed_ts", "下次可刷时间")):
            lv, rv = local.get(k), out.get(k)
            if lv is not None and rv not in (None, -1, 0) and lv != rv:
                diffs.append("%s: 本地=%s 云端=%s" % (label, lv, rv))
    return out, diffs


def load_cookie(path):
    cfg = json.load(open(path, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";").strip()


def get_tokens():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace")).get("tokens") or {}


def call(cookie, chart_id, flow_token, method, param=None):
    body = {"iChartId": chart_id, "iSubChartId": chart_id, "sIdeToken": flow_token,
            "eas_url": PAGE_URL, "method": method, "source": "4", "sArea": "1",
            "realArea": "2", "sPlatId": "1", "realPlatId": "0",
            "param": json.dumps(param or {"_source": 2}, separators=(",", ":"))}
    data = urllib.parse.urlencode(body).encode()
    headers = {"Cookie": cookie, "User-Agent": UA,
               "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
               "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        r = json.loads(resp.read().decode("utf-8", "replace"))
    # 统一取 jData：兼容 data.jData 和顶层 jData
    inner = r.get("data") or {}
    return (inner.get("jData") or r.get("jData") or {}), r


NAMES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "item_names.json")
_NAMES = None


def item_name(iid):
    """查物品中文名；返回 (显示名, 是否确定)

    数据源：aq_prop_info（小程序静态资源
      aqtwwx.qq.com/act/ca_station_manage_json/dick_prop|dick_sundries/<ID>.json），
    带本地缓存；查不到再退回旧的手工表。
    """
    global _NAMES
    if not iid:
        return "", False
    # ① 新数据源（权威、自动缓存）
    try:
        import aq_prop_info
        nm, short, _desc = aq_prop_info.name_of(iid)
        if nm:
            return nm, True
    except Exception:
        pass
    # ② 退路：旧手工表
    if _NAMES is None:
        try:
            _NAMES = json.load(open(NAMES_FILE, encoding="utf-8"))
        except Exception:
            _NAMES = {}
    v = _NAMES.get(str(iid)) or {}
    if v.get("name"):
        return v["name"], True
    g = v.get("guess") or {}
    if g.get("name") and v.get("dist", 99) <= 6:
        return g["name"], False
    return "", False


def fmt_item(item_id, num):
    return "#%d×%d" % (item_id, num)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else None
    if not path:
        files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
        if not files:
            print("没有找到 config/aq_cookie*.json")
            return 1
        path = files[0]

    print("=== 账号：%s ===" % os.path.basename(path))
    cookie = load_cookie(path)
    tokens = get_tokens()
    jd, raw = call(cookie, str(tokens.get("INJHgL")), "INJHgL", "Shop.FindShopGoods")
    if not jd:
        print("查询失败：%s" % json.dumps(raw, ensure_ascii=False)[:300])
        return 1

    # --json：给 GUI 用的结构化输出
    if "--json" in sys.argv:
        out = {
            "ok": True,
            "has_refreshed": jd.get("has_refreshed"),
            "all_refresh_num": jd.get("all_refresh_num"),
            "exchange_refresh_num": jd.get("exchange_trade_shelfs_refresh_num"),
            "now_time": jd.get("now_time"),
            "next_time": jd.get("next_time"),
            "trades": [],
        }
        for t in (jd.get("trades") or []):
            sell = t.get("sell_item") or {}
            sid = sell.get("sell_item_id")
            ex = t.get("exchange_items") or []
            # 图片候选：出售物多为 dick_prop，兑换物多为 dick_sundries，两个都试
            cands = []
            if sid:
                cands = [STATION % ("dick_prop", sid),
                         STATION % ("dick_sundries", sid)]
            ex_cands = []
            for e in ex:
                eid = e.get("exchange_item_id")
                if eid:
                    ex_cands.append(STATION % ("dick_sundries", eid))
            sn, sok = item_name(sid) if sid else ("", False)
            out["trades"].append({
                "sell_id": sid,
                "sell_name": sn,
                "sell_name_ok": sok,
                "sell_num": sell.get("sell_item_num"),
                "img": cands[0] if cands else "",
                "imgs": cands,
                "ex_imgs": ex_cands,
                "exchange": [{"id": e.get("exchange_item_id"),
                              "num": e.get("exchange_item_num"),
                              "name": item_name(e.get("exchange_item_id"))[0],
                              "name_ok": item_name(e.get("exchange_item_id"))[1]} for e in ex],
                "remain": t.get("remain_buy_num"),
                "limit": t.get("limit_buy_num"),
                "server_remain": t.get("server_remain_num"),
                "server_total": t.get("server_total_num"),
            })
        print(json.dumps(out, ensure_ascii=False))
        return 0

    print("今天是否已刷新：%s" % jd.get("has_refreshed"))
    trades = jd.get("trades") or []
    print("商品数：%d\n" % len(trades))
    for i, t in enumerate(trades, 1):
        sell = t.get("sell_item") or {}
        sid = sell.get("sell_item_id")
        snum = sell.get("sell_item_num")
        ex = t.get("exchange_items") or []
        ex_str = " + ".join(fmt_item(e.get("exchange_item_id"), e.get("exchange_item_num")) for e in ex)
        remain = t.get("remain_buy_num")
        limit = t.get("limit_buy_num")
        server_remain = t.get("server_remain_num")
        server_total = t.get("server_total_num")
        stock = ""
        if server_total:
            stock = " | 全服剩余 %s/%s" % (server_remain, server_total)
        print("%2d. %s  ⇄  %s   [剩余 %s/%s]%s" % (i, fmt_item(sid, snum), ex_str, remain, limit, stock))
        print("     图片: " + (IMG_BASE % sid))
    print("\n提示：物品名称是游戏内资源（接口只给 ID），可对照上面图片链接或游戏内确认。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
