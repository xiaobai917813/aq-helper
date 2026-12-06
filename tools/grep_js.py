import os
import sys

ROOT = r"E:\deepseek6\tools\aq_app_extracted"
NEEDLES = [
    b"comm.ams.game.qq.com",
    b"/ide/",
    b"sIdeToken",
    b"iChartId",
    "签到".encode("utf-8"),
    b"signIn",
    b"signin",
    b"doSign",
]

for dirpath, dirnames, filenames in os.walk(ROOT):
    for fn in filenames:
        if not (fn.endswith(".js") or fn.endswith(".json")):
            continue
        fp = os.path.join(dirpath, fn)
        try:
            data = open(fp, "rb").read()
        except Exception:
            continue
        for needle in NEEDLES:
            start = 0
            count = 0
            while True:
                idx = data.find(needle, start)
                if idx < 0:
                    break
                count += 1
                lo = max(0, idx - 250)
                hi = min(len(data), idx + 350)
                snippet = data[lo:hi].decode("utf-8", "replace").replace("\n", " ")
                print("### FILE:", fp.replace(ROOT, ""), "NEEDLE:", needle, "at", idx)
                print(snippet)
                print()
                start = idx + len(needle)
                if count >= 6:
                    break
