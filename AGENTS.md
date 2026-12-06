# 记忆库

> 由 `memory-add.cjs` / 「记忆库」面板维护；`ALWAYS-REMEMBER` 标记块每轮注入系统提示词。
> 详细逆向记录见 `docs\暗区小助手-接口分析.md` 与 `docs\暗区小助手-自动签到使用说明.md`。

<!-- ALWAYS-REMEMBER:BEGIN -->
- 项目：E:\deepseek6 = 「暗区突围无限小助手」自动签到 EXE（appid wx80f36a4e7fe0cdd0）；后端 comm.ams.game.qq.com/ide/；解包 tools\aq_app_extracted；接口/奖励/抓包/数据源/脚本/踩坑详见 docs\详细记忆笔记.md
- Cookie 必须分号分隔（逗号→ret:101）。签到 actId=55_uMBqb4（查/签/领/分享/商店/活跃度，tierIndex 顶层）；商店 actId=32_DUMvS6 flowToken=INJHgL chartId=373023，jData 在 r["data"]["jData"]。商店剩余=all_refresh_num−exchange_trade_shelfs_refresh_num（每天上3）；next_time 冷却 1h；aq_refresh_all.py 只刷 1 次。
- ★★ 零模拟输入：禁 mouse_event/SendKeys/SetCursorPos；验收 Select-String tools\*.ps1,app\aq_app.py -Pattern 'mouse_event|SendKeys|SetCursorPos' 零命中。
- ★★ 桌面 lnk 须同时含「暗区突围」+「小助手」（排除情报站/收益追踪/体验服/暗区小助手.lnk）；本机无真 lnk →「请手动打开小程序」。
- GUI 打包：cd app; python -m PyInstaller 暗区小助手.spec --noconfirm（spec 含全部 add-data）；先杀 exe；★ 解释器 AppData\Local\Python\bin\python.exe（PATH 首个无 Tk）。
- 多账号：config\aq_cookie_*.json 每号一个；备份 backup\config-auto-<日期>\；计划任务 AQ_DailySign 12:30/16:30/20:30，★ 触发器必须【Daily 12:30+重复 PT4H+窗口 PT8H】（「只跑一天」窗口静默失效）。
- ★ PowerShell 三坑：.ps1 必须 UTF-8 带 BOM；System.Drawing.Common 只有 pwsh7；调脚本一律 pwsh 7.x。
- ★★ tkinter 坑：①图片框 Frame+propagate(False)；②底部控件先 pack(side=bottom) 否则被日志吃光；③图用 tk.PhotoImage 挂 self（非 PIL.ImageTk）；④子窗走 _place_child；⑤reqheight 等 idle。
- ★★ 主界面时钟 datetime.now() 本地时间不叠 offset；after(1000-now%1000) 对齐整秒。aq_ui_shot.py 截图**别按模糊标题关其它窗口**（曾误关 Edge）。
- ★★ GUI：深色标题栏（图标+名称+B站「爱玩游戏的鱼干 / UID 3494374512004011」可点跳+时钟）+白卡片+橙按钮 #e8722a；图标源 桌面\素材\图片\app_icon.png（实为 ICO）→app.ico 7 尺寸；桌面 lnk 重建才刷新图标。
- ★★ 制造台 app\aq_craft_tree.py：左卡外框固定 184 不跟缩放（否则右树挤窄→居中跳动）；缩放 Z_PER_NOTCH=0.01、快滚按 e.time gap×倍数（30ms 满 20×、0.25~4、停 0.22s 清零）、_notches 返 float 每次清零、滚动走 _notches_int；滚轮 bind_all+xy_root 分区；禁 canvas.scale、合并帧只画视口卡、中文别用 width 换行；验收 14 个 test_*.py；锚点补偿重绘前；★ 有过渡动画：滚轮只登记 _zoom，_zoom_shown 每 16ms×ease0.45 逼近、尾帧连左卡，动画在跑禁重排 after（否则帧被一路推后成跳变）。
- ★ 说明行富文本（2026-12-05）：RE_ITEM 四动词含「额外产出」且数量后必须 `(?=[，,。；;\n]|$)`（否则 5.7×28 口径被当数量）；物资名后嵌 16px 小图+浅底槽 #8794a4（暗色图贴深底看不见），同行同色连续字符合成一个 create_text（不合会 328item→卡）；卡高按行数动态；icon_map 126 条（aq_sync_craft_icons.py 补图、aq_norm_craft_icons.py 压 ≤96px，_fit_img 的 sd 上限 8 缩不了 512 图）；奖励窗改卡片网格（aq_rewards_info.py --json、assets\rewards 7 张 168px 图、spec 已 add-data）。
- ★★ 抓包：servicewechat.com 走系统代理能抓、comm.ams.game.qq.com 拦不到；看图用 msedge（.png 关联坏）；物品图 aqtwwx.top/images/items/<UUID去横线>.png（1339）。
- ★★ 图鉴静态：aqtwwx.qq.com/cp/a20260909ca/js/data.js → 25 配方+247 研究成果（score=分、qualitys=星级）；工具 aq_craft_data.py --update/--list/--type X/--json；数据 assets\craft\recipes.json；等级表 aq_add_levels.py。
- login/game/damage 需真实数据；活跃度 100 才领第一档；日常「一键全自动」纯 HTTP。验证 aq_prop_info.py --shop（29/29）。
- ★★ 开机两开关解耦（Run 键免管理员）：AQ_DailySign_BootRun=`"<exe>" --bootrun`（无窗口 9.3s 退出）+AQ_DailySign_GUI=`"<exe>"`；不能用 /SC ONSTART。
- ★★ Cookie 检查 tools\aq_check_cookie.py：仅 ret==101/sMsg 命中 LOGIN_HINTS 判失效+复测；其他非 0 ret/网络异常=unknown（曾致重绑无效）；glob 排 aq_cookie__tmp_*；旧号用「🗑删除账号」清（备份 _deleted）；重绑后 _verify_saved_cookie 复检。
- ★★ 判定口径：logs\run_history.json 今天有 full_ok→-Lite 否则全套；GUI 跑完调 aq_boot_auto.py --mark-full [--fail]；--json=执行+JSON，预演必须 --dry。
- ★ pwsh：捕获 python 输出必设 [Console]::OutputEncoding=UTF8；无 $([if(...)]) 写法（无输出 exit 1），用 if/else。
- ★★ 子窗口两铁律：① 禁 .transient()（主窗最小化子窗被藏）→_place_child 里 topmost+after(500) 撤销；② 必须单例复用（aq_app.py _reuse_child/_reg_child，制造台 _INSTANCE+deiconify）；验收 test_singleton_child.py（18 项）。
- ★★ aqtwwx.net 情报站 API（2026-12-04）：真实 base=双前缀 https://aqtwwx.net/api/api/basic/v1/（chunk 单前缀、axios 运行时补 /api；单前缀→401）；签名 X-Abc=base64(ms)、X-Xyz=8位随机、X-Qwe=RSA-PKCS1v15("{ts}:{rand}")，pubkey 内嵌 tools\aq_export_market.py。
- ★ 端点：列表 itemInfo/dzi-open/list{page,pageSize,sortBy:"name",asc}→total=1423；详情 items 参数=**itemId**（searchKeyword→500）；首页 price-ranking/price-changes{24h}/key-volatility/trending-items{itemIds:11 UUID 逗号拼接}/bullet-stats/profitsRanking/market-news/predict/onlineStatistics。
- ★ 导出 aq_export_market.py→assets\market\（items/details 各1423、home_*9 个、meta.json；--details 续传）；口径：占位空详情 30、无 gridSpace 776（配件/弹药无格子语义）、有价 1393=97.9%；图鉴/兼容性数据不在本站。
- ★ 设置窗：settings.json 存 check_cookie_on_start/notify_when_done/run_steps/zoom_sensitivity/theme_id；run_all 按 steps 跑。
- ★★ 主题系统（2026-12-05）app\aq_theme.py：7 套 aq/midnight/tactical/arctic/sakura/cyber/paper，settings.json theme_id；界面颜色一律 self.C_XXX（_bind_palette 绑主题色板），禁止再写死 #hex；设置⑤/标题栏「🎨 更换主题」= show_theme_center 即时换肤（_rebuild_main 重建主界面，不重启、不丢日志）。
- ★ 主题实现要点：ttk 用 clam + apply_ttk；勾选/单选自绘 _check/_radio（clam 勾是叉）；日志 tk.Text + ttk.Scrollbar（layout 去箭头）；窗口阴影=_card 外框；渐变标题栏 Canvas hgradient（纯 tk，禁 PIL.ImageTk）；制造台 open_craft_tree(accent=) 只换强调色、画布保持深色。
- ★★ 换肤必须改 root 底色：_bind_palette 里 root.configure(bg=C_BG)。主界面 body 有 14px 外边距、卡片之间有缝，露的是 root 的 bg；只绑 self.C_XXX 不改 root 会在深色皮肤四周镶一圈白边（2026-12-05 实际踩过）。
- ★★ 设置窗（2026-12-05 晚）：小节不再带 ①②③④⑤；主题入口只保留在「设置 → 界面主题 → 打开主题中心」，主界面标题栏与底部工具条的主题按钮已删；设置底部有「❤ 赞助」彩蛋（两步弹窗，确认后不收钱，只引导去 B 站点关注）。
- ★ 子窗口单例 _reg_child：<Destroy> 绑定必须判断 event.widget is win —— Toplevel 的 bindtag 会收到子控件销毁事件，少了这个判断，重绘内容（如赞助弹窗切步骤）会把自己从 _child_wins 注销，导致关不掉/换肤时关不掉。
- ★ UI 预览截图 tools\aq_ui_preview.py（--ui-preview：不联网、不跑开机任务、不写 settings），输出 app\_shots\。
- ★★ 日志自动清理（2026-12-06）：settings 增 log_clean_enabled/log_keep_days/log_clean_every_days（默认 true/30/30）+log_clean_last；启动 3s _auto_clean_logs，只删文件名带日期且过期的 .log/.txt（无日期看 mtime），run_history.json/cookie_status.json 永不动；设置「日志清理」卡+「立即清理」先列清单确认再删；验收 tools\test_settings_new.py。
- ★★ 自定义配色（2026-12-06）：custom_theme(强调/bg/标题栏) 推导 39 角色（bg 亮度<128 深色）；register_custom 必须在 normalize 前；调色窗 show_custom_theme（colorchooser/hex/内置取色）；已在 custom 改色须先 _theme_id=""；★ _save_theme_setting 必须同时写 custom_theme（只写 theme_id → 重启丢色，实际踩过）；方案库 custom_schemes≤50，同名覆盖要确认，载入只填预览、应用才生效；__init__ 遇 custom 且三色空 → 拿最后一套自愈并写回。
- ★★ 定时自动跑（2026-12-06 晚）：走 Windows 计划任务 AQ_DailySign（关程序也跑），不是 tk after；settings 增 schedule_mode(default/custom/off)/schedule_interval_min(60)/schedule_start(08:00)/schedule_end(23:00)/schedule_popup(false)；写任务=schtasks /Create /XML（发 UTF-16、查也 UTF-16 带 BOM，_schtasks 按 BOM 判解码；schtasks 不在 PATH 走 SCHTASKS_EXE）；静默=`"<exe>" --bootrun`（写 aq-bootrun.log 后退出）、弹窗=`"<exe>" --schedrun`（开窗跑一遍弹结果后 root.destroy）；--schedrun 靠 CreateMutexW("AQ_DailySign_SingleInstance") 单例，已开着就 sys.exit(0)；时间校验=结束晚于开始（不跨午夜）+窗口≥间隔；_sched_heal 启动 1h 后任务被删自动补建；★ 状态行读 XML 的 Interval/Duration 必须只在 <Repetition> 块里搜（否则命中 IdleSettings 的 PT10M）；验收 tools\test_schedule.py（41 项，真实建→停→还原+mutex）。
- ★★ 设置窗布局（2026-12-06 实际踩过）：底部按钮条 bar 必须在 body **之前** pack(side="bottom") —— body 是 expand，先 pack 会吃满高度、后 pack 的 bottom 条被挤成 0 高、整排按钮消失；卡片多了还要把 body 塞进 Canvas+Scrollbar（7 张卡 1080p 塞不下），滚轮绑卡片区所有控件，别用 bind_all（会盖掉制造台滚轮）。
- ★ 测试卫生：test_theme_ui.py 遍历主题会改内存 self._theme_id 且不还原，后续测试一调 save_settings() 就把 tactical 写进 settings.json、清空 custom_schemes（实际踩过）；已加 orig_theme 还原。新写测试凡改内存态，收尾必须还原。
- ★★ 版本与自动更新（2026-12-06 晚）：APP_VERSION="1.0.0" 在 aq_app.py 顶部，★ 每次发版必须 +1；settings 增 update_url/update_auto_check/update_last_check/update_skip_version；启动 after(4000) 拉 version.json（{"version","url","notes","min_version"}），静默失败；下载校验 ≥10MB+MZ 头；替换靠 updates\_apply_update.bat（★ 必须 GBK 写，cmd 按 936 解；★ 不能出现 %date% 之类会撞 Python % 格式化的字面量），move 旧 exe→.new + copy 新的 + 失败回滚；发版流程见 docs\更新说明.md；验收 tools\test_update.py（40 项，_inline=True 才不炸 mainloop）。
- ★★ 两个通用坑：① _reuse_child(key) 返回 True/False 不是窗口对象，写 `if win is not None: return` 会导致窗口永远建不出来（mock 掉整个 UI 方法的测试查不出来）；② 色板键是 C_HEAD_TXT（不是 C_HEAD_TEXT）、没有 C_INPUT_BG（输入框底色用 C_CARD_ALT）；③ 彩色 emoji（🎁⏰📦）在 tkinter Text/Label 里是方框，只用 ✅❌⚙⚠。
- ★ save_settings() 不写 theme_id（主题只由 _save_theme_setting 写）：一个字段两个写入者会让「遍历主题的测试」把临时值固化进用户配置（2026-12-06 连踩两次）。
- ★★ 开源（2026-12-06）：仓库 https://github.com/xiaobai917813/aq-helper（Public，owner 显示名 `From scratch`），分支 main，Release v1.0.0 附件 `aq-helper.exe`；`.gitignore` 排 config/aq_cookie*、settings.json、backup、logs、updates、app/build、app/dist、__pycache__、tools/unpack_wxapkg.py + tools/aq_app_extracted（逆向产物不外发，用户明确只要源码）、assets/item_images|items|market|_cdn_cache|shop_cache；README 里图片引用 docs/*.png 会随仓库一起公开。
- ★★ 国内网络下载（2026-12-06 实测）：GitHub 的 release 直链和 raw 直链，**小文件能下**（version.json 328 字节 / 1.4s），但 **34.5MB 的 exe 稳定卡死** —— 不是随机波动，是连接建立后不吐数据、撑满 30s socket 超时；`curl.exe` 直接 SSL exit 35。解法：`version.json` 的 url 挂 `https://gh-proxy.com/` 前缀（实测 34.56MB / 37.2s / 950KB/s / sha256 一致）；同刻 ghproxy.net、ghfast.top、github.moeyy.xyz、ghproxy.cc 全挂。程序端 `_download_update` 已加 `Range: bytes=0-` + 失败重试 2 次（歇 1.5s、清半截文件），验收见 test_update.py 的「首次连接被截断 → 自动重试」。
- ★ 仓库里另有 `release/aq-helper.exe`（与 Release 附件同一文件，36,238,427 字节 / sha256 48ffa560…），是 raw 直链的备份路径；代价是仓库多 34.5MB，clone 慢。
<!-- ALWAYS-REMEMBER:END -->


