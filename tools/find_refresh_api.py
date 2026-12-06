PATH = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
content = open(PATH, encoding="utf-8", errors="replace").read()

# 找 Shop.RefreshShopGoods 定义所在模块的开头，定位 actId(n) 和 flowToken(r) 的赋值
start = content.find("Shop.RefreshShopGoods")
print("Shop.RefreshShopGoods @", start)
# 往前找模块边界（找最近的 "define(" 或 "actId" 定义）
seg_start = max(0, start - 4000)
seg = content[seg_start:start + 600]
# 打印片段，去掉多余空白
print("=== 模块片段 ===")
print(seg.replace("\n", " "))

print("\n=== 搜索 actId/flowToken 相关赋值 ===")
import re
for m in re.finditer(r"(?:actId|flowToken)[:=]\s*[\"']?([A-Za-z0-9_]+)", seg):
    print(m.group(0), "|", content[seg_start + m.start():seg_start + m.start() + 120].replace("\n", " "))
