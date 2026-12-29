# 暗区突围无限小助手 · 每日任务领取（HTTP）
# 流程：查任务 -> 补上报(查看商店/分享) -> 领取所有"已完成未领取"的奖励 -> 复查
# 不需要真分享：调 shopTaskReportShare(TzGaSy) 即算完成分享任务
# 用法：python aq_tasks.py [cookie文件] [--dry]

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
LOG_FILE = os.path.join(LOG_DIR, "aq-task-%s.log" % time.strftime("%Y%m%d"))

IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/55_uMBqb4"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")

# 任务名 -> 领取接口 flowToken
CLAIM = {
    "signin": ("kXwRCm", "每日签到"),
    "shop":   ("Tfh5c3", "查看商店"),
    "share":  ("sKGfsE", "分享小程序"),
    "login":  ("pGtYL7", "登录游戏"),
    "game":   ("GxgIiH", "完成对局"),
    "damage": ("wtBTPj", "造成伤害/游戏产出"),
}
# 需要"上报"才能完成的任务 -> 上报 flowToken
REPORT = {
    "shop":  ("RVoxuU", "查看商店"),
    "share": ("TzGaSy", "分享小程序"),
}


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


def get_tasks(cookie, tokens):
    r = call(cookie, str(tokens.get("b9uWvD", "599208")), "b9uWvD")
    jd = (r.get("jData") or {})
    return jd, (jd.get("taskData") or {})


def main():
    dry = "--dry" in sys.argv
    cookie_file = None
    for a in sys.argv[1:]:
        if not a.startswith("--"):
            cookie_file = a
    global CONFIG
    if cookie_file:
        CONFIG = cookie_file

    log("=== 每日任务领取开始（%s）===" % os.path.basename(CONFIG))
    cookie = load_cookie()
    try:
        tokens = get_tokens()
    except Exception as e:
        log("获取 tokens 失败: %r" % (e,))
        return 3

    jd, tasks = get_tasks(cookie, tokens)
    if not tasks:
        log("查询任务失败: %s" % json.dumps(jd, ensure_ascii=False)[:300])
        return 3

    def show(label):
        parts = []
        for k, v in tasks.items():
            if isinstance(v, dict):
                parts.append("%s(c=%s,cl=%s)" % (k, v.get("isComplete"), v.get("isClaim")))
        log("%s: %s" % (label, " ".join(parts)))

    show("初始任务状态")

    if dry:
        log("DryRun：不执行上报/领取")
        return 0

    # 1) 补上报（查看商店 / 分享）
    for key, (ft, name) in REPORT.items():
        t = tasks.get(key) or {}
        if isinstance(t, dict) and t.get("isComplete") != 1:
            try:
                r = call(cookie, str(tokens.get(ft, "")), ft)
                log("上报[%s] -> %s" % (name, json.dumps(r, ensure_ascii=False)[:200]))
            except Exception as e:
                log("上报[%s] 异常: %r" % (name, e))

    # 2) 重新查任务
    jd, tasks = get_tasks(cookie, tokens)
    show("上报后状态")

    # 3) 领取所有"已完成未领取"
    claimed = []
    for key, t in tasks.items():
        if not isinstance(t, dict):
            continue
        if t.get("isComplete") != 1 or t.get("isClaim") == 1:
            continue
        if key not in CLAIM:
            log("任务[%s] 无领取接口，跳过" % key)
            continue
        ft, name = CLAIM[key]
        try:
            r = call(cookie, str(tokens.get(ft, "")), ft)
            ret = r.get("ret", r.get("iRet"))
            log("领取[%s] -> ret=%s %s" % (name, ret, json.dumps(r, ensure_ascii=False)[:300]))
            if ret == 0:
                claimed.append(name)
        except Exception as e:
            log("领取[%s] 异常: %r" % (name, e))

    # 4) 复查
    time.sleep(1)
    jd, tasks = get_tasks(cookie, tokens)
    show("领取后状态")
    log("本次领取: %s" % (", ".join(claimed) if claimed else "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
