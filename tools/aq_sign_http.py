# 暗区突围无限小助手 · HTTP 签到（主方案）
# 原理：用抓包得到的 Cookie 直接调 AMS 接口，不点界面；支持多账号（config/aq_cookie*.json）
# 用法：
#   python aq_sign_http.py                 # 签到所有 config\aq_cookie*.json 里的账号
#   python aq_sign_http.py <cookie文件>    # 只签到指定账号
# 退出码：0=全部成功/已签到，2=有账号 cookie 失效，3=有网络/接口错误

import glob
import json
import os
import sys
import time
import urllib.request
import urllib.parse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "aq-http-%s.log" % time.strftime("%Y%m%d"))

IDE = "https://comm.ams.game.qq.com/ide/"
PAGE = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")

FLOW_STATUS = ("b9uWvD", "599208")
FLOW_SIGN = ("PgjAmO", "600363")
FLOW_RECEIVE = ("kXwRCm", "599211")


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_cookie(path):
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cookie = (cfg.get("cookie") or "").strip()
    # 关键：统一成标准分号分隔（逗号格式服务端会解析失败 -> 101 请先登录）
    cookie = cookie.replace(", ", "; ").replace(",", ";")
    return cookie, cfg


def call(cookie, flow_token, chart_id, method=""):
    body = {
        "iChartId": chart_id,
        "iSubChartId": chart_id,
        "sIdeToken": flow_token,
        "eas_url": PAGE,
        "method": method,
        "source": "4",
        "sArea": "1",
        "realArea": "2",
        "sPlatId": "1",
        "realPlatId": "0",
        "param": json.dumps({"_source": 2}, separators=(",", ":")),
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


def sign_one(path):
    """返回 0=成功/已签到 2=cookie失效 3=其它错误"""
    name = os.path.basename(path)
    try:
        cookie, cfg = load_cookie(path)
    except Exception as e:
        log("[%s] 读取配置失败: %r" % (name, e))
        return 3
    tag = cfg.get("account") or name
    log("---- 账号 [%s] (%s) ----" % (tag, name))

    try:
        st = call(cookie, FLOW_STATUS[0], FLOW_STATUS[1])
    except Exception as e:
        log("[%s] 查询失败: %r" % (tag, e))
        return 3

    if st.get("ret") != 0:
        log("[%s] 查询异常: %s" % (tag, json.dumps(st, ensure_ascii=False)[:200]))
        if st.get("ret") == 101:
            log("[%s] Cookie 失效，需要重新抓包" % tag)
        return 2

    sign = ((st.get("jData") or {}).get("signinData") or {})
    log("[%s] isSigninToday=%s signinDays=%s" % (tag, sign.get("isSigninToday"), sign.get("signinDays")))
    if sign.get("isSigninToday") == 1:
        log("[%s] 今天已签到" % tag)
        return 0

    try:
        r = call(cookie, FLOW_SIGN[0], FLOW_SIGN[1])
    except Exception as e:
        log("[%s] 签到请求失败: %r" % (tag, e))
        return 3
    log("[%s] 签到响应: %s" % (tag, json.dumps(r, ensure_ascii=False)[:300]))
    if r.get("ret") != 0:
        log("[%s] 签到失败" % tag)
        return 3

    try:
        r2 = call(cookie, FLOW_RECEIVE[0], FLOW_RECEIVE[1])
        log("[%s] 领奖响应: %s" % (tag, json.dumps(r2, ensure_ascii=False)[:300]))
    except Exception as e:
        log("[%s] 领奖异常（签到已成功）: %r" % (tag, e))

    try:
        st2 = call(cookie, FLOW_STATUS[0], FLOW_STATUS[1])
        sign2 = ((st2.get("jData") or {}).get("signinData") or {})
        log("[%s] 复查 isSigninToday=%s signinDays=%s" % (tag, sign2.get("isSigninToday"), sign2.get("signinDays")))
        if sign2.get("isSigninToday") == 1:
            log("[%s] 签到成功" % tag)
            return 0
    except Exception as e:
        log("[%s] 复查异常: %r" % (tag, e))
    return 0


def main():
    log("=== HTTP 签到开始 ===")
    files = []
    if len(sys.argv) > 1:
        files = [sys.argv[1]]
    else:
        files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
    files = [f for f in files if not f.endswith(".example.json")]

    if not files:
        log("没有找到 cookie 配置文件（config\\aq_cookie*.json）")
        return 2

    worst = 0
    for f in files:
        try:
            code = sign_one(f)
        except Exception as e:
            log("[%s] 异常: %r" % (os.path.basename(f), e))
            code = 3
        if code == 2:
            worst = max(worst, 2)
        elif code == 3 and worst < 3:
            worst = 3
    log("=== 完成，账号数=%d，结果码=%d ===" % (len(files), worst))
    return worst


if __name__ == "__main__":
    sys.exit(main())
