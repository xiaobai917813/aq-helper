import json
import urllib.request
import urllib.parse
import sys

CAP = r"E:\deepseek6\tools\capture.jsonl"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/index/index/"
ACT_SIGN = "55_uMBqb4"   # signTask
ACT_CA = "32_DUMvS6"     # ca


def load_cookie():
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
                    return v
    return None


COOKIE = load_cookie()
if not COOKIE:
    print("no cookie in capture")
    sys.exit(1)


def headers():
    return {
        "Cookie": COOKIE,
        "User-Agent": UA,
        "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
    }


def http_get(url):
    req = urllib.request.Request(url, headers=headers())
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def http_post(url, data):
    body = urllib.parse.urlencode(data).encode()
    h = headers()
    h["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def get_tokens(act):
    r = http_get(IDE + "page/" + act)
    return r.get("tokens") or {}


def call(chart_id, flow_token, method="", param=None):
    data = {
        "iChartId": str(chart_id),
        "iSubChartId": str(chart_id),
        "sIdeToken": flow_token,
        "eas_url": PAGE_URL,
        "method": method,
        "source": "2",
        "sArea": "1",
        "realArea": "1",
        "sPlatId": "1",
        "realPlatId": "0",
        "param": json.dumps(param if param is not None else {"_source": 2}, separators=(",", ":")),
    }
    return http_post(IDE, data)


if __name__ == "__main__":
    tokens = get_tokens(ACT_SIGN)
    print("tokens:", json.dumps(tokens, ensure_ascii=False))
    print()
    # 查询签到/任务状态
    r = call(tokens.get("b9uWvD"), "b9uWvD", "")
    print("=== shopTaskInit (b9uWvD) ===")
    print(json.dumps(r, ensure_ascii=False)[:4000])
