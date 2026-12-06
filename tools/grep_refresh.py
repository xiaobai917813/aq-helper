import re

PATH = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
content = open(PATH, encoding="utf-8", errors="replace").read()
print("文件长度:", len(content))

# 搜索与"刷新商店"相关的关键词
kws = ["Refresh", "refresh", "刷新", "RefreshShop", "DalyShop", "DailyShop", "dailyShop", "shopRefresh", "ShopRefresh"]

seen = set()
for kw in kws:
    idx = 0
    count = 0
    while count < 8:
        idx = content.find(kw, idx)
        if idx < 0:
            break
        snippet = content[max(0, idx - 120):idx + 260].replace("\n", " ").replace("\r", " ")
        # 去重
        key = snippet[:80]
        if key not in seen:
            seen.add(key)
            print("\n[%s @ %d] %s" % (kw, idx, snippet))
        idx += len(kw)
        count += 1
