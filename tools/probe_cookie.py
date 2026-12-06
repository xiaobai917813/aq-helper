import json
import urllib.request
import urllib.parse

CAP = r"E:\deepseek6\tools\capture.jsonl"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
CHART = "599208"
FLOW = "b9uWvD"


def latest_cookie():
    cookie = None
    for line in open(CAP, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("host") == "comm.ams.game.qq.com":
            h = r.get("req_headers") or {}
            for k, v in h.items():
                if k.lower() == "cookie":
                    cookie = v
    return cookie


raw = latest_cookie()
print("原始 cookie:", raw)

body = {
    "iChartId": CHART,
    "iSubChartId": CHART,
    "sIdeToken": FLOW,
    "eas_url": PAGE,
    "method": "",
    "source": "4",
    "sArea": "1",
    "realArea": "2",
    "sPlatId": "1",
    "realPlatId": "0",
    "param": json.dumps({"_source": 2}, separators=(",", ":")),
}
data = urllib.parse.urlencode(body).encode()


def try_cookie(label, cookie):
    h = {
        "Cookie": cookie,
        "User-Agent": UA,
        "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    req = urllib.request.Request(IDE, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            txt = resp.read().decode("utf-8", "replace")
            print("\n=== %s ===" % label)
            print(txt[:400])
    except Exception as e:
        print("\n=== %s === ERROR: %r" % (label, e))


# 1) 分号分隔（标准 cookie 格式）
semi = raw.replace(", ", "; ")
try_cookie("分号分隔", semi)

# 2) 原始逗号
try_cookie("原始逗号", raw)

# 3) 只发 openid+access_token
try:
    parts = dict(p.split("=", 1) for p in semi.split("; ") if "=" in p)
    only = "openid=%s; access_token=%s" % (parts.get("openid", ""), parts.get("access_token", ""))
    try_cookie("仅 openid+access_token", only)
except Exception as e:
    print("解析失败:", e)
