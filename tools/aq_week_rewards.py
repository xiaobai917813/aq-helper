# 暗区突围无限小助手 · 活跃度档位奖励领取（HTTP）
# 逻辑：查 activeScore + activeData -> 对每个达标且未领的档位调 shopTaskWeekRewards(tierIndex)
# 档位：100/200/400/500 活跃度（tierIndex 1/2/3/4）
# 接口：shopTaskWeekRewards flowToken=McQfxe，tierIndex 是顶层字段（不是 param）
# 用法：python aq_week_rewards.py [cookie文件] [--dry]

import json
import os
import sys
import time
import urllib.request
import urllib.parse

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(_HERE)
if not os.path.isdir(os.path.join(BASE_DIR, "config")) and os.path.isdir(os.path.join(BASE_DIR, "..", "config")):
    BASE_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
CONFIG = BASE_DIR + r"\config\aq_cookie_91.json"
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "aq-week-%s.log" % time.strftime("%Y%m%d"))

IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/55_uMBqb4"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
THRESHOLDS = [100, 200, 400, 500]   # 与 pages/shop/config.js 的 weekRewards 一致，tierIndex = index+1


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_cookie():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";").strip()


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


def query(cookie, tokens):
    r = call(cookie, str(tokens.get("b9uWvD", "599208")), "b9uWvD")
    jd = (r.get("jData") or {})
    return jd, int(jd.get("activeScore") or 0), (jd.get("activeData") or {})


def main():
    dry = "--dry" in sys.argv
    cookie_file = None
    for a in sys.argv[1:]:
        if not a.startswith("--"):
            cookie_file = a
    global CONFIG
    if cookie_file:
        CONFIG = cookie_file

    log("=== 活跃度档位奖励领取开始（%s）===" % os.path.basename(CONFIG))
    cookie = load_cookie()
    try:
        tokens = get_tokens()
    except Exception as e:
        log("获取 tokens 失败: %r" % (e,))
        return 3

    jd, score, claimed = query(cookie, tokens)
    log("当前活跃度 activeScore=%d" % score)

    todo = []
    for i, th in enumerate(THRESHOLDS):
        tier = i + 1
        got = int(claimed.get(str(th), 0)) > 0
        if got:
            log("  档位%d(%d) 已领取，跳过" % (tier, th))
            continue
        if score < th:
            log("  档位%d(%d) 未达标（还差 %d），跳过" % (tier, th, th - score))
            continue
        todo.append((tier, th))

    if not todo:
        log("没有可领取的档位")
        return 0
    if dry:
        log("DryRun：可领档位 %s，不执行" % [t for _, t in todo])
        return 0

    claimed_ok = []
    for tier, th in todo:
        log("领取档位%d（活跃度 %d）..." % (tier, th))
        try:
            r = call(cookie, str(tokens.get("McQfxe", "599209")), "McQfxe", {"tierIndex": str(tier)})
            log("  响应: %s" % json.dumps(r, ensure_ascii=False)[:300])
            if r.get("ret") == 0:
                claimed_ok.append(th)
        except Exception as e:
            log("  异常: %r" % (e,))

    time.sleep(1)
    try:
        jd2, score2, claimed2 = query(cookie, tokens)
        log("复查 activeScore=%d activeData=%s" % (score2, json.dumps(claimed2, ensure_ascii=False)))
    except Exception as e:
        log("复查异常: %r" % (e,))
    log("本次领取档位: %s" % (claimed_ok if claimed_ok else "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
