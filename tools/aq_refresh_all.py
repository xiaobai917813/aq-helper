# -*- coding: utf-8 -*-
"""
手动刷新商店：把当天剩余的刷新次数【全部用完】。
用法：
    python aq_refresh_all.py [config.json] [--dry-run]
输出（最后一行 JSON）：
    {"ok":true,"remain_before":2,"refreshed":2,"remain_after":0,"log":[...]}
"""
import sys
import os
import json
import time
import glob

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(BASE, "tools")
CONFIG_DIR = os.path.join(BASE, "config")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import aq_refresh_shop as R  # noqa: E402

LOGS = []


def log(m):
    LOGS.append(m)


def find_cfg():
    for a in sys.argv[1:]:
        if a.endswith(".json") and os.path.exists(a):
            return a
    files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
    return files[0] if files else None


def read_cookie(path):
    cfg = json.load(open(path, encoding="utf-8"))
    ck = cfg.get("cookie") or ""
    return ck.replace(", ", "; ").replace(",", ";").strip()


def save_shop_state(path, jd, remain, source="refresh", t_mid=None):
    """把商店刷新状态写回 config（本地记忆，下次先读它再云端核对）

    ★ 2026-12-03 时差修正：服务端 now_time 是「服务端处理请求那一刻」的时间戳，
      而本地时间要取「请求往返的中点」才对应得上（误差 ±RTT/2）。
      以前直接减 `int(time.time())`（响应刚回来时），会被整个 RTT 带偏，
      网络慢时能差 1~2 秒。t_mid 由调用方传入 (t0+t1)/2。
    """
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return False
    try:
        sn = int((jd or {}).get("now_time") or 0)
        nx = int((jd or {}).get("next_time") or 0)
    except Exception:
        sn, nx = 0, 0
    local_mid = int(t_mid) if t_mid else int(time.time())
    d["shop_refresh"] = {
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "server_now_ts": sn,
        "local_ts": local_mid,
        "clock_offset": (sn - local_mid) if sn else 0,
        "clock_offset_at": int(time.time()),   # 这个时差是什么时候测的（供 GUI 判断新鲜度）
        "rtt_ms": (int((time.time() - t_mid) * 2000) if t_mid else 0),
        "next_allowed_ts": nx,
        "next_allowed": (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(nx)) if nx else ""),
        "remain": int(remain if remain >= 0 else -1),
        "all_refresh_num": (jd or {}).get("all_refresh_num"),
        "used_refresh_num": (jd or {}).get("exchange_trade_shelfs_refresh_num"),
        "has_refreshed": bool((jd or {}).get("has_refreshed")),
        "source": source,
    }
    # ★ 历史记录（最多保留 30 条，方便本地回溯“刷了几次”）
    try:
        hist = d.get("shop_refresh_history")
        if not isinstance(hist, list):
            hist = []
        hist.append({
            "at": d["shop_refresh"].get("saved_at"),
            "remain": d["shop_refresh"].get("remain"),
            "all": d["shop_refresh"].get("all_refresh_num"),
            "used": d["shop_refresh"].get("used_refresh_num"),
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


def find_jd(raw):
    """从返回体里取 jData（兼容 data.jData 和顶层 jData）"""
    if not isinstance(raw, dict):
        return {}
    inner = raw.get("data") or {}
    return inner.get("jData") or raw.get("jData") or {}


def query(cookie, chart_id):
    """查询商店状态。★ 记录请求往返中点 t_mid，供时差校正用（误差 ±RTT/2）"""
    t0 = time.time()
    raw = R.call(cookie, chart_id, "Shop.FindShopGoods")
    t1 = time.time()
    if isinstance(raw, dict):
        raw["__t_mid"] = (t0 + t1) / 2.0
    return find_jd(raw), raw


def remain_of(d):
    """真正的剩余次数 = all_refresh_num - exchange_trade_shelfs_refresh_num
    依据（小程序源码 setShopRefreshConfig）：
        r = t.all_refresh_num - t.exchange_trade_shelfs_refresh_num
        r <= 0  ->  EXHAUSTED（用完）
        u = next_time - now_time > 0 -> COUNTDOWN（冷却中）
        否则 -> REFRESH_AVAILABLE
    所以 all_refresh_num 是「今天上限」，不能直接当剩余次数。"""
    if not d:
        return -1
    alln = d.get("all_refresh_num")
    used = d.get("exchange_trade_shelfs_refresh_num")
    try:
        a = int(alln) if alln is not None else None
        u = int(used) if used is not None else None
    except Exception:
        return -1
    if a is not None and u is not None:
        return max(0, a - u)
    if a is not None:
        return a
    return -1


def main():
    dry = "--dry-run" in sys.argv
    path = find_cfg()
    if not path:
        print(json.dumps({"ok": False, "msg": "没有账号配置"}, ensure_ascii=False))
        return 1

    cookie = read_cookie(path)
    chart_id = R.get_chart_id()
    log("账号：%s" % os.path.basename(path))

    jd, raw = query(cookie, chart_id)
    if not jd:
        print(json.dumps({"ok": False, "msg": "查询失败：%s" % (json.dumps(raw, ensure_ascii=False)[:200])},
                         ensure_ascii=False))
        return 1

    log("字段：%s" % ", ".join([k for k in jd.keys() if k != "trades"]))
    before = remain_of(jd)
    if before < 0:
        log("接口没返回刷新次数字段，改用 has_refreshed 判断")
        before = 0 if jd.get("has_refreshed") else 1
    log("剩余刷新次数：%d" % before)

    # ===== 计算冷却（一次刷新后 1 小时内不能再刷）=====
    # 服务端返回：now_time = 服务端当前时刻，next_time = 上次刷新时刻
    CD_SEC = 3600
    try:
        srv_now = int(jd.get("now_time") or 0)
    except Exception:
        srv_now = 0
    try:
        last_ref = int(jd.get("next_time") or 0)
    except Exception:
        last_ref = 0
    # next_time = 服务端算好的「下次可刷时间」
    #   - next_time > now_time  -> 还在冷却，差值就是剩余秒数
    #   - next_time <= now_time -> 已过冷却，现在就能刷
    if srv_now and last_ref:
        if last_ref > srv_now:
            cd_left = last_ref - srv_now
        else:
            cd_left = 0
    else:
        cd_left = 0
        log("没拿到 now_time/next_time，无法判断冷却")

    def _fmt(ts):
        if not ts:
            return "?"
        try:
            return time.strftime("%m-%d %H:%M:%S", time.localtime(ts))
        except Exception:
            return str(ts)

    if last_ref:
        log("下次可刷：%s" % _fmt(last_ref))
    if cd_left > 0:
        log("冷却中：还需等 %d 分 %d 秒（到 %s）"
            % (cd_left // 60, cd_left % 60, _fmt(last_ref)))
    else:
        log("冷却已过，现在可以刷")

    can = (before > 0) and (cd_left <= 0)

    # 本地记忆：查询到的状态先落盘（source=query）
    save_shop_state(path, jd, before, source="query",
                    t_mid=(raw or {}).get("__t_mid"))

    if dry:
        print(json.dumps({"ok": True, "dry": True,
                          "remain_before": before, "refreshed": 0,
                          "remain_after": before,
                          "cooldown_left": cd_left,
                          "can_refresh": can,
                          "last_refresh_ts": last_ref,
                          "server_now_ts": srv_now,
                          "log": LOGS}, ensure_ascii=False))
        return 0

    if before <= 0:
        log("没有剩余次数")
        print(json.dumps({"ok": True, "remain_before": 0, "refreshed": 0,
                          "remain_after": 0, "cooldown_left": cd_left,
                          "can_refresh": False, "log": LOGS}, ensure_ascii=False))
        return 0

    if cd_left > 0:
        log("不到时间，本次不刷新")
        print(json.dumps({"ok": True, "remain_before": before, "refreshed": 0,
                          "remain_after": before, "cooldown_left": cd_left,
                          "can_refresh": False,
                          "next_allowed": _fmt(last_ref),
                          "log": LOGS}, ensure_ascii=False))
        return 0

    # ===== 只刷【一】次（有 1 小时冷却，不能连刷）=====
    log("开始刷新（1 次）...")
    r2 = R.call(cookie, chart_id, "Shop.RefreshShopGoods")
    if not r2:
        log("刷新调用失败")
        print(json.dumps({"ok": False, "msg": "刷新调用失败",
                          "remain_before": before, "refreshed": 0,
                          "remain_after": before, "log": LOGS}, ensure_ascii=False))
        return 1

    # 看调用返回里有没有报错
    err = ""
    if isinstance(r2, dict):
        err = r2.get("sMsg") or ""
        ir = r2.get("iRet")
        if ir not in (0, None) and err:
            log("服务端说：%s (iRet=%s)" % (err, ir))

    time.sleep(1.5)
    jd2, raw2 = query(cookie, chart_id)
    after = remain_of(jd2) if jd2 else -1
    if after < 0:
        after = max(0, before - 1)
    else:
        log("刷后剩余：%d" % after)

    # 用最新的服务端数据算下次可刷时间
    nxt_ts = 0
    try:
        sn = int((jd2 or {}).get("now_time") or 0)
        lr = int((jd2 or {}).get("next_time") or 0)
        if sn and lr:
            nxt_ts = lr
            log("下次可刷：%s" % _fmt(nxt_ts))
    except Exception:
        pass

    save_shop_state(path, jd2 or jd, after, source="refresh",
                   t_mid=(raw2 or {}).get("__t_mid"))

    log("完成：刷了 1 次，剩余 %d" % after)
    print(json.dumps({"ok": True, "remain_before": before, "refreshed": 1,
                      "remain_after": after,
                      "cooldown_left": CD_SEC,
                      "next_allowed_ts": nxt_ts,
                      "next_allowed": _fmt(nxt_ts) if nxt_ts else "",
                      "server_msg": err,
                      "log": LOGS}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
