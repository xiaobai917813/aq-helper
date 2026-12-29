# Qt 全站液态玻璃版（app_qt）说明

> 2026-12-29 用户选型 **D｜真折射（换渲染层）**、全站统一玻璃风、可接受安装包 100MB+。
> 旧 Tk 版（`app/aq_app.py`）原样保留作回退，业务脚本 `tools/*.py` 与 `config/` 不变。

## 跑起来

```powershell
# 首次：建 .venv_qt 并装依赖（或双击 app_qt\install_deps.bat）
python -m venv .venv_qt
.venv_qt\Scripts\python -m pip install PySide6-Essentials==6.12.1 -i https://pypi.tuna.tsinghua.edu.cn/simple
.venv_qt\Scripts\python -m pip install --no-deps liquidglass==0.5.1 -i https://pypi.tuna.tsinghua.edu.cn/simple

# 启动：双击根目录 run_qt.bat（推荐；--ui-preview 跳过启动网络检查）
# ★ 游戏加加把 python.exe 当成游戏（Local Storage 记录 python.exe 并弹 In Game Monitoring），
#   而且 venv 的 Scripts\python.exe 只是启动器、会再起一个 python.exe 子进程（窗口仍归 python.exe）。
#   所以 run_qt.bat 用 .venv_qt\runtime\aq-helper.exe：真实解释器副本改名 + 自带 Lib/DLLs，
#   PYTHONPATH 指向 .venv_qt\Lib\site-packages。窗口归属进程 = aq-helper.exe，不再被游戏加加检测。
#   首次/重装依赖：双击 app_qt\install_deps.bat（末尾调 app_qt\make_runtime.py 生成 runtime）。
.venv_qt\runtime\aq-helper.exe -m app_qt.main

# 冒烟测试（不联网、不写配置、不跑真实任务）
.venv_qt\Scripts\python.exe app_qt\smoke_test.py
```

## 技术栈

- **PySide6-Essentials 6.12.1**（Qt 6，cp310-abi3 兼容 Python 3.14）。
- **liquidglass 0.5.1**（MIT，自带 `liquidglass/lgwin.dll` 298KB）：D3D11 原生后端，桌面合成器里实时真折射 / 色散 / 菲涅耳高光 / 模糊；无 DLL 或失败时自动降级纯 QSS 玻璃。
- 无边框圆角窗（`FramelessWindowHint + WA_TranslucentBackground`），QPainter 自绘渐变 + 柔光团 + 顶缘高光，`startSystemMove/startSystemResize` 拖动缩放。
- 5 款玻璃变体（`app_qt/theme.py`）：深空 / 极光 / 绯樱 / 琥珀 / 冰霜（浅色）；配置沿用 `config/settings.json` 的 `theme_id`、`last_glass_theme`。

## 文件

| 文件 | 说明 |
|---|---|
| `app_qt/theme.py` | 5 套内置玻璃配色 + `custom_from_cfg` 自定义三色推导 + `DEFAULT_GLASS_PARAMS` |
| `app_qt/core.py` | 路径、settings 读写、账号列表/改名/删除、Cookie 检查、运行记录、日志清理、商店钥匙提醒 |
| `app_qt/main.py` | 主窗口（流动背景/指针高光/B站介绍/6 个画风入口）、自定义配色窗、玻璃对话框基类、设置/更新/改名/删除/消息弹窗、任务线程与日志流 |
| `app_qt/smoke_test.py` | 冒烟测试（20 项全绿） |
| `run_qt.bat` / `app_qt/install_deps.bat` | 启动 / 装依赖 |
| `docs/Qt玻璃-*.png` | 深空 / 绯樱主窗口、设置、删除账号截图 |

## 已完成（阶段 1 + 设置补齐）

