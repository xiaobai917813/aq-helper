# 从 mitmproxy 抓包记录里提取最新 Cookie，写入配置文件
# 用法：
#   python aq_capture_cookie.py                          # 写入 config\aq_cookie.json（默认）
#   python aq_capture_cookie.py --account 新号名          # 写入 config\aq_cookie_新号名.json
#   python aq_capture_cookie.py <capture.jsonl> --account 新号名
# 退出码：0=更新成功，2=没抓到新请求

import json
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "aq-http-%s.log" % time.strftime("%Y%m%d"))

# 只认这些关键字段，避免抓到登录前的旧 cookie
REQUIRED = ("openid", "access_token", "acctype")


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def parse_args():
    since = None
    if "--since" in sys.argv:
        try:
            since = sys.argv[sys.argv.index("--since") + 1]
        except Exception:
            since = None
    capture = None
    account = None
    i = 1
    while i < len(sys.argv):
        a = sys.argv[i]
        if a == "--account" and i + 1 < len(sys.argv):
            account = sys.argv[i + 1]
            i += 2
        elif a == "--since" and i + 1 < len(sys.argv):
            i += 2                       # ★ 跳过 --since 和它的值
        elif a in ("--json", "--quiet"):
            i += 1                       # 跳过纯开关参数
        else:
            capture = a
            i += 1
    if not capture:
        capture = os.path.join(BASE_DIR, "tools", "capture.jsonl")
    return capture, account, since


NICK_KEYS = ("nick", "nickname", "nick_name", "roleName", "role_name",
             "playerName", "player_name", "rolename", "nickName", "name")


def sniff_nick(capture):
    """扫抓包记录，找角色名/昵称。返回 (nick, 来源url) 或 (None, None)。"""
    import re as _re
    if not os.path.exists(capture):
        return None, None
    for line in open(capture, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        url = r.get("url") or ""
        # 只扫 AMS 后端 + 小程序页面数据
        if "ams.game.qq.com" not in url and "servicewechat" not in url:
            continue
        body = r.get("resp_body") or ""
        if not body or len(body) > 200000:
            continue
        # 逐 key 匹配（避免把 "name": "" 之类无关字段当真）
        for k in NICK_KEYS:
            for m in _re.finditer(r'"%s"\s*:\s*"([^"]{1,40})"' % _re.escape(k), body):
                val = m.group(1).strip()
                # 过滤明显不是名字的
                if not val or val.lower() in ("null", "none", "true", "false"):
                    continue
                if val.startswith("http") or val.endswith(".png") or val.endswith(".jpg"):
                    continue
                if _re.fullmatch(r"[0-9A-Fa-f]{16,}", val):
                    continue
                return val, url
    return None, None


def main():
    capture, account, since = parse_args()
    if account:
        config = os.path.join(CONFIG_DIR, "aq_cookie_%s.json" % account)
    else:
        config = os.path.join(CONFIG_DIR, "aq_cookie.json")
    log("目标配置: %s" % os.path.basename(config))

    if not os.path.exists(capture):
        log("抓包文件不存在: %s" % capture)
        return 2

    best = None  # (t, cookie, host)
    for line in open(capture, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        host = r.get("host") or ""
        if "ams.game.qq.com" not in host:
            continue
        h = r.get("req_headers") or {}
        raw = None
        for k, v in h.items():
            if k.lower() == "cookie":
                raw = v
                break
        if not raw:
            continue
        # 关键修复：分号分隔（逗号格式服务端解析失败）
        cookie = raw.replace(", ", "; ").replace(",", ";")
        parts = {p.split("=", 1)[0].strip(): True for p in cookie.split(";") if "=" in p}
        if not all(k in parts for k in REQUIRED):
            continue
        t = r.get("t") or ""
        if since and t and t < since:      # ★ 只要本次抓包开始之后的
            continue
        if best is None or t >= best[0]:
            best = (t, cookie, host)

    if not best:
        if since:
            log("❌ 从 %s 之后没有捕获到新的 AMS 请求" % since)
            log("   → 请在小程序里【点一下任意页面】再重试（比如底部「商店」）")
            log("   → 小程序点完要等 2~3 秒让请求发出去")
        else:
            log("抓包记录里没有可用的 Cookie（未捕获到登录后的 AMS 请求）")
        return 3

    t, cookie, host = best
    old = {}
    if os.path.exists(config):
        try:
            with open(config, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = {}

    if old.get("cookie") == cookie:
        log("Cookie 无变化（仍是 %s 的）" % t)
        return 0

    # 嗅探角色名（抓到就存，抓不到不影响）
    try:
        nick, nick_src = sniff_nick(capture)
    except Exception as e:
        nick, nick_src = None, "嗅探异常 %r" % (e,)
    cfg = {
        "account": account or old.get("account") or os.path.splitext(os.path.basename(config))[0],
        "cookie": cookie,
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": "mitmproxy capture %s %s" % (t, host),
        "note": "Cookie 必须用分号分隔（mitmproxy 显示逗号是合并假象，逗号会解析失败返回 101）",
        "nick": nick or (old.get("nick") or ""),
    }
    if nick:
        log("★ 嗅探到角色名: %s" % nick)
    else:
        log("未嗅探到角色名（抓包记录里没有含名字的响应）")
    with open(config, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    log("Cookie 已更新 -> %s（来源 %s）" % (os.path.basename(config), t))
    log("前缀: %s..." % cookie[:60])
    return 0


if __name__ == "__main__":
    sys.exit(main())
