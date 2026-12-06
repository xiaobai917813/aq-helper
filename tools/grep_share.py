PATH = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
content = open(PATH, encoding="utf-8", errors="replace").read()

# 1) 完整导出列表（apis/shop.js）
start = content.find('define("apis/shop.js"')
end = content.find('currentFile:\'apis/shop.js\'', start)
seg = content[start:end]
print("=== apis/shop.js 全部导出 ===")
import re
for m in re.finditer(r"exports\.(\w+)\s*=\s*function[^}]*?flowToken:\"(\w+)\"", seg):
    print("  %-32s flowToken=%s" % (m.group(1), m.group(2)))
for m in re.finditer(r"exports\.(\w+)\s*=\s*function[^}]*?method:\"(\w+)\"[^}]*?flowToken:(\w+)", seg):
    print("  %-32s method=%s flowToken=%s" % (m.group(1), m.group(2), m.group(3)))

# 2) 搜索分享相关
print("\n=== 分享相关关键词 ===")
for kw in ["sKGfsE", "shareAppMessage", "onShareAppMessage", "showShareMenu", "shareTask", "taskShare", "分享"]:
    idx = 0
    count = 0
    while count < 4:
        i = content.find(kw, idx)
        if i < 0:
            break
        print("\n[%s @ %d] %s" % (kw, i, content[max(0, i - 150):i + 250].replace("\n", " ")))
        idx = i + len(kw)
        count += 1