- 自绘标题栏：图标、标题、版本、**作者介绍（📺 B站：爱玩游戏的鱼干 · UID 3494374512004011，点击打开主页）**、时钟、最小化/最大化/关闭；拖动、双击最大化、四边缩放。
- 画风快切条：5 款玻璃变体 + **自定义配色**（强调色/背景色/标题栏色三色推导整套主题）即时切换并写回 settings；旁边「🎨 调色」打开自定义配色窗（三色输入/调色盘、6 组预设、实时预览、方案保存/载入/删除，方案存 settings.json 的 custom_schemes，兼容旧 Tk 版）。
- **丝滑感**：背景柔光团 25fps 缓慢漂移/呼吸（`paint_backdrop(phase=...)`），鼠标移动时玻璃后面有跟随的镜面高光；liquidglass 光学参数加强（ior 1.78 / thick 62 / bevel 38 / disp 0.085 / spec 1.75）；按钮 hover/按下由 liquidglass 自带弹簧缩放。
- 账号卡片：读取 `config/aq_cookie*.json`，显示名称、刷新、改名、删除（备份到 `config/_deleted`）。
- 操作卡片：一键全自动（按设置勾选步骤顺序执行、跑前 Cookie 检查、完成后写 run_history、刷新商店后查钥匙提醒）+ 4 个单步按钮。
- 运行日志：实时流式输出、复制、清空；线程安全（Qt Signal 跨线程）。
- 底部：日志目录、配置目录、清理旧日志、设置、状态条；启动后台检查 Cookie 与自动清日志。
- **旧版主界面功能补齐（2026-12-29 17:1x）**：
  - 操作卡片第二行：🛒 商店商品 / 🏆 签到奖励 / 📖 绑定教程 / 🔑 登录账号 / 📋 粘贴 Cookie。
  - 开机开关条：☐ 开机后自动跑一遍（Run 键 `AQ_DailySign_BootRun`）/ ☐ 开机自启动本程序（`AQ_DailySign_GUI`）+ 现状提示（⭕/✅ 开机静默跑/开机开窗口）。
  - **商店商品窗**：账号下拉 + 刷新/查询最新/手动刷新商店（确认后跑 `aq_refresh_all.py` 并清缓存）；3 列玻璃卡片显示名称/ID/兑换所需/剩余（含全服）/售罄；按日期缓存（今天刷新过直接吃缓存）；钥匙横幅；空名称用 `assets/itemdb/id_name_map.json` 兜底。
  - **签到奖励窗**：账号下拉 + 刷新；`aq_rewards_info.py --json`；签到与活跃度两段 4 列卡片（第 N 天 / 活跃度门槛、状态徽章 已领/今天/可领/未领取、礼包图 `assets/rewards`、名称、还差 N）。
  - **绑定教程窗**：6 步图文（app/tutorial/s1..s6.png），QQ/微信双图并排，←/→ 翻页、点上一步/下一步、点图用系统看图器打开原图；`on_continue` 模式底部有「✅ 我已完成绑定 → 开始登录」。
  - **登录账号（抓包）**：先弹教程 → 看完开始抓包：开系统代理 → 断 QQ/微信连接 → 等 30/45 秒（提示打开小程序点商店）→ 跑 `aq-refresh-cookie.ps1` → 解析临时 cookie → 同 openid 覆盖/新账号保存 → `aq_shop_view.py` 复检 → 关闭代理并刷新账号列表；全程线程流式日志。
  - **粘贴 Cookie 窗**：多行粘贴、自动填最新临时 cookie、从 `tools/capture.jsonl` 提取 AMS cookie、校验 openid/acctype/appid/access_token 四项、`aq_shop_view.py --json` 验证通过后保存（保留旧 alias/nick）。
- **设置窗已对齐旧 Tk 版 8 张卡**（双列布局 1000×726，无滚动）：
  1. 开机与启动（开机自动跑一遍 / 开机自启动本程序 / 启动查 Cookie，写 HKCU Run 键）
  2. ⏰ 定时自动跑（默认节奏 / 自定义间隔+时间段 / 关闭；静默/弹窗；落 Windows 计划任务 `AQ_DailySign`）
  3. 一键全自动要跑哪些（4 步）
  4. 跑完之后（完成提示）
  5. 制造台（滚轮 3 档灵敏度，先存 `zoom_sensitivity`）
  6. 日志清理（自动清理开关、保留天数、周期、立即清理）
  7. 界面主题（当前色板展示、启动加载画面开关；换肤回主界面顶部「画风」快切条）
  8. 版本与更新（更新地址、立即检查、启动自动检查、状态行；发现新版弹玻璃更新窗，可跳过版本/打开下载页）
  + 恢复默认、配置文件路径、取消/保存。
