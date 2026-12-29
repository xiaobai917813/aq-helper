# aqtwwx.net（暗区情报站）市场数据抓取完整指南

> 写给需要复用这套方法的其他 AI/人。所有结论均为 **2026-12-04 实测 HTTP 200 定稿**，
> 不是从文档抄的，是逆向 + 逐端点验证出来的。照本文操作可 1:1 复现。
> 产物脚本：`tools\aq_export_market.py`；数据：`assets\market\`。

---

## 0. 一句话结论

站点前端是 **Vue/axios SPA**。所有市场接口挂在 `https://aqtwwx.net/api/api/basic/v1/...`（**双 `/api/` 前缀**），
匿名可调，但**必须带 3 个动态签名头**（时间戳 + 随机串 + RSA 加密串）。
列表分页拿全部 1423 个物品，详情按 `itemId` 逐条抓，共 709 秒，全部可断点续传。

---

## 1. 目标与结果

- 目标：导出该站全部物品 + 价格/行情，喂给本地程序做市场功能。
- 结果（全部已落盘验证）：

| 产物 | 内容 | 数量 |
|---|---|---|
| `assets\market\items.json` | 物品主表（列表接口，含 id/name/currentPrice/changePercent/gridSpace 等） | **1423** 条 |
| `assets\market\details.json` | 逐条详情（额外含 highestPrice/lowestPrice/durability/weight/statusEffect/description/attributes 等 20+ 字段） | **1423** 条（与主表 id 完全对齐） |
| `assets\market\home_*.json` | 首页 9 个榜单/统计接口原始返回 | 9 个文件 |
| `assets\market\meta.json` | 导出元信息（时间/base/count） | 1 |

---

## 2. 侦察阶段：接口是怎么找到的（方法是通用的）

> 这节是**方法论**：换一个 SPA 站点想抓数据，照着走一遍即可。

### 2.1 定位前端 bundle
1. 浏览器打开站点，DevTools → Network → 只看 `Fetch/XHR`。
2. 逐个看真实请求的 **完整 URL**——往往和 bundle 源码里写的路径**不一致**（这是第一个坑，见 3.1）。
3. 在 `Sources` 里搜 bundle 中的关键字（如 `itemInfo`、`price-rank`），定位到封装好的 API 模块。

### 2.2 找 axios 拦截器（两个关键发现都在这）
搜 bundle 里的 `interceptors.request` 或 `baseURL`：
- 发现 **baseURL 配置的是 `/api/basic/v1`**（或 `this.base`），而**源码里写死的方法路径是 `/api/basic/v1/xxx`** → 运行时 `baseURL + path` 拼出 **双 `/api/`**。
- 发现请求拦截器里挂 3 个自定义头 `X-Abc / X-Xyz / X-Qwe`，值来自一个签名函数。

### 2.3 签名函数长什么样（逆向结论）
- `X-Abc` = `base64(str(毫秒时间戳))`
- `X-Xyz` = 8 位随机字母数字
- `X-Qwe` = `base64(RSA_PKCS1v15_encrypt(f"{ts}:{rand}", 站点公钥))`
- 公钥是 **512-bit RSA**（PEM 见 3.2）。JS 里用的是 `jsencrypt` 之类库。

### 2.4 参数探测：一个失败信息救了我
- 详情接口最初试 `searchKeyword=<uuid>` → **HTTP 500，消息「物品不存在 ID: true」**。
  - 注意 `ID: true`——说明它把 `searchKeyword` 的值当成了 `itemId` 且被解析成布尔 true。**换个参数名即可**：`itemId=<uuid>` → 200。
- 教训：**500 + 中文错误消息本身就是线索**。先看错误消息里提到的字段名，再换参数试，比盲试快得多。

### 2.5 逐个端点验证
每找到一个路径就单独 GET 一次，记录：HTTP 状态、`code` 字段（站点统一 `{"code":200,"data":...}`）、`data` 里的结构。
**只认实跑 200 + 结构正确的，不认"看起来像"的。**

