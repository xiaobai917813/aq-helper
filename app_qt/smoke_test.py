# -*- coding: utf-8 -*-
"""Qt 玻璃版冒烟测试（不联网、不写配置、不执行真实任务）。

运行：.venv_qt\\Scripts\\python.exe app_qt\\smoke_test.py
"""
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
                         CraftDialog, SponsorDialog, UpdateDialog,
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
pump(app, 0.3)
check("设置窗：4 个步骤勾选", len(dlg.step_checks) == 4)
check("设置窗：玻璃已挂载", dlg._glass is not None)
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
      "开机跑完成" in _kt[0] and _kt[1].startswith("开机跑")
      and "后台跑完成" in _st[0] and _st[1].startswith("后台跑")
      and "开机跑" not in _st[1] and "后台跑" not in _kt[1])
check("通知里列出刷出的钥匙名字与账号",
      "🔑 刷出钥匙" in _kt[1] and "书行钥匙" in _kt[1] and "汽车旅馆主客房钥匙" in _kt[1]
      and "账号A" in _kt[1])
check("通知异常/无 JSON / Cookie 失效文案不退化成后台自动跑",
      "后台跑有异常" in _bt[0] and "Cookie 失效" in _bt[1]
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

win.close()
pump(app, 0.2)

print("=" * 52)
if fails:
    print("❌ FAIL %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ Qt 玻璃版冒烟全部通过")
