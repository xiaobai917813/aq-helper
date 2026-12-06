import json
import sys

path = r"E:\deepseek6\tools\capture.jsonl"
rows = []
with open(path, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            pass

print("total entries:", len(rows))
print()
for r in rows:
    host = r.get("host", "")
    if "ams" in host or "game.qq.com" in host:
        print("=" * 100)
        print(r.get("t"), r.get("kind"), r.get("method"), r.get("url"))
        print("status:", r.get("status"))
        rb = r.get("req_body") or ""
        if rb:
            print("--REQ BODY--")
            print(rb[:3000])
        sb = r.get("resp_body") or ""
        if sb:
            print("--RESP BODY--")
            print(sb[:3000])
        h = r.get("req_headers") or {}
        interesting = {k: v for k, v in h.items() if k.lower() in ("cookie", "referer", "content-type", "x-requested-with", "user-agent", "origin", "sign", "x-token", "token")}
        print("--HEADERS--", json.dumps(interesting, ensure_ascii=False)[:1500])