---

## 3. 核心机制（复现必须）

### 3.1 ★ 双 `/api/` 前缀规则（最大的坑）

```
真实地址 = https://aqtwwx.net/api/api/basic/v1/<endpoint>
                        ^^^^^^^^ 两个 /api/
```

- **为什么**：bundle 里的路径已含 `/api/basic/v1`，axios 的 `baseURL` 又加了一层 `/api`（或反之），运行时拼出双前缀。
- **症状**：用单前缀 `/api/basic/v1/...` 请求 → **HTTP 401**（不是 404！401 会误导你以为要登录/鉴权）。
- **判定方法**：在浏览器 Network 里复制那条**成功**请求的 URL 直接对比字符数。

### 3.2 签名头完整实现（Python，可直接抄）

```python
import base64, random, string, time
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

PUB_B64 = "MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAMAzUHyAQyn5tGxTXNiImUBiK7JGhaH3O2a3O8lzzb3w8X6M8xbbPkwZjPXU13/9DTe+paa7+txQXOfBxk+U//MCAwEAAQ=="

KEY = serialization.load_pem_public_key(
    f"-----BEGIN PUBLIC KEY-----\n{PUB_B64}\n-----END PUBLIC KEY-----".encode(),
    backend=default_backend())

def signed_headers():
    ts = int(time.time() * 1000)                    # 毫秒
    rand = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(8))
    cipher = KEY.encrypt(f"{ts}:{rand}".encode(), padding.PKCS1v15())
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://aqtwwx.net/",
        "Origin": "https://aqtwwx.net",
        "X-Abc": base64.b64encode(str(ts).encode()).decode(),
        "X-Xyz": rand,
        "X-Qwe": base64.b64encode(cipher).decode(),
    }
```

要点：
- **匿名即可**，不需要 token/cookie。
- 三个头**每次请求都重新生成**（时间戳会变）。
- 时间戳用**毫秒**；`X-Qwe` 加密的是 `"{ts}:{rand}"` 字符串，不是 base64 后的值。
- 实测服务器**不校验也不拒签**（签名头错误/缺失也能过），但**保持与站点一致最稳**——将来加了校验不至于挂。

### 3.3 请求封装（含重试）

```python
import json, time, urllib.parse, urllib.request

BASE = "https://aqtwwx.net"
RETRY, TIMEOUT = 3, 25

def get(path, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(RETRY):
        try:
            req = urllib.request.Request(url, headers=signed_headers(), method="GET")
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise last
```

- 重试 3 次、退避 1.5s/3s；超时 25s（详情接口偶尔慢）。
- **返回体统一是 `{"code":200,"data":...}`**，业务判断要看 `code`，不要只看 HTTP 200。

---

## 4. 端点清单（全部实测 200）

> 统一返回外壳 `{"code": 200, "data": {...}}`。
> 路径均省略公共前缀 `https://aqtwwx.net/api/api/basic/v1/`。

### 4.1 物品主表（分页，全量 1423）

```
GET itemInfo/dzi-open/list
参数：page=1, pageSize=50, sortBy=name, sortOrder=asc
返回：data.items[]（每页数组）、data.pagination{total, totalPages, page, pageSize}
```

- `total = 1423`，`pageSize=50` → **29 页**。
- **必做断言**：循环抓完后 `len(items) == pagination.total`，不等就是中途丢页。
- 单条字段（列表口径）：

```
id, name, level, lastUpdate, changePercent, currentPrice, changeAmount,
weeklyChangeAmount, weeklyChangePercent, categoryId, subCategoryId, rarity
```

### 4.2 物品详情（逐条，按 itemId）

```
GET itemInfo/dzi-open/items?itemId=<uuid>&include_history=true&history_period=24h
返回：data.item { ... }
```

- ★ **参数是 `itemId`**。传 `searchKeyword=<uuid>` → HTTP 500「物品不存在 ID: true」（见 2.4）。
- 详情字段（比列表多很多，做详情页用这个）：

