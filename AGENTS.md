# 记忆库

> 由 `memory-add.cjs` / 「记忆库」面板维护；`ALWAYS-REMEMBER` 标记块每轮注入系统提示词。
> 详细逆向记录见 `docs\暗区小助手-接口分析.md` 与 `docs\暗区小助手-自动签到使用说明.md`。

<!-- ALWAYS-REMEMBER:BEGIN -->
- 项目：E:\deepseek6 = 「暗区突围无限小助手」自动签到 EXE（appid wx80f36a4e7fe0cdd0）；后端 comm.ams.game.qq.com/ide/；解包 tools\aq_app_extracted。★ 接口/奖励/抓包/数据源/脚本/主题/定时/更新的**全部细节与踩坑** → `docs\详细记忆笔记.md`（本块只留索引与红线）
- Cookie 分号分隔（逗号→ret:101）。签到 actId=55_uMBqb4；商店 actId=32_DUMvS6 flowToken=INJHgL chartId=373023，jData 在 r["data"]["jData"]；剩余=all_refresh_num−exchange_trade_shelfs_refresh_num；next_time 冷却 1h。
- ★★ 零模拟输入：禁 mouse_event/SendKeys/SetCursorPos；验收用 Select-String 扫 tools\*.ps1 与 app\*.py 零命中。
- ★★ 打包：`cd app; python -m PyInstaller 暗区小助手.spec --noconfirm`；先杀 exe；★ 解释器 `AppData\Local\Python\bin\python.exe`（PATH 首个无 Tk）。
- ★ PowerShell 三坑：.ps1 必须 UTF-8 带 BOM；System.Drawing.Common 只有 pwsh7；调脚本一律 pwsh 7.x；捕获 python 输出必设 `[Console]::OutputEncoding=UTF8`；无 `$([if(...)])` 写法。
- ★★ tkinter 五坑：①图片框 Frame+propagate(False)；②底部控件先 pack(side=bottom) 否则被日志吃光；③图用 tk.PhotoImage 挂 self（非 PIL.ImageTk）；④子窗走 _place_child；⑤reqheight 等 idle；⑥彩色 emoji 在 Label 里是方框，只用 ✅❌⚙⚠。
- ★★ 子窗口两铁律：① **禁 .transient()**（主窗最小化子窗被藏）→_place_child 里 topmost+after(500) 撤销；② **必须单例复用**（aq_app._reuse_child/_reg_child；制造台 _INSTANCE+deiconify）；验收 test_singleton_child.py。★ _reuse_child 返回 bool 不是窗口对象。
- ★★ 制造台 aq_craft_tree.py：左卡外框固定 184；缩放 Z_PER_NOTCH=0.01；_zoom_shown 用时间轴线性插值 + 单帧位移硬上限 Z_ANIM_MAX_STEP=1.3%（禁 ease gap 比例，禁动画中改 _anim_dur）；Shift 滚轮前先 _zoom_cancel；细节见笔记。
- ★★ 测试：tools\test_*.py 共 21 个全绿才算过；改常量先查测试里写死的数。
- ★★ 抓包：servicewechat 走系统代理能抓、ams.game.qq.com 拦不到；看图用 msedge；物品图 aqtwwx.top/images/items/<uuid>.png。
- ★★ 图鉴：aqtwwx.qq.com/cp/a20260909ca/js/data.js → 25 配方+247 研究；工具 aq_craft_data.py；数据 assets\craft\recipes.json。
- login/game/damage 需真实数据；活跃度 100 才领第一档；日常「一键全自动」纯 HTTP，验证 aq_prop_info.py --shop（29/29）。
- ★★ 开机两开关解耦（Run 键免管理员）：AQ_DailySign_BootRun=`"<exe>" --bootrun`（无窗口 9.3s 退出）+AQ_DailySign_GUI=`"<exe>"`；不能用 /SC ONSTART。
- ★★ Cookie 检查 tools\aq_check_cookie.py：仅 ret==101/sMsg 命中 LOGIN_HINTS 判失效+复测；其他非 0/网络异常=unknown（曾致重绑无效）；glob 排 aq_cookie__tmp_*；旧号用「🗑删除账号」清。
- ★★ 判定口径：logs\run_history.json 今天有 full_ok→-Lite 否则全套；GUI 跑完调 aq_boot_auto.py --mark-full [--fail]；`--json`=执行+JSON，预演必须 `--dry`。
- ★★ 主题（aq_theme.py）：12 套（7 经典+5 玻璃），颜色一律 self.C_XXX 禁写死 #hex；★ 换肤必须 root.configure(bg=C_BG)；★ _save_theme_setting 必须同时写 custom_theme；save_settings() 不写 theme_id。
- ★★ 定时走 Windows 计划任务 AQ_DailySign（不是 tk after）；schtasks /XML 收发都 UTF-16 带 BOM；静默 `--bootrun`、弹窗 `--schedrun`（CreateMutexW 单例）；★ 状态行读 Interval/Duration 只在 <Repetition> 块里搜。
- ★★ 版本与自动更新：APP_VERSION 在 aq_app.py 顶部，★ 每次发版必须 +1；启动 after(4000) 拉 version.json；替换靠 updates\_apply_update.bat（★ 必须 GBK 写，不能出现 %date% 之类撞 Python % 格式化的字面量）。
- ★★ v1.1.0（2026-12-29）：新增 glass 主题（老用户首次启动自动切一次，theme_glass_migrated 落盘）+ aq_splash 启动画面（--silent/--ui-preview 不弹）；主界面隐藏制造台入口（acts2 那行注释掉，代码全留）；商店刷出钥匙提醒（_shop_key_items + assets\shop_cache\key_alert_state.json 去重）。
- ★★ v1.2.0（2026-12-29）：玻璃 5 款（glass/glass_aurora/glass_rose/glass_amber/glass_frost；is_glass/GLASS_IDS，glass_backdrop(tid=) 按 _GLASS_PALETTES 取色）；主界面「画风」快切条（经典⇄玻璃 + 5 款直选，settings.last_glass_theme）；无边框窗口自绘三键（_init_window_chrome：overrideredirect+APPWINDOW，ShowWindow 6/3/9；_draw_win_buttons tag wbtn_*；_title_drag_* 拖动）；settings.splash_enabled 开关；tools 6py+2ps1 改相对路径、PY 优先 BASE_DIR\runtime\python\python.exe；安装包 dist_installer\aq-helper-setup-v1.2.0.exe（NSIS 3.11 便携版 build_tools\nsis；脚本 build_installer\aq-helper.nsi + stage，含 Python 3.14.5 embeddable）。
- ★★ Tk 坑（2026-12-29 实测）：Canvas.lower() 是 tag_lower（画布图元），不是控件层叠顺序！要把底图压最底必须 `cv.tk.call('lower', cv._w)`（或 root.tk.call('lower', '.!canvas')）；<Configure> 会因子控件冒泡，绑-root 时要判 `e.widget is root`。PIL 12 无 PPM 编码器 → glass_backdrop 用 PNG 字节喂 tk.PhotoImage。
- ★★ 开源：github.com/xiaobai917813/aq-helper（Public/main，Release 附件 aq-helper.exe）；.gitignore 排 config/aq_cookie*、settings.json、backup、logs、updates、build、dist、__pycache__、tools/aq_app_extracted。
- ★★ 国内下载：GitHub 大文件卡死，version.json 的 url 挂 gh-proxy.com 前缀；_download_update 已加 Range+重试 2 次。
- ★★ 记忆纪律：本块 ≤4000 字，写新条目先精简旧条目；细节进 `docs\详细记忆笔记.md`，别把过程写进块里。
<!-- ALWAYS-REMEMBER:END -->