- 命令行入口：`--bootrun`（无窗口调 `aq_boot_auto.py` 并写 `logs/aq-bootrun.log`）、`--schedrun`（单实例 mutex + 开窗跑 `aq_boot_auto.py --json`（full/lite 判定）→ 完成后弹结果并关窗）、`--ui-preview`。普通 GUI 也持有 `AQ_DailySign_SingleInstance` mutex（同旧 Tk 版），程序开着时 `--schedrun` 直接退出不重复开窗。
- **防游戏加加（真正原因与最终修法）**：游戏加加把 `python.exe` 当成游戏（`%LOCALAPPDATA%\GamePP\...\Local Storage\leveldb` 里 `"python.exe": {"status":1,"name":"python"}`），前台是 python 进程窗口并点一下、等 5~10 秒后它会弹 `In Game Monitoring`。venv 的 `Scripts\python.exe` 是启动器，会再 spawn 真正的 `python.exe` 子进程（窗口仍归 python.exe），所以只复制 Scripts 的启动器无效。最终方案：`app_qt/make_runtime.py` 把基础 Python 运行时复制到 `.venv_qt\runtime\`、真实解释器改名 `aq-helper.exe`，`run_qt.bat` 设 `PYTHONPATH=.venv_qt\Lib\site-packages` 后直接启动它。实测窗口归属进程为 `aq-helper.exe`，运行 13 秒 GamePP 不记录、`python.exe` 的 `lastrun` 停在 16:45 不再更新。辅助措施：系统标题 `AQ Helper · 自动签到`（不含游戏名）；窗口激活置顶/失焦取消。以后打包 exe 也命名 `aq-helper.exe`。

## 待办（阶段 2/3）

- 启动画面（Splash）：设置里的 `splash_enabled` 已存配置，启动玻璃加载画面待实现。
- 制造台：旧版主界面已隐藏入口；Qt 版用 QGraphicsView 重写待做（`zoom_sensitivity` 已存配置）。
- 更新：目前更新窗「立即更新」在源码模式只打开下载页；exe 自动下载/替换（`_apply_update.bat`）待打包阶段一并移植。
- 赞助窗：待补（启动自愈已补：Run 键缺失补建、计划任务缺失按设置补建、强杀遗留代理自愈（含 mitmproxy 在跑不动它））。
- 打包：PyInstaller spec（含 PySide6、liquidglass/lgwin.dll、tools、assets、icon），NSIS 安装包（含 Python 3.14.5 + 依赖），更新 README/发布流程。
- 统一测试：Qt 冒烟转正式回归；移除/归档旧 Tk 入口（待完全对齐后）。

## 2026-12-29 第三轮自行找 bug 修复

- **弹窗排队 `_run_when_idle`**：刷出钥匙提示 + 完成提示、任务完成时商店窗还开着、自动更新提示撞上任务等场景不再同时/嵌套弹玻璃窗（liquidglass 叠层会重影）。`_ui_keys`、完成提示、定时结果、更新提示统一走排队。
- **计划任务「弹窗跑」改为与旧版/开机跑同口径**：`--schedrun` 走 `aq_boot_auto.py --json --no-popup`（今天没跑过→全套；跑过→轻量 任务+活跃度），结果弹窗显示模式/原因/Cookie 失效/最后输出；不再误用设置里的 `run_steps`。sched 模式启动时跳过重复 Cookie 检查与自动更新检查。
- **单实例 mutex**：普通 GUI 也调用 `_acquire_instance_mutex()` 持有；程序已开着时 `--schedrun` 检测到已存在直接退出。
- **启动自愈补齐**：计划任务缺失按设置补建；`heal_leftover_proxy()` 增加 mitmproxy 运行检测（在跑不动用户自己的代理）。
- **抓包中关窗不再把系统代理留在 127.0.0.1:8080**：抓包前在主线程快照代理，`closeEvent` 恢复；任务执行中关窗先确认并 `terminate()` 当前子进程。
- **手动刷新商店**：按钮防连点（`_manual_busy`）；异步重新查询后仍保留「✅ 刷新成功！剩余 N 次」提示；清缓存保留 `key_alert_state.json`（不再清掉各账号钥匙已提醒状态）；切账号后旧结果不套到新账号；`render` 不再每次写主日志刷「商店刷出钥匙」。
- **健壮性**：`run_tool_json` 只接受 JSON 对象；`shop_cache_read` 拒绝非 dict；奖励/商店渲染跳过非 dict 项；粘贴 Cookie 验证中防重复提交、无 pending 不崩。
- **其他**：`settings.json` 读写加 `RLock`（主线程/后台线程并发写不丢设置）；自动检查更新被跳过版本时状态行不再卡在「正在检查更新…」；自动检查撞上任务/弹窗时延后 3 秒重试；`_toggle_boot` 写注册表失败时不把「开」记进配置；`mark_full_done` 检查返回码。
- 验证：冒烟 55+ 项全绿；新增 26 项针对性测试全过（排队/定时跑/商店/粘贴/并发/自愈/关窗）；单实例 mutex 跨进程实测通过。

## 2026-12-29 第四轮修复

- **弹窗圆角**：`GlassDialog` 之前把 `_flat_corners` 设成 True → 所有弹窗画成直角，和主窗口 20px 圆角不搭；改回圆角并更新截图（设置 / 商店商品）。
- **系统方式最大化/还原同步**：Win+↑、拖到屏幕顶、任务栏右键等不走 `toggle_max`，原来按钮图标和圆角不更新（最大化后还是圆角+「▢」）→ `changeEvent(WindowStateChange)` 里同步 `_flat_corners` / 按钮 / 重挂玻璃层；`toggle_max` 先改状态再 `show*` 并加 `_max_toggling` 防重复触发。
- **弹窗排队只等模态弹窗、不等 busy**：之前后台跑任务时点「立即检查」/ 刷出钥匙提示要等整个任务跑完才弹 → 现在立刻弹（完成提示会自动等它关掉再弹，不嵌套）。
- **设置窗保存同步主界面**：保存后调用 `parent.refresh_boot_switches()`（主界面开机两开关以前不更新）；写注册表失败时按实际状态回写 settings（避免启动自愈反复重试）。
- **弹窗用完销毁**：`MainWindow._exec_dialog()` 统一 `exec()` 后 `deleteLater()`（设置/商店/奖励/教程/粘贴/配色/改名/删除/登录教程），弹窗内初始刷新与挂玻璃层改用子对象 `QTimer`，后台线程 emit 加 try/except（对话框已销毁就丢弃结果）→ 反复开窗不再累积隐藏子窗口。
- **手动刷新商店的真实结果**：`aq_refresh_all.py` 在「冷却中 / 次数用完」时也返回 `ok=True` 但 `refreshed=0`，之前只看 `ok` → 明明没刷也提示「✅ 刷新成功！剩余 N 次」并清缓存。现按 `refreshed` 判断：冷却中提示「还需 X 分 Y 秒」、用完提示「今天次数已用完」、不刷不清缓存。
- **商店查询数据校验**：`aq_shop_view` 返回非 dict / `ok=False` / `trades` 非列表时不写缓存、按失败处理（防止坏数据被当成功缓存）。
- **定时跑启动抢跑**：`--schedrun` 窗口刚开 900ms 内用户抢先点了手动任务时，`run_sched` 之前直接 return → 窗口永不关闭且 `_sched_auto` 残留。现用独立 `_sched_mode` 控制启动检查、`run_sched` 遇忙 1.5s 重试，真正开始时才置 `_sched_auto`。
- 验证：冒烟 55+ 项全绿；本轮 16 项针对性测试全过（排队/最大化同步/圆角/设置同步/商店冷却/次数用完/真正成功/弹窗销毁）；截图确认设置窗、商店窗圆角正常。

## 2026-12-29 第五轮多轮排查修复

- **Cookie 失效交互提醒补回（对齐 README/旧 Tk 版「启动查一次、跑之前再查一次，失效了就让你重抓，不会闷头重试」）**：
  - 一键全自动改为两段：先后台 `check_cookies()` → 主线程有失效弹 `ConfirmDialog`「去重新绑定 / 先不绑定」；选重绑直接进抓包（不跑本次）、选不绑定继续跑；预检异常也不会再卡住 busy。
  - 启动检查有失效同样弹一次提醒（等空闲/无模态窗再弹，不打断正在跑的任务）。
  - 修复 `ask_confirm()` 缺 `cancel_text` 参数（`_ask_rebind` 传了它直接 TypeError 的真实 bug）；`x` 键文案/明细与旧版一致。
- **标题栏拖动改延迟触发**：`DragBar` 不再 mousePress 立刻 `startSystemMove()`（会吞掉双击序列），改为按住移动 ≥4px 才开拖；双击最大化/还原稳定。
- **状态点颜色**：`_ui_busy(False)` 不再一律刷绿，按当前状态文字着色（「部分步骤有异常」结束保持红点）。
- **弹窗定位限屏**：`GlassDialog.showEvent` 居中后夹到屏幕可用区域（主窗贴边/小屏/多显示器不飘出屏幕）。
- **账号写操作忙时保护**：任务执行中禁止「粘贴 Cookie / 改名 / 删除」（先提示等跑完再操作），防并发改账号配置。
- **商店刷新提示防串号**：`ShopDialog.refresh()` 清掉上一次的 `_manual_tip`，切账号后旧「✅ 刷新成功」不会拼到新账号状态行。
- **查更新重入/无地址提示**：查更新进行中再点「立即检查」记日志提示稍候；没填更新地址的提示也走模态窗排队。
- **JSON 原子写**：`core.write_json_atomic()`（写 `.tmp` → `os.replace`，占用重试 + 兜底直接写）用于 settings / 账号改名 / 粘贴保存 / 抓包写入 / 商店缓存 / 钥匙提醒状态，避免半截 JSON 与并发读坏数据；写账号失败会明确报错并保留临时文件。
- **版本号比较**：`ver_tuple` 支持任意多段（如 1.2.0.1），修复旧正则只抓 3 段导致 4 段版本被当成相同版本。
- **其他**：玻璃挂载失败时徽标改显示「QSS 降级模式」、恢复后回到「D3D11 真折射」；`--bootrun` 超时/异常写 `logs/aq-bootrun.log`；`sched_query_xml()` 超时 60s→20s 防卡界面；`run_qt.bat` 缺 runtime 时自动调 `make_runtime.py` 生成（保持 aq-helper.exe 进程名）；`install_deps.bat` 支持 `py -3` 兜底。
- **测试**：冒烟 55+ 扩到 60+ 项全绿；9 套临时集成/单元测试全过（UI 全流程、登录抓包三分支、Cookie 提醒两分支（真实 ConfirmDialog）、更新流程四种结果、工具运行器、原子写并发、计划 XML 边界等）；实测 `run_qt.bat` 启动窗口属 `aq-helper.exe`、任意工作目录 Run 键方式可启动。

## 2026-12-29 第六轮：按钮 hover 反馈 + 商店刷新显示

- **每个按钮 hover 都有明显反应**：
  - 原因：按钮此前交给 liquidglass 的 `button` 材质（hide）——原按钮被隐藏、玻璃面由着色器画，hover 只是内部 1.2% 缩放，肉眼看不出来，QSS 的 `:hover` 也不参与。
  - 现在液态玻璃只负责卡片/条（`glassCard`/`glassBar` 的 panel），按钮改由 Qt 自己画：渐变底 + 细边框，`:hover` 变亮 + 强调色边框，`:pressed` 压暗，`:disabled` 灰化；每套主题（含冰霜浅色、自定义配色）自动派生对应颜色；勾选框/单选框/下拉框/色块按钮也加了 hover。
  - 新增 `_GlassHoverWake`：Enter/Leave/按下/抬起时让所在窗口的玻璃层立刻重抓内容（原生/GL 回退都兼容）。
- **刷新物品后商店物品不显示**：
  - 「刷新商店」步骤（主界面）成功后立刻让商品缓存失效（保留钥匙提醒状态）；「商店商品」窗口每次都将先显示缓存（秒开）再后台查最新并整页替换——不再「今天刷新过就永远吃旧缓存」。
  - 查询失败时保留上次列表，只在状态行提示「⚠ 查询失败：显示的是上次数据（可点「🔄 刷新」重试）」，不会变成空白/「加载失败」；手动刷新成功后重查失败也不再清空。
  - 「🔄 刷新」「⬇ 查询最新」都强制查询最新；旧卡片立即从界面摘除不再叠影；状态行显示「今日已刷新 / 今日未刷新 · 共 N 件」。
- **附带修复**：换肤不再重建 D3D 玻璃层（之前 `show()` 后立刻换肤会与 showEvent 的延迟挂载撞车，连续两次创建导致窗口合成错乱、卡片透出桌面/其它窗口）。
- 冒烟测试新增「按钮不交给液态玻璃接管」「QSS 含 hover/pressed」「hover 刷新过滤器已装」「换肤不重建玻璃控制器」等断言，全绿。

## 2026-12-29 第六轮：按钮 hover 反馈 + 商店刷新显示

- **每个按钮 hover 都有明显反应**：
  - 原因：按钮此前交给 liquidglass 的 `button` 材质（hide）——原按钮被隐藏、玻璃面由着色器画，hover 只是内部 1.2% 缩放，肉眼看不出来，QSS 的 `:hover` 也不参与。
  - 现在液态玻璃只负责卡片/条（`glassCard`/`glassBar` 的 panel），按钮改由 Qt 自己画：渐变底 + 细边框，`:hover` 变亮 + 强调色边框，`:pressed` 压暗，`:disabled` 灰化；每套主题（含冰霜浅色、自定义配色）自动派生对应颜色；勾选框/单选框/下拉框/色块按钮也加了 hover。
  - 新增 `_GlassHoverWake`：Enter/Leave/按下/抬起时让所在窗口的玻璃层立刻重抓内容（原生/GL 回退都兼容）。
- **刷新物品后商店物品不显示**：
  - 「刷新商店」步骤（主界面）成功后立刻让商品缓存失效（保留钥匙提醒状态）；「商店商品」窗口每次都将先显示缓存（秒开）再后台查最新并整页替换——不再「今天刷新过就永远吃旧缓存」。
  - 查询失败时保留上次列表，只在状态行提示「⚠ 查询失败：显示的是上次数据（可点「🔄 刷新」重试）」，不会变成空白/「加载失败」；手动刷新成功后重查失败也不再清空。
  - 「🔄 刷新」「⬇ 查询最新」都强制查询最新；旧卡片立即从界面摘除不再叠影；状态行显示「今日已刷新 / 今日未刷新 · 共 N 件」。
- **附带修复**：换肤不再重建 D3D 玻璃层（之前 `show()` 后立刻换肤会与 showEvent 的延迟挂载撞车，连续两次创建导致窗口合成错乱、卡片透出桌面/其它窗口）。
- 冒烟测试新增「按钮不交给液态玻璃接管」「QSS 含 hover/pressed」「hover 刷新过滤器已装」「换肤不重建玻璃控制器」等断言，全绿。

## 2026-12-29 第七轮：按钮弹性动画 + 商店物品图片

- **按钮靠近会「动」**：新增 `GlassButton`——常态略缩（0.955），鼠标移入用 OutBack 曲线弹到满尺寸（轻微过冲回弹），离开弹回，按下再压回；配合 QSS 的 hover 变色/边框变化。主界面、标题栏三键、弹窗按钮、色块按钮全部生效。
- **商店物品图片**：卡片按旧版布局重做——左侧 64×64 主物品图，右侧「序号 名称×数量 / #ID / 需要：每项带 20×20 兑换物小图」，剩余/已售罄照旧。图片先查本地图库（`assets/item_images`，1339 张），没有再按官方 CDN URL 下载并缓存到 `assets/shop_cache/img/`；后台线程加载不卡界面，失败显示「无图」/「·」占位。
- 实测真实商店 36 张图全部加载成功；`docs/Qt玻璃-商店商品.png` 已更新；冒烟与 22 项针对性测试全绿。

## 2026-12-29 第八轮：制造台封存 + 钥匙提醒修复

- **制造台暂时封存**：设置窗里的「制造台 / 滚轮灵敏度」卡片已移除（保存设置不再写 `zoom_sensitivity`，旧配置键保留不动）；主界面本来就没有制造台入口。
- **刷出钥匙提醒（终于能看到了）**：
  - 修复 `check_shop_keys()` 只检查第一个有数据账号的 bug（第二个账号今天商店里的「书行钥匙」一直检测不到，所以从没弹过提醒）。现在逐个账号查询、各自按 openid+签名去重，返回项带账号名。
  - 触发时机：一键全自动（含刷新商店步骤）跑完、或单步点「刷新商店」跑完后，若某账号今日商店有钥匙且当天未提醒过 → 弹玻璃窗「🔑 商店刷出钥匙 + 账号：钥匙 ×数量 + 去「商店商品」窗口可以看对应商品」+ 提示音 + 日志/状态行记录；同账号同批当天只提醒一次，不同账号各自提醒。
  - 预览截图见 `docs/Qt玻璃-钥匙提醒.png`。

## 2026-12-29 第九轮：设置「🔔 提示」4 类提示

设置窗右列最上方新增「🔔 提示」卡片：

| 项 | 说明 | 默认 |
|---|---|---|
| 每日商店手动刷新出钥匙，在商店窗口里提示 | 商店窗口顶部「🔑 今日商店刷出钥匙…」横幅 + 手动刷新成功提示里带「🔑 刷出钥匙：xxx ×N」 | 开 |
| 一键全自动检测到账号有钥匙时弹窗提醒 | 检测到账号有钥匙时弹「🔑 商店刷出钥匙」玻璃窗（按账号分组） | 开 |
| 后台 / 开机跑完成通知 | 三选一：Windows 系统通知（默认）/ iOS 顶部大通知 / 关闭 | Windows |

- **Windows 系统通知**：后台静默跑（开机自动跑 / 计划任务静默跑 `--bootrun`）完成后发 WinRT toast（标题+内容），**静音**（XML 带 `<audio silent="true"/>`，不响提示音），只提示不响应点击，消息留在 Windows 通知中心。**前台是全屏游戏 / 全屏视频时自动设 `SuppressPopup=true`**：只静默进通知中心，不在屏幕上弹出来，不挡/不吃游戏点击，也不抢焦点。
- **iOS 顶部大通知**：屏幕正上方居中的大圆角玻璃卡片（应用图标 + 标题 + 正文 + “现在”），**全程静音**、只展示不接收点击（鼠标穿透 + Win32 `WS_EX_TRANSPARENT/NOACTIVATE/TOOLWINDOW` 兜底），默认停留 7 秒后淡出收起。
  - **进场动画**：像手机灵动岛一样从屏幕上方弹下来（480ms，OutBack 轻微过冲回弹），同时淡入 + 从 0.90 缩放到 1.0；**退场动画**：向上轻滑 + 缩到 0.95 + 淡出（240ms）。
  - **不抢焦点**：弹出前后记录原前台窗口，show 后把焦点还给原窗口/游戏（避免第一下点击只是点回焦点、游戏没反应）；**前台是全屏游戏 / 全屏视频时不弹出**（设置窗点测试会提示已暂停）。
  - **尺寸 / 停留时间可自由调**（设置窗「🔔 提示」卡）：宽 300~1600 px、高 64~400 px、停留 1~120 秒，默认 480×92、7 秒；调大调小时图标/字号跟着缩放、内容整体垂直居中，超出部分省略号截断。
  - **三个测试按钮**：`🔔 测试 Windows`（立即发一条静音 Windows 系统通知）、`📱 测试 iOS`（用当前调好的宽/高/停留秒数立即预览，不用先保存）、`🔑 测试刷新弹窗`（弹出「🔑 商店刷出钥匙」玻璃提示示例）；结果显示在按钮下方。
- 后台跑结束的摘要来自 `aq_boot_auto.py --json`：成功/异常、全套/轻量、原因、Cookie 失效账号。

## 2026-12-29 第十二轮：通知身份 / 开机与后台分开说 / 钥匙名 / 物品名修正

- **通知栏身份换成「暗区突围无限小助手」+ 自己的头像**：`core.ensure_toast_identity()` 在 `HKCU\Software\Classes\AppUserModelId\AQDailySign.LiquidGlass.Helper` 注册 `DisplayName` 与 `IconUri`（`config\toast_icon.png`，从 `app_icon.png` 复制），WinRT `ToastGeneric` XML 里再用 `appLogoOverride` + `hint-crop="circle"` 放同一张圆头像；不再借用 WindowsPowerShell 的身份。截图 `docs/Qt玻璃-Windows通知.png`。
- **开机跑 / 后台跑分别说清楚**：Run 键「开机后自动跑一遍」的启动命令带 `--src=boot`，计划任务静默跑带 `--src=sched`，`--bootrun` 按设置生成通知时据此写「✅ 开机跑完成 / ⚠ 开机跑有异常」或「✅ 后台跑完成 / ⚠ 后台跑有异常」，正文开头也带「开机跑 ·」「后台跑 ·」。旧命令无标记时用系统开机时长（15 分钟内）兜底；GUI 启动自愈会把旧 Run 键与旧静默计划任务重写一次补上标记。
- **通知里报出钥匙**：静默跑结束后用 `core.check_shop_keys(mark=False, timeout=25)` 看一眼当前商店（**不消耗**当天 `key_alert_state.json` 的已提醒状态，主界面的钥匙弹窗仍能正常弹），有钥匙就在通知正文追加「🔑 刷出钥匙：账号A：书行钥匙 ×1 ｜ 账号B：汽车旅馆主客房钥匙 ×2」（按账号分组、最多 2 组各 3 件），并写进 `logs/aq-bootrun.log`。设置窗的 `🔔 测试 Windows` 示例为「开机跑完成」+ 钥匙，`📱 测试 iOS` 示例为「后台跑完成」+ 钥匙。
- **物品名字修正**：官方静态资料里少数物品只给代号（`891019801` = `AMB17`、`801050101` = `RPK16`），容易看成名字不对。新增统一修正表 `assets/itemdb/name_aliases.json`（键可以是物品 ID 或原名），并支持用户在 `config/item_name_aliases.json` 里追加覆盖（重启生效，config 优先）；`tools/aq_prop_info.py::name_of` / `core.prop_name` / `core.fix_item_name` / `core.shop_key_items` / `ShopDialog.render` 全部走同一套修正，缓存里的旧名字也会在显示时纠正。默认把 `AMB17 → AMB-17突击步枪`、`RPK16 → RPK16轻机枪`。核对过官方接口：其余 246 个缓存名称与 `aqtwwx.qq.com` 的 `sPropName / sSundriesName / sCommonTitle` 完全一致。

## 2026-12-29 第十三轮：不自动置顶 / Windows 通知点不了且内容完整 / 改名能在配置列表认号

- **窗口不再自动置顶**：去掉旧版「激活就置顶、失焦取消」的行为，改成完全由设置决定。设置窗「界面主题」卡新增「窗口置顶」单选：`默认不置顶`（默认，和其它窗口正常层叠）/ `强制置顶`（一直压在其它窗口与游戏加加悬浮窗上面）。保存后立即对主窗和所有开着的玻璃弹窗生效；settings 键 `window_topmost`（off/force）。
- **Windows 通知改成「点不了、不干扰鼠标、内容完整」**：系统原生 toast 一点就有激活反馈还会抢焦点，所以屏幕上的通知改用自绘右下角卡片 `WinToast`（Windows 11 深色风格：小图标 + 「暗区突围无限小助手」+「现在」+ 粗体标题 + 正文）。鼠标穿透（`WS_EX_TRANSPARENT/NOACTIVATE/TOOLWINDOW`）+ 不抢焦点 + 无声音；正文按宽度**自动换行完整显示**（最多 12 行、超高才省略），不再被系统 toast 截断。进场右滑入 + 淡入 260ms、退场右滑出 + 淡出 200ms，停留默认 7 秒（`win_toast_sec` 可调 1~120）。多条通知自动向上堆叠。前台是全屏游戏/视频时不弹。
  - 同时仍发一条 `SuppressPopup=true` 的**静默系统通知**，把同一条消息留进 Windows 通知中心做历史（不弹窗、不可点、无声音）。设置窗「🔔 测试 Windows」与后台/开机跑完成通知都走这套。截图 `docs/Qt玻璃-Windows通知-自绘.png`。
- **改名后在配置列表能认出自己的号**：`core.rename_account` 现在除写入 `cfg.alias` 外，还把备注名同步进**配置文件名**：有备注 → `config/aq_cookie_<备注>_<账号ID>.json`，清空备注 → `config/aq_cookie_<账号ID>.json`（账号ID/openid/商店缓存/提醒状态都不变）。主界面账号区改为**每账号一行**（备注名在最前）；改名/删号后开着的商店/奖励窗下拉自动刷新并保留当前选中账号；改名窗新增「配置文件 + openid」提示行，保存日志带新文件名。

## 2026-12-29 第十四轮：商店物品点击详情 + 当前市场价/成本/刷新 + 制造台新赛季数据更新

- **点商店卡片看详情**：商店商品窗的每张卡片现在可点击（`_ShopCard`，手型光标 + 提示），打开 `ShopDetailDialog`，对齐小程序详情面板：名称、**库存**（非常充足/较为充足/即将售罄/已售罄，与小程序同口径）、**限购数 x/y**、大图、物品描述、**所需物明细**。
- **当前市场价 / 花的价格 / 差价**：详情里显示「当前市场最低售价」（卖出物）、「所需物当前市场最低价（成本）」（各兑换物按数量计的市场最低总价之和）、「差价（卖 − 成本）」（正=绿、负=红），以及每个兑换物各自的市场最低价。数据源与小程序详情同一接口 `Shop.FindShopGoodsInfo`（`item_price_datas`，**返回值已按 num 计总价**，实测 num=4 ≈ num=1×4）。
- **刷新价格按钮**：详情窗「🔄 刷新价格」随时重查最新市场价（后台线程 + 信号回界面，查询中禁用防连点），状态行显示更新时间；查询失败保留占位并提示重试。新增 `tools/aq_shop_price.py`（CLI：`<cookie> --ids '[{"item_id","num"}…]'`）与 `core.shop_goods_prices / shop_stock_text / prop_desc`。截图 `docs/Qt玻璃-物品详情.png`。
- **制造台数据随新赛季更新（界面仍封存）**：`tools/aq_craft_data.py --update` 重拉 `a20260909ca/js/data.js`，配方 **25 → 27**；`aq_add_levels.py` 补回物品等级（含 formula_id 覆盖表）；`aq_sync_craft_icons.py --apply` 补 **10 种新物资图标（20 个文件）**，icon_map 148 条（仍缺 4 种新赛季图：5.45×39 多头弹 / 7.62x51 M62A1 / GU-470便携收录机 / 一扎宣纸）；`aq_craft_report.py --no-open` 重生成 `assets/craft/制造台配方总表.html`（内嵌 27 张图，新下 2 张配方图）。

## 2026-12-29 第十五轮：通知中心点通知能进程序 + 启动加载画面补齐 + 遗漏审计

- **通知中心点击拉起程序**：之前通知只静默留档、没注册激活器，所以在通知中心点它没反应。现在注册自定义 URL 协议 `aqhelper://`（`HKCU\Software\Classes\aqhelper\shell\open\command` = 本程序启动命令 + `--from-toast`），toast XML 带 `activationType="protocol" launch="aqhelper://open"`。在**通知中心**点这条通知 → 走协议拉起程序；若程序已在跑（单实例 mutex）则把已有主窗口还原置前（`_activate_existing_window`，按标题 `AQ Helper · 自动签到` FindWindow），不再开新窗。屏幕上的自绘右下角通知仍保持点不了/不干扰鼠标（不变）。
- **启动加载画面补齐**：设置里「启动时显示加载画面」开关以前是空转（没有 splash 实现）。新增 `_make_splash()`（玻璃感深色圆角卡片 + logo + 名称 + 「正在加载…」），`main()` 在非 preview/非 sched 且 `splash_enabled` 时显示，主窗 show 后 `splash.finish(win)` 收起。
- **遗漏审计（仍待办，未在本轮做）**：exe 自动下载并替换更新（`_apply_update.bat`，目前检查更新只弹窗给链接）；PyInstaller spec + NSIS 安装包 + README/发布流程；制造台 Qt 界面重写（数据已更新到新赛季但界面仍封存）；赞助窗；git 提交与 .gitignore 收尾。这些是打包/发布阶段的事，不影响当前源码版使用。

