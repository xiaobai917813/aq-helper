import json
import sys
import urllib.request
import urllib.parse

CAP = r"E:\deepseek6\tools\capture.jsonl"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")

# flowToken -> chartId（来自 /ide/page/55_uMBqb4 实测）
CHART_TASK_INIT = "599208"   # b9uWvD 初始化/查状态
CHART_SIGN = "600363"        # PgjAmO 快速签到
CHART_RECEIVE = "599211"     # kXwRCm 领每日签到奖励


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


COOKIE = latest_cookie()
print("COOKIE:", COOKIE)


def headers():
    return {
        "Cookie": COOKIE,
        "User-Agent": UA,
        "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
        "Content-Type": "application/x-www-form-urlencoded",
    }


def call(chart_id, flow_token):
    data = {
        "iChartId": chart_id,
        "iSubChartId": chart_id,
        "sIdeToken": flow_token,
        "eas_url": PAGE,
        "method": "",
        "source": "4",
        "sArea": "1",
        "realArea": "2",
        "sPlatId": "1",
        "realPlatId": "0",
        "param": json.dumps({"_source": 2}, separators=(",", ":")),
    }
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(IDE, data=body, headers=headers(), method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    if mode == "status":
        r = call(CHART_TASK_INIT, "b9uWvD")
        sign = (r.get("jData") or {}).get("signinData") or {}
        print("签到状态:", json.dumps(sign, ensure_ascii=False))
        print("完整响应:", json.dumps(r, ensure_ascii=False)[:500])
    elif mode == "sign":
        r1 = call(CHART_TASK_INIT, "b9uWvD")
        sign = (r1.get("jData") or {}).get("signinData") or {}
        if sign.get("isSigninToday") == 1:
            print("今天已签到，跳过", json.dumps(sign, ensure_ascii=False))
            sys.exit(0)
        r2 = call(CHART_SIGN, "PgjAmO")
        print("签到响应:", json.dumps(r2, ensure_ascii=False)[:500])
        r3 = call(CHART_TASK_INIT, "b9uWvD")
        sign2 = (r3.get("jData") or {}).get("signinData") or {}
        print("签到后状态:", json.dumps(sign2, ensure_ascii=False))
