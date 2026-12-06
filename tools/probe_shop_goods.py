import json
import urllib.request
import urllib.parse

CONFIG = r"E:\deepseek6\config\aq_cookie_91.json"
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")


def call(cookie, chart_id, flow_token, method=""):
    body = {"iChartId": chart_id, "iSubChartId": chart_id, "sIdeToken": flow_token,
            "eas_url": PAGE_URL, "method": method, "source": "4", "sArea": "1",
            "realArea": "2", "sPlatId": "1", "realPlatId": "0",
            "param": json.dumps({"_source": 2}, separators=(",", ":"))}
    data = urllib.parse.urlencode(body).encode()
    headers = {"Cookie": cookie, "User-Agent": UA,
               "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
               "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


if __name__ == "__main__":
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    cookie = cfg["cookie"].replace(", ", "; ").replace(",", ";")
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        tokens = json.loads(resp.read().decode("utf-8", "replace")).get("tokens") or {}
    r = call(cookie, str(tokens["INJHgL"]), "INJHgL", "Shop.FindShopGoods")
    jd = r.get("jData") or {}
    print("jData keys:", list(jd.keys()))
    trades = jd.get("trades") or []
    print("商品数:", len(trades))
    if trades:
        print("\n第一个商品完整结构:")
        print(json.dumps(trades[0], ensure_ascii=False, indent=2)[:1500])
    # 检查是否有商品名称映射
    for k in jd:
        if "item" in k.lower() or "name" in k.lower():
            print("\n[字段 %s] %s" % (k, json.dumps(jd[k], ensure_ascii=False)[:600]))
