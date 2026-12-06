import os
import re
import sys

ROOT = r"E:\deepseek6\tools\aq_app_extracted"
FILE = os.path.join(ROOT, "app-service.js")

data = open(FILE, "rb").read()
print("size:", len(data))


def show(name, idx, before=400, after=900):
    lo = max(0, idx - before)
    hi = min(len(data), idx + after)
    raw = data[lo:hi]
    try:
        txt = raw.decode("gbk", "replace")
    except Exception:
        txt = raw.decode("utf-8", "replace")
    txt = txt.replace("\n", " ")
    print("\n### " + name + " @" + str(idx))
    print(txt)


# 1) 所有 method: "..." 出现
for m in re.finditer(rb'method\s*:\s*"([a-zA-Z0-9_./\-]{2,60})"', data):
    try:
        val = m.group(1).decode()
    except Exception:
        continue
    print("METHOD ->", val, "@", m.start())

# 2) runSignFn 附近
for m in re.finditer(rb"runSignFn", data):
    show("runSignFn", m.start())
    break

# 3) chartId 赋值
for m in re.finditer(rb"chartId", data):
    show("chartId", m.start(), 200, 400)
    if m.start() > 1100000:
        break
