# 暗区突围无限小助手 · 每日商店刷新（HTTP）
# 逻辑：查商店状态(has_refreshed) -> 今天没刷过就刷一次 -> 复查
# 用法：python aq_refresh_shop.py [cookie文件] [--dry]
# 退出码：0=成功/已刷过，2=cookie失效，3=错误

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
LOG_FILE = os.path.join(LOG_DIR, "aq-shop-%s.log" % time.strftime("%Y%m%d"))

IDE_PAGE = "https://comm.ams.game.qq.com/ide/page/32_DUMvS6"
IDE = "https://comm.ams.game.qq.com/ide/"
PAGE_URL = "http://wechatmini.qq.com/aqwx/wx80f36a4e7fe0cdd0/pages/shop/shop/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI "
      "MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655")
FLOW = "INJHgL"   # flowTokenMap.ca


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_cookie():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    return cfg["cookie"].replace(", ", "; ").replace(",", ";").strip()


def get_chart_id():
    req = urllib.request.Request(IDE_PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = json.loads(resp.read().decode("utf-8", "replace"))
    return str(page["tokens"][FLOW])


def call(cookie, chart_id, method, datas=None):
    body = {
        "iChartId": chart_id,
        "iSubChartId": chart_id,
        "sIdeToken": FLOW,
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


def _save_state(path, jd, source="auto"):
    """把商店刷新状态写回 config（与 aq_refresh_all.save_shop_state 同格式）"""
    try:
        import time as _t
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return False
    try:
        sn = int((jd or {}).get("now_time") or 0)
        nx = int((jd or {}).get("next_time") or 0)
    except Exception:
        sn, nx = 0, 0
    alln = (jd or {}).get("all_refresh_num")
    used = (jd or {}).get("exchange_trade_shelfs_refresh_num")
    try:
        remain = max(0, int(alln) - int(used)) if (alln is not None and used is not None) else -1
    except Exception:
        remain = -1
    now_s = _t.strftime("%Y-%m-%d %H:%M:%S")
    d["shop_refresh"] = {
        "saved_at": now_s,
        "server_now_ts": sn,
        "local_ts": int(_t.time()),
        "clock_offset": (sn - int(_t.time())) if sn else 0,
        "next_allowed_ts": nx,
        "next_allowed": (_t.strftime("%Y-%m-%d %H:%M:%S", _t.localtime(nx)) if nx else ""),
        "remain": remain,
        "all_refresh_num": alln,
        "used_refresh_num": used,
        "has_refreshed": bool((jd or {}).get("has_refreshed")),
        "source": source,
    }
    # ★ 历史记录（最多保留 30 条）
    try:
        hist = d.get("shop_refresh_history")
        if not isinstance(hist, list):
            hist = []
        hist.append({
            "at": now_s,
            "remain": remain,
            "all": alln,
            "used": used,
            "source": source,
        })
        d["shop_refresh_history"] = hist[-30:]
    except Exception:
        pass
    try:
        json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def main():
    dry = "--dry" in sys.argv
    cookie_file = None
    for a in sys.argv[1:]:
        if not a.startswith("--"):
            cookie_file = a
    global CONFIG
    if cookie_file:
        CONFIG = cookie_file

    log("=== 每日商店刷新开始（%s）===" % os.path.basename(CONFIG))
    cookie = load_cookie()

    try:
        chart_id = get_chart_id()
    except Exception as e:
        log("获取 chartId 失败: %r" % (e,))
        return 3
    log("chartId=%s flowToken=%s" % (chart_id, FLOW))

    try:
        r = call(cookie, chart_id, "Shop.FindShopGoods")
    except Exception as e:
        log("查询商店失败: %r" % (e,))
        return 3

    data = (r.get("data") or {})
    if r.get("iRet") != 0 or data.get("iRet") != 0:
        log("查询异常: %s" % json.dumps(r, ensure_ascii=False)[:300])
        if data.get("iRet") == 101 or r.get("iRet") == 101:
            log("Cookie 失效，需要重新抓包")
            return 2
        return 3

    jd = data.get("jData") or {}
    has_refreshed = jd.get("has_refreshed")
    log("has_refreshed=%s" % has_refreshed)

    if has_refreshed:
        log("今天已经刷新过了，跳过")
        return 0
    if dry:
        log("DryRun：今天未刷新，但不执行刷新")
        return 0

    log("执行刷新 Shop.RefreshShopGoods ...")
    try:
        r2 = call(cookie, chart_id, "Shop.RefreshShopGoods")
    except Exception as e:
        log("刷新请求异常: %r" % (e,))
        return 3
    d2 = (r2.get("data") or {})
    log("刷新响应: %s" % json.dumps(r2, ensure_ascii=False)[:400])
    if r2.get("iRet") != 0 or d2.get("iRet") != 0:
        log("刷新失败")
        return 3

    # 复查
    time.sleep(1)
    try:
        r3 = call(cookie, chart_id, "Shop.FindShopGoods")
        jd3 = ((r3.get("data") or {}).get("jData") or {})
        log("复查 has_refreshed=%s" % jd3.get("has_refreshed"))
        if jd3.get("has_refreshed"):
            log("结果：刷新成功")
            return 0
    except Exception as e:
        log("复查异常（刷新本身已完成）: %r" % (e,))
    log("结果：刷新流程完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
