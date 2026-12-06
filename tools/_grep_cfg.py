P = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
c = open(P, encoding="utf-8", errors="replace").read()
# 定位 config/shop/config.js
i = c.find('currentFile:\'pages/shop/config.js\'')
seg = c[max(0,i-4000):i]
j = seg.rfind('define("pages/shop/config.js"')
if j < 0:
    j = 0
seg = seg[j:]
print("== config.js 片段 ==")
print(seg[:4000])