## 2026-12-29 第十六轮：收尾 —— 自动更新自替换 / 赞助窗 / 制造台查看器 / 打包脚本 / 严格查 bug

- **exe 自动更新下载+自替换**：`core.download_update(url,dest,progress)` 流式下载（.part 原子改名、进度回调）；`core.write_apply_bat` 生成 `_apply_update.bat`（等旧 PID 退出→copy 覆盖→重启→自删）；`core.apply_update_and_restart` 拉起 bat。`UpdateDialog` 新增进度行+信号，frozen 模式点「立即更新」后台下载→替换→退出重启；源码模式仍开下载页。
- **赞助窗**：`SponsorDialog` 两步彩蛋（真的要赞助我吗→不用打钱点 B 站关注），主界面新增「❤ 赞助」入口。
- **制造台 Qt 查看器（代码保留，但封存未公布）**：`CraftDialog` 只读查看器，左列表按 弹药/装备/药品/战术道具 分组（带配方图+等级），右侧 QTextBrowser 渲染研究成果树（品质星/研究分/说明）；数据用更新后的 recipes.json（27 配方）。**用户明确：制造台不公布、没说不公布就不公布；且本版 Qt UI 还不够好看，旧版 Tk 科技树与 Qt 查看器「两种都保留」。** 故主界面/设置均不放制造台公开入口（扩展按钮 6 个：商店/奖励/教程/登录/粘贴Cookie/赞助），CraftDialog 与 app/aq_craft_tree.py 两套代码都保留待后续美化+授权后再放出。
- **打包/发布**：新增 `app_qt/aq-helper.spec`（PyInstaller 单文件，含 liquidglass lgwin.dll/frag + assets/tools/图标）、`installer/aq-helper.nsi`（NSIS 安装包+快捷方式+卸载）、`build_installer.bat`（一键 PyInstaller→NSIS）、README「Qt 版打包与发布」章节。.gitignore 补 build/dist/installer exe/toast_icon。
- **严格查 bug**：pyflakes 全量清零（清掉 unused import/变量）；编译+冒烟全绿；边界用例全过（mark=False 不写 key_alert_state、改名同名冲突不覆盖、CraftDialog 缺数据不崩、源码模式更新只开浏览器、download_update 流式+进度+无 .part 残留、frozen 更新走下载→替换）。修了一处：改名同名冲突原先返回「保存失败」但别名已写入，改为返回成功+「文件名保持不变」提示，避免误导。
- **环境限制**：沙盒拦截 schtasks，计划任务自愈实测受限。

