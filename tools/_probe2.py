import json, urllib.request, urllib.parse
CONFIG = r"E:\deepseek6\config\aq_cookie_91.json"
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655"
cfg = json.load(open(CONFIG, encoding="utf-8"))
cookie = cfg["cookie"].replace(", ", "; ").replace(",", ";")
req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
tokens = json.load(urllib.request.urlopen(req, timeout=20)).get("tokens") or {}
body = {"iChartId": str(tokens["INJHgL"]), "iSubChartId": str(tokens["INJHgL"]), "sIdeToken": "INJHgL",
        "eas_url": PAGE_URL, "method": "Shop.FindShopGoods", "source": "4", "sArea": "1",
        "realArea": "2", "sPlatId": "1", "realPlatId": "0",
        "param": json.dumps({"_source": 2}, separators=(",", ":"))}
data = urllib.parse.urlencode(body).encode()
h = {"Cookie": cookie, "User-Agent": UA, "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html", "Content-Type": "application/x-www-form-urlencoded"}
r = json.load(urllib.request.urlopen(urllib.request.Request(IDE, data=data, headers=h, method="POST"), timeout=25))
print("TOP:", json.dumps(r, ensure_ascii=False)[:800])
print("---- jData type:", type(r.get("jData")), "len:", len(r.get("jData") or {}))
jd = r.get("jData")
if isinstance(jd, dict):
    for k, v in jd.items():
        print("  %s = %s" % (k, json.dumps(v, ensure_ascii=False)[:300] if not isinstance(v, list) else "[list len=%d] %s" % (len(v), json.dumps(v[:1], ensure_ascii=False)[:400])))
