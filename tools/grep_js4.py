import re

FILE = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
data = open(FILE, "rb").read()


def show(name, idx, before=300, after=1500):
    lo = max(0, idx - before)
    hi = min(len(data), idx + after)
    txt = data[lo:hi].decode("gbk", "replace").replace("\n", " ")
    print("\n### " + name + " @" + str(idx))
    print(txt)


print("===== actIdMap / flowTokenMap =====")
for m in re.finditer(rb"actIdMap", data):
    show("actIdMap", m.start())

print("\n\n===== flowTokenMap =====")
for m in re.finditer(rb"flowTokenMap", data):
    show("flowTokenMap", m.start(), 100, 900)

print("\n\n===== request: function (milo) =====")
for m in re.finditer(rb"request\s*:\s*function|request=function|exports\.request", data):
    show("request", m.start(), 100, 2000)
    break
