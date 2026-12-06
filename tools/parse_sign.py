import json

CAP = r"E:\deepseek6\tools\capture.jsonl"
rows = []
for line in open(CAP, encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    try:
        rows.append(json.loads(line))
    except Exception:
        pass

print("total:", len(rows))
# 只找 12:54 之后的 comm.ams 请求
for r in rows:
    if r.get("host") != "comm.ams.game.qq.com":
        continue
    t = r.get("t", "")
    if t < "12:54":
        continue
    print("=" * 110)
    print(t, r.get("method"), r.get("url"), "status=", r.get("status"))
    print("REQ_BODY:", (r.get("req_body") or "")[:1200])
    print("RESP:", (r.get("resp_body") or "")[:800])
    h = r.get("req_headers") or {}
    for k, v in h.items():
        if k.lower() in ("cookie", "referer", "content-type", "user-agent"):
            print("%s: %s" % (k, v[:800]))
