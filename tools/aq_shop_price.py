# -*- coding: utf-8 -*-
"""查商店物品的「当前市场最低售价」（小程序详情面板同款数据）。

数据源：Shop.FindShopGoodsInfo（与小程序 pages/shop-list/components/pop.js 同一接口），
    param = {"itemIds": [{"item_id": <ID>, "num": <数量>}, ...]}
    返回 jData.item_price_datas = { "<ID>": <该数量下的市场最低总价> }
    ★ 实测：返回值已按 num 计总价（num=4 约为 num=1 的 4 倍），直接相加即为「所需物当前市场最低价」。

用法：
    python aq_shop_price.py <cookie文件> --ids '[{"item_id":405090905,"num":1},...]'
输出（最后一行 JSON）：
    {"ok": true, "item_price_datas": {"405090905": 988703, ...}}
    {"ok": false, "error": "..."}
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import aq_shop_view as S


def main():
    path = None
    ids = []
    argv = sys.argv[1:]
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--ids":
            i += 1
            if i < len(argv):
                try:
                    ids = json.loads(argv[i])
                except Exception:
                    ids = []
        elif not a.startswith("--") and path is None:
            path = a
        i += 1
    if not path or not os.path.exists(path):
        print(json.dumps({"ok": False, "error": "缺少 cookie 文件"}, ensure_ascii=False))
        return 1
    if not isinstance(ids, list) or not ids:
        print(json.dumps({"ok": False, "error": "缺少 --ids"}, ensure_ascii=False))
        return 1
    try:
        cookie = S.load_cookie(path)
        tokens = S.get_tokens()
        chart = str(tokens.get("INJHgL"))
        jd, raw = S.call(cookie, chart, "INJHgL", "Shop.FindShopGoodsInfo", {"itemIds": ids})
        prices = jd.get("item_price_datas") or {}
        if not isinstance(prices, dict):
            prices = {}
        print(json.dumps({"ok": True, "item_price_datas": prices}, ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({"ok": False, "error": repr(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
