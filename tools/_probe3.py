import json, urllib.request, urllib.parse
CONFIG = r"E:\deepseek6\config\aq_cookie_91.json"
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655"
cfg = json.load(open(CONFIG, encoding="utf-8"))
cookie = cfg["cookie"].replace(", ", "; ").replace(",", ";")
tokens = json.load(urllib.request.urlopen(urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA}), timeout=20)).get("tokens") or {}

def call(ft, method, extra=None):
    body = {"iChartId": str(tokens[ft]), "iSubChartId": str(tokens[ft]), "sIdeToken": ft,
            "eas_url": PAGE_URL, "method": method, "source": "4", "sArea": "1",
            "realArea": "2", "sPlatId": "1", "realPlatId": "0",
            "param": json.dumps({"_source": 2}, separators=(",", ":"))}
    if extra: body.update(extra)
    data = urllib.parse.urlencode(body).encode()
    h = {"Cookie": cookie, "User-Agent": UA, "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html", "Content-Type": "application/x-www-form-urlencoded"}
    return json.load(urllib.request.urlopen(urllib.request.Request(IDE, data=data, headers=h, method="POST"), timeout=25))

# 先拿商品列表
r = call("INJHgL", "Shop.FindShopGoods")
jd = ((r.get("data") or {}).get("jData") or r.get("jData") or {})
trades = jd.get("trades") or []
print("商品数:", len(trades))
ids = []
for t in trades:
    ids.append(t["sell_item"]["sell_item_id"])
    for e in t.get("exchange_items") or []:
        ids.append(e["exchange_item_id"])
ids = sorted(set(ids))
print("物品ID:", ids[:20])
# 尝试 FindShopGoodsInfo 带 itemIds
param = json.dumps({"itemIds": [{"item_id": i, "num": 1} for i in ids], "_source": 2}, separators=(",", ":"))
body = {"iChartId": str(tokens["INJHgL"]), "iSubChartId": str(tokens["INJHgL"]), "sIdeToken": "INJHgL",
        "eas_url": PAGE_URL, "method": "Shop.FindShopGoodsInfo", "source": "4", "sArea": "1",
        "realArea": "2", "sPlatId": "1", "realPlatId": "0", "param": param}
h = {"Cookie": cookie, "User-Agent": UA, "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html", "Content-Type": "application/x-www-form-urlencoded"}
r2 = json.load(urllib.request.urlopen(urllib.request.Request(IDE, data=urllib.parse.urlencode(body).encode(), headers=h, method="POST"), timeout=25))
print("\nFindShopGoodsInfo:", json.dumps(r2, ensure_ascii=False)[:1200])
