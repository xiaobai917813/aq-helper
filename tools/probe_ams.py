import json
import urllib.request
import urllib.parse

CAP = r"E:\deepseek6\tools\capture.jsonl"

# 找到 ams 请求的 cookie
cookie = None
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
                cookie = v
                break
    if cookie:
        break

print("COOKIE:", (cookie or "")[:300])
if not cookie:
    raise SystemExit("no cookie")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 NetType/WIFI MiniProgramEnv/Windows WindowsWechat/WMPF XWEB/14655"


def get(url, extra_headers=None):
    headers = {
        "Cookie": cookie,
        "User-Agent": UA,
        "Referer": "https://servicewechat.com/wx80f36a4e7fe0cdd0/35/page-frame.html",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, resp.read().decode("utf-8", "replace")


for act in ["32_DUMvS6", "55_uMBqb4"]:
    url = "https://comm.ams.game.qq.com/ide/page/" + act
    try:
        status, body = get(url)
        print("\n=== /ide/page/%s status=%s" % (act, status))
        print(body[:3000])
    except Exception as e:
        print("\n=== /ide/page/%s ERROR: %r" % (act, e))