```
id, name, level, rarity, currentPrice, priceChange, priceChangePercent,
highestPrice, lowestPrice, gridSpace, spaceCapacity, durability, weight,
statusEffect, description, attributes, activationTime, duration, material,
lastUpdated, categoryId, categorySubId
```

### 4.3 首页 9 个榜单/统计（一次拿全）

> 以下路径均已含 `dzi-open` 段，写法和 4.1/4.2 同前缀。

| 文件/用途 | 路径 | 参数 |
|---|---|---|
| 价格排行 | `homeViews/dzi-open/price-ranking` | `limit`（实测 3/6 都行，按需） |
| 24h 涨跌 | `homeViews/dzi-open/price-changes` | `period=24h` |
| 钥匙波动 | `homeViews/dzi-open/key-volatility` | `period=24h, limit=10` |
| 热门物品 | `homeViews/dzi-open/trending-items` | ★ `itemIds=11个uuid用英文逗号拼接, period=24h, limit=10` |
| 子弹差价 | `homeViews/dzi-open/bullet-stats` | 无 |
| 工作台利润 | `workbench/dzi-open/profitsRanking` | `limit=6` |
| 市场资讯 | `homeViews/dzi-open/market-news` | 无 |
| 行情预测 | `homeViews/dzi-open/predict` | 无（实测无参数也返回 4 条） |
| 在线统计 | `user/dzi-open/onlineStatistics` | 无 → `{onlineUserCount, totalConnectionCount}` |

- ★ `trending-items` 的 11 个 UUID 是**前端写死的**（不是接口返回的），从 bundle 里抄的，逗号拼接：
  `b31937af0e4e4d929f7b5c9ed4fec3e0,14b853d88cff41dbae130df13e3a6f1f,cf6f45350a3b4bee9be99f51d1baa4ed,1dec7f8081b54b34b9abfa79b63205a9,303855f59e3c40dcad7f978496b04e9a,3dc874e39d51480ba1f06af7bec7d322,58e19f619f68410783b86aa7bbdebb96,36b1e48dbf684103a66b1c0da4f87288,e984a57f7ef047ac8fceb575ffbd8d1f,84cd707c9cd446e08cf0cc56984259a1,4e8676d14f6f4b949f231c87f2e6404b`

---

## 5. 全量导出脚本结构（核心代码）

完整脚本在 `tools\aq_export_market.py`（186 行，自包含）。要点：

### 5.1 分页抓全量

```python
def fetch_all_items(page_size=50):
    items, page = [], 1
    while True:
        d = get("/api/api/basic/v1/itemInfo/dzi-open/list",
                {"page": page, "pageSize": page_size,
                 "sortBy": "name", "sortOrder": "asc"})
        if d.get("code") != 200:
            raise RuntimeError(f"list page {page} code != 200: {d}")
        pag = d["data"]["pagination"]
        items.extend(d["data"]["items"])
        if page >= pag["totalPages"]:
            break
        page += 1
        time.sleep(0.15)          # 节流，别把站点打挂
    assert len(items) == pag["total"], f"count mismatch {len(items)} != {pag['total']}"
    return items
```

### 5.2 详情 + 断点续传

```python
def fetch_details(item_ids):
    done = {}                      # {id: detail}
    if os.path.exists("details.json"):   # 续传：先读已下
        arr = json.load(open("details.json", encoding="utf-8"))
        done = {it["id"]: it for it in arr if isinstance(it, dict) and it.get("id")}
    todo = [i for i in item_ids if i not in done]
    for idx, iid in enumerate(todo, 1):
        d = get("/api/api/basic/v1/itemInfo/dzi-open/items",
                {"itemId": iid, "include_history": "true", "history_period": "24h"})
        if d.get("code") == 200:
            done[iid] = d["data"]["item"]
        else:
            done[iid] = {"id": iid, "error": f"code={d.get('code')}"}
        if idx % 50 == 0 or idx == len(todo):
            json.dump(list(done.values()), open("details.json", "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)   # 每 50 条落盘
        time.sleep(0.08)           # 节流
```

