PATH = r"E:\deepseek6\tools\aq_app_extracted\app-service.js"
content = open(PATH, encoding="utf-8", errors="replace").read()

# 找 utils/milo.js 模块
idx = content.find('define("utils/milo.js"')
print("milo.js @", idx)
if idx > 0:
    seg = content[idx:idx + 3000]
    print(seg.replace("\n", " ")[:3000])
else:
    # 退而求其次：搜 request 定义
    for kw in ["exports.request", "function request", "request:function", "oDatas"]:
        i = content.find(kw)
        print("\n[%s @ %d]" % (kw, i))
        if i > 0:
            print(content[max(0, i - 200):i + 800].replace("\n", " "))
