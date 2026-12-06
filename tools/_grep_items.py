import re
P = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
c = open(P, encoding="utf-8", errors="replace").read()
print("size:", len(c))
# 找 sell_item_id 附近是否有 name 字段
for kw in ["sell_item_id", "exchange_item_id", "itemName", "item_name", "goodsName", "goods_name", "道具", "商品名"]:
    idx = 0; n = 0
    while n < 2:
        i = c.find(kw, idx)
        if i < 0: break
        print("\n[%s @%d] %s" % (kw, i, c[max(0,i-200):i+260].replace("\n"," ")))
        idx = i + len(kw); n += 1
# 找形如 {201100041 或 201100041: 的映射
m = re.findall(r"(\d{9})\s*:\s*[\"'][^\"']{2,20}[\"']", c)
print("\nID->名称 候选映射数:", len(m), m[:10])
