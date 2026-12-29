# 暗区小助手 · 签到 / 活跃度 奖励一览（含当前进度）
# 数据来源：小程序 pages/shop/config.js（signRewards / weekRewards）
# 用法：python aq_rewards_info.py [cookie文件]

import glob
import json
import os
import sys
import urllib.request
import urllib.parse

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(_HERE)
if not os.path.isdir(os.path.join(BASE_DIR, "config")) and os.path.isdir(os.path.join(BASE_DIR, "..", "config")):
    BASE_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
CONFIG_DIR = os.path.join(BASE_DIR, "config")
IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/55_uMBqb4"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
IMG = "https://game.gtimg.cn/images/aqwx/act/miniprogram/shop/reward/"

# pages/shop/config.js 里的 signRewards
SIGN_REWARDS = [
    (1, "基础随机补给包 ×1", "basic-pack.png"),
    (2, "柯恩币 ×50000", "koen.png"),
    (3, "弹挂随机包 ×1 + 背包随机包 ×1", "tactical-pack.png"),
    (4, "四级头盔随机包 ×1 + 四级防弹衣随机包 ×1", "helmet.png"),
    (5, "基础套装券 ×1", "suit.png"),
    (6, "基础随机补给包 ×2", "basic-pack.png"),
    (7, "开金礼盒 ×1", "golden.png"),
]
# pages/shop/config.js 里的 weekRewards
WEEK_REWARDS = [
    (100, "基础随机补给包 ×1", "basic-pack.png"),
    (200, "基础随机补给包 ×1", "basic-pack.png"),
    (400, "高级医疗物资自选 ×1", "medical.png"),
    (500, "开金礼盒 ×1", "golden.png"),
]


def load_cookie(path):
    cfg = json.load(open(path, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";").strip()


def get_tokens():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace")).get("tokens") or {}


def call(cookie, chart_id, flow_token):
    body = {"iChartId": chart_id, "iSubChartId": chart_id, "sIdeToken": flow_token,
            "eas_url": PAGE_URL, "method": "", "source": "4", "sArea": "1",
            "realArea": "2", "sPlatId": "1", "realPlatId": "0",
            "param": json.dumps({"_source": 2}, separators=(",", ":"))}
    data = urllib.parse.urlencode(body).encode()
    headers = {"Cookie": cookie, "User-Agent": UA,
               "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
               "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(IDE, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        r = json.loads(resp.read().decode("utf-8", "replace"))
    return (r.get("data") or {}).get("jData") or r.get("jData") or {}


def main():
    as_json = "--json" in sys.argv
    path = None
    for a in sys.argv[1:]:
        if not a.startswith("--"):
            path = a
            break
    if not path:
        files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
        if not files:
            msg = "没有找到 config/aq_cookie*.json"
            if as_json:
                print(json.dumps({"error": msg}, ensure_ascii=False))
            else:
                print(msg)
            return 1
        path = files[0]

    cookie = load_cookie(path)
    try:
        tokens = get_tokens()
        jd = call(cookie, str(tokens.get("b9uWvD")), "b9uWvD")
    except Exception as e:
        if as_json:
            print(json.dumps({"error": "查询失败：%r" % (e,), "account": os.path.basename(path)},
                             ensure_ascii=False))
        else:
            print("=== 账号：%s ===\n" % os.path.basename(path))
            print("查询失败：%r" % (e,))
        return 1

    signin = jd.get("signinData") or {}
    score = int(jd.get("activeScore") or 0)
    claimed = jd.get("activeData") or {}
    days = int(signin.get("signinDays") or 0)
    today = int(signin.get("isSigninToday") or 0)

    if as_json:
        out = {"account": os.path.basename(path), "signinDays": days,
               "isSigninToday": today, "activeScore": score,
               "imgBase": IMG, "sign": [], "week": []}
        for day, name, icon in SIGN_REWARDS:
            if day <= days:
                st = "got"
            elif day == days + 1 and not today:
                st = "today"
            else:
                st = "todo"
            out["sign"].append({"day": day, "name": name, "icon": icon, "state": st})
        for th, name, icon in WEEK_REWARDS:
            got = int(claimed.get(str(th), 0)) > 0
            if got:
                st = "got"
            elif score >= th:
                st = "can"
            else:
                st = "need"
            out["week"].append({"th": th, "name": name, "icon": icon, "state": st,
                                "need": max(0, th - score)})
        print(json.dumps(out, ensure_ascii=False))
        return 0

    print("=== 账号：%s ===\n" % os.path.basename(path))
    print("━" * 56)
    print("【签到奖励】已签 %d 天%s" % (days, "（今天已签）" if today else "（今天未签）"))
    print("━" * 56)
    for day, name, icon in SIGN_REWARDS:
        mark = "✅已领" if day <= days else ("👉今天" if day == days + 1 and not today else "  ")
        print("  第%d天  %-38s %s" % (day, name, mark))
        print("         %s%s" % (IMG, icon))

    print("\n" + "━" * 56)
    print("【活跃度奖励】当前活跃度 %d（完成每日任务获得）" % score)
    print("━" * 56)
    for th, name, icon in WEEK_REWARDS:
        got = int(claimed.get(str(th), 0)) > 0
        if got:
            mark = "✅已领"
        elif score >= th:
            mark = "🎁可领"
        else:
            mark = "还差 %d" % (th - score)
        print("  %3d 活跃度  %-34s %s" % (th, name, mark))
        print("             %s%s" % (IMG, icon))

    print("\n提示：签到每 7 天一轮；活跃度奖励每天刷新（当天任务累计）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
