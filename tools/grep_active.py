PATH = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
content = open(PATH, encoding="utf-8", errors="replace").read()

print("=== 关键词搜索 ===")
for kw in ["activeData", "activeScore", "ActiveScore", "activeReward", "receiveActive", "Active", "活跃度", "McQfxe", "weekReward", "WeekRewards"]:
    idx = 0
    count = 0
    while count < 3:
        i = content.find(kw, idx)
        if i < 0:
            break
        print("\n[%s @ %d] %s" % (kw, i, content[max(0, i - 180):i + 320].replace("\n", " ")))
        idx = i + len(kw)
        count += 1