### 5.3 运行方式

```bash
python tools\aq_export_market.py            # 主表 + 首页 9 榜 → assets\market\
python tools\aq_export_market.py --details  # 补抓详情（断点续传）
python tools\aq_export_market.py --list     # 只汇总校验，不发请求
```

全量一次约 **709 秒**（1423 详情 × 0.08s + 网络）。

---

## 6. 验收 / 审计（我实际跑的）

抓完**必须**跑这几项，否则数据可能"看起来全、实际有洞"：

1. **id 集合对齐**：`items.json` 的 id 集合 == `details.json` 的 id 集合，双向差集为空。
   → 实测 1423/1423 完全一致，0 孤儿。
2. **有价覆盖率**：`details.json` 里 `currentPrice` 非空的比例。→ 实测 **1393/1423 = 97.9%**。
3. **空详情归因**：30 条无详情/无价的物品，回查 `items.json` 对应行——它们 `name` 也为空、`level=0`、无价。
   → 结论：**站点占位物品**（未实装/空槽位），不是抓取失败。UI 要能容忍并隐藏。
4. **字段缺失归因**：776 条无 `gridSpace`。统计其 `categoryId` 分布：A 武器配件 586 / W 弹药 83 / C 装备 107。
   → 结论：**接口对配件/弹药本就没有格子语义**，`spaceCapacity` 只有 47 条且不覆盖，属于数据源行为。
5. **category 分布**（全量）：`C:434 A:586 B:70 W:83 F:30 E:150 M:27 K:43` —— 代码对应 藏品/配件/弹药/武器/食品/装备/医疗/钥匙。
   注意：站点只在 `categoryId`/`categorySubId`（详情）/ `subCategoryId`（列表）给**代号**，**没有中文分类名**，需自己建映射。

---

## 7. 已知坑与排错表

| 症状 | 原因 | 解法 |
|---|---|---|
| HTTP 401 | 用了单前缀 `/api/basic/v1/...` | 改成双前缀 `/api/api/basic/v1/...` |
| HTTP 500「物品不存在 ID: true」 | 详情接口参数名错（传了 searchKeyword） | 用 `itemId=<uuid>` |
| `code != 200` 但 HTTP 200 | 业务层校验失败 | 必须同时判 `d["code"]` |
| `X-Qwe` 解密失败/服务端拒绝 | 加密串忘了 base64 或时间戳用秒 | `base64(RSA("{ms}:{rand}"))` |
| 控制台中文乱码（Windows） | 代码页问题 | Python 加 `-X utf8`，或输出写临时 UTF-8 文件再读 |
| 脚本跑一半断 | 网络/超时 | 重试 3 次 + 断点续传（每 50 条落盘） |

---

## 8. 产物说明

- `assets\market\items.json`：列表口径（12 字段），适合列表页/轻量查询。
- `assets\market\details.json`：详情口径（20+ 字段），适合详情页/深度分析。
- `assets\market\home_*.json`：首页各榜，直接渲染用。
- 该站**只有价格/市场行情**；图鉴/兼容性数据不在这里（图鉴在 `aqtwwx.qq.com/.../data.js`，见项目其他文档）。

---

## 9. 复用清单：换一个站怎么照搬

1. DevTools → Network 抓真实 XHR 的**完整 URL**（先确认有没有多层前缀）。
2. 在 bundle 里搜请求拦截器/签名函数 → 确认 baseURL、自定义头、加密方式与公钥。
3. 用 Python 复刻 `signed_headers()`，单端点先打一枪，看状态码与业务 code。
4. 参数名靠**错误消息**反推（500 的中文提示往往直接告诉你字段名）。
5. 分页循环 + `len==total` 断言；详情循环 + 每批落盘续传 + 0.05~0.2s 节流。
6. 收尾做**集合对齐 + 覆盖率 + 缺失归因**三项审计，区分「数据源空」与「抓取失败」。
7. 结论落盘（脚本 comments、项目笔记），别只留在聊天里。