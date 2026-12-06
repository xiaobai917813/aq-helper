import os
import re

ROOT = r"E:\deepseek6\tools\aq_app_extracted"
FILE = os.path.join(ROOT, "app-service.js")
data = open(FILE, "rb").read()


def show(name, idx, before=500, after=1200):
    lo = max(0, idx - before)
    hi = min(len(data), idx + after)
    txt = data[lo:hi].decode("gbk", "replace").replace("\n", " ")
    print("\n### " + name + " @" + str(idx))
    print(txt)


for m in re.finditer(rb"FindDailySignIn", data):
    show("FindDailySignIn", m.start())

print("\n\n===== activityId assignments =====")
cnt = 0
for m in re.finditer(rb'activityId\s*:\s*[A-Za-z0-9_."]{1,40}', data):
    try:
        print("@", m.start(), m.group(0).decode("gbk", "replace"))
        cnt += 1
    except Exception:
        pass
    if cnt > 30:
        break

print("\n\n===== flowToken strings =====")
for m in re.finditer(rb'flowToken\s*[:=]\s*"([^"]{1,40})"', data):
    print("@", m.start(), m.group(1).decode("gbk", "replace"))
