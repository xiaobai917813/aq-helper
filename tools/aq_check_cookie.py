#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查所有账号 Cookie 是否失效。

用途：开机静默跑 / 计划任务 / GUI 一键全自动 之前都先跑一次，
      任何一个账号失效就提醒用户重新绑定（抓包换新 Cookie）。

判定依据（2026-12-03 实测）：
  · 有效   → ret=0 且 jData 里能拿到签到信息
  · 失效   → ret=101（sMsg 含「请先登录」）
  · 网络异常 → 抛异常，单独算 unknown（不误报为失效）

用法：
  python aq_check_cookie.py            # 人看
  python aq_check_cookie.py --json     # 机器用，输出最后一行 JSON
  python aq_check_cookie.py --quiet    # 只在有失效时输出

输出文件：logs\\cookie_status.json
退出码：0 = 全部有效 / 2 = 有账号失效 / 3 = 检测本身出错 / 4 = 没有账号配置
"""
import glob
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(BASE, "config")
LOG_DIR = os.path.join(BASE, "logs")
STATUS_FILE = os.path.join(LOG_DIR, "cookie_status.json")

IDE = "https://comm.ams.game.qq.com/ide/"
PAGE = "https://game.qq.com/comm-htdocs/mqq/comm_activity/page.html"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36 MicroMessenger/7.0.20")
FLOW_STATUS = ("b9uWvD", "599208")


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
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


# 明确的"未登录"措辞。只有这些才判失效。
LOGIN_HINTS = ("请先登录", "请登录", "未登录", "登录失效", "登录已失效",
               "登录态失效", "重新登录")


def check_one(path, retry=1):
    """返回 {file, label, ok, ret, msg}；ok=None 表示"没结论"（网络/接口异常，不判失效）

    ★ 2026-12-05 修：以前任何非 0 的 ret 都会被判「Cookie 已失效」，
      服务端偶发限流/风控/busy 返回别的 ret 时就会误报，用户去重新绑定
      也没用（因为 Cookie 本来是好的）。现在只有 ret==101 或 sMsg 明确
      讲未登录才算失效，且要连测两次都失效才下结论（防偶发抖动）。
    """
    name = os.path.basename(path)
    label = os.path.basename(path).replace("aq_cookie_", "").replace(".json", "")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        cookie = (cfg.get("cookie") or "").strip()
        # ★ 必须统一成分号分隔，逗号格式服务端返回 101（假失效）
        cookie = cookie.replace(", ", "; ").replace(",", ";")
        if not cookie:
            return {"file": name, "label": label, "ok": False,
                    "ret": None, "msg": "配置文件里没有 cookie 字段"}
        r = call(cookie, FLOW_STATUS[0], FLOW_STATUS[1])
        ret = r.get("ret")
        s_msg = str(r.get("sMsg") or "")
        if ret == 0:
            jd = r.get("jData") or {}
            inner = jd.get("iRet") if isinstance(jd, dict) else None
            if inner not in (None, 0, "0"):
                # 业务层报错：可能是活动未开/参数问题，不必然是 Cookie 失效
                return {"file": name, "label": label, "ok": None,
                        "ret": inner,
                        "msg": "接口返回 jData.iRet=%s %s（不判定失效）"
                               % (inner, jd.get("sMsg") or "")}
            return {"file": name, "label": label, "ok": True, "ret": 0, "msg": "正常"}
        # ---- ret != 0 ----
        looks_login = (ret == 101
                       or any(h in s_msg for h in LOGIN_HINTS))
        if looks_login:
            if retry > 0:
                time.sleep(1.2)                 # 隔一下再测，排除偶发抖动
                again = check_one(path, retry - 1)
                if again.get("ok") is True:
                    return {"file": name, "label": label, "ok": True, "ret": 0,
                            "msg": "正常（首次疑似失效，复测通过）"}
                again["msg"] = "Cookie 已失效（复测确认：%s）" % (again.get("msg") or s_msg)
                again["label"], again["file"] = label, name
                return again
            return {"file": name, "label": label, "ok": False,
                    "ret": ret, "msg": "Cookie 已失效（%s）" % (s_msg or "ret=101")}
        # 其他返回码 = 接口异常，不判定失效（以前这里误判成失效）
        return {"file": name, "label": label, "ok": None,
                "ret": ret, "msg": "接口异常 ret=%s %s（不判定失效）" % (ret, s_msg)}
    except Exception as e:
        # 网络问题：不判定为失效（避免误报让用户白折腾）
        return {"file": name, "label": label, "ok": None, "ret": None,
                "msg": "检测失败（网络？）：%r" % (e,)}


def main():
    as_json = "--json" in sys.argv
    quiet = "--quiet" in sys.argv
    files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
    if not files:
        res = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "total": 0,
               "invalid": [], "unknown": [], "all_ok": False,
               "accounts": [], "error": "没有账号配置"}
        if as_json:
            print(json.dumps(res, ensure_ascii=False))
        else:
            print("⚠ 没有找到账号配置（config\\aq_cookie_*.json）")
        return 4

    accounts = [check_one(p) for p in files]
    invalid = [a for a in accounts if a["ok"] is False]
    unknown = [a for a in accounts if a["ok"] is None]
    res = {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(accounts),
        "valid": len([a for a in accounts if a["ok"] is True]),
        "invalid": invalid,
        "unknown": unknown,
        "all_ok": len(invalid) == 0,
        "accounts": accounts,
    }
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    if as_json:
        print(json.dumps(res, ensure_ascii=False))
    elif not quiet:
        print("共 %d 个账号：有效 %d，失效 %d，检测失败 %d" % (
            res["total"], res["valid"], len(invalid), len(unknown)))
        for a in accounts:
            flag = "✅" if a["ok"] is True else ("❌" if a["ok"] is False else "❓")
            print("  %s %s - %s" % (flag, a["label"], a["msg"]))
        if unknown:
            print("  （❓ 只是这次没测出结论，不代表 Cookie 失效，稍后重跑即可）")

    return 0 if res["all_ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
