import json

path = r"E:\deepseek6\tools\capture.jsonl"
with open(path, encoding="utf-8") as f:
    rows = [json.loads(l) for l in f if l.strip()]

print("total:", len(rows))
for i, r in enumerate(rows):
    print(i, r.get("t"), r.get("kind"), r.get("method"), r.get("status"), r.get("host"), "|", (r.get("url") or "")[:180])
