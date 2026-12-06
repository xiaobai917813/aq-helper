import os
import sys

ROOTS = [
    r"F:\Users\34067\Documents\Tencent Files\3406796119\nt_qq\nt_data\wmpf\WmpfCache",
    r"F:\Users\34067\Documents\Tencent Files\3406796119\nt_qq\nt_data\wmpf\web\profiles",
]
NEEDLES = [
    b"ams.game.qq.com",
    b"sIdeToken",
    b"iChartId",
    b"\xe7\xad\xbe\xe5\x88\xb0",  # 签到 utf-8
]
MAX = 40 * 1024 * 1024

hits = 0
for root in ROOTS:
    if not os.path.isdir(root):
        continue
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(fp) > MAX:
                    continue
                with open(fp, "rb") as f:
                    data = f.read()
            except Exception:
                continue
            found = [n for n in NEEDLES if n in data]
            if found:
                print("HIT", fp, os.path.getsize(fp), [x.decode("utf-8", "replace") for x in found])
                hits += 1
                if hits >= 40:
                    sys.exit(0)
print("done, hits=", hits)
