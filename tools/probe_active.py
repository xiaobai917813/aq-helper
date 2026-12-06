import json
import urllib.request
import urllib.parse

BASE_DIR = r"E:\deepseek6"
CONFIG = BASE_DIR + r"\config\aq_cookie_91.json"
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/55_uMBqb4"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
THRESHOLDS = [100, 200, 400, 500]


def load_cookie():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";")


def get_tokens():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = json.loads(resp.read().decode("utf-8", "replace"))
    return page.get("tokens") or {}


def call(cookie, chart_id, flow_token, extra=None):
    body = {
        "iChartId": chart_id, "iSubChartId": chart_id, "sIdeToken": flow_token,
        "eas_url": PAGE_URL, "method": "",
        "source": "4", "sArea": "1", "realArea": "2", "sPlatId": "1", "realPlatId": "0",
        "param": json.dumps({"_source": 2}, separators=(",", ":")),
    }
    if extra:
        body.update(extra)
    data = urllib.parse.urlencode(body).encode()
    headers = {"Cookie": cookie, "User-Agent": UA,
               "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
               "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


if __name__ == "__main__":
    cookie = load_cookie()
    tokens = get_tokens()
    r = call(cookie, str(tokens["b9uWvD"]), "b9uWvD")
    jd = (r.get("jData") or {})
    print("activeScore =", jd.get("activeScore"))
    print("activeData  =", json.dumps(jd.get("activeData"), ensure_ascii=False))
    print("signinData  =", json.dumps(jd.get("signinData"), ensure_ascii=False))
    print("\n活跃度奖励档位:", THRESHOLDS)
    score = int(jd.get("activeScore") or 0)
    claimed = jd.get("activeData") or {}
    for i, th in enumerate(THRESHOLDS):
        tier = i + 1
        got = int(claimed.get(str(th), 0)) > 0
        reachable = score >= th
        print("  档位%d threshold=%d 已领=%s 达标=%s | tierIndex=%d" % (tier, th, got, reachable, tier))
