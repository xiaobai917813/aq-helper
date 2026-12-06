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


def load_cookie():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";")


def get_tokens():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def call(cookie, chart_id, flow_token, method=""):
    body = {
        "iChartId": chart_id, "iSubChartId": chart_id, "sIdeToken": flow_token,
        "eas_url": PAGE_URL, "method": method,
        "source": "4", "sArea": "1", "realArea": "2", "sPlatId": "1", "realPlatId": "0",
        "param": json.dumps({"_source": 2}, separators=(",", ":")),
    }
    data = urllib.parse.urlencode(body).encode()
    headers = {"Cookie": cookie, "User-Agent": UA,
               "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
               "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def task_summary(r):
    jd = (r.get("jData") or {})
    td = jd.get("taskData") or {}
    out = {}
    for k, v in td.items():
        if isinstance(v, dict):
            out[k] = "complete=%s claim=%s score=%s" % (v.get("isComplete"), v.get("isClaim"), v.get("score"))
    return out


if __name__ == "__main__":
    cookie = load_cookie()
    page = get_tokens()
    tokens = page.get("tokens") or {}
    print("tokens:", json.dumps(tokens, ensure_ascii=False))

    def cid(ft):
        return str(tokens.get(ft, ""))

    # 1) 查任务
    r = call(cookie, cid("b9uWvD"), "b9uWvD")
    print("\n=== 任务状态（初始） ===")
    for k, v in task_summary(r).items():
        print("  %-8s %s" % (k, v))

    # 2) 上报分享 TzGaSy
    print("\n=== 上报分享 shopTaskReportShare ===")
    r2 = call(cookie, cid("TzGaSy"), "TzGaSy")
    print(json.dumps(r2, ensure_ascii=False)[:400])

    # 3) 再查
    r3 = call(cookie, cid("b9uWvD"), "b9uWvD")
    print("\n=== 任务状态（分享上报后） ===")
    for k, v in task_summary(r3).items():
        print("  %-8s %s" % (k, v))