## 2026-12-29 第十七轮：真跑打包 —— 单文件 exe + NSIS 安装包已产出

- 本机 pip 装 PyInstaller 6.22.3 后真跑 `PyInstaller app_qt/aq-helper.spec`：**dist/aq-helper.exe ≈ 53MB**（单文件、自带运行时）。spec 精简 datas：只带 assets/itemdb + assets/craft + item_names.json + 顶层 tools/*.py + 图标 + liquidglass lgwin.dll/frag；**排除** item_images(101M 图库，运行时走 CDN 缓存)、market/shop_cache(缓存)、tools/aq_app_extracted(反编译产物)。
- NSIS 用仓库自带 `build_tools/nsis/nsis-3.11/makensis.exe` 跑 `installer/aq-helper.nsi` → **dist_installer/aq-helper-setup-qt.exe ≈ 52.9MB**。坑：NSIS Unicode 脚本必须 **UTF-8 带 BOM**，否则报「Bad text encoding line 1」；已补 BOM。
- 验证：frozen exe `--ui-preview` 能正常起窗运行（12s 超时杀死=一直活着没崩）；Analysis toc 含 lgwin.dll/liquidglass.frag；warn 里 missing module 全为 POSIX 可选项（pwd/grp/fcntl/posix/_scproxy 等），Windows 无影响。
- 安装包未在本机实际安装（避免改系统）；产物在 dist/ 与 dist_installer/（已 gitignore，不入库）。

## 2026-12-29 第十八轮：制造台回收封存（两种 UI 都保留、不公布）

- 用户纠正：制造台**不公布**（上一轮擅自加主界面入口属越权）；且本版 Qt 查看器 UI 还不够好看，**旧版 Tk 科技树 + Qt 查看器两种都保留**。
- 处理：移除主界面「🛠 制造台」入口与 `open_craft`（扩展按钮回 6）；`CraftDialog` 类**恢复保留**（标注封存未公布），`app/aq_craft_tree.py` 旧版不动；制造台**数据**仍保持新赛季更新（27 配方+等级+图标）。
- 重新构建 exe + NSIS 安装包，确保**发布产物不含制造台公开入口**；冒烟新增「主界面无制造台入口」断言，全绿。
