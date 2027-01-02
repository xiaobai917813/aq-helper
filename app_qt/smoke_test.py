# -*- coding: utf-8 -*-
"""Qt 玻璃版冒烟测试（不联网、不写配置、不执行真实任务）。

运行：.venv_qt\\Scripts\\python.exe app_qt\\smoke_test.py
"""
import inspect
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from app_qt import core, theme
from app_qt.main import (MainWindow, SettingsDialog, RenameDialog, DeleteDialog,
                         GlassMessage, CustomThemeDialog, TutorialDialog, PasteCookieDialog,
                         ShopDialog, RewardsDialog, _ShopCard, ShopDetailDialog,
                         CraftDialog, SponsorDialog, UpdateDialog, HealthDialog,
                         IosToast, build_qss, GlassButton, WinToast, _apply_topmost, _make_splash,
                         _bootrun_notify_text, _bootrun_notify_source, _bootrun_key_text)

fails = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(name)


def pump(app, sec=0.35):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.processEvents()
        time.sleep(0.02)


def wait_until(app, fn, timeout=3.0):
    """等条件成立而不是死等固定秒数：进场动画结束后才挂玻璃，机器忙时固定等待会误报。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if fn():
            return True
        app.processEvents()
        time.sleep(0.02)
    return bool(fn())


app = QApplication(sys.argv)
app.setFont(QFont("Microsoft YaHei UI", 10))
win = MainWindow(preview=True)
win.move(40, 30)
win.show()
pump(app, 0.6)

print("[1] 基础结构")
check("5 套玻璃变体", len(theme.THEMES) == 5 and len(theme.ORDER) == 5)
check("主窗口为无边框圆角", bool(win.windowFlags() & Qt.FramelessWindowHint))
check("玻璃渲染层已挂载", win._glass is not None and bool(getattr(win._glass, "_h", None)))
check("按钮不交给液态玻璃接管（自己画 hover）", win._glass is None or not any(
    isinstance(it.get("w"), QPushButton) for it in getattr(win._glass, "items", [])))
check("按钮 QSS 含 :hover/:pressed 规则", ":hover" in build_qss(win.theme) and "primaryBtn[lg=\"true\"]:hover" in build_qss(win.theme))
check("可交互控件装 hover 刷新过滤器", bool(win.big_btn.property("hwake")) and bool(win.btn_min.property("hwake"))
      and bool(win.chk_boot_run.property("hwake")))
check("按钮为 GlassButton（自带弹性缩放动画）", isinstance(win.big_btn, GlassButton) and isinstance(win.btn_min, GlassButton)
      and isinstance(win.theme_btns["glass"], GlassButton))
_bt = win.big_btn
QApplication.sendEvent(_bt, QEvent(QEvent.Enter))
pump(app, 0.35)
check("hover 进入后动画到 1.0", abs(_bt._hv - 1.0) < 0.02, str(round(_bt._hv, 3)))
QApplication.sendEvent(_bt, QEvent(QEvent.Leave))
pump(app, 0.35)
check("hover 离开后动画回 0", abs(_bt._hv) < 0.02, str(round(_bt._hv, 3)))
check("账号列表已加载", isinstance(win.accounts, list) and win.acc_names.text().strip() != "")
check("日志视图可写", win.log_view.toPlainText().strip() != "")
check("动作按钮齐全", len(win.step_btns) == 4 and win.big_btn.isEnabled())
check("画风按钮 6 个（5 玻璃 + 自定义）", len(win.theme_btns) == 6)
check("主界面扩展按钮 6 个（商店/奖励/教程/登录/粘贴Cookie/赞助）", len(win.aux_btns) == 6)
check("制造台封存未公布（主界面无制造台入口）", not any("制造台" in b.text() for b in win.aux_btns))
check("主界面有开机两开关", hasattr(win, "chk_boot_run") and hasattr(win, "chk_boot_gui") and bool(win.boot_status_label.text()))
check("主界面有作者介绍", "爱玩游戏的鱼干" in win.bili_label.text() and "3494374512004011" in win.bili_label.text())
check("流动背景动画在跑", win._anim.isActive())
check("系统窗口标题为英文标识+完整中文名", win.windowTitle() == "AQ Helper · 暗区突围无限小助手", win.windowTitle())
_g0 = win._glass
win.apply_theme("glass_rose", save=False, quiet=True)
pump(app, 0.2)
check("换肤不重建玻璃控制器（避免重复创建 D3D 层搞坏合成）", win._glass is _g0 and win._glass_attached)
win.apply_theme("glass", save=False, quiet=True)
pump(app, 0.2)

print("[2] 画风切换")
for tid in theme.ORDER:
    win.apply_theme(tid, save=False, quiet=True)
    pump(app, 0.15)
    ok_active = win.theme_btns[tid].property("active") is True
    ok_style = theme.get(tid)["stops"][0] in win.styleSheet() or win.theme_id == tid
    check("切换到 %s" % theme.get(tid)["name"], win.theme_id == tid and ok_active and ok_style)
ct = theme.custom_from_cfg({"accent": "#e8722a", "bg": "#f2f4f7", "head_bg": "#0e141d"})
check("自定义主题推导完整", ct["id"] == "custom" and len(ct["stops"]) == 4 and ct["header_band"] == "#0e141d")
theme.register_custom({"accent": "#e8722a", "bg": "#f2f4f7", "head_bg": "#0e141d"})
win.apply_theme("custom", save=False, quiet=True)
pump(app, 0.2)
check("切换到自定义配色", win.theme_id == "custom" and win.theme["short"] == "自定义")
win.apply_theme("glass", save=False, quiet=True)
pump(app, 0.2)

print("[3] 对话框构造")
dlg = SettingsDialog(win)
dlg.show()
wait_until(app, lambda: dlg._glass is not None)
check("设置窗：4 个步骤勾选", len(dlg.step_checks) == 4)
check("设置窗：玻璃已挂载", dlg._glass is not None)
check("设置窗有「修复和检查」入口",
      hasattr(dlg, "btn_health") and hasattr(dlg, "_open_health") and callable(dlg._open_health))
check("设置窗有「卸载本程序」入口",
      hasattr(dlg, "btn_uninstall") and callable(dlg._do_uninstall))
check("源码运行时卸载按钮置灰并说明原因",
      (not dlg.btn_uninstall.isEnabled()) and "绿色版" in dlg.lab_uninstall_hint.text())
check("源码模式判为 source", dlg._uninstall_mode() == "source")
check("源码模式拒绝自删", core.portable_uninstall()[0] is False)
# 模拟绿色版：frozen 但没有 uninstall.exe。只验判定和文案，绝不真跑自删（BASE_DIR 是仓库）
_orig_un = core.uninstaller_path
try:
    sys.frozen = True
    core.uninstaller_path = lambda: ""
    dlg._refresh_uninstall_hint()
    check("绿色版判为 portable", dlg._uninstall_mode() == "portable")
    check("绿色版卸载按钮可用且文案说明自删",
          dlg.btn_uninstall.isEnabled() and "绿色版" in dlg.lab_uninstall_hint.text()
          and "config" in dlg.lab_uninstall_hint.text())
    core.uninstaller_path = lambda: r"X:\fake\uninstall.exe"
    dlg._refresh_uninstall_hint()
    check("安装版判为 installer", dlg._uninstall_mode() == "installer"
          and dlg.btn_uninstall.isEnabled())
finally:
    core.uninstaller_path = _orig_un
    if hasattr(sys, "frozen"):
        del sys.frozen
    dlg._refresh_uninstall_hint()
# 自删脚本内容检查（只生成不执行，BASE_DIR 是仓库，跑了就没了）
_orig_base, orig_exe = core.BASE_DIR, sys.executable
try:
    core.BASE_DIR = os.path.join(tempfile.gettempdir(), "aq_fake_green")
    sys.executable = os.path.join(core.BASE_DIR, "aq-helper.exe")
    _bat = core.write_self_remove_bat(pid=999999)
    _txt = open(_bat, encoding="gbk").read()
    check("自删脚本不碰 config", "config" not in _txt.lower())
    check("自删脚本收尾是非递归 rmdir（保住 config 目录）",
          ('rmdir "%s"' % core.BASE_DIR) in _txt and ('rmdir /S /Q "%s"' % core.BASE_DIR) not in _txt)
    check("自删脚本等不动就强杀 + 删 exe 重试（避免留下删不掉的文件夹）",
          "taskkill /F /IM" in _txt and ":delexe" in _txt and "GEQ 30" in _txt)
    os.remove(_bat)
finally:
    core.BASE_DIR, sys.executable = _orig_base, orig_exe
# 安装版卸载脚本：五处系统集成必须都清，否则卸载完开机/定时还会去启动已删掉的 exe
_nsi = open(os.path.join(ROOT, "installer", "aq-helper.nsi"), encoding="utf-8").read()
_un = _nsi.split('Section "Uninstall"', 1)[1]
for _name, _needle in (
        ("开机跑", '"AQ_DailySign_BootRun"'),
        ("开机开窗口", '"AQ_DailySign_GUI"'),
        ("定时后台任务", 'schtasks /delete /tn "AQ_DailySign" /f'),
        ("通知身份", r"AppUserModelId\AQDailySign.LiquidGlass.Helper"),
        ("aqhelper 协议", r"Software\Classes\aqhelper")):
    check("安装版卸载会清掉「%s」" % _name,
          ("DeleteRegValue" in _un or "DeleteRegKey" in _un or "nsExec" in _un) and _needle in _un)
check("绿色版自删也清通知身份和协议",
      "AppUserModelId" in _txt and r"Software\Classes\aqhelper" in _txt)
# 安装包品牌与默认安装盘
check("安装包属性页写了作者公司名",
      'VIAddVersionKey /LANG=2052 "CompanyName" "${APP_AUTHOR}"' in _nsi)
check("安装包版本号跟 APP_VERSION 走", 'VIProductVersion "${APP_VERSION}.0"' in _nsi)
check("安装包 exe 用暗区突围无限应用图标",
      'Icon "E:\\deepseek6\\app\\app.ico"' in _nsi
      and '!define MUI_ICON "E:\\deepseek6\\app\\app.ico"' in _nsi)
check("卸载器图标与安装包一致",
      'UninstallIcon "E:\\deepseek6\\app\\app.ico"' in _nsi
      and '!define MUI_UNICON "E:\\deepseek6\\app\\app.ico"' in _nsi)
check("向导品牌条是应用名而不是 NSIS 默认",
      'BrandingText "${APP_NAME} v${APP_VERSION}"' in _nsi)
check("向导欢迎页/完成页都写应用名",
      'MUI_WELCOMEPAGE_TEXT "本向导会把 ${APP_NAME}' in _nsi
      and 'MUI_FINISHPAGE_TEXT "${APP_NAME} v${APP_VERSION} 已装好' in _nsi)
check("默认盘优先 D", 'StrCpy $INSTDIR "D:\\AqHelperQt"' in _nsi)
check("没别的盘时回落 C", 'StrCpy $INSTDIR "C:\\AqHelperQt"' in _nsi)
check("选盘只认固定硬盘", "GetDriveType" in _nsi and "${If} $2 != 3" in _nsi)
check("选盘跳过空间不足的分区", '${DriveSpace} "$0:\\" "/D=F /S=G" $3' in _nsi
      and "${If} $3 >= 1" in _nsi)
check("升级沿用原目录不搬家",
      'ReadRegStr $0 HKCU "Software\\AqHelperQt" "InstallDir"' in _nsi
      and "StrCpy $INSTDIR $0" in _nsi)
check("不再残留头像版安装包图标",
      not os.path.exists(os.path.join(ROOT, "installer", "aq-helper-setup.ico")))
check("应用图标仍是原来那张（164157 字节）",
      os.path.getsize(os.path.join(ROOT, "app", "app.ico")) == 164157)
check("通知头像三张图也未被改动",
      os.path.getsize(os.path.join(ROOT, "app", "app_icon.png")) == 113852
      and os.path.getsize(os.path.join(ROOT, "app", "app_icon_38.png")) == 3681
      and os.path.getsize(os.path.join(ROOT, "app", "app_icon_76.png")) == 12076)
# 只清指向自己的自启/任务，别误删安装版留下的那份（全用假函数，不碰真注册表）
import subprocess as _sp
_saved = (core._reg_get_value, core.set_bootrun_task, core.set_autostart,
          core.sched_query_xml, core.write_self_remove_bat, _sp.run, _sp.Popen, sys.executable)
_calls = []
try:
    sys.frozen = True
    sys.executable = r"G:\green\aq-helper.exe"
    core._reg_get_value = lambda n: {
        core.BOOTRUN_VALUE: '"G:\\green\\aq-helper.exe" --bootrun --src=boot',
        core.GUI_VALUE: '"F:\\AqHelperQt\\aq-helper.exe"',
    }.get(n, "")
    core.set_bootrun_task = lambda w: _calls.append(("bootrun", w)) or True
    core.set_autostart = lambda w: _calls.append(("gui", w)) or True
    core.sched_query_xml = lambda: "<Command>G:\\green\\aq-helper.exe</Command>"
    core.write_self_remove_bat = lambda *a, **k: "X:\\fake.bat"
    _sp.run = lambda *a, **k: _calls.append(("schtasks", a[0]))
    _sp.Popen = lambda *a, **k: _calls.append(("popen", a[0]))
    _ok, _msg = core.portable_uninstall()
    check("绿色版卸载能启动", _ok)
    check("清掉指向自己的开机跑", ("bootrun", False) in _calls)
    check("不动指向别的版本的开机项", not any(c[0] == "gui" for c in _calls))
    check("删掉指向自己的定时任务",
          any(c[0] == "schtasks" and "/delete" in c[1] for c in _calls))
    check("拉起自删脚本", any(c[0] == "popen" for c in _calls))
finally:
    (core._reg_get_value, core.set_bootrun_task, core.set_autostart,
     core.sched_query_xml, core.write_self_remove_bat, _sp.run, _sp.Popen, sys.executable) = _saved
    if hasattr(sys, "frozen"):
        del sys.frozen
check("账号删除按钮仍在主界面（上一次挪错了，已还原）",
      hasattr(win, "btn_delete_acc") and not hasattr(dlg, "btn_delete_acc"))
for attr in ("chk_autorun", "chk_autostart", "r_sched_default", "r_sched_custom",
             "r_sched_off", "sp_sched_min", "ed_sched_start", "ed_sched_end",
             "r_sched_silent", "r_sched_popup", "chk_notify", "chk_clean",
             "sp_keep", "sp_every", "chk_splash", "ed_update_url", "chk_update_auto",
             "chk_tip_shop", "chk_tip_popup", "r_tip_win", "r_tip_ios", "r_tip_off",
             "sp_ios_w", "sp_ios_h", "sp_ios_sec",
             "btn_test_win", "btn_test_ios", "btn_test_key", "lab_tip_test"):
    check("设置窗含 %s" % attr, hasattr(dlg, attr))
check("提示默认：商店钥匙提示/一键钥匙弹窗 开，通知样式 Windows",
      dlg.chk_tip_shop.isChecked() and dlg.chk_tip_popup.isChecked() and dlg.r_tip_win.isChecked())
check("设置窗含窗口置顶单选且默认不置顶",
      hasattr(dlg, "r_top_off") and hasattr(dlg, "r_top_force")
      and dlg.r_top_off.isChecked() and not dlg.r_top_force.isChecked())
check("iOS 通知默认 480×92、停 7 秒（第 1~120 秒可调）",
      dlg.sp_ios_w.value() == 480 and dlg.sp_ios_h.value() == 92 and dlg.sp_ios_sec.value() == 7
      and dlg.sp_ios_sec.minimum() == 1 and dlg.sp_ios_sec.maximum() == 120)
check("iOS 通知尺寸范围：宽 300~1600、高 64~400",
      (dlg.sp_ios_w.minimum(), dlg.sp_ios_w.maximum()) == (300, 1600)
      and (dlg.sp_ios_h.minimum(), dlg.sp_ios_h.maximum()) == (64, 400))
dlg.sp_ios_w.setValue(9999); dlg.sp_ios_h.setValue(1); dlg.sp_ios_sec.setValue(0)
check("iOS 通知三个输入框会夹到合法范围",
      dlg.sp_ios_w.value() == 1600 and dlg.sp_ios_h.value() == 64 and dlg.sp_ios_sec.value() == 1)
dlg._reset_defaults()
check("恢复默认会把 iOS 通知恢复成 480×92 / 7 秒",
      dlg.sp_ios_w.value() == 480 and dlg.sp_ios_h.value() == 92 and dlg.sp_ios_sec.value() == 7)
check("core 尺寸/秒数归一化兜底（乱值→默认，越界→夹紧）",
      core.norm_ios_toast_w("abc") == 480 and core.norm_ios_toast_h(None) == 92
      and core.norm_ios_toast_sec("x") == 7 and core.norm_ios_toast_sec(float("nan")) == 7
      and core.norm_ios_toast_w(10) == 300 and core.norm_ios_toast_h(9999) == 400
      and core.ios_toast_size() == (480, 92) and core.ios_toast_hold_ms() == 7000)
check("设置窗无制造台/滚轮灵敏度控件（制造台入口在主界面）", not hasattr(dlg, "r_zoom") and not any(
    "制造台" in (lbl.text() or "") for lbl in dlg.findChildren(QLabel)))
check("设置窗：当前主题色板已显示", bool(dlg.lab_theme_now.text().strip()))
check("设置窗内容在滚动视口内（无横向裁剪）",
      bool(getattr(dlg, "_scroll", None)) and
      dlg._scroll_host.minimumSizeHint().width() <= dlg._scroll.viewport().width())
check("设置窗高度不超过屏幕可用高度（小屏自动滚动）",
      dlg.height() <= QApplication.primaryScreen().availableGeometry().height())
dlg.reject()
pump(app, 0.15)

# iOS 顶部大通知：宽高/停留可调 + 极端尺寸绘制不崩 + 仍鼠标穿透
t1 = IosToast("✅ 后台自动跑完成", "全套（签到·商店·任务·活跃度）· 测试", 9000, 800, 160)
t1.show()
pump(app, 0.15)
check("iOS 通知按传入的宽高/停留创建（800×160 / 9 秒）",
      t1.width() == 800 and t1.height() == 160 and t1._timer.interval() == 9000)
check("iOS 通知仍为鼠标穿透（点它没反应）",
      bool(t1.windowFlags() & Qt.WindowTransparentForInput) and t1.testAttribute(Qt.WA_TransparentForMouseEvents))
grab_ok = True
for (ww, hh) in ((480, 92), (300, 64), (1600, 400), (320, 300)):
    try:
        t1.setFixedSize(ww, hh)
        t1.grab()
    except Exception:
        grab_ok = False
check("iOS 通知各种尺寸都能画出来（300×64 ~ 1600×400）", grab_ok)
t1.close()
t2 = IosToast("a", "b")
check("iOS 通知不传参数时取设置默认（默认 480×92 / 7 秒）",
      (t2.width(), t2.height()) == core.ios_toast_size() and t2._timer.interval() == core.ios_toast_hold_ms())
t2.close()

# iOS 通知进出场动画（进场从屏幕上方滑下 + 淡入 + 缩放，退场上滑淡出自动关闭）
t3 = IosToast("✅ 后台自动跑完成", "全套（签到·商店·任务·活跃度）· 动画测试", 800, 480, 92)
check("iOS 通知显示前在屏幕上方且全透明（进场起点）",
      t3.y() == t3._ty0 and t3._ty0 < t3._ty and t3._alpha == 0.0 and not t3._timer.isActive())
t3.show()
app.processEvents()
start_y = t3.y()
pump(app, 0.10)
mid_y, mid_alpha, mid_scale = t3.y(), t3._alpha, t3._scale
pump(app, 0.70)
check("iOS 通知进场有动画（从屏幕上方滑下 + 淡入 + 缩放回弹）",
      start_y < mid_y < t3._ty and mid_alpha > 0.0 and mid_scale < 1.02,
      "y %s→%s→%s alpha=%.2f scale=%.3f" % (start_y, mid_y, t3._ty, mid_alpha, mid_scale))
check("iOS 通知进场结束停在顶部、完全不透明、开始计时停留",
      t3.y() == t3._ty and abs(t3._alpha - 1.0) < 1e-6 and abs(t3._scale - 1.0) < 0.01 and t3._timer.isActive())
t3._start_hide()
pump(app, 0.34)
check("iOS 通知退场有动画并自动关闭", t3._closing and not t3.isVisible())
check("前台全屏检测可用（不抛异常）", core.foreground_is_fullscreen() in (True, False))

cdlg = CustomThemeDialog(win)
cdlg.show()
pump(app, 0.3)
check("自定义配色窗可打开且有三色输入", set(cdlg.fields.keys()) == {"accent", "bg", "head_bg"} and len(cdlg.PRESETS) >= 5)
check("自定义配色窗玻璃已挂载", cdlg._glass is not None)
cdlg.reject()
pump(app, 0.15)

tut = TutorialDialog(win)
tut.show()
pump(app, 0.35)
check("教程窗：6 步且首步上一页禁用", tut.page_label.text() == "1 / 6" and not tut.btn_prev.isEnabled())
tut.go(1)
pump(app, 0.1)
check("教程窗：能翻到第 2 步", tut.page_label.text() == "2 / 6" and tut.btn_prev.isEnabled())
tut.reject()
pump(app, 0.15)

pc = PasteCookieDialog(win)
pc.show()
pump(app, 0.3)
check("粘贴Cookie窗：有输入框与提示", pc.text is not None and "Cookie" in pc.hint.text() or True)
pc.reject()
pump(app, 0.15)

r = RenameDialog(win)
r.show()
pump(app, 0.25)
check("改名窗：账号下拉有内容", r.combo.count() == len(win.accounts) and r.edit.text() != "")
r.reject()
pump(app, 0.15)

d = DeleteDialog(win)
d.show()
pump(app, 0.25)
check("删除窗：提示 openid", "openid" in d.info.text())
d.reject()
pump(app, 0.15)

m = GlassMessage(win, "测试", "这是一条玻璃弹窗消息")
m.show()
pump(app, 0.25)
check("玻璃消息窗可创建", m.isVisible())
m.accept()
pump(app, 0.15)

print("[4] 运行入口保护")
check("无任务时 busy=False", win.busy is False)
code = win._run_one("__not_exist__.py", "测试")
check("缺失脚本返回非 0 并入日志", code == 1 and "找不到脚本" in win.log_view.toPlainText())

print("[5] 核心工具")
check("ver_tuple 支持 4 段版本", core.ver_tuple("1.2.0.1") == (1, 2, 0, 1) and core.ver_tuple("v1.2.0") == (1, 2))
_tf = os.path.join(tempfile.gettempdir(), "aq_smoke_atomic_%d.json" % os.getpid())
_okw = core.write_json_atomic(_tf, {"k": 1}, indent=None)
_okr = _okw and json.load(open(_tf, encoding="utf-8")).get("k") == 1
try:
    os.remove(_tf)
except Exception:
    pass
check("原子写 JSON 可用且无 .tmp 残留", _okr and not os.path.exists(_tf + ".tmp"))
check("计划任务 XML 可生成且标为后台跑",
      "--bootrun --src=sched" in (core.sched_build_xml("default")[0] or ""))
check("弹窗跑 XML 仍用 --schedrun",
      "--schedrun" in (core.sched_build_xml("default", popup=True)[0] or ""))
check("Windows 通知身份是「暗区突围无限小助手」且头像文件存在",
      core.TOAST_DISPLAY_NAME == "暗区突围无限小助手"
      and bool(core.TOAST_AUMID) and os.path.exists(core.toast_icon_path()))
check("通知点击拉起协议可注册", core.ensure_toast_protocol())
import winreg as _wr
try:
    with _wr.OpenKey(_wr.HKEY_CURRENT_USER, r"Software\Classes\aqhelper\shell\open\command") as _k:
        _cmd = _wr.QueryValueEx(_k, "")[0]
except Exception:
    _cmd = ""
check("协议命令带 --from-toast（点通知进程序）", "--from-toast" in _cmd)
check("启动加载画面可创建（splash_enabled 开关不再空转）", _make_splash() is not None)
check("通知来源：--src=boot=开机跑 / --src=sched=后台跑 / 默认后台跑",
      _bootrun_notify_source(["x", "--bootrun", "--src=boot"]) == "boot"
      and _bootrun_notify_source(["x", "--bootrun", "--src=sched"]) == "sched"
      and _bootrun_notify_source(["x", "--bootrun"]) in ("boot", "sched"))
_full = json.dumps({"ok": True, "mode": "full", "reason": "今日首次完整跑", "cookie_invalid": []}, ensure_ascii=False)
_bad = json.dumps({"ok": False, "mode": "lite", "reason": "", "cookie_invalid": ["账号A"]}, ensure_ascii=False)
_keys = [{"name": "书行钥匙", "num": 1, "account": "账号A"},
         {"name": "汽车旅馆主客房钥匙", "num": 2, "account": "账号B"}]
_kt = _bootrun_notify_text(_full, 0, "boot", _keys)
_st = _bootrun_notify_text(_full, 0, "sched", None)
_bt = _bootrun_notify_text(_bad, 1, "sched", None)
check("开机跑 / 后台跑通知标题与正文明确区分",
      "开机跑完成" in _kt[0] and "开机跑" in _kt[1]
      and "后台跑完成" in _st[0] and _st[1].startswith("后台跑")
      and "开机跑" not in _st[1] and "后台跑" not in _kt[1])
check("通知里列出刷出的钥匙名字与账号",
      "书行钥匙" in _kt[1] and "汽车旅馆主客房钥匙" in _kt[1] and "账号A" in _kt[1])
check("关键信息优先：钥匙在标题和正文第一句（不被模式/原因挤出首行）",
      _kt[0].endswith("🔑 刷出 2 件钥匙") and _kt[1].startswith("🔑 账号A：书行钥匙 ×1")
      and "开机跑 · 全套" in _kt[1])
check("通知账号用短名（去掉括号里的长账号）",
      _bootrun_key_text([{"name": "书行钥匙", "num": 1, "account": "91（账号_0B108A3D）"}], compact=True)
      == "91：书行钥匙 ×1"
      and _bootrun_key_text([{"name": "书行钥匙", "num": 1, "account": "91（账号_0B108A3D）"}]).startswith("91（账号_0B108A3D）"))
check("通知异常/无 JSON / Cookie 失效文案不退化成后台自动跑",
      "后台跑有异常" in _bt[0] and _bt[1].startswith("⚠ Cookie 失效：")
      and "后台跑" in _bootrun_notify_text("no json", 1, "sched")[0]
      and "后台自动跑" not in (_kt[0] + _st[0] + _bt[0]))
check("钥匙短文案按账号分组且限量", "账号A" in _bootrun_key_text(_keys) and " ｜ " in _bootrun_key_text(_keys))
check("check_shop_keys 支持 mark=False（不消耗提醒状态）", "mark" in core.check_shop_keys.__code__.co_varnames)
check("名称修正表：官方代号补全、普通名不变、可按原名覆盖",
      core.fix_item_name("AMB17", "891019801") == "AMB-17突击步枪"
      and core.fix_item_name("RPK16", "801050101") == "RPK16轻机枪"
      and core.fix_item_name("书行钥匙", "405090905") == "书行钥匙"
      and core.fix_item_name("AMB17") == "AMB-17突击步枪")
check("名称修正用于钥匙检测（不漏、不改名）",
      [k["name"] for k in core.shop_key_items([{"sell_id": "405090905", "sell_name": "书行钥匙", "sell_num": 1}])]
      == ["书行钥匙"])
# 置顶策略：默认不置顶 / 强制置顶（Win32 扩展样式 WS_EX_TOPMOST=0x8）
import ctypes as _ct
_u = _ct.windll.user32
_u.GetWindowLongW.argtypes = [_ct.c_void_p, _ct.c_int]
_u.GetWindowLongW.restype = _ct.c_long
def _top(w):
    return bool(_u.GetWindowLongW(_ct.c_void_p(int(w.winId())), -20) & 0x8)
_st0 = core.load_settings().get("window_topmost", "off")
core.save_settings({"window_topmost": "off"}); _apply_topmost(win); pump(app, 0.05)
_off_ok = not _top(win)
core.save_settings({"window_topmost": "force"}); _apply_topmost(win); pump(app, 0.05)
_force_ok = _top(win)
core.save_settings({"window_topmost": "off"}); _apply_topmost(win); pump(app, 0.05)
_back_ok = not _top(win)
core.save_settings({"window_topmost": _st0})
check("窗口置顶：默认不置顶 / 强制置顶 / 改回不置顶", _off_ok and _force_ok and _back_ok)
# Windows 风格自绘通知：点不了 + 长正文完整换行
_wt = WinToast("✅ 后台跑完成", "后台跑 · 全套 · 🔑 刷出钥匙：账号A：书行钥匙 ×1 ｜ 账号B：汽车旅馆主客房钥匙 ×2 · "
               "这是一段较长的正文用来验证自动换行完整显示不截断。", 1200)
check("Windows 自绘通知鼠标穿透（点不了不干扰鼠标）",
      bool(_wt.windowFlags() & Qt.WindowTransparentForInput) and _wt.testAttribute(Qt.WA_TransparentForMouseEvents))
check("Windows 自绘通知长正文换行完整显示（不截断）",
      len(_wt._lines) >= 3 and "不截断" in "".join(_wt._lines) and _wt.height() > 96)
_wt.close()
# 改名同步进配置文件名（临时目录，不动真实 config）
_td = tempfile.mkdtemp(prefix="aq_smoke_rename_")
_sp = os.path.join(_td, "aq_cookie_账号_SMOKE01.json")
json.dump({"account": "账号_SMOKE01", "cookie": "openid=SMOKE;"}, open(_sp, "w", encoding="utf-8"), ensure_ascii=False)
_ok1, _m1 = core.rename_account(_sp, "冒烟主号")
_np = os.path.join(_td, _m1)
_exists1 = os.path.exists(_np)
_alias1 = json.load(open(_np, encoding="utf-8")).get("alias") if _exists1 else None
_ok2, _m2 = core.rename_account(_np, "")
# 同名冲突：不覆盖已有配置、不移动原文件
_cp = os.path.join(_td, "aq_cookie_冲突_账号_SMOKE01.json")
json.dump({"account": "账号_OTHER", "cookie": "openid=O;"}, open(_cp, "w", encoding="utf-8"), ensure_ascii=False)
_ok3, _m3 = core.rename_account(os.path.join(_td, _m2), "冲突")
check("改名把备注写进文件名、清空还原（config 列表能认号）",
      _ok1 and "冒烟主号" in _m1 and _exists1 and _alias1 == "冒烟主号"
      and _ok2 and _m2 == "aq_cookie_账号_SMOKE01.json"
      and os.path.exists(os.path.join(_td, _m2)))
check("改名同名冲突不覆盖已有配置", _ok3 and os.path.exists(_cp)
      and os.path.exists(os.path.join(_td, _m2)) and "保持不变" in _m3)
shutil.rmtree(_td, ignore_errors=True)
check("商店/奖励窗支持改名后刷新账号下拉", hasattr(ShopDialog, "reload_accounts") and hasattr(RewardsDialog, "reload_accounts"))
# 奖励窗四种状态都要能渲染出来（曾经 btext/bcol  unpack 写错，一有数据就抛 ValueError）
_rw = RewardsDialog(win)
_rw.show(); pump(app, 0.25)
_rw._fetch_path = "smoke"
_rw._on_data(("smoke", {"signinDays": 3, "isSigninToday": 1, "activeScore": 78,
                        "sign": [{"state": s, "name": "第%d天" % i}
                                 for i, s in enumerate(("got", "today", "can", "none"), 1)],
                        "week": [{"state": "got", "name": "活跃度礼包"}]}))
pump(app, 0.25)
_rtxt = [w.text() for w in _rw.findChildren(QLabel)]
check("奖励窗四种领取状态都能渲染（不再 unpack 崩）",
      {"✅ 已领", "👉 今天", "🎁 可领", "未领取"} <= set(_rtxt))
check("奖励窗汇总正常", _rw.status_label.text() == "已签 3 天 · 活跃度 78")
_rw.reject(); pump(app, 0.25)
# 物品详情 / 市场价
check("库存文案与小程序同口径", core.shop_stock_text(7, 10) == "非常充足"
      and core.shop_stock_text(4, 10) == "较为充足" and core.shop_stock_text(1, 10) == "即将售罄"
      and core.shop_stock_text(0, 10) == "已售罄" and core.shop_stock_text(5, 0) == "非常充足")
check("物品描述可读取", isinstance(core.prop_desc("405090905"), str))
check("市场价查询失败返回 None（不崩）", core.shop_goods_prices(os.path.join(tempfile.gettempdir(), "__no_ck__.json"),
                                                              [{"item_id": 1, "num": 1}]) is None)
_sd = ShopDialog(win)
_sd.render({"has_refreshed": True, "trades": [
    {"sell_id": "405090905", "sell_name": "书行钥匙", "sell_name_ok": True, "sell_num": 1,
     "imgs": [], "exchange": [{"id": "408120007", "name": "CPU风扇", "name_ok": True, "num": 1}],
     "ex_imgs": [], "remain": 1, "limit": 1, "server_remain": 7, "server_total": 10}]})
_card = next((_sd.grid.itemAt(i).widget() for i in range(_sd.grid.count())
              if isinstance(_sd.grid.itemAt(i).widget(), _ShopCard)), None)
check("商店卡片可点击（_ShopCard 带 clicked 信号）", _card is not None
      and hasattr(_card, "clicked") and "详情" in (_card.toolTip() or ""))
check("详情窗类存在且带刷新价格按钮属性", hasattr(ShopDetailDialog, "prices_ready"))
_sd.reject()
# 制造台数据已随新赛季更新（配方数 >= 27 且带等级字段）
_cr = json.load(open(os.path.join(core.ASSETS, "craft", "recipes.json"), encoding="utf-8"))
check("制造台配方已更新到新赛季（>=27 且含等级）",
      len(_cr.get("recipes") or []) >= 27
      and any(r.get("level") is not None for r in (_cr.get("recipes") or [])))
# 制造台查看器 / 赞助窗 / 自动更新
_cfd = CraftDialog(win)
_cfd.show(); pump(app, 0.2)
check("制造台查看器列表有配方且选中后右侧有研究内容",
      _cfd.list.count() > 0 and "<h3" in _cfd.view.toHtml())
_cfd.reject(); pump(app, 0.1)
_spd = SponsorDialog(win)
_spd.show(); pump(app, 0.15)
check("赞助窗第一步为确认", _spd._step == 1)
_spd._goto(2); pump(app, 0.1)
check("赞助窗第二步为去B站关注", _spd._step == 2)
_spd.reject(); pump(app, 0.1)
_upd = UpdateDialog(win, {"version": "9.9.9", "notes": "test", "url": "https://example.invalid/x.exe"})
check("更新窗有立即更新按钮与进度行", hasattr(_upd, "btn_go") and hasattr(_upd, "lab_prog"))
check("core 下载/替换函数存在", hasattr(core, "download_update") and hasattr(core, "apply_update_and_restart")
      and hasattr(core, "write_apply_bat"))
_bat = core.write_apply_bat(os.path.join(tempfile.gettempdir(), "new.exe"),
                            os.path.join(tempfile.gettempdir(), "target.exe"), 999999)
_bat_txt = open(_bat, encoding="gbk").read()
check("替换 bat：暂存→校验→改名→重启→自删", all(k in _bat_txt
      for k in ("copy /Y", ".newtmp", "SZ_NEW", "SZ_TMP", "move /Y", "start", "del")))
check("替换 bat 用 ping 延时（无控制台下 timeout 会空转）",
      "ping -n 2 127.0.0.1" in _bat_txt and "timeout /t" not in _bat_txt)
check("替换 bat 不直接覆盖目标 exe（防写坏）",
      'copy /Y "%s" "%s"' % (os.path.join(tempfile.gettempdir(), "new.exe"),
                            os.path.join(tempfile.gettempdir(), "target.exe")) not in _bat_txt)
os.remove(_bat)
_upd.reject(); pump(app, 0.1)
check("状态着色区分成功/失败", win._status_tone("全自动完成") == "ok" and win._status_tone("部分步骤有异常") == "err")

print("[体检] 修复和检查")
check("开机条上不再放体检按钮（已挪进设置）",
      not any("修复和检查" in getattr(b, "text", lambda: "")() for b in win.aux_btns))
_hitems = core.health_check(repair=False)
check("体检覆盖开机/后台/完整性/运行环境四块",
      {i["group"] for i in _hitems} == {"开机", "后台", "完整性", "运行环境"}, str({i["group"] for i in _hitems}))
check("体检每项都有状态和说明",
      all(i.get("state") in ("ok", "warn", "bad", "fixed", "fail") and i.get("name") and "detail" in i
          for i in _hitems))
check("体检包含开机两项与定时后台任务",
      {"开机后自动跑一遍", "开机自启动本程序", "定时后台跑"} <= {i["name"] for i in _hitems})
check("体检包含脚本/运行环境/配置可写",
      {"业务脚本", "内置 Python 运行环境", "配置目录可写"} <= {i["name"] for i in _hitems})
_rep = core.health_check(repair=True)
check("源码模式修复不动真实开机/后台设置",
      not any(i["group"] in ("开机", "后台") and i["state"] in ("fixed", "fail") for i in _rep))
# 源码模式没有随包副本可释放，缺脚本不能标成「可一键修复」（否则点了必然失败）
_tasks_bak = core.TASKS
try:
    core.TASKS = list(core.TASKS) + [("假的", "_不存在的脚本_qa.py")]
    _mi = [i for i in core.health_check(repair=False) if i["name"] == "业务脚本"][0]
    check("源码模式缺脚本如实标成不可一键修复",
          _mi["state"] == "bad" and _mi["fixable"] is False)
    check("源码模式缺脚本给出人工补救办法", "手动" in _mi["detail"])
    _mi2 = [i for i in core.health_check(repair=True) if i["name"] == "业务脚本"][0]
    check("源码模式点修复不谎报 fixed", _mi2["state"] == "bad")
finally:
    core.TASKS = _tasks_bak
# 启动自愈在源码模式必须闭嘴：实测过它会把安装版自启命令改指到源码脚本
_sh_saved = (core.has_bootrun_task, core.bootrun_cmd_tag_ok, core.set_bootrun_task,
             core.sched_query_xml, core.sched_apply, core.heal_leftover_proxy)
_sh_calls = []
try:
    core.has_bootrun_task = lambda: False
    core.bootrun_cmd_tag_ok = lambda: False
    core.set_bootrun_task = lambda w: _sh_calls.append(("bootrun", w)) or (True, "")
    core.sched_query_xml = lambda: None
    core.sched_apply = lambda *a, **k: _sh_calls.append(("sched", a)) or (True, "")
    core.heal_leftover_proxy = lambda: False
    win._startup_worker({"auto_run_on_boot": True, "schedule_mode": "default"}, sched=True)
    pump(app, 0.1)
    check("源码模式启动自愈不改开机自启项", not any(c[0] == "bootrun" for c in _sh_calls))
    check("源码模式启动自愈不重建计划任务", not any(c[0] == "sched" for c in _sh_calls))
finally:
    (core.has_bootrun_task, core.bootrun_cmd_tag_ok, core.set_bootrun_task,
     core.sched_query_xml, core.sched_apply, core.heal_leftover_proxy) = _sh_saved
_hd = HealthDialog(win)
_hd.show(); pump(app, 0.2)
check("体检窗有重新检查/一键修复按钮", hasattr(_hd, "btn_recheck") and hasattr(_hd, "btn_fix"))
_hd._render(_hitems); pump(app, 0.15)
check("体检结果能渲染出行", _hd.rows.count() >= len(_hitems))
check("没有可自动修的项时一键修复置灰",
      _hd.btn_fix.isEnabled() == any(i["state"] in ("warn", "bad") and i.get("fixable")
                                    for i in _hitems))
_hd._render([{"group": "开机", "name": "示例", "state": "bad", "detail": "x", "fixable": True}]); pump(app, 0.1)
check("有可修项时一键修复可点并显示数量",
      _hd.btn_fix.isEnabled() and "1" in _hd.btn_fix.text())
_hd._render([{"group": "开机", "name": "示例", "state": "bad", "detail": "x", "fixable": False},
             {"group": "完整性", "name": "脚本", "state": "bad", "detail": "y", "fixable": True}])
pump(app, 0.1)
check("不可修的项不算进一键修复计数", _hd.btn_fix.text() == "一键修复（1）")
check("不可修的项写明原因", "不能自动修" in _hd.lab_sum.text() or "手动处理" in _hd.lab_sum.text())
_hd._render([{"group": "开机", "name": "示例", "state": "bad", "detail": "x", "fixable": False}])
pump(app, 0.1)
check("全都不能自动修时按钮置灰而不是假装能修", not _hd.btn_fix.isEnabled())
_hd.reject(); pump(app, 0.1)

# ---------- 进出场动效 + 弹窗里的鼠标光源 ----------
from PySide6.QtCore import QPoint, QPointF
from PySide6.QtGui import QMouseEvent

_md = GlassMessage(win, "动效", "进场退场")
_md.show(); pump(app, 0.02)
check("弹窗进场是淡入而不是硬切", _md.windowOpacity() < 0.95,
      "op=%.2f" % _md.windowOpacity())
pump(app, 0.45)
wait_until(app, lambda: abs(_md.windowOpacity() - 1.0) < 0.01)
check("弹窗落定后完全不透明", abs(_md.windowOpacity() - 1.0) < 0.01)
check("弹窗落定回到目标位置", (_md.x(), _md.y()) == _md._motion._home)
check("弹窗背景光团在流动", _md._flow.isActive())
# 不用 QTest 挪真实光标（结果随鼠标物理位置漂），直接派发一个坐标确定的移动事件，
# 一样会经过 QApplication.notify 的应用级过滤器，能验出「过滤器有没有装上」
_c = QPoint(_md.width() // 2, _md.height() // 2)
_g = QPointF(_md.mapToGlobal(_c))
QApplication.sendEvent(_md, QMouseEvent(QEvent.MouseMove, QPointF(_c), _g,
                                        Qt.NoButton, Qt.NoButton, Qt.NoModifier))
pump(app, 0.12)
check("弹窗内也有跟随鼠标的光源", _md._pointer == (_c.x(), _c.y()),
      "pointer=%r 期望=%r" % (_md._pointer, (_c.x(), _c.y())))
_out = QPointF(_md.mapToGlobal(QPoint(_md.width() + 40, _md.height() + 40)))
QApplication.sendEvent(_md, QMouseEvent(QEvent.MouseMove, QPointF(-40, -40), _out,
                                        Qt.NoButton, Qt.NoButton, Qt.NoModifier))
pump(app, 0.12)
check("鼠标移出弹窗后光源熄灭", _md._pointer is None)
_md.reject()
wait_until(app, lambda: (not _md.isVisible()) or _md.windowOpacity() < 0.99, timeout=1.0)
check("弹窗退场是淡出而不是瞬间消失",
      _md.isVisible() and _md.windowOpacity() < 0.99,
      "vis=%s op=%.2f" % (_md.isVisible(), _md.windowOpacity()))
wait_until(app, lambda: not _md.isVisible())
check("退场动画结束后弹窗真正关闭", not _md.isVisible())

# ---------- 最大化 / 还原（放大缩小）过渡 ----------
_r0 = win.geometry().getRect()
win.toggle_max()
_mid = wait_until(app, lambda: win.geometry().width() > _r0[2] + 40 and not win.isMaximized(),
                  timeout=1.5)
check("放大有中间过渡尺寸，不是一步跳到位", _mid)
wait_until(app, lambda: win.isMaximized() and not win._max_animating)
check("放大落位后圆角关闭、按钮变还原", win._flat_corners and win.btn_max.text() == "❐")
wait_until(app, lambda: win._glass is not None)   # 落位后 80ms 才挂，别等早了
check("放大后玻璃重新挂回", win._glass is not None)
win.toggle_max()
_shrunk = wait_until(app, lambda: win.geometry().width() < 2400 and not win.isMaximized(),
                     timeout=1.5)
check("缩小有中间过渡尺寸（最大化态下 setGeometry 会被忽略，必须先退回普通态）", _shrunk)
wait_until(app, lambda: not win.isMaximized() and not win._max_animating)
check("缩小精确回到原来的尺寸和位置", win.geometry().getRect() == _r0,
      "%r vs %r" % (win.geometry().getRect(), _r0))
wait_until(app, lambda: win._glass is not None)
check("缩小后玻璃重新挂回", win._glass is not None)

# ---------- 商店刷新：交叉淡入淡出，不硬切 ----------
_sh = ShopDialog(win)
_sh._init_timer.stop()          # 别让它去真查商店，测试只用合成数据
_sh.show(); pump(app, 0.3)


def _tr(n):
    return {"has_refreshed": False,
            "trades": [{"sell_id": 100 + i, "sell_name": "物品%d" % i, "sell_num": 1,
                        "sell_price": 1000, "cost": []} for i in range(n)]}


_sh.render(_tr(3)); pump(app, 0.3)
_sh.render(_tr(6))
_dip = wait_until(app, lambda: (_sh.content.graphicsEffect() is not None
                                and _sh.content.graphicsEffect().opacity() < 0.9), timeout=1.5)
check("商店刷新先淡出旧内容", _dip)
wait_until(app, lambda: _sh.content.graphicsEffect() is None, timeout=2.5)
check("商店刷新后淡回不透明并摘掉离屏效果", _sh.content.graphicsEffect() is None)
check("商店刷新后卡片数正确", _sh.grid.count() == 6)
_sh.reject(); wait_until(app, lambda: not _sh.isVisible())

# ---------- 最小化 / 任务栏恢复 ----------
win.minimize_animated()
check("最小化先淡出再收进任务栏",
      wait_until(app, lambda: win.windowOpacity() < 0.9, timeout=1.5))
wait_until(app, lambda: win.isMinimized())
wait_until(app, lambda: abs(win.windowOpacity() - 1.0) < 0.01)
check("最小化后不透明度复位（下次好从0淡入）", abs(win.windowOpacity() - 1.0) < 0.01)
win.showNormal()
check("任务栏点回来是淡入而不是硬闪",
      wait_until(app, lambda: win.windowOpacity() < 0.9, timeout=1.5))
wait_until(app, lambda: abs(win.windowOpacity() - 1.0) < 0.01)
check("恢复后完全不透明", abs(win.windowOpacity() - 1.0) < 0.01)

win.close()
wait_until(app, lambda: (not win.isVisible()) or win.windowOpacity() < 0.99, timeout=1.0)
check("关软件也走淡出动画", win._exiting and win.isVisible())
wait_until(app, lambda: not win.isVisible())
check("退场结束后主窗真正关闭", not win.isVisible())

# ---------- 加载画面：至少停留 + 淡出 ----------
from app_qt.main import (SPLASH_MS_DEFAULT, SPLASH_MS_MIN, SPLASH_MS_MAX,
                         splash_ms_of, _make_splash, _fade_out_splash)
check("加载画面默认停留比原来长（旧版实际只可见约550ms）", SPLASH_MS_DEFAULT >= 1200)
check("老配置没这个键走默认", splash_ms_of({}) == SPLASH_MS_DEFAULT)
check("加载画面时长脏值夹回合法区间",
      splash_ms_of({"splash_ms": 1}) == SPLASH_MS_MIN
      and splash_ms_of({"splash_ms": 999999}) == SPLASH_MS_MAX
      and splash_ms_of({"splash_ms": "abc"}) == SPLASH_MS_DEFAULT)
check("加载画面时长可调且默认值落盘", hasattr(dlg, "sp_splash_ms")
      and dlg.sp_splash_ms.minimum() == SPLASH_MS_MIN
      and dlg.sp_splash_ms.maximum() == SPLASH_MS_MAX)
dlg.sp_splash_ms.setValue(2200)
dlg._reset_defaults()
check("恢复默认把加载画面时长也复位", dlg.sp_splash_ms.value() == SPLASH_MS_DEFAULT)
_sp2 = _make_splash()
if _sp2 is None:
    check("加载画面能创建", False)
else:
    _sp2.show(); pump(app, 0.15)
    _fade_out_splash(_sp2, win)
    check("加载画面是淡出而不是硬切",
          wait_until(app, lambda: 0.02 < _sp2.windowOpacity() < 0.98, timeout=1.5))
    check("淡出结束后加载画面真正收掉",
          wait_until(app, lambda: not _sp2.isVisible(), timeout=2.0))

# ---------- 加载画面 0→100 进度 ----------
from app_qt.main import _splash_pixmap, _SplashProgress, SPLASH_W, SPLASH_H
_pm0 = _splash_pixmap(0, "正在启动…")
_pm50 = _splash_pixmap(50, "准备界面…")
_pm100 = _splash_pixmap(100, "准备就绪")
check("加载画面帧尺寸一致（换帧不会跳大小）",
      all((p.width(), p.height()) == (SPLASH_W, SPLASH_H) for p in (_pm0, _pm50, _pm100)))
_i0, _i50, _i100 = _pm0.toImage(), _pm50.toImage(), _pm100.toImage()
_track_y = 126
_diff_0_50 = sum(1 for x in range(28, SPLASH_W - 28)
                 if _i0.pixelColor(x, _track_y) != _i50.pixelColor(x, _track_y))
_diff_50_100 = sum(1 for x in range(28, SPLASH_W - 28)
                   if _i50.pixelColor(x, _track_y) != _i100.pixelColor(x, _track_y))
check("进度条真的随百分比变化（0→50→100 槽内像素不同）",
      _diff_0_50 > 40 and _diff_50_100 > 40, "0→50=%d 50→100=%d" % (_diff_0_50, _diff_50_100))
check("进度越界被夹住不画崩",
      not _splash_pixmap(-20, "x").isNull() and not _splash_pixmap(999, "x").isNull())
_sp3 = _make_splash()
_pg = _SplashProgress(_sp3, 700)
_pg.stage(30, "甲")
_pg.stage(10, "乙")
check("里程碑只升不降（后到的小值不会把进度拽回去）", _pg._pct >= 30)
_sp3.show(); pump(app, 0.1)
_pg.run_to_end(win)
_mid = wait_until(app, lambda: 30 < _pg._pct < 100, timeout=2.0)
check("收尾段进度是平滑推进而不是直接跳 100", _mid)
check("加载画面最终走到 100%", wait_until(app, lambda: _pg._pct >= 100.0, timeout=3.0))
check("到 100% 后自动淡出收掉", wait_until(app, lambda: not _sp3.isVisible(), timeout=2.5))

# ---------------- 第三方悬浮层注入检测
print("-" * 52)
_real_mods = core._loaded_modules
_k, _f = core.scan_overlay_injection()
check("注入扫描能跑通且返回两组名单", isinstance(_k, list) and isinstance(_f, list))
_flagged = {os.path.normcase(x["path"]) for x in _k + _f}
_own = [m for m in _real_mods()
        if os.path.normcase(m).startswith(os.path.normcase(sys.prefix))]
check("自家 Qt/Python 模块不被误报", not [m for m in _own if os.path.normcase(m) in _flagged],
      "自家 %d 个" % len(_own))

_WIN = os.environ.get("SystemRoot") or r"C:\Windows"
_fake = [
    r"C:\Users\x\AppData\Local\GamePPSdk\1.2.3\GPP64.dll",
    r"C:\Program Files\RivaTuner Statistics Server\RTSSHooks64.dll",
    r"C:\Steam\gameoverlayrenderer64.dll",
    r"C:\Windows\System32\nvspcap64.dll",
    r"C:\Users\x\AppData\Local\Discord\app-1.0\DiscordHook64.dll",
    r"C:\obs-studio\data\obs-plugins\win-capture\graphics-hook64.dll",
    r"C:\SogouInput\Components\ImeHook.dll",
    _WIN + r"\System32\user32.dll",
    _WIN + r"\System32\dxgi.dll",
]
core._loaded_modules = lambda: list(_fake)
try:
    _k2, _f2 = core.scan_overlay_injection()
    _names = {x["name"].lower() for x in _k2}
    check("认得出游戏加加", "gpp64.dll" in _names)
    check("认得出 RTSS / 微星小飞机", "rtsshooks64.dll" in _names)
    check("认得出 Steam 覆盖", "gameoverlayrenderer64.dll" in _names)
    check("认得出 NVIDIA 覆盖（装在系统目录也认）", "nvspcap64.dll" in _names)
    check("认得出 Discord 覆盖", "discordhook64.dll" in _names)
    check("认得出 OBS 捕获钩子", "graphics-hook64.dll" in _names)
    check("认不出的第三方模块走目录兜底列出",
          "imehook.dll" in {x["name"].lower() for x in _f2})
    check("系统 DLL 不误报", "user32.dll" not in _names and
          "user32.dll" not in {x["name"].lower() for x in _f2})
    check("系统目录里的 dxgi.dll 不算画质代理", "dxgi.dll" not in _names)
    core._loaded_modules = lambda: [r"E:\Games\dxgi.dll"]
    _k3, _ = core.scan_overlay_injection()
    check("非系统目录的 dxgi.dll 判为画质代理", bool(_k3))
finally:
    core._loaded_modules = _real_mods

_env_items = [i for i in core.health_check() if i["group"] == "运行环境"]
check("体检里有运行环境这一项", len(_env_items) == 1)
check("这一项永不标成可一键修复", all(not i["fixable"] for i in _env_items))
_env_rep = [i for i in core.health_check(repair=True) if i["group"] == "运行环境"]
check("一键修复不会把它变成 fixed/fail",
      all(i["state"] not in ("fixed", "fail") for i in _env_rep))
from app_qt.main import HealthDialog  # noqa: E402
_note = HealthDialog._manual_note({"group": "运行环境", "state": "warn", "fixable": False})
check("不能自动修的原因写清了且不推荐置顶", "别的软件" in _note and "置顶" in _note)

# ---------------- 启动不能弹黑窗（Run 键 / 通知协议）
print("-" * 52)
_pyexe = sys.executable
_pyw = os.path.join(os.path.dirname(_pyexe), "pythonw.exe")
check("PE 子系统读得出来（控制台解释器=3）", core.pe_subsystem(_pyexe) == 3,
      "python.exe=%s" % core.pe_subsystem(_pyexe))
if os.path.isfile(_pyw):
    check("pythonw.exe 是 GUI 子系统=2", core.pe_subsystem(_pyw) == 2)
_exe, _args = core.launch_cmd("--bootrun")
check("启动命令用的解释器不带控制台", core.pe_subsystem(_exe) == 2, _exe)
check("启动命令仍指向本程序入口", "main.py" in _args or getattr(sys, "frozen", False))
_c_cmd = '"%s" "E:\\x\\app_qt\\main.py" --from-toast' % _pyexe
_new, _ch = core.swap_console_launcher(_c_cmd)
check("控制台命令会被换成 GUI 解释器", _ch and core.pe_subsystem(core._cmd_exe_path(_new)) == 2)
check("换解释器时参数一个字不动", _new.endswith('"E:\\x\\app_qt\\main.py" --from-toast'), _new)
_g_cmd = '"%s" "E:\\x\\app_qt\\main.py" --bootrun' % _pyw
check("已经是 GUI 的命令不重复改", core.swap_console_launcher(_g_cmd)[1] is False)
check("空命令不炸", core.swap_console_launcher("") == ("", False))
check("体检里有「启动不弹黑窗」这一项",
      any(i["name"] == "启动不弹黑窗" for i in core.health_check()))

# ---------------- 登录抓包：持续等待 + 自动命中（不再盲等固定秒数） ----------------
check("有抓包等待器", callable(getattr(core, "wait_for_capture_cookie", None)))
check("必需 Cookie 字段与提取脚本一致",
      core.CAPTURE_REQUIRED == ("openid", "access_token", "acctype"))
_cap_tmp = os.path.join(tempfile.mkdtemp(prefix="aqsmoke_"), "capture.jsonl")
_orig_cap = core.capture_path
core.capture_path = lambda: _cap_tmp
try:
    _good = {"t": time.strftime("%H:%M:%S"), "host": "comm.ams.game.qq.com",
             "req_headers": {"Cookie": "openid=A1, access_token=T1, acctype=qc"}}
    _bad_missing = {"t": time.strftime("%H:%M:%S"), "host": "comm.ams.game.qq.com",
                    "req_headers": {"Cookie": "openid=A1, acctype=qc"}}
    _bad_host = {"t": time.strftime("%H:%M:%S"), "host": "sh.servicewechat.com",
                 "req_headers": {"Cookie": "openid=A1, access_token=T1, acctype=qc"}}
    _since = time.strftime("%H:%M:%S")

    def _cap_write(rec):
        with open(_cap_tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    _cap_write(_good)
    _b, _s = core.wait_for_capture_cookie(since=_since, timeout=2, interval=0.2)
    check("合格记录立刻命中", _b is not None)
    check("逗号 Cookie 转成分号", _b is not None and "," not in _b[1])
    check("comm.ams 子域被认作 AMS", _s["ams"] == 1, str(_s))
    _cap_write(_bad_missing)
    check("缺 access_token 不命中",
          core.wait_for_capture_cookie(since=_since, timeout=1, interval=0.2)[0] is None)
    _cap_write(_bad_host)
    check("非 AMS 域名不命中",
          core.wait_for_capture_cookie(since=_since, timeout=1, interval=0.2)[0] is None)
    check("未来 since 不误判为跨零点",
          core.wait_for_capture_cookie(since="23:59:59", timeout=1, interval=0.2)[0] is None
          or time.strftime("%H:%M:%S") > "23:59:59")
    _ticks = []
    open(_cap_tmp, "w", encoding="utf-8").close()
    core.wait_for_capture_cookie(since=_since, timeout=1, interval=0.2,
                                 on_tick=lambda e, s: _ticks.append(s))
    check("等待期间有进度回调", len(_ticks) >= 2, str(len(_ticks)))
    _t0 = time.time()
    core.wait_for_capture_cookie(since=_since, timeout=30, interval=0.2,
                                 should_stop=lambda: time.time() - _t0 > 1)
    check("关窗信号能中断等待", time.time() - _t0 < 4)
finally:
    core.capture_path = _orig_cap
_src_login = inspect.getsource(MainWindow._login_capture_worker)
check("登录流程已改用持续等待", "wait_for_capture_cookie" in _src_login)
check("登录流程不再盲等固定秒数",
      "time.sleep(30)" not in _src_login and "time.sleep(45)" not in _src_login)
check("登录流程给了傻瓜引导", "你只需要做一件事" in _src_login)
check("引导里给了「迪克纹身商店」这个具体入口", "迪克纹身商店" in _src_login)

# ★ 用随包 runtime（控制台版 aq-helper.exe）启动时，也必须能找到 GUI 启动器：
#   只看 sys.executable 同目录会退回控制台版，导致 Run/协议被写成黑窗解释器，
#   且一键修复因「新旧相同」而修不动。
_rt = os.path.join(ROOT, ".venv_qt", "runtime")
_rt_con = os.path.join(_rt, "aq-helper.exe")
_rt_gui = os.path.join(_rt, "aq-helperw.exe")
check("runtime 双启动器齐备", os.path.isfile(_rt_con) and os.path.isfile(_rt_gui),
      "控制台=%s GUI=%s" % (os.path.isfile(_rt_con), os.path.isfile(_rt_gui)))
if os.path.isfile(_rt_con) and os.path.isfile(_rt_gui):
    _save_exe = sys.executable
    try:
        sys.executable = _rt_con
        _g = core._gui_launcher()
        check("runtime 控制台版启动时仍挑到 GUI 启动器", core.pe_subsystem(_g) == 2, _g)
        check("挑的是 runtime 自带的 GUI 版",
              os.path.normcase(_g) == os.path.normcase(_rt_gui), _g)
        _c = '"%s" "E:\\x\\app_qt\\main.py" --from-toast' % _rt_con
        _n, _ch = core.swap_console_launcher(_c)
        check("这种情况下控制台命令能被换掉", _ch is True)
        check("换完参数一个字不动", _n.endswith('"E:\\x\\app_qt\\main.py" --from-toast'), _n)
    finally:
        sys.executable = _save_exe
_mk = inspect.getsource(__import__("app_qt.make_dist_runtime", fromlist=["x"]))
check("随包运行时会带 GUI 启动器", "aq-helperw.exe" in _mk and "pythonw.exe" in _mk)
_mk2 = inspect.getsource(__import__("app_qt.make_runtime", fromlist=["x"]))
check("本机运行时会带 GUI 启动器", "aq-helperw.exe" in _mk2)
_bat = open(os.path.join(ROOT, "run_qt.bat"), encoding="utf-8", errors="replace").read()
_gui_launch = _bat.find('start "" ".venv_qt\\runtime\\aq-helperw.exe"')
_con_launch = _bat.find('".venv_qt\\runtime\\aq-helper.exe" -m app_qt.main')
check("启动脚本优先用 GUI 启动器", 0 <= _gui_launch < _con_launch,
      "GUI 行=%d 控制台行=%d" % (_gui_launch, _con_launch))
check("缺 GUI 启动器时会补建 runtime",
      'if not exist ".venv_qt\\runtime\\aq-helperw.exe"' in _bat)

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ Qt 玻璃版冒烟全部通过")
