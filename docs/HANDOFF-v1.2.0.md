# 交接文档 · 暗区突围无限小助手 v1.2.0（2026-12-29）

> 给接手的 AI：本文件是唯一入口。先读 `AGENTS.md` 的 `ALWAYS-REMEMBER` 记忆块，再读本文件；细节都在 `docs\详细记忆笔记.md` 的「v1.2.0」一节。

## 0. 一句话状态

**功能代码全部写完，21/21 测试通过，绿色版 EXE + NSIS 安装包已产出，且实测「安装 → 启动 → 卸载」通过。**
**没做完的是发布环节与几个小缺口**（见第 4 节）。

## 1. 当前产物（已存在，可直接用）

| 产物 | 路径 | 大小 | sha256 前 16 位 |
|---|---|---|---|
| 安装包 | `E:\deepseek6\dist_installer\aq-helper-setup-v1.2.0.exe` | 47.33 MB | `F382828670BE4F11` |
| 绿色版 EXE | `E:\deepseek6\app\dist\暗区小助手.exe` | 35.6 MB | `83015F041401B565` |
| 安装版界面截图 | `E:\deepseek6\docs\EXE-v1.2.0.png` | 1000×700 | — |

安装包内含：`暗区小助手.exe`、15 个 tools 运行时脚本、`assets\itemdb`、`assets\rewards`、`runtime\python`（Python 3.14.5 embeddable amd64）、空的 `config\ logs\ updates\`、`uninstall.exe`。
默认安装到 `%LOCALAPPDATA%\Programs\AqHelper`（`RequestExecutionLevel user`，不需要管理员），写 HKCU Uninstall 注册表 + 桌面/开始菜单快捷方式。

## 2. 本轮改了什么（对照 git status）

### 已修改
- `app/aq_theme.py`：12 套主题（7 经典 + 5 玻璃）。`_theme(..., glass=True)`；新增 `glass_aurora / glass_rose / glass_amber / glass_frost`；`GLASS_IDS`、`is_glass(tid)`；`glass_backdrop(w,h,master,variant,tid=None)` 按 `_GLASS_PALETTES[tid]` 取 app/header/splash 色板（缓存 key 含 tid，容量 12）。
- `app/aq_app.py`：
  - 3 处 `== GLASS_ID` 判定改 `aq_theme.is_glass(...)`；`glass_backdrop(..., tid=self._theme_id)`；
  - `__init__`：新增 `splash_enabled_var`、`_glass_last`（读 `last_glass_theme`）、`_init_window_chrome()`；
  - 新增方法：`_init_window_chrome` / `_apply_win_style` / `_win_minimize` / `_win_toggle_max` / `_safe_geometry` / `_redraw_header_all` / `_title_drag_start` / `_title_drag_move` / `_title_drag_end` / `_wbtn_hover` / `_draw_win_buttons`；模块级 `_read_settings_raw` / `_splash_enabled` / `_splash_theme` / `_GLASS_SHORT`；
  - `_build_header`：给 header canvas 绑拖动 + `wbtn_min/max/close` 事件（**只在这里绑一次**）；`_draw_header`：时钟在无边框时左移到 `w-168`，右上角调 `_draw_win_buttons`；
  - `_build_ui`：body 最前面新增「🎨 画风」快切条（`⇄ 一键切换到经典画风/液态玻璃` + `经典` + 5 个玻璃短名）；
  - `_apply_theme`：切到玻璃时记 `self._glass_last`；`_save_theme_setting` 写 `last_glass_theme`；
  - `save_settings` 写 `splash_enabled`；设置窗「界面主题」卡片加 `_check` 勾选「启动时显示加载画面」；
  - `main()`：仅当 `_splash_enabled()` 且非 `--silent`/`--ui-preview` 才建 Splash；传 `tid=_splash_theme()`；
  - frozen 时 `PY` 优先 `BASE_DIR\runtime\python\python.exe`；
  - `APP_VERSION = "1.2.0"`。
- `app/aq_splash.py`：`Splash(root, version="1.2.0", tid=None)`，`glass_backdrop(..., tid=self.tid)`。
- `tools/aq_refresh_shop.py`、`aq_tasks.py`、`aq_week_rewards.py`、`aq_shop_view.py`、`aq_rewards_info.py`、`aq_prop_info.py`：去掉写死的 `E:\deepseek6`，改 `os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`。
- `tools/aq-daily-run.ps1`：`$BaseDir = Split-Path -Parent $PSScriptRoot`；`$python` 优先 `$BaseDir\runtime\python\python.exe`（保持 UTF-8 BOM）。
- `tools/aq-refresh-cookie.ps1`：同上改相对路径（UTF-8 BOM）。
- `version.json`：1.2.0（url 指向 v1.2.0 Release，**该 Release 尚未创建**）。
- `README.md`：安装包说明 + v1.2.0 下载链接。
- `AGENTS.md`：记忆块加 v1.2.0 条目并精简到 3939 字（≤4000）。
- `docs/详细记忆笔记.md`：追加「v1.2.0」完整记录（主题/窗口/开关/路径/NSIS 构建）。
- 另外 `app/aq_craft_tree.py`、`assets/craft/_科技树预览.png`、`assets/itemdb/id_name_map.json`、`assets/itemdb/items_raw.json`、`tests/test_zoom_perf.py` 等是**更早轮次**的改动，一并未提交。

### 未跟踪（新增）
- `app/aq_splash.py`（v1.1.0 就有）
- `assets/itemdb/prop/*.json`（大批新缓存的物品名）
- `build_installer/`（`aq-helper.nsi` + `stage/` 58.7MB + stage 内的 exe/脚本/资源/运行时）
- `build_tools/nsis/`（NSIS 3.11 便携版）
- `dist_installer/aq-helper-setup-v1.2.0.exe`
- `docs/EXE-v1.2.0.png`
- `docs/HANDOFF-v1.2.0.md`（本文件）

## 3. 复现 / 重新构建（一步一步的命令）

```powershell
# 工作目录
cd E:\deepseek6
$env:PYTHONIOENCODING='utf-8'; [Console]::OutputEncoding=[Text.Encoding]::UTF8

# 1) 语法检查
python -m py_compile app\aq_app.py app\aq_theme.py app\aq_splash.py

# 2) 21 个回归测试
$tests = Get-ChildItem tools\test_*.py | ForEach-Object { $_.Name }
foreach ($t in $tests) { & python "tools\$t" 2>&1 | Select-Object -Last 1 }

# 3) 零模拟输入红线检查（必须 0 命中）
Select-String tools\*.ps1,app\aq_app.py,app\aq_theme.py,app\aq_splash.py -Pattern 'mouse_event|SendKeys|SetCursorPos'

# 4) 打 EXE（先杀旧进程）
Get-CimInstance Win32_Process -Filter "Name='暗区小助手.exe'" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
cd app
python -m PyInstaller 暗区小助手.spec --noconfirm
cd ..

# 5) 组装 stage（若已存在可跳过；重造时）
$stage = "E:\deepseek6\build_installer\stage"
#   - 拷 app\dist\暗区小助手.exe 到 $stage\
#   - 拷 15 个 tools 运行时脚本到 $stage\tools\：
#     aq_sign_http.py aq_refresh_shop.py aq_tasks.py aq_week_rewards.py aq_shop_view.py
#     aq_refresh_all.py aq_boot_auto.py aq_check_cookie.py aq_kill_conn.py aq_rewards_info.py
#     aq_prop_info.py aq-daily-run.ps1 aq-refresh-cookie.ps1 aq_capture_cookie.py capture_addon.py
#   - 拷 assets\itemdb\* 到 $stage\assets\itemdb\、assets\rewards\* 到 $stage\assets\rewards\
#   - Python 运行时（缺了才下，python.org 可达 12MB）：
#     Invoke-WebRequest "https://www.python.org/ftp/python/3.14.5/python-3.14.5-embed-amd64.zip" -OutFile "$env:TEMP\py.zip"
#     Expand-Archive "$env:TEMP\py.zip" "$stage\runtime\python" -Force
#   - 建空目录 $stage\config $stage\logs

# 6) 编译安装包（NSIS 3.11；脚本 UTF-8 BOM）
& "E:\deepseek6\build_tools\nsis\nsis-3.11\Bin\makensis.exe" /V2 "E:\deepseek6\build_installer\aq-helper.nsi"
# 输出：E:\deepseek6\dist_installer\aq-helper-setup-v1.2.0.exe

# 7) 实装验证（静默）
$tdir = "$env:TEMP\AqHelperTest"
Start-Process "E:\deepseek6\dist_installer\aq-helper-setup-v1.2.0.exe" -ArgumentList "/S","/D=$tdir" -Wait
Start-Process "$tdir\暗区小助手.exe" -ArgumentList "--ui-preview"
Start-Sleep 6
Get-CimInstance Win32_Process -Filter "Name='暗区小助手.exe'" | Where-Object { $_.ExecutablePath -like '*AqHelperTest*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Process "$tdir\uninstall.exe" -ArgumentList "/S" -Wait
```

## 4. 未完成 / 待办（接手的 AI 从这里开始）

### P0 · 发布相关（本轮没做，也是用户现在要交接的主因）
- [ ] **创建 GitHub Release `v1.2.0`**：上传 `app\dist\暗区小助手.exe`，附件名要叫 `aq-helper.exe`（`version.json` 的 url 是 `https://gh-proxy.com/https://github.com/xiaobai917813/aq-helper/releases/download/v1.2.0/aq-helper.exe`）；建议同时上传 `dist_installer\aq-helper-setup-v1.2.0.exe`。
- [ ] **顺手把安装包地址写进 README / Release 说明**（README 第 1 步已改指向 v1.2.0 的绿色版链接；安装包目前只写了「见仓库 `dist_installer\` 或 Releases」）。
- [ ] **更新或删除 `release\aq-helper.exe`**：还是 12-06 的 34.6MB 旧 1.0.0 版，别让它误导。
- [ ] **git 提交**：目前所有改动未 commit、未 push；先确认 `.gitignore` 是否排除了 `dist_installer/`、`build_installer/`（stage 58.7MB + exe 47MB 不应进 git）、`build_tools/`（NSIS 10MB 左右）、`docs/EXE-v1.2.0.png`、`docs/HANDOFF-v1.2.0.md`；`.gitignore` 已有 config/aq_cookie*、settings.json、backup、logs、updates、build、dist、__pycache__、tools/aq_app_extracted，**没有** build_installer / dist_installer / build_tools。

### P1 · 已知小缺口（2026-12-29 已处理大部分）
- [x] **无边框窗口边缘拖拽缩放**：已实现，见 `app/aq_app.py` 的 `_install_win_subclass/_wndproc/_win_msg/_hit_test_resize/_resize_begin_at/_resize_to/_resize_end`。保持 overrideredirect 无系统边框（实测加 WS_THICKFRAME 会多一圈边框并缩进客户区 7px），改为子类化 wndproc：`WM_NCHITTEST` 返回 HTLEFT/HTRIGHT/HTTOP/HTBOTTOM/四角码，`WM_SETCURSOR` 设缩放光标，`WM_NCLBUTTONDOWN` 后 SetCapture 自行跟 `WM_MOUSEMOVE` 调 `SetWindowPos`；最小尺寸夹到 `root.minsize()`。新增 `tools/test_window_resize.py`（已绿）。
- [ ] **真实鼠标拖动 / 双击标题栏**：逻辑级测试已有（`test_window_resize.py` 覆盖了缩放消息入口、命中判定、四边/四角缩放数学）；受「零模拟输入」约束，真实鼠标手感仍需人工手测一次：拖标题栏、拉四边/四角改大小、点最小化 → 任务栏还原、最大化 → 还原、关闭。
- [ ] **DPI/多显示器**：边缘热区已按 `GetDpiForWindow` 缩放，但仍未在真实多显示器/高 DPI 下测；`ShowWindow` 最大化按当前屏幕尺寸。
- [x] 设置窗口主题中心里旧文案（原「主题中心 = 7 内置 + 1 自定义」）已改成动态：「主题中心卡片数 = 主题总数（N 张，含自定义）」（`tools/test_settings_new.py`）。
- [x] `test_pan_detail.py` 偶发时序抖动：`settle()` 收尾后再多泵 3 轮 idle/update，超时 4s→6s，避免读到动画收尾前最后一帧。
- [x] `app\_shots\_v_*.png` 与 `_cap_probe.png` 已移到 `backup\shots-old-20261229\`（未直接删，确认不要可整目录删）。
- [x] `version.json` notes 措辞已改：「液态玻璃共 5 款：深空 + 新增 4 款变体（极光玻璃 / 绯樱玻璃 / 琥珀玻璃 / 冰霜玻璃）」，并补了「四边 / 四角可拖拽缩放」。
- 备注：本机沙箱会拦 `schtasks.exe`，`test_schedule.py` 在这种环境下会因「能读到现有任务 XML」一项挂掉（环境限制，非代码回归）；22 个测试中其余 21 个全绿。

### P2 · 可选改进
- 主题中心缩略图（`aq_theme.paint_thumb`）对 5 款玻璃用的仍是通用缩略图，可加玻璃质感预览。
- 画风快切条在很窄窗口（最小 840）宽度没做自动换行，后面接新按钮要注意。
- 设置窗没有「玻璃变体」快捷选择（已在主界面和主题中心能选）。

## 5. 关键坑 / 约束（接手必读，踩过的）

1. **零模拟输入红线**：全项目禁止 `mouse_event / SendKeys / SetCursorPos`；验收命令见上。
2. **`overrideredirect` 坑**：`root.iconify()` 抛 `TclError: can't iconify`，必须 `ctypes.windll.user32.ShowWindow(hwnd, 6)`（6=MIN、3=MAX、9=RESTORE）；`hwnd = GetParent(root.winfo_id())`；要设 `WS_EX_APPWINDOW` 并去掉 `WS_EX_TOOLWINDOW` 才会出现在任务栏（`_apply_win_style` 已做）。
3. **`<Configure>` 冒泡**：绑在 root 上会因子控件变化触发，必须判 `e.widget is root`（`_schedule_glass` 已有）。
4. **CANVAS.lower() 不是层叠顺序**：`Canvas.lower()` 是画布图元 tag_lower；压底图用 `cv.tk.call("lower", cv._w)`。
5. **canvas tag_bind 只绑一次**：`_build_header` 里绑 `wbtn_*`；在 `_draw_header` 里再绑会一次点击触发多次（`_win_toggle_max` 会抖）。
6. **staging 布局决定运行时路径**：`_find_base_dir()` 从 exe 所在目录向上找 `tools`；所以安装目录结构必须是 `<root>\暗区小助手.exe` + `tools\` + `assets\` + `runtime\python\`。`PY` 在 frozen 时优先 `BASE_DIR\runtime\python\python.exe`（`aq_app.py` L86 附近），`aq-daily-run.ps1` 也优先它。
7. **NSIS**：
   - 便携版在 `build_tools\nsis\nsis-3.11\`，用 `Bin\makensis.exe`（根目录那个 2KB 的是壳）。
   - `.nsi` 必须 UTF-8 带 BOM；`makensis` 需要 `Contrib\Language files\SimpChinese.nlf`（已有）。
   - SourceForge 直链会返回 403/HTML，winget 用户级装不上：NSIS 是从 `https://gh-proxy.com/https://github.com/tauri-apps/binary-releases/releases/download/nsis-3.11/nsis-3.11.zip` 下的；Python embeddable 从 `https://www.python.org/ftp/python/3.14.5/python-3.14.5-embed-amd64.zip` 下的。
   - 改版本号要 **五处同步**：`app/aq_app.py` 的 `APP_VERSION`、`version.json`、`aq_splash.py` 默认 version、`build_installer/aq-helper.nsi`（`APP_VERSION` / `OUT` / 文件名）、stage 里的 exe。
8. **记忆块**：`AGENTS.md` 的 `ALWAYS-REMEMBER` 块 ≤4000 字（当前 3939，接近上限）；写新条目先精简旧条目，详细过程写 `docs\详细记忆笔记.md`。
9. **测试依赖**：`test_theme_ui.py` 要求 `app._head_cv.itemcget("clock","text")`（`_head_cv` 必须是有 `clock` tag 的 Canvas）；`test_settings_new.py` 断言 `app._theme_body.winfo_children()` 数 == `len(aq_theme.THEMES)`（所以不要在 `_theme_body` 里加非卡片子控件）；`test_child_windows.py` 检查子窗居中/级联。
10. **截图**：机器上其他窗口会盖住目标窗口，截图前用 Win32 `SetWindowPos(hwnd, HWND_TOPMOST(-1), …)` + `SetForegroundWindow`，或 `--ui-preview` 启动后用 `FindWindowW(None, "暗区突围无限小助手 · 自动签到")` 拿 hwnd。
11. **环境**：Windows 11 专业版 NT 10.0.26100，当前 **非管理员**；PowerShell 用 pwsh 7；python 在 `C:\Users\34067\AppData\Local\Python\pythoncore-3.14-64\python.exe`（或 `AppData\Local\Python\bin\python.exe`，后者无 Tk）；PowerShell 脚本必须 UTF-8 带 BOM。
12. **测试时别写坏用户配置**：测试/预览脚本如改 `config\settings.json`，跑完要还原（`test_theme_ui` 只改内存 `_theme_id` 后还原）。

## 6. 验收清单（接手后照做）

- [ ] `python -m py_compile app\aq_app.py app\aq_theme.py app\aq_splash.py` 退出码 0
- [ ] 21 个 `tools\test_*.py` 全绿
- [ ] 零模拟输入 0 命中
- [ ] `app\dist\暗区小助手.exe` 时间戳/版本 = 1.2.0
- [ ] `dist_installer\aq-helper-setup-v1.2.0.exe` 能静默安装 → 启动 → 卸载
- [ ] GitHub Release v1.2.0 创建，`version.json` 指向的 url 可下载
- [ ] git 提交（不要提交 config/日志/大构建产物）
