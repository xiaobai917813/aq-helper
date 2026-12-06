import json
import sys
import urllib.request
import urllib.parse

BASE_DIR = r"E:\deepseek6"
CONFIG = BASE_DIR + r"\config\aq_cookie_91.json"
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")


def load_cookie():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";")


def get_tokens():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def call(cookie, chart_id, flow_token, method="", datas=None):
    body = {
        "iChartId": chart_id,
        "iSubChartId": chart_id,
        "sIdeToken": flow_token,
        "eas_url": PAGE_URL,
        "method": method,
        "source": "4",
        "sArea": "1",
        "realArea": "2",
        "sPlatId": "1",
        "realPlatId": "0",
        "param": json.dumps(datas if datas is not None else {"_source": 2}, separators=(",", ":")),
    }
    data = urllib.parse.urlencode(body).encode()
    headers = {
        "Cookie": cookie,
        "User-Agent": UA,
        "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


if __name__ == "__main__":
    cookie = load_cookie()
    page = get_tokens()
    chart_id = str(page["tokens"]["INJHgL"])

    tests = [
        ("Shop.FindShopGoods", {"_source": 2}),
        ("Shop.FindShopGoodsInfo", {"_source": 2}),
        ("Shop.FindShopGoodsInfo", {"_source": 2, "shop_type": 1}),
        ("Shop.FindShopGoodsInfo", {"_source": 2, "type": 1}),
    ]
    for method, datas in tests:
        try:
            r = call(cookie, chart_id, "INJHgL", method, datas)
            txt = json.dumps(r, ensure_ascii=False)
            print("\n=== %s %s ===" % (method, json.dumps(datas)))
            print(txt[:1200])
            if r.get("iRet") == 0 and r.get("data", {}).get("iRet") == 0:
                print(">>> 成功！")
                break
        except Exception as e:
            print("\n=== %s 异常: %r ===" % (method, e))
