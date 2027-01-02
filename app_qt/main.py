# -*- coding: utf-8 -*-
"""暗区突围无限小助手 · Qt 全站液态玻璃版（PySide6 + liquidglass D3D11 真折射）

运行：python app_qt/main.py
入口与旧 Tk 版（app/aq_app.py）完全独立，业务脚本仍复用 tools/*.py 与同一份 config/。
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from string import Template

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app_qt import core, theme
else:
    from . import core, theme

from PySide6.QtCore import (QEvent, QEasingCurve, QObject, QPointF, QRect, QRectF,
                            QSize, Qt, QTimer, QUrl, QVariantAnimation, Signal)
from PySide6.QtGui import (QBrush, QColor, QCursor, QDesktopServices, QFont, QFontMetrics, QIcon,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea,
                               QSizePolicy, QSpinBox, QStyle, QStyleOptionButton, QTextBrowser,
                               QVBoxLayout, QWidget)

try:
    from shiboken6 import isValid as _qt_valid
except Exception:                                     # pragma: no cover
    def _qt_valid(_o):
        return True

try:
    from liquidglass import attach as lg_attach, Glass, native_available
except Exception:                                     # pragma: no cover - 无依赖时降级纯 QSS 玻璃
    lg_attach = None
    Glass = None

    def native_available():
        return False


# ====================================================================== 样式
_QSS = Template("""
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"; font-size: 13px; color: $text; }
QLabel { background: transparent; }
QFrame#glassCard { background: $card_bg; border: 1px solid $card_border; border-radius: 22px; }
QFrame#glassBar { background: $bar_bg; border: 1px solid $bar_border; border-radius: 18px; }
QFrame#softPanel { background: $panel_bg; border: 1px solid $card_border; border-radius: 14px; }
QFrame#shopCard { background: $card_bg; border: 1px solid $card_border; border-radius: 16px; }
QLabel#cardTitle { font-size: 14px; font-weight: 700; color: $text_strong; }
QLabel#cardMuted { color: $muted; font-size: 12px; }
QLabel#cardText { color: $text; font-size: 13px; }
QLabel#itemImg { background: $bar_bg; border: 1px solid $card_border; border-radius: 12px; color: $dim; font-size: 11px; }
QLabel#itemSm { background: transparent; border: none; color: $dim; font-size: 10px; }
QFrame#divider { background: $divider; border: none; max-height: 1px; min-height: 1px; }
QLabel#appTitle { font-size: 15px; font-weight: 700; color: $app_title; }
QLabel#appSub { font-size: 11px; color: $app_sub; }
QLabel#biliLabel { color: $app_sub; font-size: 12px; background: transparent; }
QLabel#biliLabel:hover { color: $accent; }
QLabel#sectionLabel { font-size: 12px; font-weight: 600; color: $muted; }
QLabel#accentLabel { color: $accent; font-weight: 700; }
QLabel#namesLabel { font-size: 14px; font-weight: 700; color: $text_strong; }
QLabel#statusText { color: $text; font-size: 12px; }
QLabel#versionLabel { color: $dim; font-size: 11px; }
QLabel#clockLabel { color: $app_sub; font-size: 12px; font-weight: 600; }
QLabel#warnLabel { color: $warn; font-size: 12px; }
QLabel#mutedLabel { color: $muted; font-size: 12px; }
QPushButton { background: transparent; border: none; color: $text; }
/* ★ 按钮不再交给 liquidglass（hide 材质只有 1.2% 缩放，hover 看不出来；QSS hover 又被快照遮住要等 2.5 秒）。
   现在按钮由 Qt 自己画：渐变玻璃底 + 细描边，hover 变亮 + 强调色边框，pressed 压暗，立刻响应。 */
QPushButton[lg="true"] { font-size: 13px; font-weight: 600; border-radius: 18px; padding: 10px 18px; color: $text_strong; border: 1px solid $btn_border; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bs_t, stop:1 $bs_b); }
QPushButton[lg="true"]:hover { border: 1px solid $accent; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bs_ht, stop:1 $bs_hb); }
QPushButton[lg="true"]:pressed { border: 1px solid $accent; background: $bs_p; }
QPushButton[lg="true"]:disabled { color: $dim; border: 1px solid $btn_border; background: $bs_d; }
QPushButton#primaryBtn[lg="true"] { color: $on_primary; font-size: 15px; font-weight: 700; padding: 16px 24px; border-radius: 23px; border: 1px solid $bp_bd; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bp_t, stop:1 $bp_b); }
QPushButton#primaryBtn[lg="true"]:hover { border: 1px solid #ffffff; background: $bp_h; }
QPushButton#primaryBtn[lg="true"]:pressed { border: 1px solid $bp_p; background: $bp_p; }
QPushButton#primaryBtn[lg="true"]:disabled { color: $dim; border: 1px solid $bp_d; background: $bp_d; }
QPushButton#softBtn[lg="true"] { color: $text_strong; padding: 11px 10px; }
QPushButton#ghostBtn[lg="true"] { color: $muted; padding: 8px 14px; border: 1px solid $btn_border; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bg_t, stop:1 $bg_b); }
QPushButton#ghostBtn[lg="true"]:hover { color: $text_strong; border: 1px solid $accent; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bg_ht, stop:1 $bg_hb); }
QPushButton#ghostBtn[lg="true"]:pressed { color: $text_strong; border: 1px solid $accent; background: $bg_p; }
QPushButton#ghostBtn[lg="true"]:disabled { color: $dim; border: 1px solid $btn_border; background: $bg_d; }
QPushButton#smallBtn[lg="true"] { color: $muted; padding: 5px 12px; font-size: 12px; font-weight: 500; border: 1px solid $btn_border; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bg_t, stop:1 $bg_b); }
QPushButton#smallBtn[lg="true"]:hover { color: $text_strong; border: 1px solid $accent; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bg_ht, stop:1 $bg_hb); }
QPushButton#smallBtn[lg="true"]:pressed { color: $text_strong; border: 1px solid $accent; background: $bg_p; }
QPushButton#smallBtn[lg="true"]:disabled { color: $dim; border: 1px solid $btn_border; background: $bg_d; }
QPushButton#themePill[lg="true"] { color: $muted; padding: 6px 15px; font-size: 12px; font-weight: 600; border-radius: 15px; border: 1px solid $chip_bd; background: $chip_bg; }
QPushButton#themePill[lg="true"]:hover { color: $text_strong; border: 1px solid $accent; background: $chip_h; }
QPushButton#themePill[lg="true"]:pressed { border: 1px solid $accent; background: $chip_p; }
QPushButton#themePill[lg="true"][active="true"] { color: $on_primary; border: 1px solid $bp_bd; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $bp_t, stop:1 $bp_b); }
QPushButton#themePill[lg="true"][active="true"]:hover { color: $on_primary; border: 1px solid #ffffff; background: $bp_h; }
QPushButton#themePill[lg="true"][active="true"]:pressed { border: 1px solid $bp_p; background: $bp_p; }
QPushButton#dangerBtn[lg="true"] { color: #ffffff; padding: 11px 20px; border: 1px solid $dan_b; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $dan_t, stop:1 $dan_b); }
QPushButton#dangerBtn[lg="true"]:hover { border: 1px solid #fb7185; background: $dan_h; }
QPushButton#dangerBtn[lg="true"]:pressed { border: 1px solid $dan_p; background: $dan_p; }
QPushButton#winBtn { background: transparent; color: $app_sub; border: none; border-radius: 9px; font-size: 14px; font-weight: 500; }
QPushButton#winBtn:hover { background: $title_hover; color: $app_title; }
QPushButton#winBtn:pressed { background: $title_hover; color: $app_title; }
QPushButton#winClose { background: transparent; color: $app_sub; border: none; border-radius: 9px; font-size: 14px; font-weight: 500; }
QPushButton#winClose:hover { background: $close_hover; color: #ffffff; }
QPushButton#winClose:pressed { background: $close_hover; color: #ffffff; }
QPlainTextEdit#logView { background: transparent; border: none; color: $console_fg; font-family: "Cascadia Mono", "Consolas", "Microsoft YaHei UI"; font-size: 12px; selection-background-color: rgba(96,165,250,0.38); selection-color: #ffffff; padding: 2px 4px; }
QLineEdit, QComboBox, QSpinBox { background: $input_bg; border: 1px solid $input_border; border-radius: 10px; padding: 8px 12px; color: $text; font-size: 13px; selection-background-color: $primary_bg; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: $accent; }
QComboBox:hover, QSpinBox:hover, QLineEdit:hover { border-color: $accent; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView { background: $popup_bg; color: $popup_fg; border: 1px solid $card_border; selection-background-color: $primary_bg; outline: 0; padding: 4px; }
QSpinBox { padding-right: 22px; }
QSpinBox::up-button, QSpinBox::down-button { width: 18px; background: transparent; border: none; }
QCheckBox { spacing: 9px; color: $text; font-size: 13px; background: transparent; }
QCheckBox:hover, QRadioButton:hover { color: $text_strong; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px; border: 1px solid $input_border; background: $input_bg; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { background: $primary_bg; border-color: $accent; }
QRadioButton { spacing: 8px; color: $text; font-size: 13px; background: transparent; }
QRadioButton::indicator { width: 17px; height: 17px; border-radius: 9px; border: 1px solid $input_border; background: $input_bg; }
QRadioButton::indicator:hover { border-color: $accent; }
QRadioButton::indicator:checked { background: $primary_bg; border-color: $accent; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 4px 1px; }
QScrollBar::handle:vertical { background: $scroll; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: $scroll_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; background: none; border: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
""")


def _mc(base, other, amt):
    """把 hex 基色向 other 混 amt（按钮 hover/pressed/disabled 派生色）；非 hex（rgba）就原样返回。"""
    try:
        if isinstance(base, str) and base.startswith("#") and len(base) in (4, 7):
            return theme.mix(base, other, amt)
    except Exception:
        pass
    return base


def build_qss(t):
    dark = bool(t.get("dark", True))
    primary_bg = t["primary_bg"]
    soft_bg = t["soft_bg"]
    ghost_bg = t["ghost_bg"]
    primary_hover = t.get("primary_hover") or primary_bg
    return _QSS.substitute(
        text=t["text"], text_strong=t["text_strong"], muted=t["muted"],
        accent=t["accent"], dim=t["dim"], warn=t["warn"],
        on_primary=t.get("on_primary", "#ffffff"),
        app_title=t.get("header_text") or t["text_strong"],
        app_sub=t.get("header_sub") or t["muted"],
        primary_bg=primary_bg, soft_bg=soft_bg, ghost_bg=ghost_bg,
        card_bg=t["card_bg"], card_border=t["card_border"],
        bar_bg=t["bar_bg"], bar_border=t["bar_border"],
        panel_bg=("rgba(255,255,255,0.05)" if dark else "rgba(255,255,255,0.32)"),
        divider=("rgba(255,255,255,0.10)" if dark else "rgba(15,38,68,0.12)"),
        console_fg=t["console_fg"], input_bg=t["input_bg"], input_border=t["input_border"],
        chip_bg=t["chip_bg"], title_hover=t["title_hover"], close_hover=t["close_hover"],
        popup_bg=("#0b1730" if dark else "#f4f8ff"),
        popup_fg=("#f1f5ff" if dark else "#0b1b33"),
        scroll=("rgba(255,255,255,0.22)" if dark else "rgba(15,38,68,0.26)"),
        scroll_hover=("rgba(255,255,255,0.36)" if dark else "rgba(15,38,68,0.40)"),
        btn_border=("rgba(255,255,255,0.20)" if dark else "rgba(15,38,68,0.22)"),
        bs_t=_mc(soft_bg, "#ffffff", 0.16), bs_b=soft_bg,
        bs_ht=_mc(soft_bg, "#ffffff", 0.34), bs_hb=_mc(soft_bg, "#ffffff", 0.10),
        bs_p=_mc(soft_bg, "#000000", 0.16), bs_d=_mc(soft_bg, "#94a3b8", 0.52),
        bg_t=_mc(ghost_bg, "#ffffff", 0.16), bg_b=ghost_bg,
        bg_ht=_mc(ghost_bg, "#ffffff", 0.34), bg_hb=_mc(ghost_bg, "#ffffff", 0.10),
        bg_p=_mc(ghost_bg, "#000000", 0.14), bg_d=_mc(ghost_bg, "#94a3b8", 0.52),
        bp_t=_mc(primary_bg, "#ffffff", 0.16), bp_b=primary_bg,
        bp_bd=_mc(primary_bg, "#ffffff", 0.42), bp_h=primary_hover,
        bp_p=_mc(primary_bg, "#000000", 0.22), bp_d=_mc(primary_bg, "#94a3b8", 0.55),
        dan_t=_mc("#be123c", "#ffffff", 0.14), dan_b="#be123c",
        dan_h="#e11d48", dan_p="#9f1239",
        chip_bd=("rgba(255,255,255,0.16)" if dark else "rgba(15,38,68,0.18)"),
        chip_h=("rgba(255,255,255,0.22)" if dark else "rgba(15,38,68,0.10)"),
        chip_p=("rgba(255,255,255,0.32)" if dark else "rgba(15,38,68,0.16)"),
    )


def paint_backdrop(widget, t, dim_overlay=False, phase=0.0, pointer=None):
    """圆角渐变 + 流动柔光团 + 顶缘高光 + 指针跟随高光 + 细描边（paintEvent 共用）。"""
    import math
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing, True)
    rect = QRectF(widget.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
    w, h = max(1, widget.width()), max(1, widget.height())
    radius = 0.0 if getattr(widget, "_flat_corners", False) else 20.0
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)

    stops = t["stops"]
    g = QLinearGradient(0, 0, w, h)
    pos = [0.0, 0.36, 0.68, 1.0]
    for i, c in enumerate(stops[:4]):
        g.setColorAt(pos[min(i, 3)], QColor(c))
    p.fillPath(path, QBrush(g))

    p.save()
    p.setClipPath(path)
    for i, (fx, fy, fr, colhex, alpha) in enumerate(t.get("glows") or []):
        # ★ 流动光团：位置缓慢漂移 + 半径呼吸 + 亮度起伏 → 液态玻璃后面的背景是活的
        dx = math.sin(phase * 0.9 + i * 2.1) * 0.045
        dy = math.cos(phase * 0.7 + i * 1.7) * 0.035
        aa = max(0, min(255, int(alpha * (0.86 + 0.14 * math.sin(phase * 1.05 + i * 1.3)))))
        col = QColor(colhex)
        col.setAlpha(aa)
        fade = QColor(colhex)
        fade.setAlpha(0)
        rg = QRadialGradient(QPointF(w * (fx + dx), h * (fy + dy)),
                             max(w, h) * fr * (1.0 + 0.05 * math.sin(phase * 0.6 + i)))
        rg.setColorAt(0.0, col)
        rg.setColorAt(0.55, QColor(col.red(), col.green(), col.blue(), int(aa * 0.35)))
        rg.setColorAt(1.0, fade)
        p.fillRect(QRectF(0, 0, w, h), QBrush(rg))
    if dim_overlay:
        p.fillRect(QRectF(0, 0, w, h), QColor(4, 8, 22, 90 if t.get("dark") else 60))
    # 指针跟随的镜面高光（iOS 液态玻璃那种随手指流动的反光）
    if pointer is not None:
        px, py = float(pointer[0]), float(pointer[1])
        r = max(180.0, min(w, h) * 0.42)
        hi = QColor(255, 255, 255, 42 if t.get("dark") else 80)
        hz = QColor(255, 255, 255, 0)
        rg = QRadialGradient(QPointF(px, py), r)
        rg.setColorAt(0.0, hi)
        rg.setColorAt(0.45, QColor(255, 255, 255, 18 if t.get("dark") else 34))
        rg.setColorAt(1.0, hz)
        p.fillRect(QRectF(0, 0, w, h), QBrush(rg))
    # 顶缘高光带
    sheen = QLinearGradient(0, 0, 0, min(160, h * 0.4))
    sheen.setColorAt(0.0, QColor(255, 255, 255, 52 if t.get("dark") else 120))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(0, 0, w, min(160, h * 0.4)), QBrush(sheen))
    # 自定义主题：用户选的「标题栏色」画成顶部色带（仅主窗口）
    if t.get("header_band") and getattr(widget, "_draw_header_band", False):
        band_h = 56
        hb = QColor(t["header_band"])
        hb.setAlpha(244)
        p.fillRect(QRectF(0, 0, w, band_h), hb)
        hsheen = QLinearGradient(0, 0, 0, band_h)
        hsheen.setColorAt(0.0, QColor(255, 255, 255, 30))
        hsheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(0, 0, w, band_h), QBrush(hsheen))
        line = QColor(t.get("header_line") or t["accent"])
        line.setAlpha(215)
        p.fillRect(QRectF(0, band_h, w, 2), line)
    p.restore()

    pen = QPen(QColor(255, 255, 255, 70 if t.get("dark") else 190), 1.1)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.end()


# ====================================================================== 可拖动条
class DragBar(QWidget):
    """标题栏拖动条。

    ★ 不在 mousePress 里立刻 startSystemMove：那会进入系统移动循环，吃掉双击序列
      （双击标题栏最大化就时灵时不灵）。改为按下先记坐标，移动超过 4px 才真正开拖，
      双击事件就能稳定送达。
    """

    def __init__(self, target, parent=None):
        super().__init__(parent)
        self._target = target
        self._press_pos = None
        self._moving = False
        self.setAttribute(Qt.WA_StyledBackground, False)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_pos = e.globalPosition().toPoint()
            self._moving = False
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press_pos is not None and (e.buttons() & Qt.LeftButton):
            gp = e.globalPosition().toPoint()
            if not self._moving and (gp - self._press_pos).manhattanLength() >= 4:
                self._moving = True
                self._press_pos = None
                wh = self._target.windowHandle()
                if wh is not None:
                    wh.startSystemMove()
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._press_pos = None
        self._moving = False
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and hasattr(self._target, "toggle_max"):
            self._press_pos = None
            self._moving = False
            self._target.toggle_max()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)


def _apply_topmost(widget):
    """按设置决定层叠：off=默认不置顶（普通窗口层叠）；force=强制置顶（压住游戏加加悬浮窗）。

    ★ 旧版是「激活就置顶、失焦取消」，用户不需要也不想要这种自动置顶，改成完全由设置决定。
    """
    try:
        _set_topmost(widget, core.topmost_mode() == "force")
    except Exception:
        pass


def _set_topmost(widget, on):
    """SetWindowPos 置顶/取消置顶（不改变大小位置、不抢焦点）。"""
    try:
        import ctypes
        hwnd = int(widget.winId())
        u = ctypes.windll.user32
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = ctypes.c_bool
        SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
        u.SetWindowPos(hwnd, -1 if on else -2, 0, 0, 0, 0,
                       SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
    except Exception:
        pass


class LinkLabel(QLabel):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class _GlassHoverWake(QObject):
    """可交互控件 hover / 按下时，让所在窗口的液态玻璃叠层立刻重抓快照。

    ★ 背景：liquidglass 的叠层画的是「窗口快照 + 玻璃」，只有 Resize/Layout/输入等事件才重抓；
      Enter/Leave 不在它的监听表里，hover 变化要等 2.5 秒 idle 轮询才上屏 → 看起来「鼠标靠过去没反应」。
      这里在 Enter/Leave/Press/Release 时把 controller 标脏并清掉节流时间，下一次 30ms 轮询立即重抓。
    """

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Enter, QEvent.Leave, QEvent.HoverEnter, QEvent.HoverLeave,
                 QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            try:
                w = obj.window() if isinstance(obj, QWidget) else None
                g = getattr(w, "_glass", None) if w is not None else None
                if g is not None:
                    if hasattr(g, "_content_dirty"):
                        g._content_dirty = True     # NativeController(D3D11)：让 16ms 帧循环立刻重抓窗口内容
                    else:
                        g._dirty = True             # GlassOverlay(Qt/GL 回退)：标脏并清节流，下一轮 30ms 轮询即重抓
                        g._last_refresh = 0.0
            except Exception:
                pass
        return False


_HOVER_WAKE = None


def _install_hover_wake(w):
    global _HOVER_WAKE
    try:
        if _HOVER_WAKE is None:
            _HOVER_WAKE = _GlassHoverWake()
        if not w.property("hwake"):
            w.setProperty("hwake", True)
            w.installEventFilter(_HOVER_WAKE)
    except Exception:
        pass


def _install_hover_wake_tree(root):
    """给窗口里所有可交互控件（按钮/勾选/单选/下拉/可点标签）装上 hover 刷新（幂等）。"""
    global _HOVER_WAKE
    try:
        if _HOVER_WAKE is None:
            _HOVER_WAKE = _GlassHoverWake()
        for w in root.findChildren(QWidget):
            if isinstance(w, (QPushButton, QCheckBox, QRadioButton, QComboBox)) \
                    or w.objectName() in ("biliLabel", "swatch"):
                _install_hover_wake(w)
    except Exception:
        pass


class _WindowMotion(QObject):
    """窗口进出场动效：淡入 + 轻微下落到位，退场淡出 + 微微下沉。

    只改「整体不透明度」和「位置」，**不改尺寸**——尺寸一变原生玻璃叠层跟不上，
    会出现拖影/错位，所以缩放让给 IosToast 那种纯自绘窗口，这里不做。
    进场结束后才挂玻璃、退场开始前先摘玻璃，避免叠层跟着动画抖。
    """
    ENTER_MS = 170
    EXIT_MS = 130
    SLIDE = 16

    def __init__(self, win):
        super().__init__(win)
        self._w = win
        self._home = None
        self._cb = None
        self._running = False
        self._in = QVariantAnimation(self)
        self._in.setDuration(self.ENTER_MS)
        # OutQuint 收尾更缓，落位那一下不「顿」；OutCubic 尾段偏线性，看着不够顺
        self._in.setEasingCurve(QEasingCurve.OutQuint)
        self._in.setStartValue(0.0)
        self._in.setEndValue(1.0)
        self._in.valueChanged.connect(self._on_in)
        self._out = QVariantAnimation(self)
        self._out.setDuration(self.EXIT_MS)
        # InCubic 前 1/3 时间几乎不动，看着还是「啪一下没了」；InOutQuad 两端都平滑
        self._out.setEasingCurve(QEasingCurve.InOutQuad)
        self._out.setStartValue(0.0)
        self._out.setEndValue(1.0)
        self._out.valueChanged.connect(self._on_out)
        self._out.finished.connect(self._finish)
        # 兜底：动画因为窗口被隐藏等原因没跑完时，也要把窗口真正关掉，不能卡住
        self._guard = QTimer(self)
        self._guard.setSingleShot(True)
        self._guard.timeout.connect(self._finish)

    def is_animating(self):
        return bool(self._running)

    def enter(self, x=None, y=None, on_done=None):
        w = self._w
        if x is None or y is None:
            g = w.frameGeometry()
            x, y = g.x(), g.y()
        self._home = (int(x), int(y))
        self._done_cb = on_done
        self._running = True
        try:
            self._in.finished.connect(self._settled, Qt.UniqueConnection)
        except Exception:
            pass
        try:
            w.setWindowOpacity(0.0)
            w.move(int(x), int(y) + self.SLIDE)
        except Exception:
            pass
        self._in.start()

    def _on_in(self, v):
        try:
            v = float(v)
            self._w.setWindowOpacity(max(0.0, min(1.0, v)))
            if self._home:
                x, y = self._home
                self._w.move(x, int(round(y + self.SLIDE * (1.0 - v))))
        except Exception:
            pass

    def _settled(self):
        self._running = False
        try:
            self._w.setWindowOpacity(1.0)
            if self._home:
                self._w.move(*self._home)
        except Exception:
            pass
        cb = getattr(self, "_done_cb", None)
        if cb:
            try:
                cb()
            except Exception:
                pass

    def exit(self, cb):
        self._cb = cb
        self._running = True
        self._in.stop()
        self._guard.start(self.EXIT_MS + 220)
        self._out.start()

    def _on_out(self, v):
        try:
            v = float(v)
            self._w.setWindowOpacity(max(0.0, 1.0 - v))
            if self._home:
                x, y = self._home
                self._w.move(x, int(round(y + self.SLIDE * 0.6 * v)))
        except Exception:
            pass

    def _finish(self):
        self._running = False
        self._guard.stop()
        cb, self._cb = self._cb, None
        if cb:
            try:
                cb()
            except Exception:
                pass

    # ---- 只淡入淡出、不挪窗口：最小化/任务栏恢复用，玻璃层挂着也不会拖影 ----
    def fade(self, frm, to, ms, cb=None):
        self._fade_cb = cb
        a = QVariantAnimation(self)
        a.setDuration(int(ms))
        a.setEasingCurve(QEasingCurve.OutQuint if to > frm else QEasingCurve.InOutQuad)
        a.setStartValue(float(frm))
        a.setEndValue(float(to))
        a.valueChanged.connect(lambda v: self._w.setWindowOpacity(max(0.0, min(1.0, float(v)))))
        a.finished.connect(self._fade_done)
        self._fade = a
        try:
            self._w.setWindowOpacity(float(frm))
        except Exception:
            pass
        a.start()

    def _fade_done(self):
        cb = getattr(self, "_fade_cb", None)
        self._fade_cb = None
        if cb:
            try:
                cb()
            except Exception:
                pass


_IOS_TOASTS = []


class IosToast(QWidget):
    """iOS 风格顶部大通知：屏幕正上方居中、只展示不接收点击（鼠标穿透），默认停 7 秒后淡出收起。

    宽/高/停留时间默认取设置里的 ios_toast_w / ios_toast_h / ios_toast_sec（默认 480×92、7 秒），
    也可由调用方显式传入（设置窗的「测试 iOS」用当前调节值即时预览）。
    动画：进场像手机灵动岛一样从屏幕上方弹下来（OutBack 轻微回弹 + 位移 + 缩放 + 淡入），
          退场向上轻滑 + 缩小 + 淡出；全程不抢焦点（show 后把焦点还给原窗口）。
    """

    ENTER_MS = 480
    EXIT_MS = 240

    def __init__(self, title, body, hold_ms=None, width=None, height=None):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._title = str(title or "")
        self._body = str(body or "")
        self._icon = QPixmap(core.resource_path("app_icon_38.png"))
        if self._icon.isNull():
            ico = core.resource_path("app.ico")
            if os.path.exists(ico):
                self._icon = QPixmap(ico)
        if width is None or height is None:
            sw, sh = core.ios_toast_size()
            width = sw if width is None else width
            height = sh if height is None else height
        w = core.norm_ios_toast_w(width)
        h = core.norm_ios_toast_h(height)
        if hold_ms is None:
            hold_ms = core.ios_toast_hold_ms()
        try:
            hold_ms = max(500, int(hold_ms))
        except Exception:
            hold_ms = core.IOS_TOAST_SEC_DEF * 1000
        self._hold_ms = hold_ms
        self.setFixedSize(w, h)
        # 动画状态：_alpha 画笔不透明度（0~1）、_scale 内容缩放、_ty 最终 y、_ty0 进场起点 y（屏幕上方）
        self._alpha = 0.0
        self._scale = 1.0
        self._tx, self._ty, self._ty0 = 0, 16, -h
        self._y_exit0 = 16
        self._entered = False
        self._closing = False
        self._restore_fg = 0
        try:
            scr = QApplication.primaryScreen()
            ar = scr.availableGeometry() if scr is not None else None
            if ar is not None:
                self._tx = ar.center().x() - w // 2
                self._ty = ar.top() + 16
        except Exception:
            pass
        self._ty0 = self._ty - h - 14
        self.move(self._tx, self._ty0)
        # 进场：0→1 OutBack（轻微过冲回弹）
        self._ain = QVariantAnimation(self)
        self._ain.setDuration(self.ENTER_MS)
        _ec = QEasingCurve(QEasingCurve.OutBack)
        _ec.setOvershoot(1.5)
        self._ain.setEasingCurve(_ec)
        self._ain.setStartValue(0.0)
        self._ain.setEndValue(1.0)
        self._ain.valueChanged.connect(self._on_enter)
        self._ain.finished.connect(self._on_enter_done)
        # 退场：0→1 InCubic（上滑 + 缩一点 + 淡出）
        self._aout = QVariantAnimation(self)
        self._aout.setDuration(self.EXIT_MS)
        self._aout.setEasingCurve(QEasingCurve.InCubic)
        self._aout.setStartValue(0.0)
        self._aout.setEndValue(1.0)
        self._aout.valueChanged.connect(self._on_exit)
        self._aout.finished.connect(self.close)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(hold_ms)
        self._timer.timeout.connect(self._start_hide)

    def _harden_clickthrough(self):
        """Win32 兜底：确保 WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW，鼠标点击直接穿透到游戏/桌面。"""
        _harden_clickthrough(self)

    def showEvent(self, e):
        super().showEvent(e)
        if self._entered:
            return
        self._entered = True
        self._harden_clickthrough()
        self._on_enter(0.0)
        QTimer.singleShot(0, self._ain.start)
        # 弹通知不能把正在玩的游戏/窗口的焦点抢走（否则第一下点击只是把焦点点回来，游戏没反应）
        fg = int(getattr(self, "_restore_fg", 0) or 0)
        if fg:
            QTimer.singleShot(0, lambda: core.restore_foreground(fg))
            QTimer.singleShot(90, lambda: core.restore_foreground(fg))

    def _on_enter(self, v):
        try:
            v = float(v)
            self._alpha = max(0.0, min(1.0, v / 0.55))
            self._scale = 0.90 + 0.10 * v
            self.move(self._tx, int(round(self._ty0 + (self._ty - self._ty0) * v)))
            self.update()
        except Exception:
            pass

    def _on_enter_done(self):
        try:
            self._alpha = 1.0
            self._scale = 1.0
            self.move(self._tx, self._ty)
            self.update()
            if not self._closing:
                self._timer.start(self._hold_ms)
        except Exception:
            pass

    def _start_hide(self):
        try:
            if self._closing:
                return
            self._closing = True
            self._ain.stop()
            self._aout.stop()
            self._y_exit0 = self.y()
            self._aout.start()
        except Exception:
            self.close()

    def _on_exit(self, v):
        try:
            v = max(0.0, min(1.0, float(v)))
            self._alpha = 1.0 - v
            self._scale = 1.0 - 0.05 * v
            up = min(48.0, max(18.0, self.height() * 0.35))
            self.move(self._tx, int(round(self._y_exit0 - up * v)))
            self.update()
        except Exception:
            pass

    def closeEvent(self, e):
        try:
            self._timer.stop()
            self._ain.stop()
            self._aout.stop()
        except Exception:
            pass
        super().closeEvent(e)

    def paintEvent(self, _e):
        try:
            W, H = float(self.width()), float(self.height())
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.TextAntialiasing, True)
            p.setOpacity(max(0.0, min(1.0, float(self._alpha))))
            if abs(self._scale - 1.0) > 0.001:
                p.translate(W / 2.0, H / 2.0)
                p.scale(self._scale, self._scale)
                p.translate(-W / 2.0, -H / 2.0)
            rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
            rad = max(12.0, min(24.0, H * 0.26))
            path = QPainterPath()
            path.addRoundedRect(rect, rad, rad)
            g = QLinearGradient(0, 0, 0, H)
            g.setColorAt(0.0, QColor(50, 57, 82, 236))
            g.setColorAt(0.55, QColor(30, 35, 54, 238))
            g.setColorAt(1.0, QColor(22, 26, 42, 242))
            p.fillPath(path, QBrush(g))
            p.save()
            p.setClipPath(path)
            sh_h = max(24.0, H * 0.5)
            sh = QLinearGradient(0, 0, 0, sh_h)
            sh.setColorAt(0.0, QColor(255, 255, 255, 34))
            sh.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillRect(QRectF(0, 0, W, sh_h), QBrush(sh))
            rg = QRadialGradient(QPointF(W * 0.16, -H * 0.13), max(110.0, H * 1.6))
            rg.setColorAt(0.0, QColor(125, 211, 252, 52))
            rg.setColorAt(1.0, QColor(125, 211, 252, 0))
            p.fillRect(self.rect(), QBrush(rg))
            p.restore()
            p.setPen(QPen(QColor(255, 255, 255, 60), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            # 尺寸缩放系数：92 高 = 1.0；调大时图标/字号跟着放大，调小时按比例缩小
            k = max(0.85, min(2.2, H / 92.0))
            isz = int(max(26, min(110, round(46 * k))))
            ix = int(max(10, round(16 * k)))
            iy = int((H - isz) / 2)
            if not self._icon.isNull():
                ip = self._icon.scaled(isz, isz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                p.drawPixmap(ix + (isz - ip.width()) // 2, iy + (isz - ip.height()) // 2, ip)
            tx = ix + isz + int(max(10, round(14 * k)))
            pad_top = max(6.0, round(H * 0.12))
            pad_bot = max(6.0, round(H * 0.10))
            gap = max(1.0, round(2 * k))
            # 先按可用高度算标题/正文各自尺寸，再整体垂直居中（调高后文字不会挤在顶部）
            f1 = QFont("Microsoft YaHei UI")
            f1.setPixelSize(max(12, int(round(10.0 * k * 1.33))))
            f1.setBold(True)
            fm1 = QFontMetrics(f1)
            title_h = max(18.0, min(H * 0.34, fm1.height() + 4.0))
            now_w = max(34.0, round(44 * k))
            f2 = QFont("Microsoft YaHei UI")
            f2.setPixelSize(max(12, int(round(9.0 * k * 1.33))))
            fm2 = QFontMetrics(f2)
            bw = max(40.0, W - tx - max(12.0, round(16 * k)))
            body_avail = max(12.0, H - pad_top - title_h - gap - pad_bot)
            max_lines = max(1, int(body_avail // max(1, fm2.lineSpacing())))
            bt = fm2.elidedText(self._body, Qt.ElideRight, int(bw * max_lines))
            br = fm2.boundingRect(QRectF(0, 0, bw, body_avail).toRect(),
                                  int(Qt.AlignTop | Qt.AlignLeft | Qt.TextWordWrap), bt)
            body_used = max(fm2.lineSpacing(), min(body_avail, float(br.height())))
            total_h = title_h + gap + body_used
            y0 = max(pad_top, min(H - pad_bot - total_h, (H - total_h) / 2.0))
            if y0 < pad_top:
                y0 = pad_top
            # 标题行
            p.setFont(f1)
            p.setPen(QColor("#ffffff"))
            ttxt = fm1.elidedText(self._title, Qt.ElideRight, max(40, int(W - tx - now_w - 16)))
            p.drawText(QRectF(tx, y0, W - tx - now_w - 14, title_h),
                       int(Qt.AlignVCenter | Qt.AlignLeft), ttxt)
            f3 = QFont("Microsoft YaHei UI")
            f3.setPixelSize(max(11, int(round(9.0 * k * 1.33))))
            p.setFont(f3)
            p.setPen(QColor(235, 240, 255, 150))
            p.drawText(QRectF(W - now_w - 16, y0, now_w, title_h),
                       int(Qt.AlignVCenter | Qt.AlignRight), "现在")
            # 正文：剩余高度给多少行就画多少行，超出用省略号，不溢出圆角框
            p.setFont(f2)
            p.setPen(QColor(232, 238, 252, 228))
            p.drawText(QRectF(tx, y0 + title_h + gap, bw, body_avail),
                       int(Qt.AlignTop | Qt.AlignLeft | Qt.TextWordWrap), bt)
            p.end()
        except Exception:
            pass


def show_ios_toast(title, body, hold_ms=None, width=None, height=None):
    """主界面里弹一条 iOS 顶部大通知（非阻塞）。宽/高/停留默认取设置，也可显式传入做预览。

    ★ 前台是全屏游戏/全屏视频时不弹（避免盖在游戏上影响操作）；鼠标穿透 + 不抢焦点。
    """
    try:
        if QApplication.instance() is None:
            return False
        if core.foreground_is_fullscreen():
            return False
        fg = core.get_foreground_window()
        t = IosToast(title, body, hold_ms, width, height)
        t._restore_fg = fg
        _IOS_TOASTS.append(t)

        def _drop(*_a):
            try:
                if t in _IOS_TOASTS:
                    _IOS_TOASTS.remove(t)
            except Exception:
                pass

        t._aout.finished.connect(_drop)
        t.show()
        return True
    except Exception:
        return False


def _show_ios_toast_blocking(title, body, hold_ms=None):
    """后台静默跑（--bootrun）没有主窗口：临时建 QApplication 只显示 iOS 顶部大通知，到点后退出。

    前台是全屏游戏/全屏视频时不弹，直接返回 False（后台跑结果仍写日志）。
    """
    try:
        if core.foreground_is_fullscreen():
            return False
        app = QApplication.instance()
        if app is None:
            app = QApplication(list(sys.argv))
            app.setFont(QFont("Microsoft YaHei UI", 10))
        h_ms = max(500, int(hold_ms)) if hold_ms is not None else core.ios_toast_hold_ms()
        fg = core.get_foreground_window()
        t = IosToast(title, body, h_ms)
        t._restore_fg = fg
        t.show()
        QTimer.singleShot(h_ms + t.ENTER_MS + t.EXIT_MS + 220, app.quit)
        app.exec()
        try:
            t.close()
        except Exception:
            pass
        return True
    except Exception:
        return False


_WIN_TOASTS = []


def _harden_clickthrough(widget):
    """Win32 兜底：WS_EX_TRANSPARENT|NOACTIVATE|TOOLWINDOW，鼠标点击直接穿透，不抢焦点。"""
    try:
        import ctypes
        hwnd = int(widget.winId())
        u = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = 0x20, 0x08000000, 0x80, 0x40000
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
        st = u.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_EXSTYLE)
        st = (st | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        u.SetWindowLongW(ctypes.c_void_p(hwnd), GWL_EXSTYLE, st)
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = ctypes.c_bool
        u.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass


class WinToast(QWidget):
    """Windows 11 风格右下角通知（自绘）：和 iOS 通知一样**点不了、不干扰鼠标**。

    系统原生 toast 一点就有激活反馈（还会抢焦点），所以这里自己画一张右下角卡片：
    鼠标穿透 + 不抢焦点 + 无声音；正文按宽度自动换行、**完整显示不截断**（超高才省略）。
    同时调用方会另发一条 SuppressPopup 的系统通知，把这条消息静默留进 Windows 通知中心。
    """

    ENTER_MS = 260
    EXIT_MS = 200
    WIDTH = 400
    PAD = 14

    def __init__(self, title, body, hold_ms=None):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._title = str(title or "")
        self._body = str(body or "")
        self._icon = QPixmap(core.resource_path("app_icon_38.png"))
        if self._icon.isNull():
            ico = core.resource_path("app.ico")
            if os.path.exists(ico):
                self._icon = QPixmap(ico)
        if hold_ms is None:
            hold_ms = core.win_toast_sec() * 1000
        try:
            hold_ms = max(500, int(hold_ms))
        except Exception:
            hold_ms = core.WIN_TOAST_SEC_DEF * 1000
        self._hold_ms = hold_ms
        # 正文按宽度换行，完整显示（最多 12 行，超出才省略号）
        f_body = QFont("Microsoft YaHei UI", 9)
        fm = QFontMetrics(f_body)
        bw = self.WIDTH - self.PAD * 2
        self._lines = []
        for para in self._body.split("\n"):
            cur = ""
            for ch in para:
                if fm.horizontalAdvance(cur + ch) > bw and cur:
                    self._lines.append(cur)
                    cur = ch
                else:
                    cur += ch
            self._lines.append(cur)
        if len(self._lines) > 12:
            self._lines = self._lines[:12]
            self._lines[-1] = fm.elidedText(self._lines[-1] + "…", Qt.ElideRight, bw)
        line_h = fm.height() + 2
        head_h, title_h = 24, 26
        h = self.PAD + head_h + title_h + max(1, len(self._lines)) * line_h + self.PAD
        h = max(96, min(460, h))
        self.setFixedSize(self.WIDTH, h)
        self._alpha = 0.0
        self._tx, self._ty, self._tx0 = 0, 0, 0
        self._entered = False
        self._closing = False
        self._restore_fg = 0
        try:
            scr = QApplication.primaryScreen()
            ar = scr.availableGeometry() if scr is not None else None
            if ar is not None:
                stack = sum(1 for t in _WIN_TOASTS if t is not self and t.isVisible())
                self._tx = ar.right() - self.WIDTH - 12
                self._ty = ar.bottom() - h - 12 - stack * (h + 8)
        except Exception:
            pass
        self._tx0 = self._tx + 60
        self.move(self._tx0, self._ty)
        self._ain = QVariantAnimation(self)
        self._ain.setDuration(self.ENTER_MS)
        self._ain.setEasingCurve(QEasingCurve.OutCubic)
        self._ain.setStartValue(0.0)
        self._ain.setEndValue(1.0)
        self._ain.valueChanged.connect(self._on_enter)
        self._ain.finished.connect(self._on_enter_done)
        self._aout = QVariantAnimation(self)
        self._aout.setDuration(self.EXIT_MS)
        self._aout.setEasingCurve(QEasingCurve.InCubic)
        self._aout.setStartValue(0.0)
        self._aout.setEndValue(1.0)
        self._aout.valueChanged.connect(self._on_exit)
        self._aout.finished.connect(self.close)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(hold_ms)
        self._timer.timeout.connect(self._start_hide)

    def showEvent(self, e):
        super().showEvent(e)
        if self._entered:
            return
        self._entered = True
        _harden_clickthrough(self)
        self._on_enter(0.0)
        QTimer.singleShot(0, self._ain.start)
        fg = int(getattr(self, "_restore_fg", 0) or 0)
        if fg:
            QTimer.singleShot(0, lambda: core.restore_foreground(fg))
            QTimer.singleShot(90, lambda: core.restore_foreground(fg))

    def _on_enter(self, v):
        try:
            v = float(v)
            self._alpha = max(0.0, min(1.0, v / 0.6))
            self.move(int(round(self._tx0 + (self._tx - self._tx0) * v)), self._ty)
            self.update()
        except Exception:
            pass

    def _on_enter_done(self):
        try:
            self._alpha = 1.0
            self.move(self._tx, self._ty)
            self.update()
            if not self._closing:
                self._timer.start(self._hold_ms)
        except Exception:
            pass

    def _start_hide(self):
        try:
            if self._closing:
                return
            self._closing = True
            self._ain.stop()
            self._aout.stop()
            self._x_exit0 = self.x()
            self._aout.start()
        except Exception:
            self.close()

    def _on_exit(self, v):
        try:
            v = max(0.0, min(1.0, float(v)))
            self._alpha = 1.0 - v
            self.move(int(round(getattr(self, "_x_exit0", self._tx) + 60 * v)), self._ty)
            self.update()
        except Exception:
            pass

    def closeEvent(self, e):
        try:
            self._timer.stop()
            self._ain.stop()
            self._aout.stop()
        except Exception:
            pass
        super().closeEvent(e)

    def paintEvent(self, _e):
        try:
            W, H = float(self.width()), float(self.height())
            p = QPainter(self)
            p.setOpacity(self._alpha)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.TextAntialiasing, True)
            rect = QRectF(0.5, 0.5, W - 1, H - 1)
            path = QPainterPath()
            path.addRoundedRect(rect, 8, 8)
            p.fillPath(path, QColor(32, 32, 32, 246))
            p.setPen(QPen(QColor(255, 255, 255, 30), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            pad = self.PAD
            # 头部：小图标 + 应用名 + 右侧「现在」
            if not self._icon.isNull():
                ip = self._icon.scaled(16, 16, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                p.drawPixmap(int(pad), int(pad + 2), ip)
            fh = QFont("Microsoft YaHei UI", 8)
            p.setFont(fh)
            p.setPen(QColor(160, 160, 160))
            p.drawText(QRectF(pad + 22, pad, W - pad * 2 - 60, 20),
                       int(Qt.AlignVCenter | Qt.AlignLeft), core.TOAST_DISPLAY_NAME)
            p.drawText(QRectF(W - pad - 40, pad, 40, 20),
                       int(Qt.AlignVCenter | Qt.AlignRight), "现在")
            y = pad + 24
            ft = QFont("Microsoft YaHei UI", 10)
            ft.setBold(True)
            p.setFont(ft)
            p.setPen(QColor(255, 255, 255))
            fm_t = QFontMetrics(ft)
            p.drawText(QRectF(pad, y, W - pad * 2, 24), int(Qt.AlignVCenter | Qt.AlignLeft),
                       fm_t.elidedText(self._title, Qt.ElideRight, int(W - pad * 2)))
            y += 26
            fb = QFont("Microsoft YaHei UI", 9)
            p.setFont(fb)
            p.setPen(QColor(232, 232, 232))
            fm_b = QFontMetrics(fb)
            lh = fm_b.height() + 2
            for ln in self._lines:
                if y + lh > H - pad + 2:
                    break
                p.drawText(QRectF(pad, y, W - pad * 2, lh), int(Qt.AlignVCenter | Qt.AlignLeft), ln)
                y += lh
            p.end()
        except Exception:
            pass


def show_win_toast(title, body, hold_ms=None):
    """主界面里弹一条 Windows 风格右下角通知（非阻塞、点不了、不干扰鼠标、内容完整）。"""
    try:
        if QApplication.instance() is None:
            return False
        if core.foreground_is_fullscreen():
            return False
        fg = core.get_foreground_window()
        t = WinToast(title, body, hold_ms)
        t._restore_fg = fg
        _WIN_TOASTS.append(t)

        def _drop(*_a):
            try:
                if t in _WIN_TOASTS:
                    _WIN_TOASTS.remove(t)
            except Exception:
                pass

        t._aout.finished.connect(_drop)
        t.show()
        return True
    except Exception:
        return False


def _show_win_toast_blocking(title, body, hold_ms=None):
    """后台静默跑（--bootrun）没有主窗口：临时建 QApplication 只显示右下角通知，到点退出。"""
    try:
        if core.foreground_is_fullscreen():
            return False
        app = QApplication.instance()
        if app is None:
            app = QApplication(list(sys.argv))
            app.setFont(QFont("Microsoft YaHei UI", 10))
        h_ms = max(500, int(hold_ms)) if hold_ms is not None else core.win_toast_sec() * 1000
        fg = core.get_foreground_window()
        t = WinToast(title, body, h_ms)
        t._restore_fg = fg
        t.show()
        QTimer.singleShot(h_ms + t.ENTER_MS + t.EXIT_MS + 220, app.quit)
        app.exec()
        try:
            t.close()
        except Exception:
            pass
        return True
    except Exception:
        return False


class GlassButton(QPushButton):
    """带弹性缩放反馈的按钮。

    ★ 只靠 QSS :hover 换颜色/边框对用户来说"反馈不够"：这里让按钮自己动起来——
      常态略缩到 0.955，鼠标一靠近用 OutBack 曲线弹到 1.0（轻微过冲再回落），
      离开弹回；按下再压回到 ~0.955。配色（:hover/:pressed）仍由 QSS 决定：
      paintEvent 里用 QStyleOptionButton 手动置 State_MouseOver / State_Sunken 再 drawControl。
    """

    BASE = 0.955      # 常态相对满尺寸的比例（放大不超自身矩形，不会被裁剪）
    PRESS = 0.042

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self._hv = 0.0      # hover 进度 0..1
        self._pr = 0.0      # 按下进度 0..1
        self._hovered = False
        self._a_hv = QVariantAnimation(self)
        self._a_hv.setDuration(190)
        self._a_hv.setEasingCurve(QEasingCurve.OutBack)
        self._a_hv.valueChanged.connect(self._on_hv)
        self._a_pr = QVariantAnimation(self)
        self._a_pr.setDuration(70)
        self._a_pr.setEasingCurve(QEasingCurve.OutCubic)
        self._a_pr.valueChanged.connect(self._on_pr)

    def _on_hv(self, v):
        try:
            self._hv = float(v)
            self.update()
        except Exception:
            pass

    def _on_pr(self, v):
        try:
            self._pr = float(v)
            self.update()
        except Exception:
            pass

    def _anim_to(self, anim, cur, target):
        anim.stop()
        anim.setStartValue(float(cur))
        anim.setEndValue(float(target))
        anim.start()

    def enterEvent(self, e):
        if self.isEnabled():
            self._hovered = True
            self._anim_to(self._a_hv, self._hv, 1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self._anim_to(self._a_hv, self._hv, 0.0)
        self._anim_to(self._a_pr, self._pr, 0.0)
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self._anim_to(self._a_pr, self._pr, 1.0)
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._anim_to(self._a_pr, self._pr, 0.0)
        super().mouseReleaseEvent(e)

    def changeEvent(self, e):
        if e.type() == QEvent.EnabledChange and not self.isEnabled():
            self._hovered = False
            self._a_hv.stop()
            self._a_pr.stop()
            self._hv = 0.0
            self._pr = 0.0
            self.update()
        super().changeEvent(e)

    def paintEvent(self, e):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.TextAntialiasing, True)
            s = self.BASE + (1.0 - self.BASE) * self._hv - self.PRESS * self._pr
            w, h = self.width(), self.height()
            p.translate(w / 2.0, h / 2.0)
            p.scale(s, s)
            p.translate(-w / 2.0, -h / 2.0)
            opt = QStyleOptionButton()
            self.initStyleOption(opt)
            opt.state &= ~(QStyle.State_MouseOver | QStyle.State_Sunken)
            if self.isEnabled() and (self._hovered or self.underMouse()):
                opt.state |= QStyle.State_MouseOver
            if self.isDown():
                opt.state |= QStyle.State_Sunken
            self.style().drawControl(QStyle.CE_PushButton, opt, p, self)
            p.end()
        except Exception:
            super().paintEvent(e)


def _btn(text, obj="softBtn", lg=True):
    b = GlassButton(text)
    b.setObjectName(obj)
    b.setProperty("lg", lg)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    _install_hover_wake(b)
    return b


# ====================================================================== 主窗口
TUTORIAL_STEPS = [
    ("第 1 步 · 打开搜索",
     "微信或 QQ 都行：在左上角搜索框里输入「暗区突围无限小助手」",
     [("s1.png", "")]),
    ("第 2 步 · 点搜索结果",
     "QQ 点「进入综合搜索」；微信点「最近使用过的小程序」里的那个",
     [("s2_qq.png", "QQ"), ("s2_wx.png", "微信")]),
    ("第 3 步 · 点开小程序",
     "点搜索结果里的小程序（腾讯官方，10万+人用过）",
     [("s3_qq.png", "QQ"), ("s3_wx.png", "微信")]),
    ("第 4 步 · 点底部「商店」",
     "小程序打开后，点底部导航中间的「商店」",
     [("s4.png", "")]),
    ("第 5 步 · 绑定角色",
     "点底部「我的」→ 点「QQ绑定」或「微信绑定」，绑定后回本程序",
     [("s5.png", "")]),
    ("第 6 步 · 准备就绪，可以开始",
     "⚠ 绑定之前请先打开「暗区突围无限小助手」并登录好，然后点下面的「我已完成绑定 → 开始登录」。\n"
     "⚠ 抓包开始后请不要退出小程序，整个过程约 30~60 秒，退出会导致抓不到 Cookie。",
     [("s6.png", "")]),
]


class _Fetch(QObject):
    done = Signal(object)


class _ShopImgSig(QObject):
    ready = Signal(str)      # ck：图片解析完成（成功→本地路径 / 失败→空）


_SHOP_IMG_PATH = {}     # ck -> 本地路径 / ""（失败）
_SHOP_IMG_PIX = {}      # ck -> QPixmap（按 size 缩放后）
_SHOP_IMG_BUSY = set()  # 正在下载中的 ck
_SHOP_IMG_LOCK = threading.Lock()
_SHOP_IMG_SEM = threading.Semaphore(4)


def _shop_img_thread(sig, ck, name, urls):
    """后台解析一张物品图（本地图库优先，否则下载缓存），完成后发信号回主线程。"""
    def run():
        fp = None
        try:
            with _SHOP_IMG_SEM:
                fp = core.resolve_item_image(name, urls)
        except Exception:
            fp = None
        with _SHOP_IMG_LOCK:
            _SHOP_IMG_PATH[ck] = fp or ""
            _SHOP_IMG_BUSY.discard(ck)
        try:
            sig.ready.emit(ck)
        except Exception:
            pass      # 对话框已销毁
    threading.Thread(target=run, daemon=True).start()


class Bus(QObject):
    log = Signal(str)
    status = Signal(str)
    busy = Signal(bool)
    keys = Signal(list)
    update = Signal(object, object, bool)
    refresh_acc = Signal()
    precheck = Signal(object)
    cookie_state = Signal(object)


class MainWindow(QWidget):
    def __init__(self, preview=False):
        super().__init__()
        self.preview = preview
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # ★ 系统窗口标题（任务栏 / Alt+Tab 显示的就是它）：英文标识 + 完整中文名。
        #   曾经只写英文 "AQ Helper · 自动签到" 来躲游戏加加的标题关键词匹配，
        #   但任务栏按钮一窄就被截成 "AQ Hel…"，用户根本认不出这是什么程序。
        #   若游戏加加又按中文名把它当游戏，在游戏加加里加白名单即可。
        self.setWindowTitle("AQ Helper · 暗区突围无限小助手")
        self.setMinimumSize(940, 660)
        self.resize(1080, 800)
        ico = core.resource_path("app.ico")
        if os.path.exists(ico):
            self.setWindowIcon(QIcon(ico))

        self.busy = False
        self.accounts = []
        self._glass = None
        self._glass_attached = False
        self._flat_corners = False
        self._checking_update = False
        self._sched_auto = False
        self._sched_mode = False
        self._sched_msg = ""
        self._capturing = False
        self._capture_prev_proxy = None
        self._cur_proc = None
        self._max_toggling = False
        self._draw_header_band = True
        self._anim_phase = 0.0
        self._pointer = None
        theme.register_custom(core.load_custom_cfg())
        self.theme_id = core.current_theme_id()
        self.theme = theme.get(self.theme_id)

        self.bus = Bus()
        self.bus.log.connect(self._ui_log)
        self.bus.status.connect(self._ui_status)
        self.bus.busy.connect(self._ui_busy)
        self.bus.keys.connect(self._ui_keys)
        self.bus.update.connect(self._ui_update_result)
        self.bus.refresh_acc.connect(self._ui_refresh_accounts)
        self.bus.precheck.connect(self._ui_precheck)
        self.bus.cookie_state.connect(self._ui_cookie_state)

        self._build_ui()
        self.apply_theme(self.theme_id, save=False, quiet=True)
        self.load_accounts()

        self._clock = QTimer(self)
        self._clock.timeout.connect(self._tick_clock)
        self._clock.start(1000)
        self._tick_clock()

        # 流动背景：40ms 一帧（25fps）让柔光团缓慢漂移，玻璃折射跟着动 → 丝滑的液态感
        self._anim = QTimer(self)
        self._anim.timeout.connect(self._anim_tick)
        self._anim.start(40)

        self._motion = _WindowMotion(self)
        self._motion_shown = False
        self._exiting = False
        self._close_ok = False

        QApplication.instance().installEventFilter(self)

    # ------------------------------------------------------------ 基础状态
    def _tick_clock(self):
        try:
            now = time.localtime()
            self.clock_label.setText(time.strftime("%m-%d %H:%M:%S", now))
        except Exception:
            pass

    def append_log(self, text):
        self._ui_log(text)

    def _ui_log(self, text):
        try:
            for line in str(text).splitlines() or [""]:
                self.log_view.appendPlainText(line)
            sb = self.log_view.verticalScrollBar()
            sb.setValue(sb.maximum())
        except Exception:
            pass

    @staticmethod
    def _status_tone(text):
        s = str(text)
        if any(k in s for k in ("异常", "失败", "错误", "失效")):
            return "err"
        if any(k in s for k in ("正在", "执行", "检查")):
            return "warn"
        return "ok"

    def _ui_status(self, text):
        self.status_label.setText(str(text))
        col = self.theme.get(self._status_tone(text), self.theme["ok"])
        self.status_dot.setStyleSheet("color: %s; font-size: 12px;" % col)

    def _ui_busy(self, busy):
        was_busy = self.busy
        self.busy = bool(busy)
        for b in [self.big_btn] + list(self.step_btns):
            b.setEnabled(not self.busy)
        if self.busy:
            self.status_dot.setStyleSheet("color: %s; font-size: 12px;" % self.theme["warn"])
        else:
            # ★ 按当前状态文字着色：失败提示（「部分步骤有异常」等）的红点别被刷成绿点
            col = self.theme.get(self._status_tone(self.status_label.text()), self.theme["ok"])
            self.status_dot.setStyleSheet("color: %s; font-size: 12px;" % col)
            if was_busy and getattr(self, "_sched_auto", False):
                self._sched_auto = False
                msg = (getattr(self, "_sched_msg", "") or self.status_label.text()
                       or "定时任务执行结束")
                self._sched_msg = ""
                QTimer.singleShot(150, lambda m=msg: self._run_when_idle(
                    lambda: self._sched_done(m)))
            elif was_busy and getattr(self, "_notify_done", False):
                self._notify_done = False
                msg = self.status_label.text() or "一键全自动执行结束"
                QTimer.singleShot(150, lambda m=msg: self._run_when_idle(lambda: GlassMessage(
                    self, "一键全自动 · 完成", "流程结束：%s\n\n详细结果请看主界面日志。" % m).exec()))

    def _run_when_idle(self, fn, tries=0):
        """等「当前没有模态弹窗」时再执行 fn。

        ★ liquidglass 的原生叠层是独立的透明顶层窗：两个玻璃弹窗嵌套/同时开
          （刷出钥匙提示 + 完成提示、任务跑完时商店窗还开着、更新提示撞上别的弹窗）
          会互相盖住、错位重影。所有「后台事件触发的弹窗」统一走这里排队。
        ★ 只等模态弹窗、不等 busy：后台跑任务时手动查更新/钥匙提示照样立刻弹
          （任务完成提示自己会等这个弹窗关掉再弹，不会嵌套）。
        ★ 不再设重试上限：以前最多等 1200×250ms=5 分钟就静默放弃，商店窗开久一点
          钥匙提醒就被丢掉了（而"今天已提醒"已经写死，当天再也不弹）。现在一直等到
          能弹为止；窗口被销毁时调用抛异常，链条自然终止。
        """
        try:
            if QApplication.activeModalWidget() is not None:
                QTimer.singleShot(250, lambda: self._run_when_idle(fn, tries + 1))
                return
            fn()
        except Exception:
            pass

    def _reset_update_status(self):
        """自动检查更新结束：只在状态行还停在「检查更新」时复位（别盖掉任务状态）。"""
        try:
            if not self.busy and "检查更新" in self.status_label.text():
                self._ui_status("就绪")
        except Exception:
            pass

    def _sched_done(self, msg):
        try:
            GlassMessage(self, "⏰ 定时任务完成", msg or "定时任务执行结束").exec()
        except Exception:
            pass
        self.close()

    def _ui_keys(self, keys):
        if not keys:
            return
        # 按账号分组（多账号检查修复后可能一次提醒多个号的钥匙）
        by_acc = {}
        for k in keys:
            by_acc.setdefault(k.get("account") or "", []).append(k)
        parts = []
        for acc, ks in by_acc.items():
            nm = "、".join("%s ×%s" % (k.get("name"), k.get("num")) for k in ks)
            parts.append("%s：%s" % (acc, nm) if acc else nm)
        names = "\n".join(parts)
        flat = " ｜ ".join(parts)
        self.append_log("🔑 商店刷出钥匙 %d 件：%s" % (len(keys), flat))
        self._ui_status("🔑 商店刷出钥匙 %d 件：%s" % (len(keys), flat))

        def _mark():
            """提醒真正发出后才记「今天已提醒」，按账号各自记。"""
            by_oid = {}
            for k in keys:
                by_oid.setdefault(k.get("oid") or "", []).append(k)
            for oid, ks in by_oid.items():
                try:
                    core.shop_key_mark_notified(oid, ks)
                except Exception:
                    pass

        if not core.tip_key_popup_enabled():
            _mark()     # 提示 2 关闭：日志/状态行就是提醒本体，写完即标记
            return      # 不弹窗不响铃
        QApplication.beep()
        text = "今日商店刷出了 %d 件钥匙：\n\n%s\n\n💡 去「商店商品」窗口可以看对应商品。" % (len(keys), names)

        def _show():
            _mark()     # ★ 弹窗真要弹了才标记；排队等着的时候不标记，被挡住也不会漏
            GlassMessage(self, "🔑 商店刷出钥匙", text).exec()

        self._run_when_idle(_show)

    # ------------------------------------------------------------ 界面构建
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 14)
        root.setSpacing(10)

        # --- 自绘标题栏 ---
        bar = DragBar(self)
        bar.setFixedHeight(44)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(6, 0, 2, 0)
        bl.setSpacing(10)
        self.logo = QLabel()
        p = core.resource_path("app_icon_38.png")
        if os.path.exists(p):
            self.logo.setPixmap(QPixmap(p).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        bl.addWidget(self.logo)
        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(0)
        t1 = QLabel("暗区突围无限小助手")
        t1.setObjectName("appTitle")
        t1.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.sub_label = QLabel("Liquid Glass · v%s" % core.APP_VERSION)
        self.sub_label.setObjectName("appSub")
        self.sub_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title_box.addWidget(t1)
        title_box.addWidget(self.sub_label)
        bl.addLayout(title_box)
        bl.addStretch(1)
        self.bili_label = LinkLabel("📺 B站：爱玩游戏的鱼干 · UID 3494374512004011")
        self.bili_label.setObjectName("biliLabel")
        self.bili_label.setCursor(Qt.PointingHandCursor)
        self.bili_label.setToolTip("点击打开作者 B 站主页")
        self.bili_label.clicked.connect(self._open_bili)
        bl.addWidget(self.bili_label)
        bl.addSpacing(10)
        self.clock_label = QLabel("")
        self.clock_label.setObjectName("clockLabel")
        self.clock_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bl.addWidget(self.clock_label)
        bl.addSpacing(8)
        self.btn_min = GlassButton("—")
        self.btn_max = GlassButton("▢")
        self.btn_close = GlassButton("✕")
        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.setObjectName("winBtn")
            b.setFixedSize(36, 30)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
        self.btn_close.setObjectName("winClose")
        self.btn_min.clicked.connect(self.minimize_animated)
        self.btn_max.clicked.connect(self.toggle_max)
        self.btn_close.clicked.connect(self.close)
        bl.addWidget(self.btn_min)
        bl.addWidget(self.btn_max)
        bl.addWidget(self.btn_close)
        root.addWidget(bar)

        # --- 画风切换条 ---
        theme_bar = QFrame()
        theme_bar.setObjectName("glassBar")
        tl = QHBoxLayout(theme_bar)
        tl.setContentsMargins(16, 8, 14, 8)
        tl.setSpacing(7)
        lab = QLabel("🎨 画风")
        lab.setObjectName("accentLabel")
        tl.addWidget(lab)
        tl.addSpacing(4)
        self.theme_btns = {}
        for tid in list(theme.ORDER) + [theme.CUSTOM_ID]:
            b = _btn(theme.get(tid)["short"], "themePill")
            b.setCheckable(False)
            b.clicked.connect(lambda _c=False, t=tid: self.apply_theme(t))
            tl.addWidget(b)
            self.theme_btns[tid] = b
        self.btn_custom_edit = _btn("🎨 调色", "smallBtn")
        self.btn_custom_edit.setToolTip("自定义强调色 / 背景色 / 标题栏色")
        self.btn_custom_edit.clicked.connect(self.open_custom_theme)
        tl.addWidget(self.btn_custom_edit)
        tl.addStretch(1)
        self.badge = QLabel("D3D11 真折射" if lg_attach is not None else "QSS 降级模式")
        self.badge.setObjectName("mutedLabel")
        tl.addWidget(self.badge)
        root.addWidget(theme_bar)

        # --- 账号卡片 ---
        acc_card = QFrame()
        acc_card.setObjectName("glassCard")
        al = QHBoxLayout(acc_card)
        al.setContentsMargins(18, 14, 16, 14)
        al.setSpacing(14)
        avatar = QLabel("👤")
        avatar.setFixedSize(44, 44)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setStyleSheet("font-size: 20px; background: rgba(255,255,255,0.10); border-radius: 22px;")
        al.addWidget(avatar)
        abox = QVBoxLayout()
        abox.setSpacing(2)
        abox.setContentsMargins(0, 0, 0, 0)
        self.acc_caption = QLabel("当前账号")
        self.acc_caption.setObjectName("sectionLabel")
        self.acc_names = QLabel("（没有账号配置，需要先抓包）")
        self.acc_names.setObjectName("namesLabel")
        self.acc_names.setWordWrap(True)
        abox.addWidget(self.acc_caption)
        abox.addWidget(self.acc_names)
        al.addLayout(abox, 1)
        self.btn_refresh_acc = _btn("🔄 刷新账号", "ghostBtn")
        self.btn_rename_acc = _btn("✏️ 改名", "ghostBtn")
        self.btn_delete_acc = _btn("🗑 删除", "ghostBtn")
        self.btn_refresh_acc.clicked.connect(self.load_accounts)
        self.btn_rename_acc.clicked.connect(self.open_rename)
        self.btn_delete_acc.clicked.connect(self.open_delete)
        al.addWidget(self.btn_refresh_acc)
        al.addWidget(self.btn_rename_acc)
        al.addWidget(self.btn_delete_acc)
        root.addWidget(acc_card)

        # --- 操作卡片 ---
        act_card = QFrame()
        act_card.setObjectName("glassCard")
        vl = QVBoxLayout(act_card)
        vl.setContentsMargins(18, 16, 18, 16)
        vl.setSpacing(10)
        self.big_btn = _btn("▶   一键全自动（签到 · 商店 · 任务 · 活跃度）", "primaryBtn")
        self.big_btn.setMinimumHeight(54)
        self.big_btn.clicked.connect(self.run_all)
        vl.addWidget(self.big_btn)
        row = QHBoxLayout()
        row.setSpacing(9)
        self.step_btns = []
        for label, script in core.TASKS:
            b = _btn(label, "softBtn")
            b.setMinimumHeight(42)
            b.clicked.connect(lambda _c=False, s=script, l=label: self.run_step(s, l))
            row.addWidget(b, 1)
            self.step_btns.append(b)
        vl.addLayout(row)
        aux = QHBoxLayout()
        aux.setSpacing(9)
        self.aux_btns = []
        for txt, cb in (("🛒 商店商品", self.open_shop), ("🏆 签到奖励", self.open_rewards),
                        ("📖 绑定教程", self.open_tutorial), ("🔑 登录账号", self.on_login_clicked),
                        ("📋 粘贴 Cookie", self.open_paste_cookie),
                        ("❤ 赞助", self.open_sponsor)):
            b = _btn(txt, "softBtn")
            b.setMinimumHeight(38)
            b.clicked.connect(cb)
            aux.addWidget(b, 1)
            self.aux_btns.append(b)
        vl.addLayout(aux)
        root.addWidget(act_card)

        # --- 开机开关条 ---
        boot_card = QFrame()
        boot_card.setObjectName("glassBar")
        bol = QHBoxLayout(boot_card)
        bol.setContentsMargins(16, 5, 16, 5)
        bol.setSpacing(16)
        self.chk_boot_run = QCheckBox("开机后自动跑一遍")
        self.chk_boot_gui = QCheckBox("开机自启动本程序")
        self.chk_boot_run.setToolTip("开机后后台静默跑任务，不弹窗口（写 HKCU Run 键）")
        self.chk_boot_gui.setToolTip("开机只打开程序窗口，不跑任务")
        self.chk_boot_run.toggled.connect(lambda v: self._toggle_boot("run", v))
        self.chk_boot_gui.toggled.connect(lambda v: self._toggle_boot("gui", v))
        bol.addWidget(self.chk_boot_run)
        bol.addWidget(self.chk_boot_gui)
        self.boot_status_label = QLabel("")
        self.boot_status_label.setObjectName("mutedLabel")
        bol.addWidget(self.boot_status_label)
        bol.addStretch(1)
        root.addWidget(boot_card)
        self.refresh_boot_switches()

        # --- 日志卡片 ---
        log_card = QFrame()
        log_card.setObjectName("glassCard")
        log_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        ll = QVBoxLayout(log_card)
        ll.setContentsMargins(16, 12, 14, 12)
        ll.setSpacing(6)
        lh = QHBoxLayout()
        lh.setSpacing(8)
        accent_bar = QFrame()
        accent_bar.setFixedSize(3, 16)
        accent_bar.setStyleSheet("background: %s; border-radius: 1px;" % self.theme["accent"])
        self.accent_bar = accent_bar
        lh.addWidget(accent_bar)
        ltitle = QLabel("运行日志")
        ltitle.setStyleSheet("font-size: 14px; font-weight: 700;")
        lh.addWidget(ltitle)
        hint = QLabel("可滚动 · 可复制")
        hint.setObjectName("mutedLabel")
        lh.addWidget(hint)
        lh.addStretch(1)
        b_copy = _btn("📋 复制", "smallBtn")
        b_clear = _btn("🧹 清空", "smallBtn")
        b_copy.clicked.connect(self.copy_log)
        b_clear.clicked.connect(self.clear_log)
        lh.addWidget(b_copy)
        lh.addWidget(b_clear)
        ll.addLayout(lh)
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(4000)
        self.log_view.setFont(QFont("Consolas", 10))
        self.log_view.setFrameShape(QFrame.NoFrame)
        ll.addWidget(self.log_view, 1)
        root.addWidget(log_card, 1)

        # --- 底部工具 + 状态 ---
        foot_card = QFrame()
        foot_card.setObjectName("glassBar")
        fl = QVBoxLayout(foot_card)
        fl.setContentsMargins(14, 8, 14, 8)
        fl.setSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        for txt, cb in (("📂 日志目录", self.open_logs),
                        ("📁 配置目录", self.open_configs),
                        ("🧹 清理旧日志", self.clean_logs_now),
                        ("⚙ 设置", self.open_settings)):
            b = _btn(txt, "smallBtn")
            b.clicked.connect(cb)
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        self.version_label = QLabel("v%s · 纯 HTTP · 无模拟输入" % core.APP_VERSION)
        self.version_label.setObjectName("versionLabel")
        btn_row.addWidget(self.version_label)
        fl.addLayout(btn_row)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: %s; font-size: 12px;" % self.theme["ok"])
        self.status_dot.setFixedWidth(14)
        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("statusText")
        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label, 1)
        fl.addLayout(status_row)
        root.addWidget(foot_card)

    # ------------------------------------------------------------ 主题
    def apply_theme(self, tid, save=True, quiet=False):
        tid = theme.normalize(tid)
        if tid == theme.CUSTOM_ID:
            theme.register_custom(core.load_custom_cfg())
        self.theme_id = tid
        self.theme = theme.get(tid)
        self.setStyleSheet(build_qss(self.theme))
        for gid, b in getattr(self, "theme_btns", {}).items():
            b.setProperty("active", gid == tid)
            b.style().unpolish(b)
            b.style().polish(b)
        try:
            self.accent_bar.setStyleSheet("background: %s; border-radius: 1px;" % self.theme["accent"])
            self.sub_label.setText("Liquid Glass · %s · v%s" % (self.theme["name"], core.APP_VERSION))
            # 账号名颜色是内联样式（load_accounts 里设的），换肤时要跟着更新，否则浅色主题下白字看不见
            if getattr(self, "accounts", None):
                self.acc_names.setStyleSheet("color: %s;" % self.theme["text_strong"])
            else:
                self.acc_names.setStyleSheet("color: %s;" % self.theme["warn"])
        except Exception:
            pass
        if save:
            core.save_theme_id(tid)
        self.update()
        # ★ 换肤不再重建液态玻璃控制器：面板(glassCard/glassBar)的玻璃效果与主题色无关（tint=False），
        #   按钮已由 QSS 自绘、不再用 liquidglass 的按钮材质，也就没有按主题缓存的 tint。
        #   以前每次换肤都 close→create 一遍 D3D 层：show 后立刻换肤会与 showEvent 的 80ms 自动挂载
        #   撞车（连续两次重建），实测会把窗口合成搞坏（卡片区域透出后面的桌面/其它窗口）。
        self._ensure_glass()
        if not quiet:
            self.append_log("🎨 已切换画风：%s" % self.theme["name"])

    def _anim_tick(self):
        try:
            if not self.isVisible() or self.isMinimized():
                return
            if QApplication.activeModalWidget() is not None:
                return
            # 进出场/最大化动画期间别再重绘整幅渐变背景：两件重活抢帧，动画就发卡
            if self._motion.is_animating() or getattr(self, "_max_animating", False):
                return
            self._anim_phase += 0.045
            self.update()
        except Exception:
            pass

    def _open_bili(self):
        url = "https://space.bilibili.com/3494374512004011"
        try:
            webbrowser.open(url)
        except Exception:
            pass
        self.append_log("🔗 已打开作者 B 站主页：%s" % url)

    def open_custom_theme(self):
        self._exec_dialog(CustomThemeDialog(self))

    def _exec_dialog(self, dlg):
        """模态执行完立刻 deleteLater。

        对话框都是主窗口的子对象，不删的话每次打开都留一套隐藏窗口（含图片/定时器/线程对象），
        开几十次商店窗后内存一直涨。子对象定时器随对话框一起销毁，不会回调已删对象。
        """
        try:
            dlg.exec()
        finally:
            try:
                dlg.deleteLater()
            except Exception:
                pass

    # ------------------------------------------------------------ 主界面扩展窗口
    def _ui_refresh_accounts(self):
        self.load_accounts()
        self.refresh_boot_switches()

    def open_shop(self):
        self._exec_dialog(ShopDialog(self))

    def open_rewards(self):
        self._exec_dialog(RewardsDialog(self))

    def open_sponsor(self):
        self._exec_dialog(SponsorDialog(self))

    def open_health(self):
        self._exec_dialog(HealthDialog(self))

    def open_tutorial(self):
        self._exec_dialog(TutorialDialog(self))

    def open_paste_cookie(self):
        if self.busy:
            self.append_log("⚠ 任务正在执行，等它跑完再更新 Cookie")
            return
        self._exec_dialog(PasteCookieDialog(self))

    def on_login_clicked(self):
        if self.busy:
            self.append_log("⚠ 任务正在执行，等它跑完再点「登录账号」")
            return
        self.append_log("\n" + "═" * 64)
        self.append_log("【第 1 步】先看绑定教程：在微信/QQ 里搜索「暗区突围无限小助手」并绑定角色")
        dlg = TutorialDialog(self, on_continue=self._start_login_capture)
        self._exec_dialog(dlg)

    def _start_login_capture(self):
        if self.busy:
            return
        # ★ 抓包前先快照系统代理（主线程里读）：抓包途中直接关窗口时 closeEvent 要靠它恢复，
        #   否则后台线程被结束、finally 不执行，系统代理留在 127.0.0.1:8080 导致整机断网
        self._capturing = True
        try:
            self._capture_prev_proxy = core.get_proxy_state()
        except Exception:
            self._capture_prev_proxy = None
        self.bus.log.emit("\n" + "═" * 64)
        self.bus.log.emit("【第 2 步】开始登录账号（打开小程序 + 抓包）")
        self.bus.status.emit("正在登录账号（打开小程序 + 抓包）…")
        self.bus.busy.emit(True)
        threading.Thread(target=self._login_capture_worker, daemon=True).start()

    def _login_capture_worker(self):
        prev_proxy = self._capture_prev_proxy
        try:
            cap_since = time.strftime("%H:%M:%S")
            t_cap0 = time.time()
            self.bus.log.emit("      （只接受 %s 之后的新请求）" % cap_since)
            pok, pmsg = core.set_system_proxy(True)
            self.bus.log.emit("      🌐 " + pmsg)
            if not pok:
                self.bus.log.emit("      ⚠ 代理开启失败，抓包大概率无效")
            self.bus.log.emit("      ⚡ 正在断开 QQ/微信 的既有连接（可能弹 UAC，请点「是」）...")
            kok, kmsg = core.kill_conns()
            self.bus.log.emit(("      ✅ " if kok else "      ⚠ ") + kmsg)
            time.sleep(3)
            self.bus.log.emit("[1/3] 检查小程序进程...")
            running, why = core.detect_mini_program()
            if running:
                self.bus.log.emit("      ✅ " + why)
            else:
                self.bus.log.emit("      ⚠ " + why)
            self.bus.log.emit("      ★ 你只需要做一件事：把微信/QQ 里的「暗区突围无限小助手」打开")
            self.bus.log.emit("      ★ 打开后放着就行，程序会一直等，抓到就自动往下走（最多 3 分钟）")
            self.bus.log.emit("[2/3] 抓包中（不用掐时间，抓到会自动继续）...")

            fired = set()

            def _tip(key, msg):
                if key not in fired:
                    fired.add(key)
                    self.bus.log.emit(msg)

            def _tick(elapsed, stat):
                # ★ 分级傻瓜引导：按「实际抓到了什么」说话，而不是让用户猜要点哪里
                if elapsed >= 20 and stat["new"] == 0:
                    _tip("none", "      → 还没看到任何流量：请确认小程序真的打开了"
                                 "（微信里搜「暗区突围无限小助手」）")
                elif elapsed >= 20 and stat["ams"] == 0 and stat["wechat"] > 0:
                    _tip("idle", "      → 小程序在跑，但还没发业务请求：在里面点一下底部任意标签"
                                 "（比如「商店」）就会发，或者点一下「迪克纹身商店」")
                if elapsed >= 90 and stat["ams"] == 0:
                    _tip("cold", "      → 还是没抓到：请把小程序完全关掉，再重新打开一次"
                                 "（冷启动最容易抓到）")
                if elapsed >= 150:
                    _tip("last", "      → 最后 30 秒，仍会自动检测…")
                k = int(elapsed // 30)
                if k >= 1:
                    _tip("p%d" % k, "      …已等 %d 秒，本次抓到 %d 条（其中业务请求 %d 条）"
                         % (int(elapsed), stat["new"], stat["ams"]))

            best, stat = core.wait_for_capture_cookie(
                since=cap_since, timeout=180, interval=2.0,
                on_tick=_tick, should_stop=lambda: not self._capturing)
            if best is None:
                self.bus.log.emit("")
                if stat["ams"] > 0:
                    self.bus.log.emit("❌ 抓包失败：抓到 %d 条业务请求，但里面没有完整的登录凭证"
                                      % stat["ams"])
                    self.bus.log.emit("   → 请在小程序里确认已经登录并绑定了角色，再重试")
                elif stat["wechat"] > 0:
                    self.bus.log.emit("❌ 抓包失败：小程序有流量，但 3 分钟内没发过业务请求")
                    self.bus.log.emit("   → 请把小程序完全关掉重新打开，并在里面点一下底部「商店」")
                else:
                    self.bus.log.emit("❌ 抓包失败：3 分钟内没有任何小程序流量")
                    self.bus.log.emit("   → 请确认微信/QQ 已登录，且小程序能正常打开")
                return
            self.bus.log.emit("      ✅ 第 %.0f 秒抓到登录凭证（本次共 %d 条业务请求）"
                              % (time.time() - t_cap0, stat["ams"]))
            tmp_name = "_tmp_%d" % int(time.time())
            try:
                r = subprocess.run(
                    [core.PY, os.path.join(core.TOOLS, "aq_capture_cookie.py"),
                     core.capture_path(), "--account", tmp_name, "--since", cap_since],
                    cwd=core.TOOLS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    timeout=120, creationflags=core.NO_WINDOW, env=core.tool_env())
                out = (r.stdout or b"").decode("utf-8", "replace")
                for line in out.strip().splitlines()[-6:]:
                    self.bus.log.emit("      " + line.strip())
            except subprocess.TimeoutExpired:
                self.bus.log.emit("❌ 超时：提取 Cookie 没在 2 分钟内完成")
                return
            tmp_file = os.path.join(core.CONFIG_DIR, "aq_cookie_%s.json" % tmp_name)
            if not os.path.exists(tmp_file):
                self.bus.log.emit("")
                self.bus.log.emit("❌ 抓包失败：凭证写入临时配置失败")
                self.bus.log.emit("   → 请重试一次；若仍失败，可用「粘贴 Cookie」手动添加")
                return
            cfg = json.load(open(tmp_file, encoding="utf-8"))
            cookie = cfg.get("cookie", "")
            m = re.search(r"openid=([0-9A-Za-z]+)", cookie)
            oid = m.group(1) if m else "unknown"
            dup_path, dup_cfg = None, None
            for f2 in core.account_files():
                try:
                    c2 = json.load(open(f2, encoding="utf-8"))
                except Exception:
                    continue
                m2 = re.search(r"openid=([0-9A-Za-z]+)", str(c2.get("cookie") or ""))
                if m2 and m2.group(1) == oid:
                    dup_path, dup_cfg = f2, c2
                    break
            if dup_path:
                alias = (dup_cfg.get("alias") or dup_cfg.get("nick") or dup_cfg.get("account")
                         or os.path.basename(dup_path))
                alias = core.decode_unicode_escapes(alias)
                old_ck = str(dup_cfg.get("cookie") or "").strip()
                new_ck = str(cookie or "").strip()
                if old_ck and new_ck and old_ck == new_ck:
                    self.bus.log.emit("ℹ 这个账号已经登录过了（Cookie 一模一样），无需重复添加：%s" % alias)
                    try:
                        os.remove(tmp_file)
                    except Exception:
                        pass
                    return
                dup_cfg["cookie"] = cookie
                dup_cfg["saved_at"] = cfg.get("saved_at") or dup_cfg.get("saved_at")
                dup_cfg["source"] = cfg.get("source") or dup_cfg.get("source")
                if not core.write_json_atomic(dup_path, dup_cfg, indent=2):
                    self.bus.log.emit("❌ 写入账号配置失败：%s" % dup_path)
                    return
                try:
                    os.remove(tmp_file)
                except Exception:
                    pass
                self.bus.log.emit("♻ 已覆盖更新：%s（openid=%s...）" % (alias, oid[:8]))
                self.bus.log.emit("✅ 完成！现在可以点「一键全自动」了")
                return
            try:
                if cfg.get("nick"):
                    cfg["nick"] = core.decode_unicode_escapes(cfg["nick"])
            except Exception:
                pass
            name = "账号_" + oid[:8]
            new_file = os.path.join(core.CONFIG_DIR, "aq_cookie_%s.json" % name)
            cfg["account"] = name
            if not core.write_json_atomic(new_file, cfg, indent=2):
                self.bus.log.emit("❌ 写入新账号配置失败：%s" % new_file)
                return
            try:
                os.remove(tmp_file)
            except Exception:
                pass
            self.bus.log.emit("[3/3] 已添加新账号：%s（openid=%s...）" % (name, oid[:8]))
            self.bus.log.emit("⏳ 正在复检新 Cookie…")
            res = core.run_tool_json([os.path.join(core.TOOLS, "aq_shop_view.py"), new_file, "--json"], timeout=90)
            if res is not None:
                if res.get("ok"):
                    self.bus.log.emit("✅ 复检通过：Cookie 有效，可以正常签到")
                else:
                    self.bus.log.emit("⚠ 复检未通过：%s" % (res.get("msg") or ""))
            self.bus.log.emit("✅ 完成！现在可以点「一键全自动」了")
        except Exception as e:
            self.bus.log.emit("❌ 异常：%r" % (e,))
        finally:
            try:
                if prev_proxy is not None:
                    core.restore_proxy_state(prev_proxy)
                    self.bus.log.emit("🌐 已恢复抓包前的系统代理设置")
                else:
                    core.set_system_proxy(False)
                    self.bus.log.emit("🌐 已关闭抓包代理")
            except Exception:
                pass
            self._capturing = False
            self.bus.refresh_acc.emit()
            self.bus.busy.emit(False)
            self.bus.status.emit("就绪")

    # ------------------------------------------------------------ 开机开关
    def refresh_boot_switches(self):
        try:
            for cb, val in ((self.chk_boot_run, core.has_bootrun_task()),
                            (self.chk_boot_gui, core.is_autostart_on())):
                cb.blockSignals(True)
                cb.setChecked(bool(val))
                cb.blockSignals(False)
            self._update_boot_status_label()
        except Exception:
            pass

    def _update_boot_status_label(self):
        try:
            parts = []
            if self.chk_boot_run.isChecked() and core.has_bootrun_task():
                parts.append("✅ 开机静默跑（不弹窗）")
            if self.chk_boot_gui.isChecked() and core.is_autostart_on():
                parts.append("✅ 开机开窗口")
            self.boot_status_label.setText("  ·  ".join(parts) if parts else "⭕ 开机不做任何事")
        except Exception:
            pass

    def _toggle_boot(self, kind, want):
        if kind == "run":
            ok, msg = core.set_bootrun_task(bool(want))
        else:
            ok, msg = core.set_autostart(bool(want))
        self.append_log(("✅ " if ok else "❌ ") + msg)
        self._ui_status("开机设置已更新" if ok else "开机设置修改失败")
        self.refresh_boot_switches()
        # ★ 按注册表实际状态回写（写失败时别把「开」记进 settings，否则每次启动自愈都重试）
        if kind == "run":
            core.save_settings({"auto_run_on_boot": bool(core.has_bootrun_task())})
        else:
            core.save_settings({"autostart": bool(core.is_autostart_on())})

    def paintEvent(self, _e):
        paint_backdrop(self, self.theme, phase=self._anim_phase, pointer=self._pointer)

    def changeEvent(self, e):
        if e.type() == QEvent.ActivationChange:
            _apply_topmost(self)
        elif e.type() == QEvent.WindowStateChange:
            # 任务栏点回来 / Win+↓ 还原：以前是「啪」一下整窗蹦出来，这里补淡入
            try:
                old = e.oldState()
                if (old & Qt.WindowMinimized) and not self.isMinimized() \
                        and not getattr(self, "_minimizing", False):
                    self.setWindowOpacity(0.0)
                    self._motion.fade(0.0, 1.0, 170)
            except Exception:
                pass
            # ★ 系统方式最大化/还原（Win+↑、拖到屏幕顶、任务栏右键）不会走 toggle_max：
            #   这里同步按钮图标与圆角，否则最大化后还是圆角+按钮还是「▢」
            if not getattr(self, "_max_toggling", False):
                mx = self.isMaximized()
                if bool(getattr(self, "_flat_corners", False)) != mx:
                    self._flat_corners = mx
                    self.btn_max.setText("❐" if mx else "▢")
                    self.update()
                    QTimer.singleShot(80, self._ensure_glass)
        super().changeEvent(e)

    # ------------------------------------------------------------ liquidglass
    def _glass_rules(self):
        if Glass is None:
            return []
        # ★ 按钮不交给 liquidglass：它的 button 材质会把原按钮隐藏（hide），hover 只有 1.2% 缩放，
        #   几乎看不出；改由 Qt 自己画（QSS 渐变 + :hover/:pressed），响应在按钮上立刻可见。
        #   液态玻璃只负责卡片/条（panel，原控件保留，只叠折射边缘）。
        return [
            Glass(lambda w: isinstance(w, QFrame) and w.objectName() == "glassCard", "panel", radius=22),
            Glass(lambda w: isinstance(w, QFrame) and w.objectName() == "glassBar", "panel", radius=18),
        ]

    def _ensure_glass(self):
        """没有挂载才挂（幂等）；已经挂着就不动，避免重复 close/create D3D 层把窗口合成搞坏。"""
        if self._glass is not None and getattr(self, "_glass_attached", False):
            return
        self._reattach_glass()

    def _reattach_glass(self):
        if lg_attach is None or not self.isVisible():
            return
        try:
            if self._glass is not None:
                try:
                    self._glass.close()
                except Exception:
                    pass
                self._glass = None
            self._glass = lg_attach(self, rules=self._glass_rules(),
                                    params=dict(theme.DEFAULT_GLASS_PARAMS), popups=False)
            self._glass_attached = True
            try:
                self.badge.setText("D3D11 真折射")
            except Exception:
                pass
        except Exception as e:
            self._glass = None
            self._glass_attached = False
            try:
                self.badge.setText("QSS 降级模式")
            except Exception:
                pass
            if not getattr(self, "_glass_warned", False):
                self._glass_warned = True
                self.append_log("⚠ 液态玻璃渲染层不可用，已退回 QSS 玻璃：%r" % (e,))

    def showEvent(self, e):
        super().showEvent(e)
        _install_hover_wake_tree(self)
        _apply_topmost(self)
        if not self._motion_shown and not self.isMaximized():
            self._motion_shown = True
            self._motion.enter(on_done=self._ensure_glass)
            return
        self._motion_shown = True
        if not self._glass_attached:
            QTimer.singleShot(80, self._ensure_glass)

    def closeEvent(self, e):
        if self.busy and not self._close_ok:
            if not ask_confirm(self, "正在执行",
                               "任务还在执行中，现在退出会中断它。\n\n确定要退出吗？",
                               ok_text="退出"):
                e.ignore()
                return
            self._close_ok = True       # 退场动画结束后会再走一次 closeEvent，别重复追问
            proc = getattr(self, "_cur_proc", None)
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass
        if getattr(self, "_capturing", False):
            # 抓包中直接关窗：后台线程被结束，finally 不会跑 → 这里恢复抓包前的系统代理
            try:
                prev = getattr(self, "_capture_prev_proxy", None)
                if prev is not None:
                    core.restore_proxy_state(prev)
                else:
                    core.set_system_proxy(False)
            except Exception:
                pass
            self._capturing = False
        try:
            if self._glass is not None:
                self._glass.close()
        except Exception:
            pass
        if not self._exiting and not self.isMaximized():
            # 关软件也走淡出下沉，别一下消失。玻璃已摘、代理已恢复，动画期间不做别的收尾
            self._exiting = True
            self._anim.stop()
            e.ignore()
            self._motion.exit(self.close)
            return
        e.accept()
        QApplication.instance().quit()

    # ------------------------------------------------------------ 窗口拖动缩放
    MAX_MS = 210

    def minimize_animated(self):
        """最小化：先淡出再交给系统收进任务栏，别整窗瞬间消失。"""
        if getattr(self, "_minimizing", False) or self.isMinimized():
            return
        self._minimizing = True
        self._motion.fade(1.0, 0.0, 120, self._do_minimize)

    def _do_minimize(self):
        try:
            self.showMinimized()
        except Exception:
            pass
        self._minimizing = False
        # 藏起来之后把不透明度还原，下次从任务栏回来才好从 0 淡入
        QTimer.singleShot(0, lambda: self.setWindowOpacity(1.0))

    def toggle_max(self):
        """最大化/还原（放大缩小）走过渡动画，不再一下跳过去。

        动画期间每帧改窗口尺寸，原生玻璃叠层跟不上会拖影，所以先摘玻璃、落位后再挂回来。
        """
        if getattr(self, "_max_animating", False) or getattr(self, "_max_toggling", False):
            return
        to_max = not self.isMaximized()
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            self._max_finish(to_max)
            return
        start = QRect(self.geometry())
        if to_max:
            self._normal_rect = QRect(start)
            end = QRect(scr.availableGeometry())
        else:
            end = QRect(getattr(self, "_normal_rect", None) or start)
            if end.width() < 200 or end.height() < 160:
                end = QRect(start)
            # ★ 最大化状态下 setGeometry 会被系统忽略，动画根本不动。
            #   先退回普通状态、同一轮事件里立刻摆回全屏尺寸，视觉上不留跳变。
            self._max_toggling = True
            try:
                self.showNormal()
                self.setGeometry(start)
            finally:
                self._max_toggling = False
        try:
            if self._glass is not None:
                self._glass.close()
        except Exception:
            pass
        self._glass = None
        self._glass_attached = False
        self._flat_corners = False        # 变形过程中一律圆角，落位再决定
        self._max_animating = True
        self._max_to = to_max
        a = QVariantAnimation(self)
        a.setDuration(self.MAX_MS)
        a.setEasingCurve(QEasingCurve.OutQuint)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.valueChanged.connect(lambda v, s=start, e=end: self._max_step(s, e, v))
        a.finished.connect(lambda: self._max_finish(self._max_to))
        self._max_anim = a
        a.start()

    def _max_step(self, s, e, v):
        try:
            v = float(v)
            self.setGeometry(QRect(
                int(round(s.x() + (e.x() - s.x()) * v)),
                int(round(s.y() + (e.y() - s.y()) * v)),
                int(round(s.width() + (e.width() - s.width()) * v)),
                int(round(s.height() + (e.height() - s.height()) * v))))
        except Exception:
            pass

    def _max_finish(self, to_max):
        self._max_animating = False
        self._max_toggling = True
        try:
            if to_max:
                self._flat_corners = True
                self.btn_max.setText("❐")
                self.showMaximized()
            else:
                self._flat_corners = False
                self.btn_max.setText("▢")
                self.showNormal()
                r = getattr(self, "_normal_rect", None)
                if r is not None:
                    self.setGeometry(r)
        finally:
            self._max_toggling = False
        self.update()
        QTimer.singleShot(80, self._ensure_glass)

    def _edges_at(self, global_pos):
        if self.isMaximized():
            return Qt.Edges()
        local = self.mapFromGlobal(global_pos)
        b = 7
        x, y, w, h = local.x(), local.y(), self.width(), self.height()
        edges = Qt.Edges()
        if x <= b:
            edges |= Qt.LeftEdge
        elif x >= w - b:
            edges |= Qt.RightEdge
        if y <= b:
            edges |= Qt.TopEdge
        elif y >= h - b:
            edges |= Qt.BottomEdge
        return edges

    @staticmethod
    def _cursor_for_edges(edges):
        if edges in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            return Qt.SizeFDiagCursor
        if edges in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            return Qt.SizeBDiagCursor
        if edges in (Qt.LeftEdge, Qt.RightEdge):
            return Qt.SizeHorCursor
        if edges in (Qt.TopEdge, Qt.BottomEdge):
            return Qt.SizeVerCursor
        return Qt.ArrowCursor

    def eventFilter(self, obj, ev):
        try:
            if ev.type() in (QEvent.MouseMove, QEvent.MouseButtonPress):
                if isinstance(obj, QWidget) and (obj is self or self.isAncestorOf(obj)):
                    gp = ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else QCursor.pos()
                    edges = self._edges_at(gp)
                    if ev.type() == QEvent.MouseMove:
                        try:
                            lp = self.mapFromGlobal(gp)
                            if 0 <= lp.x() <= self.width() and 0 <= lp.y() <= self.height():
                                self._pointer = (lp.x(), lp.y())
                        except Exception:
                            pass
                        if edges and not (ev.buttons() & Qt.LeftButton):
                            self.setCursor(self._cursor_for_edges(edges))
                        elif not self.underMouse() or not edges:
                            if QApplication.overrideCursor() is None:
                                self.unsetCursor()
                    elif ev.type() == QEvent.MouseButtonPress and edges and ev.button() == Qt.LeftButton:
                        wh = self.windowHandle()
                        if wh is not None:
                            wh.startSystemResize(edges)
                            return True
        except Exception:
            pass
        return super().eventFilter(obj, ev)

    def leaveEvent(self, e):
        self.unsetCursor()
        self._pointer = None
        super().leaveEvent(e)

    # ------------------------------------------------------------ 账号
    def load_accounts(self):
        self.accounts = core.load_accounts()
        names = [a["name"] for a in self.accounts]
        if names:
            # 每个账号单独一行，备注名在最前，一眼能认出哪个是自己的号
            self.acc_names.setText("\n".join(names))
            self.acc_names.setStyleSheet("color: %s;" % self.theme["text_strong"])
            self.acc_caption.setText("当前账号 · %d 个" % len(names))
        else:
            self.acc_names.setText("（没有账号配置，需要先抓包）")
            self.acc_names.setStyleSheet("color: %s;" % self.theme["warn"])
            self.acc_caption.setText("当前账号")
        self.append_log("检测到 %d 个账号配置" % len(names))
        self._sync_account_dialogs()

    def _sync_account_dialogs(self):
        """改名/删号后，把开着的商店/奖励窗的账号下拉也刷新（保留当前选中的 openid）。"""
        try:
            for w in QApplication.topLevelWidgets():
                if isinstance(w, (ShopDialog, RewardsDialog)) and w.isVisible():
                    w.reload_accounts()
        except Exception:
            pass

    def open_rename(self):
        if self.busy:
            self.append_log("⚠ 任务正在执行，等它跑完再改账号")
            return
        if not self.accounts:
            self.append_log("没有账号可改名")
            return
        self._exec_dialog(RenameDialog(self))

    def open_delete(self):
        if self.busy:
            self.append_log("⚠ 任务正在执行，等它跑完再删账号")
            return
        if not self.accounts:
            self.append_log("没有账号可删除")
            return
        self._exec_dialog(DeleteDialog(self))

    # ------------------------------------------------------------ 运行任务
    def _guard_cookies_thread(self):
        try:
            st = core.check_cookies()
        except Exception:
            st = None
        if not st:
            return
        bad = st.get("invalid") or []
        if bad:
            self.bus.log.emit("⚠ 发现 %d 个账号 Cookie 已失效：" % len(bad))
            for a in bad:
                self.bus.log.emit("  • %s：%s" % (a.get("label") or a.get("file"), a.get("msg") or ""))

    def _run_one(self, script, label):
        path = os.path.join(core.TOOLS, script)
        if not os.path.exists(path):
            self.bus.log.emit("  [错误] 找不到脚本：%s" % path)
            return 1
        files = core.account_files()
        if not files:
            self.bus.log.emit("  [错误] 没有账号配置，请先抓包")
            return 1
        last = 0
        for f in files:
            self.bus.log.emit("→ %s  %s" % (script, os.path.basename(f)))
            try:
                proc = core.popen_tool([path, f])
                self._cur_proc = proc
                if proc.stdout is not None:
                    for line in proc.stdout:
                        self.bus.log.emit("  " + line.rstrip())
                proc.wait()
                if proc.returncode != 0:
                    last = proc.returncode
                    self.bus.log.emit("  [exit=%s]" % proc.returncode)
                elif script == "aq_refresh_shop.py":
                    # ★ 刷新商店成功后商品缓存必须失效：否则「商店商品」窗口还拿「今天刷新过」的旧缓存
                    #   显示刷新前的物品（新刷出的东西不显示）
                    core.invalidate_shop_cache()
            except Exception as e:
                last = 1
                self.bus.log.emit("  [异常] %r" % (e,))
            finally:
                self._cur_proc = None
        return last

    def run_all(self):
        if self.busy:
            return
        if not core.account_files():
            self.append_log("⚠ 没有账号配置，请先抓包绑定")
            self._ui_status("没有账号配置")
            if self._sched_auto:
                self._sched_auto = False
                QTimer.singleShot(120, lambda: self._run_when_idle(
                    lambda: self._sched_done("没有账号配置，本次未执行")))
            return
        picked = set(core.run_steps_setting())
        steps = [(lbl, sc) for lbl, sc in core.TASKS if lbl in picked]
        if not steps:
            self.append_log("⚠ 设置里一个步骤都没勾 → 本次不执行")
            self._ui_status("没有要执行的步骤")
            if self._sched_auto:
                self._sched_auto = False
                QTimer.singleShot(120, lambda: self._run_when_idle(
                    lambda: self._sched_done("设置里一个步骤都没勾，本次未执行")))
            return
        self._notify_done = bool(core.load_settings().get("notify_when_done", False))
        self._pending_steps = steps
        self.bus.log.emit("\n" + "═" * 64)
        self.bus.log.emit("⏳ 执行前检查 Cookie 有效性…")
        self.bus.status.emit("正在检查 Cookie 有效性…")
        self.bus.busy.emit(True)
        threading.Thread(target=self._precheck_worker, daemon=True).start()

    def _precheck_worker(self):
        """一键全自动前的 Cookie 检查（旧 Tk 版：失效就弹窗问要不要重新绑定，选是则本次不跑）。"""
        try:
            st = core.check_cookies()
        except Exception:
            st = None
        try:
            self.bus.precheck.emit(st)
        except Exception:
            pass

    def _ui_precheck(self, st):
        if QApplication.activeModalWidget() is not None:
            # 预检期间用户开了商店/设置窗：等它关掉再决定（别把确认框套在别的模态窗上）
            self._run_when_idle(lambda: self._ui_precheck(st))
            return
        steps = getattr(self, "_pending_steps", None) or []
        self._pending_steps = None
        try:
            bad = (st or {}).get("invalid") or []
            if bad:
                self.bus.log.emit("⚠ 发现 %d 个账号 Cookie 已失效：" % len(bad))
                for a in bad:
                    self.bus.log.emit("  • %s：%s" % (a.get("label") or a.get("file"), a.get("msg") or ""))
                if self._ask_rebind(bad, (st or {}).get("total") or 0):
                    self.bus.log.emit("▶ 跳过教程，直接开始抓包换新 Cookie...")
                    self._pending_steps = None
                    self._notify_done = False      # 没跑，别弹「一键全自动完成」
                    self.bus.busy.emit(False)
                    self._start_login_capture()
                    return
                self.bus.log.emit("ℹ 已跳过绑定，继续跑（失效账号会失败）")
        except Exception as e:
            # 提醒界面本身出错不能把 busy 卡死：记一笔继续跑
            self.bus.log.emit("⚠ Cookie 失效提醒异常：%r（继续执行）" % (e,))
        if not steps:
            self._notify_done = False
            self.bus.busy.emit(False)
            return
        self.bus.log.emit("▶ 开始一键全自动（%s）" % " / ".join(l for l, _ in steps))
        self.bus.status.emit("正在执行全自动流程…")
        # busy 已经是 True（precheck 阶段就置上了），直接开跑
        threading.Thread(target=self._run_all_worker, args=(steps,), daemon=True).start()

    def _ask_rebind(self, bad, total):
        """弹「账号已失效，要重新绑定吗？」：返回 True=现在去抓包，False=继续跑。"""
        lines = ["  • %s：%s" % (a.get("label") or a.get("file"), a.get("msg") or "") for a in bad]
        txt = "以下账号的 Cookie 已失效，今天没法签到 / 刷新商店：\n\n%s\n\n" % "\n".join(lines)
        if total and len(bad) >= total:
            txt += "⚠ 全部账号都失效了。\n\n"
        txt += ("点「去重新绑定」→ 现在抓包换新 Cookie（本次不执行）\n"
                "点「先不绑定」→ 先跑其他还有效的账号\n\n"
                "💡 如果这个号你已经不用了（换号后留下的旧记录），别反复重新绑定，\n"
                "   点「先不绑定」，然后在主界面点「🗑 删除」把它清掉即可。")
        return ask_confirm(self, "账号已失效，要重新绑定吗？", txt,
                           ok_text="去重新绑定", cancel_text="先不绑定")

    def _ui_cookie_state(self, st):
        """启动 Cookie 检查结果（后台线程查完回来）：有失效就提醒是否重新绑定。"""
        bad = (st or {}).get("invalid") or []
        if not bad:
            return
        total = (st or {}).get("total") or 0

        def ask(attempt=0):
            if self.busy or QApplication.activeModalWidget() is not None:
                if attempt < 200:
                    QTimer.singleShot(1500, lambda: ask(attempt + 1))
                return
            self.bus.log.emit("⚠ 发现 %d 个账号 Cookie 已失效" % len(bad))
            try:
                go = self._ask_rebind(bad, total)
            except Exception as e:
                self.bus.log.emit("⚠ 重新绑定提醒异常：%r" % (e,))
                return
            if go:
                self.bus.log.emit("▶ 跳过教程，直接开始抓包换新 Cookie...")
                self._start_login_capture()
            else:
                self.bus.log.emit("ℹ 已跳过重新绑定（失效账号跑任务时会失败）")
        self._run_when_idle(ask)

    def _run_all_worker(self, steps):
        ok = True
        try:
            for label, script in steps:
                self.bus.status.emit("正在执行：%s…" % label)
                code = self._run_one(script, label)
                if code != 0:
                    ok = False
            if core.mark_full_done(ok):
                self.bus.log.emit("  📝 已记入今日运行记录（开机/计划任务不会重复跑全套）")
            if any(sc == "aq_refresh_shop.py" for _, sc in steps):
                keys = core.check_shop_keys()
                if keys:
                    self.bus.keys.emit(keys)
            self.bus.log.emit("✔ 全自动流程结束：%s" % ("全部成功" if ok else "有步骤异常，请查看日志"))
            self.bus.status.emit("全自动完成" if ok else "部分步骤有异常，请查看日志")
        except Exception as e:
            self.bus.log.emit("  [异常] %r" % (e,))
            self.bus.status.emit("执行异常")
        finally:
            self.bus.busy.emit(False)

    def run_sched(self):
        """--schedrun（计划任务「弹窗跑」）：开窗跑一遍，跑完弹结果并关窗。

        ★ 与旧 Tk 版 / --bootrun 同一口径：走 aq_boot_auto.py 判定 full/lite
          （今天没跑过 → 全套签到+商店+任务+活跃度；今天跑过 → 轻量任务+活跃度），
          不读设置里的 run_steps。
        """
        if self.busy:
            # 窗口刚开时用户可能已经手动点了任务：等它跑完再跑定时这一遍
            QTimer.singleShot(1500, self.run_sched)
            return
        self._sched_auto = True
        self._sched_msg = ""
        self.bus.log.emit("\n" + "═" * 64)
        self.bus.log.emit("⏰ 定时自动跑到点（弹窗跑）")
        self.bus.status.emit("⏰ 定时自动跑执行中…")
        self.bus.busy.emit(True)
        threading.Thread(target=self._sched_worker, daemon=True).start()

    def _sched_worker(self):
        ok, msg = False, "定时跑没有返回结果"
        try:
            tool = os.path.join(core.TOOLS, "aq_boot_auto.py")
            if not os.path.exists(tool):
                msg = "找不到 aq_boot_auto.py，本次没跑。"
            else:
                info = None
                try:
                    proc = core.popen_tool([tool, "--json", "--no-popup"])
                    self._cur_proc = proc
                    if proc.stdout is not None:
                        for line in proc.stdout:
                            text = line.rstrip()
                            self.bus.log.emit("  " + text)
                            t = text.strip()
                            if t.startswith("{"):
                                try:
                                    j = json.loads(t)
                                except Exception:
                                    j = None
                                if isinstance(j, dict):
                                    info = j
                    proc.wait()
                finally:
                    self._cur_proc = None
                if not info:
                    msg = "定时跑判定失败，详情看日志。"
                else:
                    mode = info.get("mode")
                    ok = bool(info.get("ok"))
                    mtxt = ("全套（签到+商店+任务+活跃度）" if mode == "full"
                            else "轻量（任务+活跃度）")
                    parts = ["模式：%s" % mtxt]
                    if info.get("reason"):
                        parts.append("原因：%s" % info["reason"])
                    bad = info.get("cookie_invalid") or []
                    if bad:
                        parts.append("⚠ Cookie 失效：%s" % "、".join(str(x) for x in bad))
                    tail = str(info.get("tail") or "").strip()
                    if tail:
                        parts.append("最后输出：\n" + tail)
                    msg = "\n".join(parts)
                    self.bus.log.emit("⏰ 定时跑结果：%s" % ("成功" if ok else "失败"))
        except Exception as e:
            self.bus.log.emit("  [异常] %r" % (e,))
            msg = "定时跑异常：%r" % (e,)
        finally:
            self._sched_msg = msg
            self.bus.status.emit("定时自动跑完成" if ok else "定时自动跑失败，请看日志")
            self.bus.busy.emit(False)

    def run_step(self, script, label):
        if self.busy:
            return
        if not core.account_files():
            self.append_log("⚠ 没有账号配置，请先抓包绑定")
            return
        self.bus.log.emit("\n" + "═" * 64)
        self.bus.log.emit("▶ 开始：%s" % label)
        self.bus.status.emit("正在执行：%s…" % label)
        self.bus.busy.emit(True)
        threading.Thread(target=self._single_worker, args=(script, label), daemon=True).start()

    def _single_worker(self, script, label):
        try:
            code = self._run_one(script, label)
            if script == "aq_refresh_shop.py":
                keys = core.check_shop_keys()
                if keys:
                    self.bus.keys.emit(keys)
            self.bus.log.emit("✔ %s 完成（exit=%s）" % (label, code))
            self.bus.status.emit("%s 完成（exit=%s）" % (label, code))
        except Exception as e:
            self.bus.log.emit("  [异常] %r" % (e,))
            self.bus.status.emit("%s 异常" % label)
        finally:
            self.bus.busy.emit(False)

    # ------------------------------------------------------------ 日志/目录
    def copy_log(self):
        QApplication.clipboard().setText(self.log_view.toPlainText())
        self._ui_status("日志已复制到剪贴板")

    def clear_log(self):
        self.log_view.clear()
        self._ui_status("日志已清空")

    @staticmethod
    def _open_dir(path):
        try:
            os.makedirs(path, exist_ok=True)
            os.startfile(path)  # noqa: S606 - Windows 打开资源管理器
        except Exception:
            pass

    def open_logs(self):
        self._open_dir(core.LOG_DIR)

    def open_configs(self):
        self._open_dir(core.CONFIG_DIR)

    def clean_logs_now(self):
        n = core.clean_old_logs(force=True, quiet=True)
        self.append_log("🧹 已清理 %d 个过期日志" % n)
        self._ui_status("已清理 %d 个过期日志" % n)

    def open_settings(self):
        dlg = SettingsDialog(self)
        self._exec_dialog(dlg)

    # ------------------------------------------------------------ 版本与更新
    def check_update(self, manual=False):
        if self._checking_update:
            if manual:
                self.append_log("⏳ 已经在检查更新了，请稍等结果…")
            return
        if not manual and (self.busy or QApplication.activeModalWidget() is not None):
            # 自动检查：正在跑任务 / 有弹窗开着 → 过会儿再查（别盖状态行，也别在任务里弹更新窗）
            QTimer.singleShot(3000, lambda: self.check_update(False))
            return
        url = core.update_url()
        if not url:
            if manual:
                self._run_when_idle(lambda: GlassMessage(
                    self, "检查更新",
                    "还没填更新地址。\n\n⚙ 设置 →「版本与更新」→ 更新地址，"
                    "填 version.json 的网址。").exec())
            return
        self._checking_update = True
        if manual:
            self.append_log("🔍 正在检查新版本…")
        self._ui_status("正在检查更新…")

        def worker():
            info, err = core.fetch_update_info(url)
            self.bus.update.emit(info, err, manual)

        threading.Thread(target=worker, daemon=True).start()

    def _ui_update_result(self, info, err, manual):
        self._checking_update = False
        core.save_settings({"update_last_check": time.strftime("%Y-%m-%d %H:%M:%S")})
        if err is not None or not info:
            if manual:
                self.append_log("❌ 检查更新失败：%r" % (err,))
                self._ui_status("检查更新失败")
                self._run_when_idle(lambda: GlassMessage(
                    self, "检查更新",
                    "检查失败：%r\n\n常见原因：没联网 / 地址填错 / 文件不是合法 JSON" % (err,)).exec())
            else:
                self._reset_update_status()
            return
        remote = str(info.get("version") or "")
        rv, lv = core.ver_tuple(remote), core.ver_tuple(core.APP_VERSION)
        if not rv or rv <= lv:
            if manual:
                self.append_log("✅ 已是最新版本 v%s" % core.APP_VERSION)
                self._ui_status("已是最新版本 v%s" % core.APP_VERSION)
                self._run_when_idle(lambda: GlassMessage(
                    self, "检查更新", "已经是最新版本（v%s）。" % core.APP_VERSION).exec())
            else:
                self._reset_update_status()
            return
        if not manual:
            skip = str(core.load_settings().get("update_skip_version") or "")
            if skip and core.ver_tuple(skip) >= rv:
                # ★ 修复：跳过这个版本时之前直接 return，状态行永远停在「正在检查更新…」
                self._reset_update_status()
                return
        self.append_log("🎁 发现新版本 v%s（当前 v%s）" % (remote, core.APP_VERSION))
        if not self.busy:
            self._ui_status("发现新版本 v%s" % remote)
        self._run_when_idle(lambda: UpdateDialog(self, info).exec())

    # ------------------------------------------------------------ 启动后台检查
    def start_startup_checks(self):
        st = core.load_settings()
        self.append_log("✓ 液态玻璃渲染层：%s" % ("D3D11 原生后端" if native_available() else "QSS 降级模式"))
        self.append_log("✓ 当前画风：%s · 业务脚本目录：%s" % (self.theme["name"], core.TOOLS))
        if self.preview:
            return
        sched = bool(getattr(self, "_sched_mode", False))
        if not sched and st.get("check_cookie_on_start", True) and core.account_files():
            self.append_log("⏳ 正在检查 Cookie 有效性…")
        threading.Thread(target=self._startup_worker, args=(st, sched), daemon=True).start()
        try:
            # ★ 计划任务弹窗跑（--schedrun）时不自动查更新：跑任务途中别弹更新窗
            if not sched and st.get("update_auto_check", True) and core.update_url():
                QTimer.singleShot(4000, lambda: self.check_update(False))
        except Exception:
            pass

    def _startup_worker(self, st, sched=False):
        try:
            try:
                if (not sched and not getattr(self, "_capturing", False) and not self.busy
                        and core.heal_leftover_proxy()):
                    self.bus.log.emit("🔧 检测到上次抓包遗留的系统代理 127.0.0.1:8080 → 已自动关闭（防断网）")
            except Exception:
                pass
            try:
                # ★ 源码运行绝不自愈开机/后台项：那会把用户安装版的自启命令改指到
                #   python + 源码脚本（实测会），换台机器或删了仓库开机就跑不起来。
                #   health_check 早就有这条守卫，这里以前漏了。
                if st.get("auto_run_on_boot") and getattr(sys, "frozen", False):
                    if not core.has_bootrun_task():
                        ok, msg = core.set_bootrun_task(True)
                        self.bus.log.emit("🔧 检测到「开机后自动跑一遍」已开启但 Run 键缺失 → %s" % ("已自动补建" if ok else "补建失败"))
                        self.bus.refresh_acc.emit()
                    elif not core.bootrun_cmd_tag_ok():
                        # 旧 Run 键没有 --src=boot，完成通知分不清是开机跑还是后台跑 → 重写一次
                        ok, msg = core.set_bootrun_task(True)
                        self.bus.log.emit("🔧 开机跑命令是旧版（通知分不清开机/后台跑）→ %s" % ("已更新" if ok else "更新失败"))
            except Exception:
                pass
            try:
                # 定时跑自愈：任务被删按设置补建；旧静默任务缺 --src=sched 也重建一次
                mode = str(st.get("schedule_mode") or "default").lower()
                if mode != "off" and getattr(sys, "frozen", False):
                    xml = core.sched_query_xml()
                    args = (mode, st.get("schedule_start") or "08:00",
                            st.get("schedule_end") or "23:00",
                            st.get("schedule_interval_min") or 60,
                            bool(st.get("schedule_popup", False)))
                    if xml is None:
                        ok, msg = core.sched_apply(*args)
                        self.bus.log.emit("🔧 定时跑自愈：%s" % msg)
                    elif ("--bootrun" in xml and "--src=sched" not in xml
                          and not bool(st.get("schedule_popup", False))):
                        ok, msg = core.sched_apply(*args)
                        self.bus.log.emit("🔧 定时跑旧任务补上「后台跑」标记：%s" % msg)
            except Exception:
                pass
            if not sched and st.get("check_cookie_on_start", True) and core.account_files():
                res = core.check_cookies()
                bad = (res or {}).get("invalid") or []
                total = (res or {}).get("total")
                if res is None:
                    self.bus.log.emit("ℹ Cookie 检查没有返回结果，稍后执行任务时会再查")
                elif bad:
                    self.bus.log.emit("⚠ 发现 %d 个账号 Cookie 已失效：" % len(bad))
                    for a in bad:
                        self.bus.log.emit("  • %s：%s" % (a.get("label") or a.get("file"), a.get("msg") or ""))
                    self.bus.status.emit("⚠ %d 个账号 Cookie 失效" % len(bad))
                    if not sched:
                        self.bus.cookie_state.emit(res)
                elif total is not None:
                    self.bus.log.emit("✓ Cookie 检查通过（%s 个账号有效）" % total)
            if st.get("log_clean_enabled", True):
                n = core.clean_old_logs(quiet=True)
                if n:
                    self.bus.log.emit("🧹 已自动清理 %d 个过期日志" % n)
        except Exception as e:
            self.bus.log.emit("ℹ 启动检查异常：%r" % (e,))


# ====================================================================== 玻璃对话框基类
class GlassDialog(QDialog):
    def __init__(self, parent, title, width=520):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self._parent_win = parent
        # ★ 嵌套弹窗的 parent 可能本身是 GlassDialog（只有 _theme，没有 theme 属性）
        self._theme = getattr(parent, "theme", None) or getattr(parent, "_theme", None) or theme.get(theme.DEFAULT_ID)
        self._glass = None
        self._glass_ok = False
        # ★ 和主窗口一致的 20px 圆角（之前误设为 True → 弹窗画成直角，跟玻璃风不搭）
        self._flat_corners = False
        self.setFixedWidth(width)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(22, 16, 22, 20)
        self.outer.setSpacing(12)
        self.bar = DragBar(self)
        self.bar.setFixedHeight(34)
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(2, 0, 0, 0)
        bl.setSpacing(8)
        lab = QLabel(title)
        lab.setStyleSheet("font-size: 16px; font-weight: 700;")
        lab.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bl.addWidget(lab)
        bl.addStretch(1)
        xb = GlassButton("✕")
        xb.setObjectName("winClose")
        xb.setFixedSize(34, 28)
        xb.setCursor(Qt.PointingHandCursor)
        xb.setFocusPolicy(Qt.NoFocus)
        xb.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 9px; color: %s; font-size: 13px; }"
            "QPushButton:hover { background: #e81123; color: #ffffff; }" % self._theme["muted"])
        xb.clicked.connect(self.reject)
        bl.addWidget(xb)
        self.outer.addWidget(self.bar)
        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        self.outer.addLayout(self.body)
        self.footer = QHBoxLayout()
        self.footer.setSpacing(10)
        self.outer.addSpacing(2)
        self.outer.addLayout(self.footer)
        self.setStyleSheet(build_qss(self._theme))
        # 子对象定时器：弹窗关掉 deleteLater 后不会再来回调已删除的 C++ 对象
        self._attach_timer = QTimer(self)
        self._attach_timer.setSingleShot(True)
        self._attach_timer.timeout.connect(self._attach_glass)
        # 跟着鼠标走的光源 + 流动光团：以前只有主窗口有，弹窗一律是死背景
        self._anim_phase = 0.0
        self._pointer = None
        self._flow = QTimer(self)
        self._flow.timeout.connect(self._flow_tick)
        self._motion = _WindowMotion(self)
        self._closing = False
        self._pending_result = 0

    def paintEvent(self, _e):
        paint_backdrop(self, self._theme, dim_overlay=True,
                       phase=self._anim_phase, pointer=self._pointer)

    def _flow_tick(self):
        try:
            if not self.isVisible() or self._closing:
                return
            self._anim_phase += 0.045
            self.update()
        except Exception:
            pass

    def eventFilter(self, obj, ev):
        # 弹窗里的控件会吃掉鼠标事件，所以和主窗口一样挂在应用上取全局坐标
        try:
            if ev.type() == QEvent.MouseMove and self.isVisible() and not self._closing:
                gp = ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else QCursor.pos()
                lp = self.mapFromGlobal(gp)
                if 0 <= lp.x() <= self.width() and 0 <= lp.y() <= self.height():
                    self._pointer = (lp.x(), lp.y())
                    self.update()
                elif self._pointer is not None:
                    self._pointer = None
                    self.update()
        except Exception:
            pass
        return super().eventFilter(obj, ev)

    def changeEvent(self, e):
        if e.type() == QEvent.ActivationChange:
            _apply_topmost(self)
        super().changeEvent(e)

    def card(self):
        f = QFrame()
        f.setObjectName("glassCard")
        return f

    def _glass_rules(self):
        if Glass is None:
            return []
        # ★ 按钮不交给 liquidglass：它的 button 材质会把原按钮隐藏（hide），hover 只有 1.2% 缩放，
        #   几乎看不出；改由 Qt 自己画（QSS 渐变 + :hover/:pressed），响应在按钮上立刻可见。
        #   液态玻璃只负责卡片/条（panel，原控件保留，只叠折射边缘）。
        return [
            Glass(lambda w: isinstance(w, QFrame) and w.objectName() == "glassCard", "panel", radius=22),
            Glass(lambda w: isinstance(w, QFrame) and w.objectName() == "glassBar", "panel", radius=18),
        ]

    def _attach_glass(self):
        if lg_attach is None or not self.isVisible():
            return
        if self._glass is not None:
            return      # 已经挂过（防重复 attach：连续两次 close/create 会把窗口合成搞坏）
        try:
            self._glass = lg_attach(self, rules=self._glass_rules(),
                                    params=dict(theme.DEFAULT_GLASS_PARAMS), popups=False)
        except Exception:
            self._glass = None

    def _cleanup_glass(self):
        try:
            if self._glass is not None:
                self._glass.close()
        except Exception:
            pass
        self._glass = None

    def done(self, result):
        if self._closing:
            self._cleanup_glass()
            super().done(result)
            return
        # 退场动画：先摘掉玻璃叠层（否则它跟不上位移会拖影），淡出下沉完再真正关
        self._closing = True
        self._pending_result = int(result)
        self._cleanup_glass()
        self._flow.stop()
        self._pointer = None
        try:
            QApplication.instance().removeEventFilter(self)
        except Exception:
            pass
        self._motion.exit(lambda: self.done(self._pending_result))

    def closeEvent(self, e):
        if not self._closing:
            # 点系统关闭/Alt+F4 也走同一条退场动画，别硬切
            e.ignore()
            self.reject()
            return
        self._cleanup_glass()
        self._flow.stop()
        try:
            QApplication.instance().removeEventFilter(self)
        except Exception:
            pass
        e.accept()

    def showEvent(self, e):
        super().showEvent(e)
        _install_hover_wake_tree(self)
        _apply_topmost(self)
        self.adjustSize()
        parent = self._parent_win
        x = y = None
        if parent is not None:
            pg = parent.frameGeometry()
            x = pg.center().x() - self.width() // 2
            y = pg.center().y() - self.height() // 2
        if x is not None:
            # 夹在可用屏幕范围内：主窗口靠边/小屏/多显示器时，弹窗别飘出屏幕外
            try:
                scr = self.screen() or QApplication.primaryScreen()
                if scr is not None:
                    ar = scr.availableGeometry()
                    x = max(ar.left(), min(x, ar.right() - self.width() + 1))
                    y = max(ar.top(), min(y, ar.bottom() - self.height() + 1))
            except Exception:
                pass
            self.move(x, y)
        # 进场：淡入 + 从下方 16px 滑到位，落定后才挂玻璃
        self._closing = False
        self._pointer = None
        try:
            QApplication.instance().installEventFilter(self)
        except Exception:
            pass
        self._motion.enter(x, y, on_done=self._after_intro)

    def _after_intro(self):
        # 落定之后才挂玻璃、才开流动重绘，进场那 170ms 只做淡入+位移一件事
        self._attach_glass()
        if not self._closing:
            self._flow.start(40)


class GlassMessage(GlassDialog):
    def __init__(self, parent, title, text):
        super().__init__(parent, title, width=460)
        card = self.card()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 18, 20, 18)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setStyleSheet("font-size: 13px; line-height: 150%;")
        cl.addWidget(lab)
        self.body.addWidget(card)
        self.footer.addStretch(1)
        ok = _btn("知道了", "primaryBtn")
        ok.setMinimumWidth(120)
        ok.clicked.connect(self.accept)
        self.footer.addWidget(ok)


# ====================================================================== 设置
class _LegacySettingsDialog(GlassDialog):
    """早期阶段 1 的简化设置窗（保留作参考，已由下方完整版 SettingsDialog 覆盖）。"""
    def __init__(self, parent):
        super().__init__(parent, "⚙  设置", width=600)
        st = core.load_settings()
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 18)
        cv.setSpacing(10)

        def sec(text):
            l = QLabel(text)
            l.setObjectName("sectionLabel")
            cv.addWidget(l)

        def div():
            d = QFrame()
            d.setObjectName("divider")
            cv.addWidget(d)

        sec("一键全自动要跑哪些步骤")
        grid = QGridLayout()
        grid.setHorizontalSpacing(26)
        grid.setVerticalSpacing(8)
        chosen = set(core.run_steps_setting())
        self.step_checks = {}
        for i, (label, _sc) in enumerate(core.TASKS):
            cb = QCheckBox(label)
            cb.setChecked(label in chosen)
            self.step_checks[label] = cb
            grid.addWidget(cb, i // 2, i % 2)
        cv.addLayout(grid)
        div()
        sec("启动与提醒")
        self.chk_cookie = QCheckBox("启动时检查 Cookie 有效性")
        self.chk_cookie.setChecked(bool(st.get("check_cookie_on_start", True)))
        self.chk_notify = QCheckBox("一键全自动完成后弹窗提示")
        self.chk_notify.setChecked(bool(st.get("notify_when_done", False)))
        self.chk_splash = QCheckBox("启动时显示加载画面")
        self.chk_splash.setChecked(bool(st.get("splash_enabled", True)))
        for cb in (self.chk_cookie, self.chk_notify, self.chk_splash):
            cv.addWidget(cb)
        div()
        sec("日志清理")
        self.chk_clean = QCheckBox("自动清理过期日志")
        self.chk_clean.setChecked(bool(st.get("log_clean_enabled", True)))
        cv.addWidget(self.chk_clean)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(QLabel("保留最近"))
        self.sp_keep = QSpinBox()
        self.sp_keep.setRange(1, 3650)
        self.sp_keep.setValue(core._norm_days(st.get("log_keep_days"), 30))
        self.sp_keep.setSuffix(" 天")
        r.addWidget(self.sp_keep)
        r.addSpacing(14)
        r.addWidget(QLabel("每"))
        self.sp_every = QSpinBox()
        self.sp_every.setRange(1, 3650)
        self.sp_every.setValue(core._norm_days(st.get("log_clean_every_days"), 30))
        self.sp_every.setSuffix(" 天清一次")
        r.addWidget(self.sp_every)
        r.addStretch(1)
        cv.addLayout(r)
        self.body.addWidget(card)

        self.footer.addStretch(1)
        cancel = _btn("取消", "ghostBtn")
        save = _btn("保存设置", "primaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._save)
        self.footer.addWidget(cancel)
        self.footer.addWidget(save)

    def _save(self):
        steps = [lbl for lbl, cb in self.step_checks.items() if cb.isChecked()]
        if not steps:
            GlassMessage(self, "⚠ 提示", "「一键全自动」至少要勾选一个步骤。").exec()
            return
        core.save_settings({
            "run_steps": steps,
            "check_cookie_on_start": bool(self.chk_cookie.isChecked()),
            "notify_when_done": bool(self.chk_notify.isChecked()),
            "splash_enabled": bool(self.chk_splash.isChecked()),
            "log_clean_enabled": bool(self.chk_clean.isChecked()),
            "log_keep_days": int(self.sp_keep.value()),
            "log_clean_every_days": int(self.sp_every.value()),
        })
        parent = self._parent_win
        parent.append_log("⚙ 设置已保存（一键步骤：%s）" % " / ".join(steps))
        parent._ui_status("设置已保存")
        try:
            parent.refresh_boot_switches()
        except Exception:
            pass
        self.accept()


# ====================================================================== 完整设置（对齐旧 Tk 版 8 张卡）
class SettingsDialog(GlassDialog):
    test_result = Signal(str)      # 测试按钮的后台线程 → 界面线程回显结果
    test_win_banner = Signal(str, str)   # 后台线程 → 界面线程弹自绘右下角通知（QWidget 只能在 GUI 线程建）

    def __init__(self, parent):
        super().__init__(parent, "⚙  设置", width=1000)
        st = core.load_settings()
        self.test_result.connect(self._tip_test_msg)
        self.test_win_banner.connect(lambda t, b: show_win_toast(t, b))

        cols = QHBoxLayout()
        cols.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(10)
        right = QVBoxLayout()
        right.setSpacing(10)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)

        def card(col, title, hint_text=""):
            f = QFrame()
            f.setObjectName("glassCard")
            box = QVBoxLayout(f)
            box.setContentsMargins(16, 12, 16, 14)
            box.setSpacing(7)
            hd = QHBoxLayout()
            hd.setSpacing(8)
            bar = QFrame()
            bar.setFixedSize(3, 15)
            bar.setStyleSheet("background: %s; border-radius: 1px;" % self._theme["accent"])
            hd.addWidget(bar)
            lab = QLabel(title)
            lab.setStyleSheet("font-size: 14px; font-weight: 700;")
            hd.addWidget(lab)
            if hint_text:
                h = QLabel(hint_text)
                h.setObjectName("mutedLabel")
                hd.addWidget(h)
            hd.addStretch(1)
            box.addLayout(hd)
            col.addWidget(f)
            return box

        def hint(text):
            l = QLabel(text)
            l.setObjectName("mutedLabel")
            l.setWordWrap(True)
            return l

        # ★ 卡片内容变多后会超过小屏高度：整块放进透明滚动区，showEvent 里按屏幕可用高度封顶
        self._scroll_host = QWidget()
        self._scroll_host.setObjectName("settingsScrollHost")
        self._scroll_host.setStyleSheet("QWidget#settingsScrollHost { background: transparent; }")
        self._scroll_lay = QVBoxLayout(self._scroll_host)
        self._scroll_lay.setContentsMargins(0, 0, 0, 0)
        self._scroll_lay.setSpacing(0)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        self._scroll.viewport().setStyleSheet("background: transparent;")
        self._scroll.viewport().setAutoFillBackground(False)
        self._scroll.setWidget(self._scroll_host)
        self.body.addWidget(self._scroll, 1)

        # 1) 开机与启动
        b1 = card(left, "开机与启动")
        self.chk_autorun = QCheckBox("开机后自动跑一遍（后台静默，不弹窗口）")
        self.chk_autorun.setChecked(core.has_bootrun_task())
        self.chk_autostart = QCheckBox("开机自启动本程序（只打开窗口，不跑任务）")
        self.chk_autostart.setChecked(core.is_autostart_on())
        self.chk_cookie = QCheckBox("启动时检查 Cookie，失效就提醒我")
        self.chk_cookie.setChecked(bool(st.get("check_cookie_on_start", True)))
        for w in (self.chk_autorun, self.chk_autostart, self.chk_cookie):
            b1.addWidget(w)
        b1.addWidget(hint("（不管这里勾没勾，真正点「一键全自动」之前都会再查一次）"))

        # 2) 定时自动跑
        b2 = card(left, "⏰ 定时自动跑", "走 Windows 计划任务，关掉程序也会到点跑")
        rrow = QHBoxLayout()
        rrow.setSpacing(10)
        self.r_sched_default = QRadioButton("默认节奏（12:30 / 16:30 / 20:30）")
        self.r_sched_custom = QRadioButton("自定义")
        self.r_sched_off = QRadioButton("关闭定时跑")
        self.sched_group = QButtonGroup(self)
        for r in (self.r_sched_default, self.r_sched_custom, self.r_sched_off):
            self.sched_group.addButton(r)
            rrow.addWidget(r)
        rrow.addStretch(1)
        b2.addLayout(rrow)
        sched_mode = str(st.get("schedule_mode") or "default").lower()
        (self.r_sched_off if sched_mode == "off" else
         self.r_sched_custom if sched_mode == "custom" else self.r_sched_default).setChecked(True)

        irow = QHBoxLayout()
        irow.setSpacing(6)
        irow.addWidget(QLabel("每隔"))
        self.sp_sched_min = QSpinBox()
        self.sp_sched_min.setRange(5, 1440)
        self.sp_sched_min.setValue(core.norm_minutes(st.get("schedule_interval_min"), 60))
        self.sp_sched_min.setSuffix(" 分钟/次")
        self.sp_sched_min.setFixedWidth(122)
        irow.addWidget(self.sp_sched_min)
        for txt, val in (("30分", 30), ("1小时", 60), ("2小时", 120), ("4小时", 240)):
            qb = _btn(txt, "smallBtn")
            qb.clicked.connect(lambda _c=False, v=val: self.sp_sched_min.setValue(v))
            irow.addWidget(qb)
        irow.addStretch(1)
        b2.addLayout(irow)

        trow = QHBoxLayout()
        trow.setSpacing(7)
        trow.addWidget(QLabel("只在"))
        self.ed_sched_start = QLineEdit(core.norm_hhmm(st.get("schedule_start"), "08:00"))
        self.ed_sched_end = QLineEdit(core.norm_hhmm(st.get("schedule_end"), "23:00"))
        for e in (self.ed_sched_start, self.ed_sched_end):
            e.setFixedWidth(66)
            e.setAlignment(Qt.AlignCenter)
            e.setMaxLength(5)
        trow.addWidget(self.ed_sched_start)
        trow.addWidget(QLabel("到"))
        trow.addWidget(self.ed_sched_end)
        trow.addWidget(QLabel("之间跑"))
        trow.addStretch(1)
        b2.addLayout(trow)
        b2.addWidget(hint("（结束要晚于开始；间隔 5~1440 分钟）"))

        prow = QHBoxLayout()
        prow.setSpacing(16)
        self.r_sched_silent = QRadioButton("静默跑（后台无窗口）")
        self.r_sched_popup = QRadioButton("弹窗跑（到点开窗）")
        self.popup_group = QButtonGroup(self)
        self.popup_group.addButton(self.r_sched_silent)
        self.popup_group.addButton(self.r_sched_popup)
        prow.addWidget(self.r_sched_silent)
        prow.addWidget(self.r_sched_popup)
        prow.addStretch(1)
        (self.r_sched_popup if st.get("schedule_popup", False) else self.r_sched_silent).setChecked(True)
        b2.addLayout(prow)
        b2.addWidget(hint("弹窗跑：跑完点掉结果自动关窗；程序已开着时不会重复开窗"))
        try:
            _st_txt = core.sched_status_text()
        except Exception:
            _st_txt = "读取失败"
        b2.addWidget(hint("现状：%s　·　跑的内容与开机跑一致：今天没跑过→全套，跑过→轻量（任务+活跃度）；"
                          "弹窗跑时程序已开着就不会重复开窗" % _st_txt))

        # 3) 全自动跑哪几步
        b3 = card(left, "「一键全自动」要跑哪些", "取消勾选就跳过；只影响手动点的这次")
        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        chosen = set(core.run_steps_setting())
        self.step_checks = {}
        for i, (label, _sc) in enumerate(core.TASKS):
            cb = QCheckBox(label)
            cb.setChecked(label in chosen)
            self.step_checks[label] = cb
            grid.addWidget(cb, i // 2, i % 2)
        b3.addLayout(grid)

        # 4) 跑完之后
        b4 = card(left, "跑完之后")
        self.chk_notify = QCheckBox("弹出结果提示框（关掉就只看日志）")
        self.chk_notify.setChecked(bool(st.get("notify_when_done", False)))
        b4.addWidget(self.chk_notify)

        # ★ 制造台暂时封存（Qt 版还没迁移、旧版入口也已隐藏）：设置窗里不再显示「制造台 / 滚轮灵敏度」卡片

        # 5.5) 提示（4 类）
        b_tip = card(right, "🔔 提示", "可各自开关")
        self.chk_tip_shop = QCheckBox("每日商店手动刷新出钥匙，在商店窗口里提示")
        self.chk_tip_shop.setChecked(bool(st.get("tip_shop_key", True)))
        b_tip.addWidget(self.chk_tip_shop)
        self.chk_tip_popup = QCheckBox("一键全自动检测到账号有钥匙时弹窗提醒")
        self.chk_tip_popup.setChecked(bool(st.get("tip_key_popup", True)))
        b_tip.addWidget(self.chk_tip_popup)
        trow = QHBoxLayout()
        trow.setSpacing(12)
        trow.addWidget(QLabel("后台 / 开机跑完成通知"))
        trow.addStretch(1)
        b_tip.addLayout(trow)
        nrow = QHBoxLayout()
        nrow.setSpacing(14)
        self.tip_notify_group = QButtonGroup(self)
        self.r_tip_win = QRadioButton("Windows 系统通知")
        self.r_tip_ios = QRadioButton("iOS 顶部大通知")
        self.r_tip_off = QRadioButton("关闭")
        for r in (self.r_tip_win, self.r_tip_ios, self.r_tip_off):
            self.tip_notify_group.addButton(r)
            nrow.addWidget(r)
        nrow.addStretch(1)
        _ns = core.bootrun_notify_style()
        {"win": self.r_tip_win, "ios": self.r_tip_ios, "off": self.r_tip_off}.get(
            _ns, self.r_tip_win).setChecked(True)
        b_tip.addLayout(nrow)

        # iOS 顶部大通知：尺寸（宽×高 px）与停留时间（秒）都能自由调，默认 480×92、停 7 秒
        iosrow = QHBoxLayout()
        iosrow.setSpacing(6)
        _iw, _ih = core.ios_toast_size()
        iosrow.addWidget(QLabel("iOS 通知"))
        iosrow.addWidget(QLabel("宽"))
        self.sp_ios_w = QSpinBox()
        self.sp_ios_w.setRange(core.IOS_TOAST_W_MIN, core.IOS_TOAST_W_MAX)
        self.sp_ios_w.setValue(_iw)
        self.sp_ios_w.setSuffix(" px")
        self.sp_ios_w.setFixedWidth(84)
        iosrow.addWidget(self.sp_ios_w)
        iosrow.addWidget(QLabel("高"))
        self.sp_ios_h = QSpinBox()
        self.sp_ios_h.setRange(core.IOS_TOAST_H_MIN, core.IOS_TOAST_H_MAX)
        self.sp_ios_h.setValue(_ih)
        self.sp_ios_h.setSuffix(" px")
        self.sp_ios_h.setFixedWidth(82)
        iosrow.addWidget(self.sp_ios_h)
        iosrow.addSpacing(4)
        iosrow.addWidget(QLabel("停留"))
        self.sp_ios_sec = QSpinBox()
        self.sp_ios_sec.setRange(core.IOS_TOAST_SEC_MIN, core.IOS_TOAST_SEC_MAX)
        self.sp_ios_sec.setValue(core.ios_toast_sec())
        self.sp_ios_sec.setSuffix(" 秒")
        self.sp_ios_sec.setFixedWidth(74)
        iosrow.addWidget(self.sp_ios_sec)
        iosrow.addStretch(1)
        b_tip.addLayout(iosrow)

        # 三个测试按钮：点一下立刻看实际效果（iOS 用当前调好的宽高/停留即时预览，不用先保存）
        tbtn_row = QHBoxLayout()
        tbtn_row.setSpacing(8)
        self.btn_test_win = _btn("🔔 测试 Windows", "smallBtn")
        self.btn_test_win.clicked.connect(self._test_windows_notify)
        tbtn_row.addWidget(self.btn_test_win)
        self.btn_test_ios = _btn("📱 测试 iOS", "smallBtn")
        self.btn_test_ios.clicked.connect(self._test_ios_notify)
        tbtn_row.addWidget(self.btn_test_ios)
        self.btn_test_key = _btn("🔑 测试刷新弹窗", "smallBtn")
        self.btn_test_key.clicked.connect(self._test_refresh_popup)
        tbtn_row.addWidget(self.btn_test_key)
        tbtn_row.addStretch(1)
        b_tip.addLayout(tbtn_row)
        self.lab_tip_test = QLabel("")
        self.lab_tip_test.setObjectName("mutedLabel")
        self.lab_tip_test.setWordWrap(True)
        b_tip.addWidget(self.lab_tip_test)
        b_tip.addWidget(hint("iOS 通知可自由调宽/高/停留秒数（默认 480×92、停 7 秒），点「测试」即时预览"))
        b_tip.addWidget(hint("通知只做提示（点击无反应）、无声音；Windows 通知会留在通知栏里；完成时会写明「开机跑 / 后台跑」并列出刷出的钥匙"))

        # 6) 日志清理
        b6 = card(right, "日志清理", "只清 logs 目录里过期的日志，运行记录不动")
        self.chk_clean = QCheckBox("自动清理过期日志")
        self.chk_clean.setChecked(bool(st.get("log_clean_enabled", True)))
        b6.addWidget(self.chk_clean)
        lrow = QHBoxLayout()
        lrow.setSpacing(7)
        lrow.addWidget(QLabel("保留"))
        self.sp_keep = QSpinBox()
        self.sp_keep.setRange(1, 3650)
        self.sp_keep.setValue(core._norm_days(st.get("log_keep_days"), 30))
        self.sp_keep.setSuffix(" 天")
        self.sp_keep.setFixedWidth(86)
        lrow.addWidget(self.sp_keep)
        lrow.addWidget(QLabel("每"))
        self.sp_every = QSpinBox()
        self.sp_every.setRange(1, 3650)
        self.sp_every.setValue(core._norm_days(st.get("log_clean_every_days"), 30))
        self.sp_every.setSuffix(" 天")
        self.sp_every.setFixedWidth(86)
        lrow.addWidget(self.sp_every)
        lrow.addWidget(QLabel("清一次"))
        clean_btn = _btn("🧹 清理", "smallBtn")
        clean_btn.clicked.connect(self._clean_now)
        lrow.addWidget(clean_btn)
        lrow.addStretch(1)
        b6.addLayout(lrow)
        self.lab_log_status = QLabel("")
        self.lab_log_status.setObjectName("mutedLabel")
        b6.addWidget(self.lab_log_status)
        b6.addWidget(hint("默认保留 30 天、每 30 天清一次（都可改，1~3650）；run_history.json、cookie_status.json 永远保留"))

        # 7) 界面主题
        b7 = card(right, "界面主题", "全站统一液态玻璃 · 5 款变体")
        trow2 = QHBoxLayout()
        trow2.setSpacing(8)
        trow2.addWidget(QLabel("当前"))
        self.theme_swatches = []
        for _k in range(3):
            sw = QLabel()
            sw.setFixedSize(20, 20)
            self.theme_swatches.append(sw)
            trow2.addWidget(sw)
        self.lab_theme_now = QLabel("")
        self.lab_theme_now.setStyleSheet("font-weight: 700;")
        trow2.addWidget(self.lab_theme_now)
        trow2.addStretch(1)
        b7.addLayout(trow2)
        # ★ 不在这里放换肤按钮：设置窗是独立顶层窗口，换肤会重建主窗玻璃层，
        #   liquidglass 原生叠层会错位/重影（实测多次换肤后满屏鬼影）。统一回主界面顶部「画风」切。
        self.theme_pick_btns = {}
        b7.addWidget(hint("主界面顶部「🎨 画风」可切换 5 款玻璃 + 自定义配色；点「🎨 调色」自定强调色 / 背景色 / 标题栏色并保存方案。"))
        self.chk_splash = QCheckBox("启动时显示加载画面（关掉就直接进主界面）")
        self.chk_splash.setChecked(bool(st.get("splash_enabled", True)))
        b7.addWidget(self.chk_splash)
        sprow = QHBoxLayout()
        sprow.setSpacing(12)
        sprow.addWidget(QLabel("加载画面停留"))
        self.sp_splash_ms = QSpinBox()
        self.sp_splash_ms.setRange(SPLASH_MS_MIN, SPLASH_MS_MAX)
        self.sp_splash_ms.setSingleStep(100)
        self.sp_splash_ms.setSuffix(" 毫秒")
        self.sp_splash_ms.setValue(splash_ms_of(st))
        sprow.addWidget(self.sp_splash_ms)
        sprow.addStretch(1)
        b7.addLayout(sprow)
        b7.addWidget(hint("这是加载画面「至少」停留多久：主界面准备得快就等满这个时间再淡出，"
                          "准备得慢就等它好了再淡出，不会为了凑时间拖着不进主界面。"))
        # 窗口置顶：默认不置顶；需要压住游戏加加等悬浮窗时才选强制置顶
        toprow = QHBoxLayout()
        toprow.setSpacing(12)
        toprow.addWidget(QLabel("窗口置顶"))
        self.topmost_group = QButtonGroup(self)
        self.r_top_off = QRadioButton("默认不置顶")
        self.r_top_force = QRadioButton("强制置顶")
        for r in (self.r_top_off, self.r_top_force):
            self.topmost_group.addButton(r)
            toprow.addWidget(r)
        toprow.addStretch(1)
        (self.r_top_force if core.topmost_mode() == "force" else self.r_top_off).setChecked(True)
        b7.addLayout(toprow)
        b7.addWidget(hint("默认不置顶：和其它窗口正常层叠；强制置顶：一直压在其它窗口/游戏加加悬浮窗上面"))
        self._refresh_theme_row()

        # 8) 版本与更新
        b8 = card(right, "版本与更新", "启动时自动看有没有新版")
        urow = QHBoxLayout()
        urow.setSpacing(7)
        urow.addWidget(QLabel("更新地址"))
        self.ed_update_url = QLineEdit(str(st.get("update_url") or core.DEFAULT_UPDATE_URL))
        self.ed_update_url.setPlaceholderText(core.DEFAULT_UPDATE_URL)
        urow.addWidget(self.ed_update_url, 1)
        chk_btn = _btn("立即检查", "smallBtn")
        chk_btn.clicked.connect(self._check_update_now)
        urow.addWidget(chk_btn)
        b8.addLayout(urow)
        self.chk_update_auto = QCheckBox("启动时自动检查（查到新版本会提示，静默失败不打扰）")
        self.chk_update_auto.setChecked(bool(st.get("update_auto_check", True)))
        b8.addWidget(self.chk_update_auto)
        self.lab_update_status = QLabel(core.update_status_text())
        self.lab_update_status.setObjectName("mutedLabel")
        b8.addWidget(self.lab_update_status)

        # 9) 修复和检查
        b9 = card(right, "🩺 修复和检查", "开机 / 后台 / 完整性")
        hrow = QHBoxLayout()
        hrow.setSpacing(10)
        hlab = QLabel("查开机自启项、定时后台任务，以及脚本 / 运行环境 / 物品库是否齐全")
        hlab.setObjectName("mutedLabel")
        hlab.setWordWrap(True)
        hrow.addWidget(hlab, 1)
        self.btn_health = _btn("打开体检", "smallBtn")
        self.btn_health.setToolTip("检查开机自启、定时后台任务和程序文件是否齐全，发现问题可一键修复")
        self.btn_health.clicked.connect(self._open_health)
        hrow.addWidget(self.btn_health)
        b9.addLayout(hrow)
        b9.addWidget(hint("自启项被清理软件删了、计划任务丢了、脚本或运行环境缺文件，都能查出来并一键补回；"
                          "只动注册表、计划任务和本程序自己的文件，不碰账号绑定和 Cookie"))

        # 10) 卸载本程序（用户要的「删除这个应用」的入口）
        b_un = card(right, "🗑 卸载本程序", "从这台电脑上移除")
        urow = QHBoxLayout()
        urow.setSpacing(10)
        ulab = QLabel("关闭程序并打开卸载向导，桌面和开始菜单的图标一起清掉")
        ulab.setObjectName("mutedLabel")
        ulab.setWordWrap(True)
        urow.addWidget(ulab, 1)
        self.btn_uninstall = _btn("🗑 卸载", "dangerBtn")
        self.btn_uninstall.clicked.connect(self._do_uninstall)
        urow.addWidget(self.btn_uninstall)
        b_un.addLayout(urow)
        self.lab_uninstall_hint = hint("")
        b_un.addWidget(self.lab_uninstall_hint)
        self._refresh_uninstall_hint()

        left.addStretch(1)
        right.addStretch(1)
        self._scroll_lay.addLayout(cols)
        self._scroll_lay.addStretch(1)

        # 底部
        reset_btn = _btn("恢复默认", "ghostBtn")
        reset_btn.clicked.connect(self._reset_defaults)
        self.footer.addWidget(reset_btn)
        cfg_lab = QLabel("配置文件：config\\settings.json")
        cfg_lab.setObjectName("mutedLabel")
        self.footer.addWidget(cfg_lab)
        self.footer.addStretch(1)
        cancel = _btn("取消", "ghostBtn")
        save = _btn("保存设置", "primaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._save)
        self.footer.addWidget(cancel)
        self.footer.addWidget(save)

    # ---------- 显示：按屏幕可用高度给卡片区封顶（小屏自动出滚动条，底部按钮不被挤出屏幕） ----------
    def showEvent(self, e):
        try:
            scr = QApplication.primaryScreen()
            ar = scr.availableGeometry() if scr is not None else None
            if ar is not None:
                chrome = 150        # 标题栏 + 上下边距 + 间距 + 底部按钮行的大致高度
                want = int(self._scroll_host.sizeHint().height())
                avail = max(360, int(ar.height()) - 24 - chrome)
                self._scroll.setFixedHeight(max(220, min(want, avail)))
        except Exception:
            pass
        super().showEvent(e)

    # ---------- 主题行 ----------
    def _refresh_theme_row(self):
        t = self._theme
        cols = [t["stops"][0], t["stops"][2], t["primary_bg"]]
        for sw, c in zip(self.theme_swatches, cols):
            sw.setStyleSheet("background: %s; border: 1px solid %s; border-radius: 6px;" % (c, t["card_border"]))
        self.lab_theme_now.setText(t["name"])
        for tid, b in self.theme_pick_btns.items():
            b.setProperty("active", tid == t["id"])
            b.style().unpolish(b)
            b.style().polish(b)

    # ---------- 立即清理 ----------
    def _clean_now(self):
        n = core.clean_old_logs(keep_days=int(self.sp_keep.value()), force=True, quiet=True)
        self._parent_win.append_log("🧹 已清理 %d 个过期日志（保留最近 %d 天）" % (n, int(self.sp_keep.value())))
        self._parent_win._ui_status("已清理 %d 个过期日志" % n)
        self.lab_log_status.setText("🧹 已清理 %d 个过期日志（保留最近 %d 天）" % (n, int(self.sp_keep.value())))

    # ---------- 立即检查更新 ----------
    def _check_update_now(self):
        parent = self._parent_win
        # ★ 走完整保存（含 URL/自动检查），保存成功关窗后再查更新：既不丢其它未保存项，
        #   也避免设置窗 + 更新结果窗两个玻璃弹窗嵌套叠层。
        # ★ 不能判 self.result()：GlassDialog.done() 第一次只放退场动画就返回，
        #   动画跑完才真正写 result，这里立刻读到的还是 0，导致「点了没反应」。
        #   改用 _save() 的返回值判断是否保存成功。
        if self._save():
            QTimer.singleShot(220, lambda: parent.check_update(manual=True))

    def _open_health(self):
        # 嵌套在设置窗上（与「提示测试」同做法），日志/开机开关刷新回主窗
        HealthDialog(self, host=self._parent_win).exec()

    def _uninstall_mode(self):
        """installer=有卸载向导；portable=绿色版自删；source=源码运行不能删。"""
        if not getattr(sys, "frozen", False):
            return "source"
        return "installer" if core.uninstaller_path() else "portable"

    def _refresh_uninstall_hint(self):
        mode = self._uninstall_mode()
        self.btn_uninstall.setEnabled(mode != "source")
        if mode == "installer":
            self.btn_uninstall.setToolTip("打开卸载向导：%s" % core.uninstaller_path())
            self.lab_uninstall_hint.setText(
                "账号绑定、Cookie、设置和桌面存档都在 config 里，卸载不会删，重装后接着用；"
                "想彻底清干净，卸载完再把安装目录里的 config 文件夹删掉")
        elif mode == "portable":
            self.btn_uninstall.setToolTip("绿色版自删：清开机项/计划任务/快捷方式，退出后删程序文件")
            self.lab_uninstall_hint.setText(
                "这是解压即用的绿色版，系统里没有安装记录，所以没有卸载向导。"
                "点卸载会清掉开机自启、定时任务、桌面和开始菜单图标，退出后自动删掉程序文件；"
                "config 里的账号和设置保留，想彻底清干净就再把 config 文件夹删掉")
        else:
            self.btn_uninstall.setToolTip("当前是源码运行，不能自删")
            self.lab_uninstall_hint.setText(
                "现在是源码运行（代码仓库），不能自删，删了代码就没了；"
                "打包出来的安装版/绿色版才有卸载按钮可用")

    def _do_uninstall(self):
        mode = self._uninstall_mode()
        if mode == "source":
            self._refresh_uninstall_hint()
            GlassMessage(self, "ℹ 源码运行不能卸载",
                         "现在跑的是代码仓库，删不得。\n\n打包出来的安装版或绿色版才有卸载可用。").exec()
            return
        if mode == "installer":
            txt = ("会先关闭本程序，再打开卸载向导。\n\n"
                   "桌面和开始菜单的图标、程序文件、开机自启和定时任务都会清掉。\n"
                   "账号绑定 / Cookie / 设置留在 config 里不删，重装后能接着用。\n\n"
                   "确定要卸载吗？")
        else:
            txt = ("这是绿色版，没有卸载向导，由程序自己清理。\n\n"
                   "会清掉：开机自启、定时后台任务、桌面和开始菜单图标、"
                   "程序文件（exe / tools / runtime / assets / updates / logs）。\n"
                   "会保留：config 里的账号绑定、Cookie、设置和桌面存档。\n\n"
                   "程序会先退出，再由一个小脚本删文件，删完脚本自删。\n\n"
                   "确定要卸载吗？")
        if not ask_confirm(self, "卸载本程序", txt, ok_text="卸载"):
            return
        if mode == "installer":
            p = core.uninstaller_path()
            try:
                os.startfile(p)  # noqa: S606 - 拉起 NSIS 卸载向导
            except Exception as e:
                GlassMessage(self, "⚠ 打不开卸载向导",
                             "没能启动卸载程序：%r\n\n可以到「控制面板 → 程序和功能」里卸载。" % (e,)).exec()
                return
            note = "🗑 已打开卸载向导，程序即将退出"
        else:
            ok, msg = core.portable_uninstall()
            if not ok:
                GlassMessage(self, "⚠ 卸载没能启动", str(msg)).exec()
                return
            note = "🗑 " + str(msg)
        try:
            self._parent_win.append_log(note)
        except Exception:
            pass
        QTimer.singleShot(120, self._quit_for_uninstall)

    def _quit_for_uninstall(self):
        try:
            self.reject()
        except Exception:
            pass
        w = self._parent_win
        if w is not None:
            try:
                w._close_ok = True      # 别再弹「任务还在执行」的二次确认
                w.close()
            except Exception:
                pass

    # ---------- 提示测试按钮 ----------
    def _tip_test_msg(self, text):
        try:
            self.lab_tip_test.setText(str(text or ""))
        except Exception:
            pass

    def _test_windows_notify(self):
        self._tip_test_msg("⏳ 正在发送 Windows 系统通知…（首次可能要等 1~2 秒）")

        _t = "✅ 开机跑完成"
        _b = ("开机跑 · 全套（签到·商店·任务·活跃度）· 🔑 刷出钥匙：示例账号：书行钥匙 ×1 · "
              "这是一条测试通知，正文会自动换行完整显示")

        def work():
            ok = False
            try:
                # 系统通知只静默留档（不弹不可点）；屏幕上的自绘通知回 GUI 线程弹
                ok = core.send_windows_toast(_t, _b, quiet=True)
            except Exception:
                ok = False
            try:
                self.test_win_banner.emit(_t, _b)
            except Exception:
                pass
            try:
                self.test_result.emit(
                    "✅ Windows 通知已弹出（右下角，点它没反应；同一条已静默留进系统通知中心）" if ok
                    else "⚠ 自绘通知已弹出，但系统通知中心留档失败（PowerShell / 通知服务不可用）")
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _test_ios_notify(self):
        w = int(self.sp_ios_w.value())
        h = int(self.sp_ios_h.value())
        sec = int(self.sp_ios_sec.value())
        _t = "✅ 后台跑完成"
        _b = "后台跑 · 轻量（任务·活跃度）· 🔑 刷出钥匙：示例账号：书行钥匙 ×1 · 这是一条测试通知"
        # ★ 跟真实开机跑一致：屏幕弹 iOS 大通知的同时，静默留一份进系统通知中心。
        #   以前这里只弹不留，点测试后去通知中心看是空的，会误以为留档功能坏了。
        archived = False
        try:
            archived = core.send_windows_toast(_t, _b, quiet=True)
        except Exception:
            archived = False
        ok = show_ios_toast(_t, _b, sec * 1000, w, h)
        _tail = "；同一条已静默留进系统通知中心" if archived else "；但通知中心留档失败（PowerShell / 通知服务不可用）"
        if ok:
            self._tip_test_msg(
                "📱 已弹出 iOS 顶部通知：%d × %d px，停留 %d 秒（点它没有反应，到点自动淡出）%s" % (w, h, sec, _tail))
        elif core.foreground_is_fullscreen():
            self._tip_test_msg("ℹ 当前前台是全屏程序（游戏/视频），已暂停弹出通知；退出全屏再试" + _tail)
        else:
            self._tip_test_msg("❌ iOS 通知弹出失败" + _tail)

    def _test_refresh_popup(self):
        text = ("今日商店刷出了 2 件钥匙：\n\n示例账号：工厂文件室钥匙 ×1、员工宿舍钥匙 ×1\n\n"
                "💡 去「商店商品」窗口可以看对应商品。")
        GlassMessage(self, "🔑 商店刷出钥匙", text).exec()

    # ---------- 恢复默认 ----------
    def _reset_defaults(self):
        for cb in self.step_checks.values():
            cb.setChecked(True)
        self.chk_cookie.setChecked(True)
        self.chk_notify.setChecked(False)
        self.chk_splash.setChecked(True)
        self.sp_splash_ms.setValue(SPLASH_MS_DEFAULT)
        self.r_top_off.setChecked(True)
        self.chk_clean.setChecked(True)
        self.sp_keep.setValue(30)
        self.sp_every.setValue(30)
        self.r_sched_default.setChecked(True)
        self.sp_sched_min.setValue(60)
        self.ed_sched_start.setText("08:00")
        self.ed_sched_end.setText("23:00")
        self.r_sched_silent.setChecked(True)
        self.chk_tip_shop.setChecked(True)
        self.chk_tip_popup.setChecked(True)
        self.r_tip_win.setChecked(True)
        self.sp_ios_w.setValue(core.IOS_TOAST_W_DEF)
        self.sp_ios_h.setValue(core.IOS_TOAST_H_DEF)
        self.sp_ios_sec.setValue(core.IOS_TOAST_SEC_DEF)
        self.lab_tip_test.setText("")
        self.chk_update_auto.setChecked(True)
        self._parent_win.append_log("ℹ 已恢复默认值（还要点「保存设置」才写进去）")

    # ---------- 保存 ----------
    def _save(self):
        """保存设置。返回 True 表示保存成功并已关窗，False 表示被拦下（调用方据此决定后续动作）。"""
        steps = [lbl for lbl, cb in self.step_checks.items() if cb.isChecked()]
        if not steps:
            GlassMessage(self, "⚠ 提示", "「一键全自动」至少要勾一个步骤，否则点了什么都不会跑。").exec()
            return False
        interval = core.norm_minutes(self.sp_sched_min.value(), 60)
        start = core.norm_hhmm(self.ed_sched_start.text(), "08:00")
        end = core.norm_hhmm(self.ed_sched_end.text(), "23:00")
        self.sp_sched_min.setValue(interval)
        self.ed_sched_start.setText(start)
        self.ed_sched_end.setText(end)
        mode = ("off" if self.r_sched_off.isChecked() else
                "custom" if self.r_sched_custom.isChecked() else "default")
        popup = bool(self.r_sched_popup.isChecked())
        if mode == "custom":
            _x, err = core.sched_build_xml("custom", start, end, interval, popup)
            if _x is None:
                GlassMessage(self, "定时自动跑", err).exec()
                return False
        core.save_settings({
            "auto_run_on_boot": bool(self.chk_autorun.isChecked()),
            "autostart": bool(self.chk_autostart.isChecked()),
            "check_cookie_on_start": bool(self.chk_cookie.isChecked()),
            "notify_when_done": bool(self.chk_notify.isChecked()),
            "run_steps": steps,
            "splash_enabled": bool(self.chk_splash.isChecked()),
            "splash_ms": int(self.sp_splash_ms.value()),
            "log_clean_enabled": bool(self.chk_clean.isChecked()),
            "log_keep_days": int(self.sp_keep.value()),
            "log_clean_every_days": int(self.sp_every.value()),
            "schedule_mode": mode,
            "schedule_interval_min": interval,
            "schedule_start": start,
            "schedule_end": end,
            "schedule_popup": popup,
            "update_url": self.ed_update_url.text().strip(),
            "update_auto_check": bool(self.chk_update_auto.isChecked()),
            "tip_shop_key": bool(self.chk_tip_shop.isChecked()),
            "tip_key_popup": bool(self.chk_tip_popup.isChecked()),
            "bootrun_notify": ("ios" if self.r_tip_ios.isChecked() else
                               "off" if self.r_tip_off.isChecked() else "win"),
            "ios_toast_w": int(self.sp_ios_w.value()),
            "ios_toast_h": int(self.sp_ios_h.value()),
            "ios_toast_sec": int(self.sp_ios_sec.value()),
            "window_topmost": ("force" if self.r_top_force.isChecked() else "off"),
        })
        parent = self._parent_win
        try:
            # 置顶策略立刻生效（主窗 + 所有开着的玻璃弹窗）
            _apply_topmost(parent)
            for w in QApplication.topLevelWidgets():
                if isinstance(w, GlassDialog) and w.isVisible():
                    _apply_topmost(w)
        except Exception:
            pass
        ok1, m1 = core.set_bootrun_task(bool(self.chk_autorun.isChecked()))
        ok2, m2 = core.set_autostart(bool(self.chk_autostart.isChecked()))
        parent.append_log(("✅ " if ok1 else "❌ ") + m1)
        parent.append_log(("✅ " if ok2 else "❌ ") + m2)
        if not ok1 or not ok2:
            # 写注册表失败时按实际状态回写，别把「开」留在 settings 里让启动自愈反复重试
            core.save_settings({"auto_run_on_boot": bool(core.has_bootrun_task()),
                                "autostart": bool(core.is_autostart_on())})
        try:
            # ★ 同步主界面开机开关条（之前设置窗保存后主界面勾选状态不更新）
            parent.refresh_boot_switches()
        except Exception:
            pass
        ok, msg = core.sched_apply(mode, start, end, interval, popup)
        parent.append_log(msg)
        if not ok:
            GlassMessage(self, "定时自动跑", msg + "\n\n其余设置已保存。").exec()
            return False
        parent.append_log("✅ 设置已保存（步骤：%s；启动查 Cookie：%s；完成提示：%s）" % (
            " / ".join(steps), "开" if self.chk_cookie.isChecked() else "关",
            "开" if self.chk_notify.isChecked() else "关"))
        parent._ui_status("设置已保存")
        self.accept()
        return True


# ====================================================================== 更新弹窗
class UpdateDialog(GlassDialog):
    update_progress = Signal(int, int)
    update_done = Signal(bool, str)

    def __init__(self, parent, info):
        super().__init__(parent, "🎁  发现新版本", width=560)
        self._busy = False
        self.update_progress.connect(self._on_prog)
        self.update_done.connect(self._on_done)
        remote = str(info.get("version") or "")
        notes = str(info.get("notes") or "").strip().replace("\\n", "\n") or "（作者没写更新说明）"
        minv = str(info.get("min_version") or "")
        force = bool(minv) and core.ver_tuple(core.APP_VERSION) < core.ver_tuple(minv)
        dl = str(info.get("url") or "").strip()
        self._remote = remote
        self._dl = dl

        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 18)
        cv.setSpacing(8)
        ver = QLabel("v%s  →  v%s" % (core.APP_VERSION, remote))
        ver.setStyleSheet("font-size: 17px; font-weight: 700;")
        cv.addWidget(ver)
        if force:
            w = QLabel("⚠ 这个版本必须更新才能继续用")
            w.setObjectName("warnLabel")
            cv.addWidget(w)
        cap = QLabel("更新内容")
        cap.setObjectName("sectionLabel")
        cv.addWidget(cap)
        # ★ 更新说明可能很长（1.1.5 的 notes 有 5385 字 / 159 行）。以前直接塞 QLabel，
        #   弹窗被撑到 3917px，而屏幕只有 1600px，footer 的「立即更新」被顶到屏幕外，
        #   实测 widgetAt 命中 None，根本点不到。改成带滚动的区域 + 按屏幕高度封顶。
        scr_geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        max_body = max(150, min(520, scr_geo.height() - 330))
        inner_w = max(240, self.maximumWidth() - 44 - 40 - 16)
        body = QLabel(notes)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body.setStyleSheet("font-size: 13px; line-height: 150%;")
        body.setFixedWidth(inner_w)
        need_h = body.sizeHint().height() + 8
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        sc.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        sc.viewport().setAutoFillBackground(False)
        sc.setWidget(body)
        sc.setFixedHeight(max(96, min(need_h, max_body)))
        self.notes_scroll = sc
        cv.addWidget(sc)
        if not dl:
            w2 = QLabel("（version.json 里没写下载地址，只能自己去下载）")
            w2.setObjectName("warnLabel")
            cv.addWidget(w2)
        self.lab_prog = QLabel("")
        self.lab_prog.setObjectName("mutedLabel")
        self.lab_prog.setWordWrap(True)
        cv.addWidget(self.lab_prog)
        self.body.addWidget(card)

        self.footer.addStretch(1)
        later = _btn("稍后再说", "ghostBtn")
        later.clicked.connect(self.reject)
        self.footer.addWidget(later)
        if not force:
            skip = _btn("跳过这个版本", "ghostBtn")
            skip.clicked.connect(self._skip)
            self.footer.addWidget(skip)
        if dl:
            self.btn_go = _btn("立即更新", "primaryBtn")
            self.btn_go.clicked.connect(self._go)
            self.footer.addWidget(self.btn_go)

    def _skip(self):
        core.save_settings({"update_skip_version": self._remote})
        self._parent_win.append_log("已跳过 v%s，下次不再提醒" % self._remote)
        self.accept()

    def _go(self):
        # 源码模式（非 exe）：没有可替换的单文件 exe，打开下载地址让用户自己下
        if not getattr(sys, "frozen", False):
            self._parent_win.append_log("ℹ 源码模式（非 exe）不自动替换，已打开下载地址")
            try:
                webbrowser.open(self._dl)
            except Exception:
                pass
            self.accept()
            return
        if self._busy:
            return
        self._busy = True
        if hasattr(self, "btn_go"):
            self.btn_go.setEnabled(False)
        self.lab_prog.setText("⏳ 开始下载更新包…")
        dest = os.path.join(tempfile.gettempdir(), "aq-helper-update.exe")
        url = self._dl

        def work():
            ok, err, _size = core.download_update(
                url, dest, progress=lambda d, t: self.update_progress.emit(d, t))
            try:
                self.update_done.emit(ok, dest if ok else err)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_prog(self, done, total):
        try:
            mb = done / 1048576.0
            if total > 0:
                self.lab_prog.setText("⏳ 下载中 %.1f / %.1f MB（%d%%）" % (
                    mb, total / 1048576.0, int(done * 100 / total)))
            else:
                self.lab_prog.setText("⏳ 下载中 %.1f MB" % mb)
        except Exception:
            pass

    def _on_done(self, ok, payload):
        if not ok:
            self._busy = False
            if hasattr(self, "btn_go"):
                self.btn_go.setEnabled(True)
            self.lab_prog.setText("❌ 下载失败：%s（可点「立即更新」重试）" % payload)
            return
        self.lab_prog.setText("✅ 下载完成，正在替换并重启…")
        try:
            core.apply_update_and_restart(payload)
        except Exception as e:
            self._busy = False
            if hasattr(self, "btn_go"):
                self.btn_go.setEnabled(True)
            self.lab_prog.setText("❌ 启动替换失败：%r" % (e,))
            return
        QTimer.singleShot(400, lambda: QApplication.instance().quit())


# ====================================================================== 修复和检查
class HealthDialog(GlassDialog):
    """体检开机自启 / 定时后台任务 / 程序完整性，可一键修复。

    检查要调 schtasks（可能几秒），一律放后台线程，结果用信号回 UI 线程渲染。
    """
    check_done = Signal(list)

    ICON = {"ok": "✅", "warn": "⚠", "bad": "❌", "fixed": "🔧", "fail": "❌"}

    def __init__(self, parent, host=None):
        super().__init__(parent, "🩺  修复和检查", width=660)
        self._busy = False
        self._items = []
        # 从设置窗打开时 parent 是设置窗，日志和开机开关刷新要回主窗
        self._host = host or parent
        self.check_done.connect(self._render)

        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 18)
        cv.setSpacing(8)
        self.lab_sum = QLabel("⏳ 正在检查开机、后台和文件完整性…")
        self.lab_sum.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.lab_sum.setWordWrap(True)
        cv.addWidget(self.lab_sum)
        tip = QLabel("查开机自启项、定时后台任务、以及脚本/运行环境/物品库是否齐全。"
                     "修复只动注册表、计划任务和本程序自己的文件，不碰账号绑定和 Cookie。")
        tip.setObjectName("mutedLabel")
        tip.setWordWrap(True)
        cv.addWidget(tip)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setMinimumHeight(320)
        self.scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.rows = QVBoxLayout(host)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(7)
        self.rows.addStretch(1)
        self.scroll.setWidget(host)
        cv.addWidget(self.scroll)
        self.body.addWidget(card)

        self.footer.addStretch(1)
        self.btn_recheck = _btn("重新检查", "ghostBtn")
        self.btn_recheck.clicked.connect(lambda: self._run(False))
        self.footer.addWidget(self.btn_recheck)
        self.btn_fix = _btn("一键修复", "primaryBtn")
        self.btn_fix.setEnabled(False)
        self.btn_fix.clicked.connect(lambda: self._run(True))
        self.footer.addWidget(self.btn_fix)
        b_close = _btn("关闭", "softBtn")
        b_close.clicked.connect(self.accept)
        self.footer.addWidget(b_close)
        QTimer.singleShot(80, lambda: self._run(False))

    def _run(self, repair):
        if self._busy:
            return
        self._busy = True
        self.btn_recheck.setEnabled(False)
        self.btn_fix.setEnabled(False)
        self.lab_sum.setText("⏳ 正在修复…" if repair else "⏳ 正在检查…")

        def work(flag=repair):
            try:
                items = core.health_check(repair=flag)
            except Exception as e:
                items = [{"group": "完整性", "name": "体检本身出错",
                          "state": "fail", "detail": repr(e)}]
            try:
                self.check_done.emit(items)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _clear_rows(self):
        while self.rows.count():
            it = self.rows.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    @staticmethod
    def _manual_note(it):
        """不能自动修的项，直接把原因写在那一行下面，别让用户对着亮着的按钮瞎点。"""
        if it.get("state") not in ("warn", "bad") or it.get("fixable"):
            return ""
        if it.get("group") in ("开机", "后台") and not getattr(sys, "frozen", False):
            return ("\n      ⛔ 不能自动修：现在是源码运行，动系统自启/计划任务会把安装版的命令"
                    "指到源码上；装好的版本里才能一键修")
        if it.get("group") == "运行环境":
            return ("\n      ⛔ 本程序不自动处理：那是别的软件挂进来的，去它自己的设置里关一次就好。"
                    "置顶硬压只会让你的窗口一直盖住别的程序，副作用更大，所以不做")
        return "\n      ⛔ 不能自动修：按上面这条的说明手动处理"

    def _render(self, items):
        self._busy = False
        self._items = list(items or [])
        self._clear_rows()
        group = None
        for it in self._items:
            if it.get("group") != group:
                group = it.get("group")
                cap = QLabel({"开机": "开机启动", "后台": "后台定时跑",
                              "完整性": "程序完整性",
                              "运行环境": "运行环境（第三方干扰）"}.get(group, group))
                cap.setObjectName("sectionLabel")
                self.rows.addWidget(cap)
            row = QLabel("%s  %s\n      %s%s" % (
                self.ICON.get(it.get("state"), "•"), it.get("name", ""), it.get("detail", ""),
                self._manual_note(it)))
            row.setWordWrap(True)
            row.setTextInteractionFlags(Qt.TextSelectableByMouse)
            color = {"ok": self._theme.get("muted"),
                     "fixed": self._theme.get("accent"),
                     "warn": "#e0a33e", "bad": "#e05a5a", "fail": "#e05a5a"}.get(it.get("state"))
            row.setStyleSheet("font-size: 13px; line-height: 145%%; color: %s;" % color)
            self.rows.addWidget(row)
        self.rows.addStretch(1)

        bad = [i for i in self._items if i.get("state") in ("warn", "bad")]
        can = [i for i in bad if i.get("fixable")]
        manual = [i for i in bad if not i.get("fixable")]
        fixed = [i for i in self._items if i.get("state") == "fixed"]
        fail = [i for i in self._items if i.get("state") == "fail"]
        ok = [i for i in self._items if i.get("state") == "ok"]
        if bad and can and manual:
            self.lab_sum.setText("发现 %d 项要处理：%d 项可一键修复，%d 项得手动处理（共 %d 项）" % (
                len(bad), len(can), len(manual), len(self._items)))
        elif bad and can:
            self.lab_sum.setText("发现 %d 项要处理（共 %d 项，%d 项正常）" % (
                len(bad), len(self._items), len(ok)))
        elif bad:
            self.lab_sum.setText("发现 %d 项异常，但都不能自动修（共 %d 项）——每项下面写了原因" % (
                len(bad), len(self._items)))
        elif fail:
            self.lab_sum.setText("修复了 %d 项，还有 %d 项没修好（共 %d 项）" % (
                len(fixed), len(fail), len(self._items)))
        elif fixed:
            self.lab_sum.setText("🔧 已修复 %d 项，现在全部正常（共 %d 项）" % (
                len(fixed), len(self._items)))
        else:
            self.lab_sum.setText("✅ 全部正常，共检查 %d 项" % len(self._items))
        self.btn_recheck.setEnabled(True)
        # ★ 只按「真有修复动作」的项计数：以前把不能修的也算进去，
        #   按钮亮着但点下去只是重新检查一遍，看着就是「修复没用」
        self.btn_fix.setEnabled(bool(can))
        self.btn_fix.setText("一键修复（%d）" % len(can) if can else "一键修复")
        self.btn_fix.setToolTip(
            "修复这 %d 项：%s" % (len(can), "、".join(i.get("name", "") for i in can))
            if can else "当前没有能自动修的项；异常项的原因写在每一项下面")

        p = self._host
        try:
            if fixed or fail:
                p.append_log("🩺 修复和检查：修复 %d 项，失败 %d 项" % (len(fixed), len(fail)))
                for i in fixed + fail:
                    p.append_log("  • %s：%s" % (i.get("name"), i.get("detail")))
                p.refresh_boot_switches()
            elif bad:
                p.append_log("🩺 修复和检查：发现 %d 项异常（%d 项可一键修复，%d 项要手动处理）"
                             % (len(bad), len(can), len(manual)))
        except Exception:
            pass
        self.adjustSize()


# ====================================================================== 主界面扩展功能弹窗
class ConfirmDialog(GlassDialog):
    def __init__(self, parent, title, text, ok_text="确定", cancel_text="取消"):
        super().__init__(parent, title, width=470)
        self.ok = False
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 16)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setStyleSheet("font-size: 13px; line-height: 150%;")
        cv.addWidget(lab)
        self.body.addWidget(card)
        self.footer.addStretch(1)
        c = _btn(cancel_text, "ghostBtn")
        o = _btn(ok_text, "primaryBtn")
        c.clicked.connect(self.reject)
        o.clicked.connect(self._yes)
        self.footer.addWidget(c)
        self.footer.addWidget(o)

    def _yes(self):
        self.ok = True
        self.accept()


def ask_confirm(parent, title, text, ok_text="确定", cancel_text="取消"):
    d = ConfirmDialog(parent, title, text, ok_text=ok_text, cancel_text=cancel_text)
    d.exec()
    return d.ok


# ---------------------------------------------------------------------- 商店商品
class ShopDialog(GlassDialog):
    def __init__(self, parent):
        super().__init__(parent, "🛒  每日商店商品", width=1060)
        self.accounts = core.load_accounts()
        self._manual_busy = False
        self._manual_tip = ""
        self._shown_openid = None
        self._show_err = False
        self._req_seq = 0
        self._img_labels = {}      # ck -> [QLabel...]（当前这一轮渲染出来的图框）
        self._img_sig = _ShopImgSig(self)
        self._img_sig.ready.connect(self._on_img_ready)
        self._fetch = _Fetch(self)
        self._fetch.done.connect(self._on_data)
        self._job = _Fetch(self)
        self._job.done.connect(self._on_manual_done)

        top = QFrame()
        top.setObjectName("glassBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(14, 7, 12, 7)
        tl.setSpacing(8)
        tl.addWidget(QLabel("账号："))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(240)
        for a in self.accounts:
            self.combo.addItem(a["name"])
        if not self.accounts:
            self.combo.addItem("（无账号）")
        tl.addWidget(self.combo)
        self.status_label = QLabel("")
        self.status_label.setObjectName("mutedLabel")
        tl.addWidget(self.status_label, 1)
        b_reload = _btn("🔄 刷新", "smallBtn")
        b_force = _btn("⬇ 查询最新", "smallBtn")
        b_manual = _btn("🛠 手动刷新商店", "smallBtn")
        self.btn_manual = b_manual
        b_reload.clicked.connect(lambda _c=False: self.refresh(True))
        b_force.clicked.connect(lambda _c=False: self.refresh(True))
        b_manual.clicked.connect(self._manual_refresh)
        tl.addWidget(b_reload)
        tl.addWidget(b_force)
        tl.addWidget(b_manual)
        self.body.addWidget(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setMinimumHeight(480)
        self.content = QWidget()
        self.content.setObjectName("shopContent")
        self.grid = QGridLayout(self.content)
        self.grid.setContentsMargins(4, 4, 8, 4)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        self.scroll.setWidget(self.content)
        self.body.addWidget(self.scroll, 1)

        self.combo.currentIndexChanged.connect(lambda _i: self.refresh(False))
        self._init_timer = QTimer(self)
        self._init_timer.setSingleShot(True)
        self._init_timer.timeout.connect(lambda: self.refresh(False))
        self._init_timer.start(140)

    def _clear(self):
        self._img_labels = {}
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                # ★ 先摘掉再 deleteLater：只 deleteLater 的话旧卡片在事件循环删除前还停在原位可见，
                #   和新卡片叠在一起（刷新时闪成重影/旧内容残留）
                w.hide()
                w.setParent(None)
                w.deleteLater()

    # ---------- 物品图片（本地图库优先 + 官方 CDN 下载缓存） ----------
    def _load_pix(self, fp, size):
        try:
            pm = QPixmap(fp)
            if pm.isNull():
                return None
            inner = size - 6 if size >= 40 else max(8, size - 2)
            return pm.scaled(inner, inner, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        except Exception:
            return None

    def _set_img(self, ck, pm):
        for lbl in list(self._img_labels.get(ck) or []):
            try:
                if _qt_valid(lbl):
                    lbl.setPixmap(pm)
                    lbl.setText("")
            except Exception:
                pass

    def _set_img_fail(self, ck):
        for lbl in list(self._img_labels.get(ck) or []):
            try:
                if _qt_valid(lbl):
                    lbl.setText("无图" if lbl.width() >= 40 else "·")
            except Exception:
                pass

    def _make_img(self, name, urls, size, obj, placeholder):
        lbl = QLabel(placeholder)
        lbl.setObjectName(obj)
        lbl.setFixedSize(size, size)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setToolTip("")
        ulist = [str(u) for u in (urls or []) if u]
        ck = "%s|%s|%d" % (name or "", ulist[0] if ulist else "", size)
        self._img_labels.setdefault(ck, []).append(lbl)
        self._ensure_img(ck, name, ulist, size)
        return lbl

    def _ensure_img(self, ck, name, urls, size):
        pm = _SHOP_IMG_PIX.get(ck)
        if pm is not None:
            self._set_img(ck, pm)
            return
        if ck in _SHOP_IMG_PATH:
            fp = _SHOP_IMG_PATH.get(ck) or ""
            if fp and os.path.exists(fp):
                pm = self._load_pix(fp, size)
                if pm is not None:
                    _SHOP_IMG_PIX[ck] = pm
                    self._set_img(ck, pm)
                    return
            self._set_img_fail(ck)
            return
        with _SHOP_IMG_LOCK:
            if ck in _SHOP_IMG_BUSY:
                return          # 已在下载，等 ready 信号
            _SHOP_IMG_BUSY.add(ck)
        _shop_img_thread(self._img_sig, ck, name, urls)

    def _on_img_ready(self, ck):
        labels = self._img_labels.get(ck) or []
        if not labels:
            return
        fp = _SHOP_IMG_PATH.get(ck) or ""
        size = None
        for lbl in labels:
            try:
                if _qt_valid(lbl):
                    size = lbl.width()
                    break
            except Exception:
                pass
        if not fp or not os.path.exists(fp) or not size:
            self._set_img_fail(ck)
            return
        pm = _SHOP_IMG_PIX.get(ck)
        if pm is None:
            pm = self._load_pix(fp, size)
            if pm is None:
                self._set_img_fail(ck)
                return
            _SHOP_IMG_PIX[ck] = pm
        self._set_img(ck, pm)

    def reload_accounts(self):
        """改名/删号后刷新下拉（保留当前选中账号的 openid）。"""
        try:
            cur = core.cfg_openid(self._cur_path())
        except Exception:
            cur = None
        self.accounts = core.load_accounts()
        self.combo.blockSignals(True)
        self.combo.clear()
        for a in self.accounts:
            self.combo.addItem(a["name"])
        if not self.accounts:
            self.combo.addItem("（无账号）")
        idx = 0
        if cur:
            for i, a in enumerate(self.accounts):
                if core.cfg_openid(a["path"]) == cur:
                    idx = i
                    break
        self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)

    def _cur_path(self):
        i = self.combo.currentIndex()
        if 0 <= i < len(self.accounts):
            return self.accounts[i]["path"]
        return None

    def refresh(self, force=False):
        """查询商店商品。

        ★ 现在无论 force 与否都会后台查一次最新（force 只为兼容调用方保留）：
          - 有缓存先秒开显示缓存，再查最新覆盖（旧列表不会闪空）；
          - 以前「今天刷新过 + 今天是缓存 → 直接看缓存就 return」→ 主界面「刷新商店」步骤刷过之后
            商店窗/点「🔄 刷新」还一直显示刷新前的旧物品（新刷出的东西看不到），就是这个原因；
          - 查询失败时保留现有列表（只改状态提示），不再清空成「加载失败」。
        """
        path = self._cur_path()
        self._manual_tip = ""      # 换账号/重新查询时丢掉上一次的「刷新成功」提示，别串到别的账号
        if not path:
            self._clear()
            self._shown_openid = None
            self._show_err = False
            self.status_label.setText("没有账号配置")
            return
        openid = core.cfg_openid(path)
        if getattr(self, "_shown_openid", None) != openid:
            self._clear()             # 切账号：先清掉上一个账号的列表，别串号
            self._show_err = False
            self._shown_openid = openid
        self._req_seq = getattr(self, "_req_seq", 0) + 1
        seq = self._req_seq
        cached, cdate, csaved = core.shop_cache_read(openid)
        today = time.strftime("%Y-%m-%d")
        if cached:
            self.render(cached, cdate)
            self.status_label.setText("⏳ 正在查询最新…（当前显示 %s 的缓存）" % (csaved or cdate or "上次"))
        else:
            self.status_label.setText("加载中…")

        def work():
            data = core.run_tool_json([os.path.join(core.TOOLS, "aq_shop_view.py"), path, "--json"], timeout=90)
            if isinstance(data, dict) and data.get("ok", True) and isinstance(data.get("trades"), list):
                core.shop_cache_write(openid, data, today)
            else:
                data = None      # 失败/结构不对：别把坏数据写进缓存当成功
            try:
                self._fetch.done.emit((path, data, seq))
            except Exception:
                pass      # 对话框已关闭销毁（线程还在跑）→ 丢弃结果

        threading.Thread(target=work, daemon=True).start()

    def _on_data(self, payload):
        if len(payload) == 3:
            path, data, seq = payload
            if seq != getattr(self, "_req_seq", 0):
                return      # 过时的查询结果（之后又点过刷新/换了账号）
        else:
            path, data = payload
        if path != self._cur_path():
            return
        tip = getattr(self, "_manual_tip", "")
        self._manual_tip = ""
        if not data:
            oid = core.cfg_openid(path)
            has_view = (getattr(self, "_shown_openid", None) == oid
                        and self.grid.count() > 0 and not getattr(self, "_show_err", False))
            if has_view:
                # 已有列表：保留（可能是缓存旧数据或手动刷新前的列表），只提示查询失败
                self.status_label.setText((tip + " ｜ " if tip else "")
                                          + "⚠ 查询失败：显示的是上次数据（可点「🔄 刷新」重试）")
            else:
                self._clear()
                self._show_err = True
                self.status_label.setText("加载失败")
                lbl = QLabel("查询失败：拿不到商店数据（可稍后点「🔄 刷新」重试）")
                lbl.setObjectName("warnLabel")
                self.grid.addWidget(lbl, 0, 0)
            return
        self._show_err = False
        self.render(data, None)
        if tip:
            # 提示 1：手动刷新刷出了钥匙 → 在提示里直接点出来（开关关闭则只显示普通刷新成功）
            try:
                ks = core.shop_key_items(data.get("trades") or [])
                if ks and core.tip_shop_key_enabled():
                    tip += " · 🔑 刷出钥匙：" + "、".join("%s ×%s" % (k["name"], k["num"]) for k in ks)
            except Exception:
                pass
            # ★ 手动刷新成功后要重新查询，异步 render 会把「✅ 刷新成功！剩余 N 次」覆盖掉 → 拼回去
            self.status_label.setText(tip + " ｜ " + self.status_label.text())

    def render(self, data, cdate=None):
        """刷新时先淡出旧卡片再换新的，别整片内容硬切。"""
        if self.grid.count() > 0 and self.isVisible() and not self._closing:
            self._pending = (data, cdate)
            self._fade_content(1.0, 0.0, 90, self._swap_pending)
            return
        self._render_cards(data, cdate)

    def _swap_pending(self):
        p = getattr(self, "_pending", None)
        self._pending = None
        if p is None:
            return
        self._render_cards(p[0], p[1])
        self._fade_content(0.0, 1.0, 150, self._drop_fade_effect)

    def _drop_fade_effect(self):
        # 淡完就摘掉效果：留着会让这块一直走离屏渲染，白白掉性能。
        # 摘之前必须先停动画，否则回调还会去写已删除的 effect（shiboken RuntimeError）
        a = getattr(self, "_fade_anim", None)
        if a is not None:
            try:
                a.stop()
                a.disconnect()
            except Exception:
                pass
        try:
            self.content.setGraphicsEffect(None)
        except Exception:
            pass

    def _fade_content(self, frm, to, ms, cb):
        old = getattr(self, "_fade_anim", None)
        if old is not None:
            try:
                old.stop()
                old.disconnect()
            except Exception:
                pass
        eff = self.content.graphicsEffect()
        if not isinstance(eff, QGraphicsOpacityEffect):
            eff = QGraphicsOpacityEffect(self.content)
            self.content.setGraphicsEffect(eff)
        eff.setOpacity(float(frm))
        a = QVariantAnimation(self)
        a.setDuration(int(ms))
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.setStartValue(float(frm))
        a.setEndValue(float(to))

        def _tick(v, e=eff):
            if _qt_valid(e):
                e.setOpacity(max(0.0, min(1.0, float(v))))
        a.valueChanged.connect(_tick)
        a.finished.connect(cb)
        self._fade_anim = a
        a.start()

    def _render_cards(self, data, cdate=None):
        self._clear()
        if not isinstance(data, dict):
            data = {}
        trades = data.get("trades") or []
        if not isinstance(trades, list):
            trades = []
        tag = (" · 缓存 %s" % cdate) if cdate else ""
        self._show_err = False
        ref = data.get("has_refreshed")
        ref_txt = "今日已刷新" if ref in (True, 1, "true", "True") else "今日未刷新"
        self.status_label.setText("%s　共 %d 件%s" % (ref_txt, len(trades), tag))
        row0 = 0
        keys = core.shop_key_items(trades)
        if keys and core.tip_shop_key_enabled():      # 提示 1 开关：每日商店窗口内的钥匙提示
            kn = "、".join("%s ×%s" % (k["name"], k["num"]) for k in keys)
            banner = QLabel("🔑 今日商店刷出钥匙 %d 件：%s" % (len(keys), kn))
            banner.setStyleSheet("font-size: 14px; font-weight: 700; color: %s; padding: 6px 4px;" % self._theme["accent"])
            banner.setWordWrap(True)
            self.grid.addWidget(banner, 0, 0, 1, 3)
            row0 = 1
            # ★ 不在这里写主界面日志：每次打开商店窗/读缓存都会 render 一遍，
            #   会反复刷「商店刷出钥匙」误导用户（真正的提醒在 check_shop_keys / _ui_keys）
        if not trades:
            lbl = QLabel("今天没有商品")
            lbl.setObjectName("cardMuted")
            self.grid.addWidget(lbl, row0, 0)
            return
        COLS = 3
        for c in range(COLS):
            self.grid.setColumnStretch(c, 1)
        for i, t in enumerate(trades, 1):
            if not isinstance(t, dict):
                continue
            card = _ShopCard(t)
            card.setObjectName("shopCard")
            card.clicked.connect(self._open_detail)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 9, 12, 10)
            cl.setSpacing(4)
            top = QHBoxLayout()
            top.setSpacing(10)
            sid = t.get("sell_id")
            sname = str(t.get("sell_name") or "").strip()
            sok = t.get("sell_name_ok")
            if not sname:
                sname = core.prop_name(sid) or ""
                sok = bool(sname)
            sname = core.fix_item_name(sname, sid) or ""   # 缓存/官方代号名称修正
            title = sname if sname else ("物品 #%s" % sid)
            if sname and sok is False:      # 只有接口明确说名字不可信才加 ?（缺字段不算）
                title = "?" + sname
            # ---- 大图（商店售卖的物品） ----
            simgs = t.get("imgs") or ([t.get("img")] if t.get("img") else [])
            if not isinstance(simgs, list):
                simgs = [simgs]
            big = self._make_img(sname, simgs, 64, "itemImg", "…")
            top.addWidget(big, 0, Qt.AlignTop)

            right = QVBoxLayout()
            right.setSpacing(2)
            t1 = QLabel("%d. %s  ×%s" % (i, title, t.get("sell_num")))
            t1.setObjectName("cardTitle")
            t1.setWordWrap(True)
            right.addWidget(t1)
            tid = QLabel("#%s" % sid)
            tid.setObjectName("cardMuted")
            right.addWidget(tid)
            # ---- 兑换物：每行 小图 + 名称 + ×数量 ----
            ex = t.get("exchange") or []
            if not isinstance(ex, list):
                ex = []
            ex_imgs = t.get("ex_imgs") or []
            if not isinstance(ex_imgs, list):
                ex_imgs = []
            exh = QLabel("需要：" if ex else "需要：—")
            exh.setObjectName("cardMuted")
            right.addWidget(exh)
            for i2, e in enumerate(ex):
                if not isinstance(e, dict):
                    continue
                en = str(e.get("name") or "").strip()
                eok = e.get("name_ok")
                if not en:
                    en = core.prop_name(e.get("id")) or ""
                    eok = bool(en)
                en = core.fix_item_name(en, e.get("id")) or ""
                if en and eok is False:
                    en = "?" + en
                erow = QHBoxLayout()
                erow.setSpacing(4)
                u2 = ex_imgs[i2] if i2 < len(ex_imgs) else ""
                th = self._make_img(en, [u2] if u2 else [], 20, "itemSm", "·")
                erow.addWidget(th)
                nl = QLabel(en or ("#%s" % e.get("id")))
                nl.setObjectName("cardText")
                erow.addWidget(nl, 1)
                num = QLabel("×%s" % e.get("num"))
                num.setStyleSheet("color: %s; font-size: 12px; font-weight: 700;" % self._theme["warn"])
                erow.addWidget(num)
                right.addLayout(erow)
            remain, limit = t.get("remain"), t.get("limit")
            sold = (limit is not None and remain == 0)
            st = "剩余 %s/%s" % (remain, limit)
            if t.get("server_total"):
                st += "   全服 %s/%s" % (t.get("server_remain"), t.get("server_total"))
            if sold:
                st += "   （已售罄）"
            stl = QLabel(st)
            stl.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" %
                              (self._theme["err"] if sold else self._theme["ok"]))
            right.addWidget(stl)
            right.addStretch(1)
            top.addLayout(right, 1)
            cl.addLayout(top)
            self.grid.addWidget(card, row0 + (i - 1) // COLS, (i - 1) % COLS)

    def _manual_refresh(self):
        if getattr(self, "_manual_busy", False):
            return
        path = self._cur_path()
        if not path:
            self.status_label.setText("还没有账号，请先点主界面的「🔑 登录账号」或「📋 粘贴 Cookie」")
            return
        if not ask_confirm(
                self, "刷新商店",
                "用当前账号的商店刷新次数刷 1 次？\n\n"
                "⏱ 每次刷新后需等 1 小时才能再刷\n"
                "⏳ 剩余次数以服务器为准，次数用完或冷却中会提示失败\n\n"
                "确定现在刷 1 次吗？", ok_text="现在刷 1 次"):
            return
        # ★ 防连点：刷新一次要等 1 小时，按钮不锁的话连点会并发跑多次、白白消耗刷新次数
        self._manual_busy = True
        try:
            self.btn_manual.setEnabled(False)
        except Exception:
            pass
        self.status_label.setText("正在刷新商店（1 次）…")

        def work():
            try:
                out = subprocess.run([core.PY, os.path.join(core.TOOLS, "aq_refresh_all.py"), path],
                                     cwd=core.TOOLS, capture_output=True, text=True, encoding="utf-8",
                                     errors="replace", timeout=180, creationflags=core.NO_WINDOW,
                                     env=core.tool_env())
                res = None
                for line in reversed((out.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        try:
                            res = json.loads(line)
                        except Exception:
                            res = None
                        break
                try:
                    self._job.done.emit((path, res, (out.stderr or out.stdout or "")[:300]))
                except Exception:
                    pass
            except Exception as e:
                try:
                    self._job.done.emit((path, None, repr(e)))
                except Exception:
                    pass

        threading.Thread(target=work, daemon=True).start()

    def _on_manual_done(self, payload):
        path, res, err = payload
        self._manual_busy = False
        try:
            self.btn_manual.setEnabled(True)
        except Exception:
            pass
        p = self._parent_win
        if not res or not res.get("ok"):
            msg = (res or {}).get("msg") or err or "刷新失败"
            p.append_log("❌ 手动刷新商店失败：%s" % str(msg)[:200])
            self.status_label.setText("❌ 刷新失败：%s" % str(msg)[:120])
            p._ui_status("手动刷新商店失败")
            return
        after = res.get("remain_after")
        nxt = res.get("next_allowed") or ""
        try:
            refreshed = int(res.get("refreshed") or 0)
        except Exception:
            refreshed = 0
        if refreshed < 1:
            # ★ aq_refresh_all.py 在「次数用完 / 冷却中」时也返回 ok=True，但 refreshed=0（一次都没刷）；
            #   之前只看 ok → 明明没刷也提示「刷新成功！剩余 N 次」
            try:
                cd = int(res.get("cooldown_left") or 0)
            except Exception:
                cd = 0
            remain = res.get("remain_before", after)
            if str(remain) == "0":
                msg = "今天刷新次数已用完（剩余 0 次），本次没有刷新"
            elif cd > 0:
                msg = "还在冷却中：还需 %d 分 %d 秒%s，本次没有刷新" % (
                    cd // 60, cd % 60, ("（到 %s 可再刷）" % nxt) if nxt else "")
            else:
                msg = "本次没有刷新（剩余 %s 次）" % remain
            p.append_log("⏳ 手动刷新商店：%s" % msg)
            self.status_label.setText("⏳ " + msg)
            p._ui_status("商店没有刷新：%s" % msg[:40])
            return
        p.append_log("✅ 手动刷新商店成功，剩余 %s 次%s" % (after, ("，下次可刷 %s" % nxt) if nxt else ""))
        # 只让当前账号的商品缓存失效（其他账号缓存不动；key_alert_state.json 不是缓存）
        # 不在这里清空界面列表：refresh(True) 会保留当前列表直到新数据回来再整页替换，
        # 万一重查失败，旧列表还在、界面不会变成「加载失败」空白。
        try:
            core.invalidate_shop_cache(core.cfg_openid(path))
        except Exception:
            pass
        tip = "✅ 刷新成功！剩余 %s 次" % after
        if nxt:
            tip += " · 下次可刷：%s（每次刷完需等 1 小时）" % nxt
        p._ui_status("商店刷新成功，剩余 %s 次" % after)
        if path != self._cur_path():
            # 刷新期间用户切了账号：只提示，不把结果套到别的账号的列表上
            self.status_label.setText(tip)
            return
        self.refresh(True)
        self._manual_tip = tip
        self.status_label.setText(tip)

    def _open_detail(self, trade):
        """点卡片 → 物品详情（库存/限购/描述/图 + 当前市场价 + 成本 + 差价，可刷新价格）。"""
        if not isinstance(trade, dict):
            return
        dlg = ShopDetailDialog(self, trade, self._cur_path())
        dlg.exec()
        dlg.deleteLater()


class _ShopCard(QFrame):
    """可点击的商店卡片：左键按下发 clicked(trade)，打开详情。"""
    clicked = Signal(object)

    def __init__(self, trade):
        super().__init__()
        self._trade = trade
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点击查看物品详情与当前市场价")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self._trade)
        super().mousePressEvent(e)


class ShopDetailDialog(GlassDialog):
    """物品详情面板（对齐小程序详情）：名称/库存/限购/描述/大图 +
    「当前市场最低售价」「所需物当前市场最低价（成本）」「差价」+ 各兑换物价格 + 刷新价格按钮。"""
    prices_ready = Signal(dict)
    img_ready = Signal(str)

    def __init__(self, parent, trade, path):
        super().__init__(parent, "🔍  物品详情", width=600)
        self._trade = trade or {}
        self._path = path
        self._prices = None
        self._busy = False
        t = self._trade
        sid = t.get("sell_id")
        name = core.fix_item_name(str(t.get("sell_name") or "").strip() or (core.prop_name(sid) or ""), sid)
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(18, 14, 18, 16)
        cv.setSpacing(8)
        hr = QHBoxLayout()
        hl = QLabel(name or ("物品 #%s" % sid))
        hl.setObjectName("cardTitle")
        hl.setWordWrap(True)
        hr.addWidget(hl, 1)
        stock = core.shop_stock_text(t.get("server_remain"), t.get("server_total"))
        sl = QLabel("库存：%s" % stock)
        sl.setObjectName("mutedLabel")
        hr.addWidget(sl)
        cv.addLayout(hr)
        ll = QLabel("限购数 %s/%s" % (t.get("remain"), t.get("limit")))
        ll.setObjectName("warnLabel")
        cv.addWidget(ll)
        mr = QHBoxLayout()
        mr.setSpacing(12)
        self.img = QLabel("…")
        self.img.setObjectName("itemImg")
        self.img.setFixedSize(96, 96)
        self.img.setAlignment(Qt.AlignCenter)
        mr.addWidget(self.img, 0, Qt.AlignTop)
        rc = QVBoxLayout()
        rc.setSpacing(4)
        desc = core.prop_desc(sid) or "（暂无描述）"
        dl = QLabel(desc)
        dl.setObjectName("mutedLabel")
        dl.setWordWrap(True)
        rc.addWidget(dl)
        self.lab_sell = QLabel("当前市场最低售价：…")
        self.lab_sell.setObjectName("cardText")
        rc.addWidget(self.lab_sell)
        self.lab_cost = QLabel("所需物当前市场最低价（成本）：…")
        self.lab_cost.setObjectName("cardText")
        rc.addWidget(self.lab_cost)
        self.lab_diff = QLabel("差价（卖 − 成本）：…")
        self.lab_diff.setObjectName("cardText")
        rc.addWidget(self.lab_diff)
        mr.addLayout(rc, 1)
        cv.addLayout(mr)
        exl = QLabel("所需物明细：")
        exl.setObjectName("sectionLabel")
        cv.addWidget(exl)
        self.ex_box = QVBoxLayout()
        self.ex_box.setSpacing(3)
        cv.addLayout(self.ex_box)
        self.lab_price_status = QLabel("")
        self.lab_price_status.setObjectName("mutedLabel")
        self.lab_price_status.setWordWrap(True)
        cv.addWidget(self.lab_price_status)
        self.body.addWidget(card)
        self.footer.addStretch(1)
        self.btn_refresh = _btn("🔄 刷新价格", "smallBtn")
        self.btn_refresh.clicked.connect(self._query_prices)
        self.footer.addWidget(self.btn_refresh)
        c = _btn("关闭", "ghostBtn")
        c.clicked.connect(self.reject)
        self.footer.addWidget(c)
        self.prices_ready.connect(self._on_prices)
        self.img_ready.connect(self._on_img)
        threading.Thread(target=self._load_img, daemon=True).start()
        self._query_prices()

    def _ids(self):
        t = self._trade
        ids = [{"item_id": t.get("sell_id"), "num": t.get("sell_num") or 1}]
        for e in (t.get("exchange") or []):
            if isinstance(e, dict) and e.get("id"):
                ids.append({"item_id": e.get("id"), "num": e.get("num") or 1})
        return [x for x in ids if x.get("item_id")]

    def _query_prices(self):
        if self._busy:
            return
        self._busy = True
        self.btn_refresh.setEnabled(False)
        self.lab_price_status.setText("⏳ 正在查最新市场价…")
        ids, path = self._ids(), self._path

        def work():
            pr = None
            try:
                pr = core.shop_goods_prices(path, ids)
            except Exception:
                pr = None
            try:
                self.prices_ready.emit(pr or {})
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_prices(self, pr):
        self._busy = False
        self.btn_refresh.setEnabled(True)
        self._prices = pr or {}
        t = self._trade
        sid = str(t.get("sell_id"))
        sell = self._prices.get(sid)
        cost = 0
        have_cost = False
        while self.ex_box.count():
            it = self.ex_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for e in (t.get("exchange") or []):
            if not isinstance(e, dict):
                continue
            eid = str(e.get("id"))
            en = core.fix_item_name(str(e.get("name") or "").strip() or (core.prop_name(e.get("id")) or ""), e.get("id"))
            p = self._prices.get(eid)
            if p is not None:
                cost += p
                have_cost = True
            row = QLabel("%s ×%s　市场最低价：%s" % (
                en or ("#%s" % eid), e.get("num"),
                ("{:,}".format(p) if p is not None else "—")))
            row.setObjectName("cardText")
            self.ex_box.addWidget(row)
        if sell is not None:
            self.lab_sell.setText("当前市场最低售价：{:,}".format(sell))
        else:
            self.lab_sell.setText("当前市场最低售价：—（查不到）")
        if have_cost:
            self.lab_cost.setText("所需物当前市场最低价（成本）：{:,}".format(cost))
        else:
            self.lab_cost.setText("所需物当前市场最低价（成本）：—（查不到）")
        if sell is not None and have_cost:
            d = sell - cost
            self.lab_diff.setText("差价（卖 − 成本）：{:+,}".format(d))
            self.lab_diff.setStyleSheet("color: %s; font-weight: 700;" % (
                self._theme["ok"] if d >= 0 else self._theme["err"]))
        else:
            self.lab_diff.setText("差价（卖 − 成本）：—")
        self.lab_price_status.setText(
            "✓ 市场价已更新（%s）· 点「刷新价格」可再查最新" % time.strftime("%H:%M:%S")
            if (sell is not None or have_cost) else "⚠ 市场价查询失败，点「刷新价格」重试")

    def _load_img(self):
        t = self._trade
        sid = t.get("sell_id")
        name = core.fix_item_name(str(t.get("sell_name") or "").strip() or (core.prop_name(sid) or ""), sid)
        urls = t.get("imgs") or ([t.get("img")] if t.get("img") else [])
        fp = ""
        try:
            fp = core.resolve_item_image(name, urls) or ""
        except Exception:
            fp = ""
        try:
            self.img_ready.emit(fp)
        except Exception:
            pass

    def _on_img(self, fp):
        try:
            if fp and os.path.exists(fp):
                pm = QPixmap(fp).scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.img.setPixmap(pm)
            else:
                self.img.setText("无图")
        except Exception:
            pass


# ---------------------------------------------------------------------- 签到奖励
class RewardsDialog(GlassDialog):
    def __init__(self, parent):
        super().__init__(parent, "🏆  签到 / 活跃度奖励", width=980)
        self.accounts = core.load_accounts()
        self._fetch = _Fetch(self)
        self._fetch.done.connect(self._on_data)

        top = QFrame()
        top.setObjectName("glassBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(14, 7, 12, 7)
        tl.setSpacing(8)
        tl.addWidget(QLabel("账号："))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(260)
        for a in self.accounts:
            self.combo.addItem(a["name"])
        if not self.accounts:
            self.combo.addItem("（无账号）")
        tl.addWidget(self.combo)
        self.status_label = QLabel("")
        self.status_label.setObjectName("mutedLabel")
        tl.addWidget(self.status_label, 1)
        b_reload = _btn("🔄 刷新", "smallBtn")
        b_reload.clicked.connect(lambda _c=False: self.refresh())
        tl.addWidget(b_reload)
        self.body.addWidget(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setMinimumHeight(500)
        self.content = QWidget()
        self.content.setObjectName("rewardContent")
        self.vbox = QVBoxLayout(self.content)
        self.vbox.setContentsMargins(4, 4, 8, 6)
        self.vbox.setSpacing(8)
        self.scroll.setWidget(self.content)
        self.body.addWidget(self.scroll, 1)

        self.combo.currentIndexChanged.connect(lambda _i: self.refresh())
        self._init_timer = QTimer(self)
        self._init_timer.setSingleShot(True)
        self._init_timer.timeout.connect(self.refresh)
        self._init_timer.start(140)

    def _clear(self):
        while self.vbox.count():
            it = self.vbox.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
            elif it.layout() is not None:
                self._clear_layout(it.layout())

    def _clear_layout(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
            elif it.layout() is not None:
                self._clear_layout(it.layout())

    def reload_accounts(self):
        """改名/删号后刷新下拉（保留当前选中账号的 openid）。"""
        try:
            cur = core.cfg_openid(self._cur_path())
        except Exception:
            cur = None
        self.accounts = core.load_accounts()
        self.combo.blockSignals(True)
        self.combo.clear()
        for a in self.accounts:
            self.combo.addItem(a["name"])
        if not self.accounts:
            self.combo.addItem("（无账号）")
        idx = 0
        if cur:
            for i, a in enumerate(self.accounts):
                if core.cfg_openid(a["path"]) == cur:
                    idx = i
                    break
        self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)

    def _cur_path(self):
        i = self.combo.currentIndex()
        if 0 <= i < len(self.accounts):
            return self.accounts[i]["path"]
        return None

    def refresh(self):
        path = self._cur_path()
        self._clear()
        if not path:
            self.status_label.setText("")
            l = QLabel("没有账号配置")
            l.setObjectName("warnLabel")
            self.vbox.addWidget(l)
            return
        self.status_label.setText("查询中…")
        self._fetch_path = path

        def work():
            data = core.run_tool_json([os.path.join(core.TOOLS, "aq_rewards_info.py"), path, "--json"], timeout=60)
            try:
                self._fetch.done.emit((path, data))
            except Exception:
                pass      # 对话框已关闭销毁 → 丢弃结果

        threading.Thread(target=work, daemon=True).start()

    def _on_data(self, payload):
        path, data = payload
        if path != getattr(self, "_fetch_path", None):
            return
        self._clear()
        if not isinstance(data, dict) or not data or data.get("error"):
            self.status_label.setText("")
            err_txt = data.get("error") if isinstance(data, dict) else None
            l = QLabel(str(err_txt or "查询失败：没有数据"))
            l.setObjectName("warnLabel")
            l.setWordWrap(True)
            self.vbox.addWidget(l)
            return
        days, today = data.get("signinDays", 0), data.get("isSigninToday", 0)
        score = data.get("activeScore", 0)
        self.status_label.setText("已签 %d 天 · 活跃度 %d" % (days, score))
        t = self._theme
        h1 = QLabel("【签到奖励】已签 %d 天%s" % (days, "（今天已签）" if today else "（今天未签）"))
        h1.setStyleSheet("font-size: 14px; font-weight: 700; color: %s;" % t["accent"])
        self.vbox.addWidget(h1)
        self._add_cards(data.get("sign") or [], "sign")
        h2 = QLabel("【活跃度奖励】当前活跃度 %d" % score)
        h2.setStyleSheet("font-size: 14px; font-weight: 700; color: %s;" % t["accent"])
        self.vbox.addWidget(h2)
        self._add_cards(data.get("week") or [], "week")

    def _icon_path(self, fn):
        if not fn:
            return None
        for p in (os.path.join(core.BASE_DIR, "app", "rewards", fn),
                  os.path.join(core.ASSETS, "rewards", fn)):
            if os.path.exists(p):
                return p
        return None

    def _add_cards(self, items, kind):
        t = self._theme
        if not isinstance(items, list):
            items = []
        wrap = QWidget()
        wrap.setObjectName("rewardGrid")
        grid = QGridLayout(wrap)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        cols = 4
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            st = item.get("state")
            if st == "got":
                btext, bcol = "✅ 已领", t["ok"]
            elif st == "today":
                btext, bcol = "👉 今天", t["warn"]
            elif st == "can":
                btext, bcol = "🎁 可领", t["warn"]
            else:
                btext, bcol = "未领取", t["muted"]
            card = QFrame()
            card.setObjectName("shopCard")
            card.setMinimumHeight(176)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 10)
            cl.setSpacing(3)
            hr = QHBoxLayout()
            head_txt = ("第 %d 天" % item.get("day", 0)) if kind == "sign" else ("活跃度 %d" % item.get("th", 0))
            hl = QLabel(head_txt)
            hl.setObjectName("cardMuted")
            hr.addWidget(hl)
            hr.addStretch(1)
            bl = QLabel(btext)
            bl.setStyleSheet("color: %s; font-size: 11px; font-weight: 700;" % bcol)
            hr.addWidget(bl)
            cl.addLayout(hr)
            icon = QLabel()
            icon.setAlignment(Qt.AlignCenter)
            icon.setFixedHeight(86)
            p = self._icon_path(item.get("icon") or "")
            if p:
                pm = QPixmap(p)
                if not pm.isNull():
                    icon.setPixmap(pm.scaled(84, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                else:
                    icon.setText("（无图）")
            else:
                icon.setText("（无图）")
            cl.addWidget(icon)
            nm = QLabel(str(item.get("name") or ""))
            nm.setWordWrap(True)
            nm.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            nm.setStyleSheet("font-size: 12px;")
            cl.addWidget(nm, 1)
            if kind == "week" and st == "need":
                need = QLabel("还差 %d" % item.get("need", 0))
                need.setObjectName("cardMuted")
                need.setAlignment(Qt.AlignHCenter)
                cl.addWidget(need)
            grid.addWidget(card, i // cols, i % cols)
        self.vbox.addWidget(wrap)


# ---------------------------------------------------------------------- 制造台（只读查看器 · 封存未公布）
# ★ 用户要求：制造台不公布（没说不公布就不公布）；旧版 Tk 科技树与本 Qt 查看器「两种都保留」。
#   因此本类仅保留代码、不在主界面/设置放公开入口；待 UI 美化并经用户同意后再放出。
class CraftDialog(GlassDialog):
    """制造台配方 / 研究成果查看器（只读，封存）。数据用 assets/craft/recipes.json（随新赛季更新）。"""
    TYPES = ["弹药", "装备", "药品", "战术道具"]

    def __init__(self, parent):
        super().__init__(parent, "🛠  制造台", width=920)
        self._recipes = []
        try:
            d = json.load(open(os.path.join(core.ASSETS, "craft", "recipes.json"), encoding="utf-8"))
            self._recipes = d.get("recipes") or []
        except Exception:
            self._recipes = []
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(16, 12, 16, 14)
        cv.setSpacing(8)
        h = QLabel("新赛季数据 · 只读查看：左侧选配方，右侧看研究成果（参考研究分 / 品质）")
        h.setObjectName("mutedLabel")
        h.setWordWrap(True)
        cv.addWidget(h)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.list = QListWidget()
        self.list.setMinimumWidth(280)
        self.list.setIconSize(QSize(36, 36))
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        row.addWidget(self.list, 0)
        row.addWidget(self.view, 1)
        cv.addLayout(row, 1)
        self.body.addWidget(card)
        self.footer.addStretch(1)
        c = _btn("关闭", "ghostBtn")
        c.clicked.connect(self.reject)
        self.footer.addWidget(c)
        self._fill()
        self.list.currentRowChanged.connect(self._show)
        for i in range(self.list.count()):
            if isinstance(self.list.item(i).data(Qt.UserRole), dict):
                self.list.setCurrentRow(i)
                break

    def _icon(self, r):
        p = os.path.join(core.ASSETS, "craft", "img", "img_%s.png" % r.get("formula_id"))
        return QIcon(p) if os.path.exists(p) else QIcon()

    def _fill(self):
        for t in self.TYPES + sorted({r.get("type") for r in self._recipes} - set(self.TYPES)):
            grp = [r for r in self._recipes if r.get("type") == t]
            if not grp:
                continue
            head = QListWidgetItem("── %s ──" % t)
            head.setFlags(Qt.NoItemFlags)
            self.list.addItem(head)
            for r in grp:
                lv = r.get("level")
                txt = "%s%s" % (r.get("Name") or "?", ("  Lv%s" % lv) if lv else "")
                it = QListWidgetItem(self._icon(r), txt)
                it.setData(Qt.UserRole, r)
                self.list.addItem(it)

    def _show(self, row):
        it = self.list.item(row) if row >= 0 else None
        r = it.data(Qt.UserRole) if it is not None else None
        if not isinstance(r, dict):
            self.view.setHtml("")
            return
        acc = self._theme["accent"]
        ok = self._theme["ok"]
        mut = self._theme["muted"]
        lv = r.get("level")
        html = ["<h3 style='color:%s'>%s</h3>" % (acc, r.get("Name") or "?"),
                "<p style='color:%s'>类型：%s%s</p>" % (
                    mut, r.get("type") or "?", ("　等级：Lv%s" % lv) if lv else "")]
        for a in (r.get("affixList") or []):
            stars = "●" * len(a.get("qualitys") or [])
            html.append("<p style='margin:6px 0 2px'><b style='color:%s'>%s</b> "
                        "<span style='color:%s'>%s</span> "
                        "<span style='color:%s'>%s</span></p>" % (
                            ok, a.get("note") or "", acc, stars, mut, a.get("effect_name") or ""))
            for c in (a.get("childrens") or []):
                html.append("<p style='margin:2px 0 2px 18px;color:%s'>· %s "
                            "<span style='color:%s'>研究分 %s / 品质 %s</span><br>"
                            "<span style='color:%s'>%s</span></p>" % (
                                self._theme["text_strong"], c.get("note") or "",
                                acc, c.get("score"), c.get("quality"),
                                mut, (c.get("effect_text") or "").replace("<", "&lt;")))
        self.view.setHtml("".join(html))


# ---------------------------------------------------------------------- 个人赞助
class SponsorDialog(GlassDialog):
    """两步彩蛋：① 真的要赞助我吗？ ② 不用打钱，点个 B 站关注就行。"""
    BILI = "https://space.bilibili.com/3494374512004011"

    def __init__(self, parent):
        super().__init__(parent, "❤  个人赞助", width=460)
        self._step = 1
        self._wrap = QVBoxLayout()
        self._wrap.setSpacing(8)
        self.body.addLayout(self._wrap)
        self._render()

    def _clear_wrap(self):
        while self._wrap.count():
            it = self._wrap.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _render(self):
        self._clear_wrap()
        # 清掉旧 footer 按钮（保留 stretch）
        while self.footer.count():
            it = self.footer.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        big = QLabel("❤" if self._step == 1 else "🙏")
        big.setStyleSheet("font-size: 30px; color: %s;" % self._theme["accent"])
        big.setAlignment(Qt.AlignCenter)
        self._wrap.addWidget(big)
        if self._step == 1:
            t = QLabel("真的要赞助我吗？")
            t.setStyleSheet("font-size: 15px; font-weight: 700;")
            t.setAlignment(Qt.AlignCenter)
            self._wrap.addWidget(t)
            self.footer.addStretch(1)
            okb = _btn("确认", "primaryBtn")
            okb.clicked.connect(lambda: self._goto(2))
            cb = _btn("取消", "ghostBtn")
            cb.clicked.connect(self.reject)
            self.footer.addWidget(okb)
            self.footer.addWidget(cb)
        else:
            t = QLabel("说真的，不用打钱")
            t.setStyleSheet("font-size: 15px; font-weight: 700;")
            t.setAlignment(Qt.AlignCenter)
            self._wrap.addWidget(t)
            d = QLabel("真想支持我的话，帮我点个 B 站关注就行了。\n不花钱，但对我来说比钱实在。")
            d.setObjectName("mutedLabel")
            d.setAlignment(Qt.AlignCenter)
            d.setWordWrap(True)
            self._wrap.addWidget(d)
            u = QLabel("B站：爱玩游戏的鱼干 · UID 3494374512004011")
            u.setObjectName("mutedLabel")
            u.setAlignment(Qt.AlignCenter)
            self._wrap.addWidget(u)
            self.footer.addStretch(1)
            go = _btn("去 B 站关注", "primaryBtn")
            go.clicked.connect(self._follow)
            nb = _btn("下次一定", "ghostBtn")
            nb.clicked.connect(self.reject)
            self.footer.addWidget(go)
            self.footer.addWidget(nb)

    def _goto(self, step):
        self._step = step
        self._render()

    def _follow(self):
        try:
            webbrowser.open(self.BILI)
        except Exception:
            pass
        self.accept()


# ---------------------------------------------------------------------- 粘贴 Cookie
class PasteCookieDialog(GlassDialog):
    def __init__(self, parent):
        super().__init__(parent, "📋  粘贴 Cookie", width=760)
        self._verifying = False
        self._pending = None
        self._fetch = _Fetch(self)
        self._fetch.done.connect(self._on_verified)
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(18, 14, 18, 16)
        cv.setSpacing(7)
        l1 = QLabel("① 把微信/QQ 小程序里的 Cookie 整条粘贴到下面")
        l1.setStyleSheet("font-weight: 700;")
        cv.addWidget(l1)
        l2 = QLabel("格式必须包含：openid=... acctype=qc appid=... access_token=...")
        l2.setObjectName("mutedLabel")
        cv.addWidget(l2)
        self.text = QPlainTextEdit()
        self.text.setObjectName("logView")
        self.text.setFixedHeight(120)
        self.text.setFont(QFont("Consolas", 9))
        self.text.setPlaceholderText("openid=...; acctype=qc; appid=...; access_token=...")
        cv.addWidget(self.text)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("font-size: 12px; color: %s;" % self._theme["muted"])
        cv.addWidget(self.hint)
        howto = ("② 怎么拿到 Cookie？推荐用抓包工具（Fiddler / Charles / mitmproxy）查看 "
                 "comm.ams.game.qq.com 的请求并复制 Cookie 请求头；"
                 "也可以点下面「从抓包记录提取」读本程序抓包留下的 tools\\capture.jsonl；"
                 "或者先点「登录账号」自动抓取（最新临时文件会自动填进来）。")
        h = QLabel(howto)
        h.setObjectName("mutedLabel")
        h.setWordWrap(True)
        cv.addWidget(h)
        self.body.addWidget(card)

        b_ext = _btn("📥 从抓包记录提取", "ghostBtn")
        b_ext.clicked.connect(self._from_capture)
        self.footer.addWidget(b_ext)
        self.footer.addStretch(1)
        c = _btn("取消", "ghostBtn")
        s = _btn("✅ 验证并保存", "primaryBtn")
        c.clicked.connect(self.reject)
        s.clicked.connect(self._save)
        self.footer.addWidget(c)
        self.footer.addWidget(s)
        self._autofill()

    def _set_hint(self, text, kind="muted"):
        col = self._theme.get(kind, self._theme["muted"])
        if kind == "muted":
            col = self._theme["muted"]
        self.hint.setStyleSheet("font-size: 12px; color: %s;" % col)
        self.hint.setText(text)

    def _autofill(self):
        try:
            tmps = glob.glob(os.path.join(core.CONFIG_DIR, "aq_cookie__tmp_*.json"))
            if tmps:
                tmps.sort(key=os.path.getmtime, reverse=True)
                d = json.load(open(tmps[0], encoding="utf-8"))
                if d.get("cookie"):
                    self.text.setPlainText(d["cookie"])
                    self._set_hint("已自动填入最近一次抓到的 Cookie（来自 %s），确认无误可直接保存"
                                   % os.path.basename(tmps[0]), "ok")
        except Exception:
            pass

    def _from_capture(self):
        cap = os.path.join(core.TOOLS, "capture.jsonl")
        best = None
        try:
            for line in open(cap, encoding="utf-8", errors="replace"):
                line = line.strip()
                if not line or "ams.game.qq.com" not in line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                h = r.get("req_headers") or {}
                ck = None
                for k, v in h.items():
                    if str(k).lower() == "cookie":
                        ck = v
                        break
                if ck and "openid=" in ck:
                    best = (r.get("t") or "", ck)
            if best:
                self.text.setPlainText(best[1])
                self._set_hint("已从抓包记录填入（时间 %s）" % best[0], "ok")
            else:
                self._set_hint("抓包记录里没有能找到 Cookie 的 AMS 请求", "err")
        except Exception as e:
            self._set_hint("读抓包记录失败：%r" % (e,), "err")

    def _save(self):
        if getattr(self, "_verifying", False):
            return
        raw = self.text.toPlainText().strip()
        if not raw:
            self._set_hint("请先粘贴 Cookie", "err")
            return
        ck = raw.replace("\n", "").replace("\r", "").replace(", ", "; ").replace(",", ";")
        parts = {}
        for seg in ck.split(";"):
            seg = seg.strip()
            if "=" in seg:
                k, v = seg.split("=", 1)
                parts[k.strip()] = v.strip()
        need = ["openid", "acctype", "appid", "access_token"]
        miss = [k for k in need if not parts.get(k)]
        if miss:
            self._set_hint("缺少字段：%s\n（粘贴的内容里必须同时有这四项）" % "、".join(miss), "err")
            return
        cookie = "; ".join("%s=%s" % (k, parts[k]) for k in need)
        oid = parts["openid"]
        name = "账号_" + oid[:8]
        self._set_hint("正在验证 Cookie…", "muted")
        self._verifying = True
        self._pending = (cookie, oid, name)

        def work():
            tmpj = os.path.join(core.CONFIG_DIR, "_verify_%s.json" % name)
            try:
                os.makedirs(core.CONFIG_DIR, exist_ok=True)
                json.dump({"cookie": cookie, "account": name}, open(tmpj, "w", encoding="utf-8"), ensure_ascii=False)
                res = core.run_tool_json([os.path.join(core.TOOLS, "aq_shop_view.py"), tmpj, "--json"], timeout=90)
            except Exception as e:
                res = {"ok": False, "msg": repr(e)}
            finally:
                try:
                    os.remove(tmpj)
                except Exception:
                    pass
            try:
                self._fetch.done.emit(res or {"ok": False, "msg": "无输出"})
            except Exception:
                pass      # 对话框已关闭销毁 → 丢弃结果

        threading.Thread(target=work, daemon=True).start()

    def _on_verified(self, res):
        self._verifying = False
        pending = getattr(self, "_pending", None)
        if not pending:
            return
        self._pending = None
        cookie, oid, name = pending
        if not res or not bool(res.get("ok")):
            msg = (res or {}).get("msg") or "Cookie 无效或已过期"
            self._set_hint("❌ 这个 Cookie 无效或已过期：%s" % msg, "err")
            return
        path = os.path.join(core.CONFIG_DIR, "aq_cookie_%s.json" % name)
        old = {}
        if os.path.exists(path):
            try:
                old = json.load(open(path, encoding="utf-8"))
            except Exception:
                old = {}
        cfg = {
            "account": old.get("account") or name,
            "alias": old.get("alias") or "",
            "nick": old.get("nick") or "",
            "openid": oid,
            "cookie": cookie,
            "source": "manual paste %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        os.makedirs(core.CONFIG_DIR, exist_ok=True)
        if not core.write_json_atomic(path, cfg, indent=2):
            self._set_hint("❌ 写入账号配置失败：%s" % path, "err")
            self._parent_win.append_log("❌ 写入账号配置失败：%s" % os.path.basename(path))
            return
        self._set_hint("✅ 验证通过，已保存为 %s（openid %s…）" % (name, oid[:8]), "ok")
        p = self._parent_win
        p.append_log("✅ 手动粘贴 Cookie 成功：%s" % os.path.basename(path))
        p.load_accounts()
        p._ui_status("新账号已保存")


# ---------------------------------------------------------------------- 绑定教程
class ImgLabel(QLabel):
    clicked = Signal(str)

    def __init__(self, path):
        super().__init__()
        self._path = path
        self.setCursor(Qt.PointingHandCursor)
        self.setAlignment(Qt.AlignCenter)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self._path)
        super().mouseReleaseEvent(e)


class TutorialDialog(GlassDialog):
    def __init__(self, parent, on_continue=None):
        super().__init__(parent, "📖  绑定教程 · 暗区突围无限小程序", width=860)
        self.idx = 0
        self.on_continue = on_continue
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 14, 20, 16)
        cv.setSpacing(8)
        self.title_label = QLabel("")
        self.title_label.setStyleSheet("font-size: 17px; font-weight: 700; color: %s;" % self._theme["accent"])
        cv.addWidget(self.title_label)
        self.desc_label = QLabel("")
        self.desc_label.setWordWrap(True)
        self.desc_label.setStyleSheet("font-size: 13px; line-height: 155%;")
        cv.addWidget(self.desc_label)
        self.img_row = QHBoxLayout()
        self.img_row.setSpacing(12)
        cv.addLayout(self.img_row, 1)
        hint = QLabel("💡 点图片可以用系统看图程序打开原图 · ← / → 键翻页")
        hint.setObjectName("mutedLabel")
        cv.addWidget(hint)
        self.body.addWidget(card)

        self.btn_prev = _btn("◀ 上一步", "ghostBtn")
        self.btn_next = _btn("下一步 ▶", "ghostBtn")
        self.btn_prev.clicked.connect(lambda: self.go(-1))
        self.btn_next.clicked.connect(lambda: self.go(1))
        self.page_label = QLabel("")
        self.page_label.setObjectName("mutedLabel")
        self.footer.addWidget(self.btn_prev)
        self.footer.addWidget(self.btn_next)
        self.footer.addWidget(self.page_label)
        self.footer.addStretch(1)
        if on_continue is not None:
            self.btn_go = _btn("✅ 我已完成绑定 → 开始登录", "primaryBtn")
            self.btn_go.clicked.connect(self._go_on)
            self.footer.addWidget(self.btn_go)
        else:
            self.btn_go = None
        close_b = _btn("关闭", "ghostBtn")
        close_b.clicked.connect(self.reject)
        self.footer.addWidget(close_b)
        self.render()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self.go(-1)
        elif e.key() == Qt.Key_Right:
            self.go(1)
        else:
            super().keyPressEvent(e)

    def go(self, delta):
        self.idx = max(0, min(len(TUTORIAL_STEPS) - 1, self.idx + delta))
        self.render()

    def _clear_imgs(self):
        while self.img_row.count():
            it = self.img_row.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
            elif it.layout() is not None:
                self._clear_layout(it.layout())

    def _clear_layout(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
            elif it.layout() is not None:
                self._clear_layout(it.layout())

    def render(self):
        title, desc, files = TUTORIAL_STEPS[self.idx]
        self.title_label.setText(title)
        self.desc_label.setText(desc)
        self.page_label.setText("%d / %d" % (self.idx + 1, len(TUTORIAL_STEPS)))
        self._clear_imgs()
        base = os.path.join(os.path.dirname(core.resource_path("app.ico")), "tutorial")
        n = max(1, len(files))
        max_w = 380 if n > 1 else 760
        for fname, lab in files:
            col = QVBoxLayout()
            col.setSpacing(4)
            if lab:
                ll = QLabel(lab)
                ll.setAlignment(Qt.AlignCenter)
                ll.setStyleSheet("font-size: 13px; font-weight: 700; color: %s;" % self._theme["accent"])
                col.addWidget(ll)
            p = os.path.join(base, fname)
            img = ImgLabel(p)
            img.setMinimumHeight(300)
            if os.path.exists(p):
                pm = QPixmap(p)
                if not pm.isNull():
                    img.setPixmap(pm.scaled(max_w, 430, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                else:
                    img.setText("图片加载失败")
            else:
                img.setText("缺少 %s" % fname)
            img.clicked.connect(lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))
            col.addWidget(img, 0, Qt.AlignCenter)
            self.img_row.addLayout(col, 1)
        self.btn_prev.setEnabled(self.idx > 0)
        self.btn_next.setEnabled(self.idx < len(TUTORIAL_STEPS) - 1)
        if self.btn_go is not None:
            if self.idx == len(TUTORIAL_STEPS) - 1:
                self.btn_go.setText("✅ 看完了 → 开始登录（第 6 步）")
            else:
                self.btn_go.setText("✅ 我已完成绑定 → 开始登录")

    def _go_on(self):
        cb = self.on_continue
        self.accept()
        if cb is not None:
            QTimer.singleShot(150, cb)


# ====================================================================== 自定义配色
class ColorPreview(QWidget):
    """自定义三色实时预览（QPainter 直接画，不挂 liquidglass，避免叠层问题）。"""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setMinimumHeight(128)
        self.setMaximumHeight(128)

    def set_cfg(self, cfg):
        self.cfg = cfg
        self.update()

    def paintEvent(self, _e):
        t = theme.custom_from_cfg(self.cfg)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        for i, c in enumerate(t["stops"][:4]):
            g.setColorAt([0.0, 0.36, 0.68, 1.0][i], QColor(c))
        p.fillPath(path, QBrush(g))
        p.save()
        p.setClipPath(path)
        for fx, fy, fr, colhex, alpha in t["glows"]:
            col = QColor(colhex); col.setAlpha(alpha); fade = QColor(colhex); fade.setAlpha(0)
            rg = QRadialGradient(QPointF(w * fx, h * fy), max(w, h) * fr)
            rg.setColorAt(0, col); rg.setColorAt(1, fade)
            p.fillRect(QRectF(0, 0, w, h), QBrush(rg))
        # 标题栏色带
        hb = QColor(t["header_band"]); hb.setAlpha(244)
        p.fillRect(QRectF(0, 0, w, 34), hb)
        line = QColor(t["header_line"]); line.setAlpha(215)
        p.fillRect(QRectF(0, 34, w, 2), line)
        p.setPen(QColor(t["header_text"]))
        f = QFont("Microsoft YaHei UI", 10, QFont.Bold)
        p.setFont(f)
        p.drawText(QRectF(14, 0, w - 28, 34), Qt.AlignVCenter | Qt.AlignLeft, "暗区突围无限小助手 · 标题栏")
        # 模拟玻璃卡片 + 主按钮
        card = QRectF(16, 46, w - 32, h - 62)
        p.setPen(QPen(QColor(255, 255, 255, 120 if t["dark"] else 200), 1))
        p.setBrush(QColor(255, 255, 255, 22 if t["dark"] else 110))
        p.drawRoundedRect(card, 14, 14)
        p.setPen(QColor(t["text_strong"]))
        p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        p.drawText(QRectF(32, 52, 240, 28), Qt.AlignVCenter | Qt.AlignLeft, "玻璃卡片预览")
        btn = QRectF(32, 82, 150, 30)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["primary_bg"]))
        p.drawRoundedRect(btn, 15, 15)
        p.setPen(QColor(t["on_primary"]))
        p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
        p.drawText(btn, Qt.AlignCenter, "▶ 一键全自动")
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 90 if t["dark"] else 190), 1.1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class CustomThemeDialog(GlassDialog):
    PRESETS = [
        ("橙光", "#e8722a", "#f2f4f7", "#0e141d"),
        ("深空蓝", "#60a5fa", "#071226", "#050b1a"),
        ("薄荷", "#2dd4bf", "#04201c", "#021412"),
        ("绯樱", "#f472b6", "#1b0a16", "#12060f"),
        ("琥珀", "#fbbf24", "#1a0f04", "#120902"),
        ("极简白", "#2563eb", "#f7f9fc", "#1e293b"),
    ]

    def __init__(self, parent):
        super().__init__(parent, "🎨  自定义配色", width=620)
        cur = core.load_custom_cfg()

        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(18, 14, 18, 16)
        cv.setSpacing(9)
        cap = QLabel("三色定整套玻璃配色：强调色 / 背景色 / 标题栏色")
        cap.setObjectName("sectionLabel")
        cv.addWidget(cap)

        self.fields = {}
        rows = (("accent", "强调色", "按钮、高亮、选中态"),
                ("bg", "背景色", "主界面底色（深/浅自动适配文字）"),
                ("head_bg", "标题栏色", "顶部标题栏色带"))
        for key, label, hint_text in rows:
            r = QHBoxLayout()
            r.setSpacing(8)
            lab = QLabel(label)
            lab.setFixedWidth(66)
            r.addWidget(lab)
            ed = QLineEdit(cur[key])
            ed.setFixedWidth(96)
            ed.setMaxLength(7)
            ed.setAlignment(Qt.AlignCenter)
            r.addWidget(ed)
            sw = GlassButton()
            sw.setObjectName("swatch")
            sw.setFixedSize(44, 30)
            sw.setCursor(Qt.PointingHandCursor)
            sw.setToolTip("点这里打开调色盘")
            sw.clicked.connect(lambda _c=False, k=key: self._pick_color(k))
            r.addWidget(sw)
            h = QLabel(hint_text)
            h.setObjectName("mutedLabel")
            r.addWidget(h)
            r.addStretch(1)
            cv.addLayout(r)
            self.fields[key] = (ed, sw)
            ed.textChanged.connect(self._refresh)

        prow = QHBoxLayout()
        prow.setSpacing(6)
        plab = QLabel("预设")
        plab.setObjectName("mutedLabel")
        prow.addWidget(plab)
        for name, a, b, hd in self.PRESETS:
            pb = _btn(name, "smallBtn")
            pb.clicked.connect(lambda _c=False, x=(a, b, hd): self._set_cfg({"accent": x[0], "bg": x[1], "head_bg": x[2]}))
            prow.addWidget(pb)
        prow.addStretch(1)
        cv.addLayout(prow)

        self.preview = ColorPreview(cur)
        cv.addWidget(self.preview)
        self.body.addWidget(card)

        # 方案库
        card2 = self.card()
        sv = QVBoxLayout(card2)
        sv.setContentsMargins(18, 12, 18, 14)
        sv.setSpacing(8)
        cap2 = QLabel("我的方案（存进 config\\settings.json → custom_schemes）")
        cap2.setObjectName("sectionLabel")
        sv.addWidget(cap2)
        row = QHBoxLayout()
        row.setSpacing(7)
        self.combo = QComboBox()
        self.combo.setMinimumWidth(160)
        row.addWidget(self.combo, 1)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("方案名（保存时用）")
        self.name_edit.setMaximumWidth(130)
        row.addWidget(self.name_edit)
        b_save = _btn("💾 保存方案", "smallBtn")
        b_del = _btn("🗑 删除", "smallBtn")
        b_save.clicked.connect(self._save_scheme)
        b_del.clicked.connect(self._del_scheme)
        row.addWidget(b_save)
        row.addWidget(b_del)
        sv.addLayout(row)
        self.scheme_hint = QLabel("")
        self.scheme_hint.setObjectName("mutedLabel")
        sv.addWidget(self.scheme_hint)
        self.body.addWidget(card2)
        self.combo.currentIndexChanged.connect(self._load_scheme)
        self._reload_schemes()

        self.footer.addStretch(1)
        cancel = _btn("取消", "ghostBtn")
        apply_btn = _btn("应用并保存", "primaryBtn")
        cancel.clicked.connect(self.reject)
        apply_btn.clicked.connect(self._apply)
        self.footer.addWidget(cancel)
        self.footer.addWidget(apply_btn)
        self._refresh()

    # ---------- 颜色读写 ----------
    def _cfg(self):
        return {k: theme.norm_hex(self.fields[k][0].text(), theme.CUSTOM_DEFAULT[k]) for k in ("accent", "bg", "head_bg")}

    def _set_cfg(self, cfg):
        for k in ("accent", "bg", "head_bg"):
            if k in cfg:
                self.fields[k][0].setText(theme.norm_hex(cfg[k], theme.CUSTOM_DEFAULT[k]))

    def _pick_color(self, key):
        ed, sw = self.fields[key]
        cur = QColor(theme.norm_hex(ed.text(), theme.CUSTOM_DEFAULT[key]))
        col = QColorDialog.getColor(cur, self, "选择%s" % {"accent": "强调色", "bg": "背景色", "head_bg": "标题栏色"}[key])
        if col.isValid():
            ed.setText(col.name().lower())

    def _refresh(self, *_a):
        cfg = self._cfg()
        for k in ("accent", "bg", "head_bg"):
            ed, sw = self.fields[k]
            c = theme.norm_hex(ed.text(), theme.CUSTOM_DEFAULT[k])
            sw.setStyleSheet("QPushButton { background: %s; border: 2px solid rgba(255,255,255,0.55); border-radius: 8px; }"
                             "QPushButton:hover { border: 2px solid #ffffff; background: %s; }" % (c, c))
        try:
            self.preview.set_cfg(cfg)
        except Exception:
            pass

    # ---------- 方案库 ----------
    def _reload_schemes(self, select=None):
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem("（选择已保存方案…）")
        names = []
        for sc in core.load_custom_schemes():
            names.append(sc["name"])
            self.combo.addItem(sc["name"])
        if select and select in names:
            self.combo.setCurrentIndex(names.index(select) + 1)
        self.combo.blockSignals(False)

    def _load_scheme(self, idx):
        if idx <= 0:
            return
        schemes = core.load_custom_schemes()
        if idx - 1 < len(schemes):
            sc = schemes[idx - 1]
            self._set_cfg(sc)
            self.name_edit.setText(sc["name"])

    def _save_scheme(self):
        name = self.name_edit.text().strip() or "我的方案"
        core.save_custom_scheme(name, self._cfg())
        self._reload_schemes(select=name)
        self._parent_win.append_log("💾 自定义配色方案已保存：%s" % name)
        self.scheme_hint.setText("✅ 方案「%s」已保存到 config\\settings.json" % name)

    def _del_scheme(self):
        idx = self.combo.currentIndex()
        if idx <= 0:
            return
        name = self.combo.currentText()
        core.delete_custom_scheme(name)
        self._reload_schemes()
        self._parent_win.append_log("🗑 已删除配色方案：%s" % name)

    def _apply(self):
        cfg = self._cfg()
        core.save_custom_theme(cfg, apply=True)
        parent = self._parent_win
        parent.append_log("🎨 已应用自定义配色：强调 %s · 背景 %s · 标题栏 %s" % (cfg["accent"], cfg["bg"], cfg["head_bg"]))
        self.accept()
        # ★ 先关掉本窗（done() 里已释放玻璃叠层）再换主窗主题，避免两窗叠层重影
        QTimer.singleShot(160, lambda: parent.apply_theme(theme.CUSTOM_ID, save=True))


# ====================================================================== 账号改名/删除
def _read_acc(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


class RenameDialog(GlassDialog):
    def __init__(self, parent):
        super().__init__(parent, "✏️  账号备注名", width=480)
        self.accounts = parent.accounts
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 18)
        cv.setSpacing(8)
        l1 = QLabel("选择账号")
        l1.setObjectName("sectionLabel")
        cv.addWidget(l1)
        self.combo = QComboBox()
        for a in self.accounts:
            self.combo.addItem(a["name"])
        cv.addWidget(self.combo)
        self.lab_which = QLabel("")
        self.lab_which.setObjectName("mutedLabel")
        self.lab_which.setWordWrap(True)
        cv.addWidget(self.lab_which)
        l2 = QLabel("新备注名（留空 = 清除备注）")
        l2.setObjectName("sectionLabel")
        cv.addWidget(l2)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("例如：主号 / 小号")
        cv.addWidget(self.edit)
        self.body.addWidget(card)
        self.combo.currentIndexChanged.connect(self._fill)
        self._fill()
        self.footer.addStretch(1)
        c = _btn("取消", "ghostBtn")
        s = _btn("保存", "primaryBtn")
        c.clicked.connect(self.reject)
        s.clicked.connect(self._save)
        self.footer.addWidget(c)
        self.footer.addWidget(s)

    def _fill(self, *_a):
        i = self.combo.currentIndex()
        if 0 <= i < len(self.accounts):
            p = self.accounts[i]["path"]
            cfg = _read_acc(p)
            self.edit.setText(str(cfg.get("alias") or cfg.get("nick") or ""))
            oid = core.cfg_openid(p) or ""
            self.lab_which.setText("配置文件：%s\nopenid：%s…（改备注后文件名也会带上备注，方便在 config 里认号）" % (
                os.path.basename(p), (oid[:10] if oid else "（无）")))

    def _save(self):
        i = self.combo.currentIndex()
        if not (0 <= i < len(self.accounts)):
            return
        acc = self.accounts[i]
        ok, msg = core.rename_account(acc["path"], self.edit.text())
        parent = self._parent_win
        if ok:
            parent.load_accounts()
            parent.append_log("✏️ 账号备注已保存：%s → 配置文件 %s" % (
                self.edit.text().strip() or "（已清除）", msg))
            self.accept()
        else:
            GlassMessage(self, "保存失败", "写入账号配置失败：\n%s" % msg).exec()


class DeleteDialog(GlassDialog):
    def __init__(self, parent, host=None):
        super().__init__(parent, "🗑  删除账号", width=500)
        # 从设置窗打开时 parent 是设置窗，账号列表/刷新/日志都要回主窗
        self._host = host or parent
        self.accounts = self._host.accounts
        card = self.card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 16, 20, 18)
        cv.setSpacing(8)
        l1 = QLabel("选择要删除的账号")
        l1.setObjectName("sectionLabel")
        cv.addWidget(l1)
        self.combo = QComboBox()
        for a in self.accounts:
            self.combo.addItem(a["name"])
        cv.addWidget(self.combo)
        self.info = QLabel("")
        self.info.setObjectName("mutedLabel")
        self.info.setWordWrap(True)
        cv.addWidget(self.info)
        warn = QLabel("删除后该账号不再参与签到；文件会先备份到 config\\_deleted\\。")
        warn.setObjectName("warnLabel")
        warn.setWordWrap(True)
        cv.addWidget(warn)
        self.body.addWidget(card)
        self.combo.currentIndexChanged.connect(self._show)
        self._show()
        self.footer.addStretch(1)
        c = _btn("取消", "ghostBtn")
        d = _btn("删除", "dangerBtn")
        c.clicked.connect(self.reject)
        d.clicked.connect(self._do)
        self.footer.addWidget(c)
        self.footer.addWidget(d)

    def _show(self, *_a):
        i = self.combo.currentIndex()
        if not (0 <= i < len(self.accounts)):
            return
        f = self.accounts[i]["path"]
        cfg = _read_acc(f)
        oid = core.cfg_openid(f)
        oid_s = (oid[:10] + "…") if oid else "（无 openid）"
        self.info.setText("文件：%s\nopenid：%s\n保存时间：%s" % (
            os.path.basename(f), oid_s, cfg.get("saved_at") or "（未知）"))

    def _do(self):
        i = self.combo.currentIndex()
        if not (0 <= i < len(self.accounts)):
            return
        acc = self.accounts[i]
        ok, msg = core.delete_account(acc["path"])
        parent = self._host
        if ok:
            parent.load_accounts()
            parent.append_log("🗑 已删除账号：%s（备份 → %s）" % (acc["name"], msg))
            self.accept()
        else:
            GlassMessage(self, "删除失败", "删除账号失败：\n%s" % msg).exec()


# ====================================================================== 入口
_BOOTRUN_LABEL = {"boot": "开机跑", "sched": "后台跑"}


def _bootrun_key_text(keys, compact=False):
    """把 check_shop_keys(mark=False) 的结果压成一句短文案（通知正文里说清有什么钥匙）。

    compact=True 给系统通知用：账号只留短名（「91」而不是「91（账号_0B108A3D）」）。
    ★ 系统通知折叠时只露正文第一行，长账号名会把钥匙名挤出可见区。
    """
    by_acc = {}
    for k in (keys or []):
        if not isinstance(k, dict):
            continue
        acc = str(k.get("account") or "")
        if compact and "（" in acc:
            acc = acc.split("（", 1)[0].strip()
        by_acc.setdefault(acc, []).append("%s ×%s" % (k.get("name"), k.get("num")))
    parts = []
    for acc, ns in by_acc.items():
        txt = "、".join(ns[:3]) + ("…" if len(ns) > 3 else "")
        parts.append(("%s：%s" % (acc, txt)) if acc else txt)
        if len(parts) >= 2:
            break
    return " ｜ ".join(parts)


def _bootrun_notify_text(stdout, code, source="sched", keys=None):
    """从 aq_boot_auto.py --json 的输出取最后一条 JSON → 通知标题/正文。

    source=boot（开机后自动跑一遍，Run 键）/ sched（定时静默跑或手动 --bootrun），
    两者标题与正文都明确写「开机跑」或「后台跑」，不再笼统称后台自动跑。
    keys：core.check_shop_keys(mark=False) 的结果，有钥匙就在通知里列出钥匙名。

    ★ 关键信息放最前：Windows 通知折叠时只显示正文第一行（约 15 个汉字）。
      以前正文是「开机跑 · 轻量（任务·活跃度） · 今天 13:42:45 已完成完整流程… · 🔑 刷出钥匙：…」，
      第一行被模式/原因占满，钥匙被挤到截断线以外根本看不到。
      现在：标题带「🔑 刷出 N 件钥匙」，正文第一句就是钥匙名（账号用短名），
      模式/原因等次要信息排到后面。
    """
    label = _BOOTRUN_LABEL.get(source, "后台跑")
    info = None
    for line in reversed((stdout or "").strip().splitlines()):
        t = line.strip()
        if t.startswith("{"):
            try:
                j = json.loads(t)
            except Exception:
                j = None
            if isinstance(j, dict):
                info = j
            break
    ktxt = _bootrun_key_text(keys, compact=True)
    if not isinstance(info, dict):
        if code == 0:
            title, body = "✅ %s完成" % label, "详情见 logs\\aq-bootrun.log"
        else:
            title, body = "⚠ %s失败" % label, "退出码 %s，详情见 logs\\aq-bootrun.log" % code
        if ktxt:
            title += " · 🔑 刷出 %d 件钥匙" % len(keys or [])
            body = "🔑 %s · %s" % (ktxt, body)
        return title, body[:400]
    mode = info.get("mode")
    mtxt = "全套（签到·商店·任务·活跃度）" if mode == "full" else "轻量（任务·活跃度）"
    ok = bool(info.get("ok"))
    reason = str(info.get("reason") or "").strip()
    title = "✅ %s完成" % label if ok else "⚠ %s有异常" % label
    parts = []
    if ktxt:
        title += " · 🔑 刷出 %d 件钥匙" % len(keys or [])
        parts.append("🔑 " + ktxt)
    bad = info.get("cookie_invalid") or []
    if bad:
        parts.append("⚠ Cookie 失效：" + "、".join(str(x) for x in bad[:3]))
    tail = "%s · %s" % (label, mtxt)
    if reason:
        tail += " · " + reason
    elif not ok:
        tail += " · 有步骤失败，详情见日志"
    parts.append(tail)
    return title, " · ".join(parts)[:400]


def _bootrun_notify_source(argv):
    """判断这次静默跑是「开机跑」还是「后台跑」：优先看启动命令里的 --src 标记。

    旧版 Run 键 / 计划任务没有标记时，用系统开机时长兜底（开机 15 分钟内算开机跑）。
    """
    a = " ".join(str(x) for x in (argv or []))
    if "--src=boot" in a:
        return "boot"
    if "--src=sched" in a:
        return "sched"
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetTickCount64.restype = ctypes.c_ulonglong
        up = k.GetTickCount64() / 1000.0
        if 0 < up < 900:
            return "boot"
    except Exception:
        pass
    return "sched"


def _run_bootrun_cli(argv=None):
    """--bootrun：开机跑 / 后台静默跑一次（完全无窗口），写 logs/aq-bootrun.log；
    跑完按设置里的「后台 / 开机跑完成通知」发 Windows 系统通知 或 iOS 顶部大通知（或关闭）。
    通知会明确说是开机跑还是后台跑，并把刷出的钥匙名字带上。"""
    tool = os.path.join(core.TOOLS, "aq_boot_auto.py")
    log = os.path.join(core.LOG_DIR, "aq-bootrun.log")

    def _wlog(text):
        try:
            os.makedirs(core.LOG_DIR, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(text)
        except Exception:
            pass

    out = ""
    rc = 1
    if not os.path.exists(tool):
        _wlog("[%s] qt-bootrun: 找不到 aq_boot_auto.py\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    else:
        # ★ 开跑前先等网络就绪：开机那一刻常常还没连上网，直接跑业务请求全失败，
        #   等于白跑一趟还弹「开机跑有异常」。按用户要求不设上限，一直等到有网再跑。
        #   等待期间不调用 aq_boot_auto.py，所以 run_history 不会被写上 full_at，
        #   万一中途被系统终止，下次触发照样跑全套，不会误判成「今天已跑过」。
        if not core.net_ready():
            _wlog("[%s] qt-bootrun: 还没连上网，开始等网络就绪（每 5 秒探一次 %s，不设上限）\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), core.NET_PROBE_HOST))
            _mark = {"m": 0}

            def _tick(sec, n):
                # 每分钟记一条，既能看出还在等，又不把日志刷屏
                if sec // 60 > _mark["m"]:
                    _mark["m"] = sec // 60
                    _wlog("[%s] qt-bootrun: 仍在等网络，已等 %d 秒（探测 %d 次）\n" % (
                        time.strftime("%Y-%m-%d %H:%M:%S"), sec, n))

            core.wait_for_network(interval=5.0, on_tick=_tick)
            _wlog("[%s] qt-bootrun: 网络已就绪，开始执行\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        try:
            r = subprocess.run([core.PY, tool, "--json", "--no-popup"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=1800,
                               creationflags=core.NO_WINDOW, env=core.tool_env())
            out = r.stdout or ""
            rc = r.returncode
            _wlog("[%s] qt-bootrun exit=%s\n%s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), rc, out[-3000:]))
        except subprocess.TimeoutExpired:
            _wlog("[%s] qt-bootrun 超时（>30 分钟），已放弃等待\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception as e:
            _wlog("[%s] qt-bootrun 异常：%r\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), e))
    # 后台 / 开机跑完成通知（3=Windows 系统通知 / 4=iOS 顶部大通知 / 关闭）
    try:
        style = core.bootrun_notify_style()
        if style != "off":
            src = _bootrun_notify_source(argv)
            keys = []
            try:
                # 只看一眼，不消耗当天「已提醒」状态（主界面钥匙弹窗还能照常弹）
                keys = core.check_shop_keys(mark=False, timeout=25) or []
            except Exception:
                keys = []
            if keys:
                _wlog("[%s] qt-bootrun %s 检测到钥匙 %d 件：%s\n" % (
                    time.strftime("%Y-%m-%d %H:%M:%S"), _BOOTRUN_LABEL.get(src, src),
                    len(keys), _bootrun_key_text(keys)))
            title, body = _bootrun_notify_text(out, rc, src, keys)
            # ★ 不论屏幕上用哪种样式，都先静默留一份进 Windows 通知中心。
            #   以前只有 win 样式留档，选「iOS 顶部大通知」时通知中心是空的，
            #   跑完想回头查跑成什么样都查不到；前台全屏时 iOS 通知还不弹，
            #   等于一点痕迹都不留。留档与屏幕样式解耦，两边都不会漏。
            archived = False
            try:
                archived = core.send_windows_toast(title, body, quiet=True)
            except Exception:
                archived = False
            _wlog("[%s] qt-bootrun: 通知中心留档%s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"),
                "成功" if archived else "失败（PowerShell / 通知服务不可用）"))
            if style == "ios":
                _show_ios_toast_blocking(title, body)
            else:
                # 屏幕上用自绘右下角通知展示完整内容（系统那条已静默留档，不弹不可点）
                _show_win_toast_blocking(title, body)
    except Exception:
        pass
    return rc


_INSTANCE_MUTEX = None


def _acquire_instance_mutex():
    """计划任务弹窗跑（--schedrun）单实例：已有实例就退出，不重复开窗跑。"""
    global _INSTANCE_MUTEX
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, "AQ_DailySign_SingleInstance")
        held = (k32.GetLastError() == 183)
        if h:
            _INSTANCE_MUTEX = h
        return held
    except Exception:
        return False


def _activate_existing_window():
    """通知中心点通知时若程序已在跑：把已有主窗口还原并置前，而不是再开一个。"""
    try:
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.FindWindowW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        hwnd = int(u.FindWindowW(None, "AQ Helper · 自动签到") or 0)
        if not hwnd:
            return False
        u.ShowWindow(ctypes.c_void_p(hwnd), 9)      # SW_RESTORE
        u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        u.SetForegroundWindow(ctypes.c_void_p(hwnd))
        return True
    except Exception:
        return False


SPLASH_MS_DEFAULT = 1600
SPLASH_MS_MIN = 400
SPLASH_MS_MAX = 5000
SPLASH_FADE_MS = 240


def splash_ms_of(st):
    """加载画面「至少」停留多久（毫秒）。老配置没这个键就走默认，脏值夹回合法区间。"""
    try:
        v = int((st or {}).get("splash_ms", SPLASH_MS_DEFAULT))
    except Exception:
        v = SPLASH_MS_DEFAULT
    return max(SPLASH_MS_MIN, min(SPLASH_MS_MAX, v))


def _fade_out_splash(splash, win):
    """加载画面淡出后再收掉，跟其它窗口一样别硬切。"""
    try:
        anim = QVariantAnimation(splash)
        anim.setDuration(SPLASH_FADE_MS)
        anim.setEasingCurve(QEasingCurve.InOutQuad)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.valueChanged.connect(lambda v: splash.setWindowOpacity(float(v)))

        def _done():
            try:
                splash.finish(win)
                splash.deleteLater()
            except Exception:
                pass

        anim.finished.connect(_done)
        splash._fade_anim = anim  # 保住引用，不然动画对象被回收就不动了
        anim.start()
    except Exception:
        try:
            splash.finish(win)
            splash.deleteLater()
        except Exception:
            pass


SPLASH_W, SPLASH_H = 420, 170


def _splash_pixmap(pct, text):
    """画一帧加载画面：玻璃感深色卡片 + logo + 名称 + 0→100 进度条与百分比。"""
    pm = QPixmap(SPLASH_W, SPLASH_H)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(1, 1, SPLASH_W - 2, SPLASH_H - 2), 18, 18)
    g = QLinearGradient(0, 0, 0, SPLASH_H)
    g.setColorAt(0, QColor(38, 44, 66, 245))
    g.setColorAt(1, QColor(22, 26, 42, 248))
    p.fillPath(path, QBrush(g))
    p.setPen(QPen(QColor(255, 255, 255, 50), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    ico = QPixmap(core.resource_path("app_icon_76.png"))
    if ico.isNull():
        ico = QPixmap(core.resource_path("app_icon_38.png"))
    if not ico.isNull():
        ico = ico.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap(28, 34, ico)
    p.setPen(QColor("#ffffff"))
    f = QFont("Microsoft YaHei UI", 15)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(110, 32, 290, 34), int(Qt.AlignVCenter | Qt.AlignLeft), "暗区突围无限小助手")
    p.setFont(QFont("Microsoft YaHei UI", 10))
    p.setPen(QColor(200, 210, 235, 200))
    p.drawText(QRectF(110, 68, 230, 24), int(Qt.AlignVCenter | Qt.AlignLeft), str(text))
    pct = max(0.0, min(100.0, float(pct)))
    p.setPen(QColor("#ffffff"))
    fb = QFont("Microsoft YaHei UI", 10)
    fb.setBold(True)
    p.setFont(fb)
    p.drawText(QRectF(330, 68, 62, 24), int(Qt.AlignVCenter | Qt.AlignRight), "%d%%" % int(round(pct)))
    # 进度槽 + 进度条
    track = QRectF(28, 122, SPLASH_W - 56, 8)
    tp = QPainterPath()
    tp.addRoundedRect(track, 4, 4)
    p.fillPath(tp, QBrush(QColor(255, 255, 255, 38)))
    w = track.width() * pct / 100.0
    if w > 0.5:
        bp = QPainterPath()
        bp.addRoundedRect(QRectF(track.x(), track.y(), max(8.0, w), track.height()), 4, 4)
        bg = QLinearGradient(track.x(), 0, track.x() + track.width(), 0)
        bg.setColorAt(0, QColor(120, 170, 255))
        bg.setColorAt(1, QColor(180, 140, 255))
        p.fillPath(bp, QBrush(bg))
    p.end()
    return pm


class _SplashProgress(QObject):
    """加载画面进度：真实里程碑打底，剩余「至少停留」时间里平滑推到 100 再淡出。

    里程碑只升不降；收尾段用 ease-out，不会出现「卡在 99% 半天再啪一下」。
    """
    TICK_MS = 40

    def __init__(self, sp, stay_ms):
        super().__init__(sp)
        self._sp = sp
        self._win = None
        self._pct = 0.0
        self._floor = 0.0
        self._text = "正在启动…"
        self._stay = max(0, int(stay_ms))
        self._t0 = time.perf_counter()
        self._ramp_ms = 1.0
        self._from = 0.0
        self._end_start = self._t0
        self._done = False
        self._timer = QTimer(self)
        self._timer.setInterval(self.TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._render()

    def stage(self, pct, text):
        self._floor = max(self._floor, float(pct))
        self._pct = max(self._pct, self._floor)
        self._text = str(text)
        self._render()

    def run_to_end(self, win):
        self._win = win
        self._end_start = time.perf_counter()
        left = self._stay - (self._end_start - self._t0) * 1000.0
        self._ramp_ms = max(120.0, left)
        self._from = self._pct
        self._timer.start()

    def _tick(self):
        k = min(1.0, (time.perf_counter() - self._end_start) * 1000.0 / self._ramp_ms)
        e = 1.0 - (1.0 - k) ** 3
        self._pct = self._from + (100.0 - self._from) * e
        if k >= 1.0:
            self._timer.stop()
            self._pct = 100.0
            self._text = "准备就绪"
            self._render()
            if not self._done:
                self._done = True
                _fade_out_splash(self._sp, self._win)
            return
        self._render()

    def _render(self):
        try:
            self._sp.setPixmap(_splash_pixmap(self._pct, self._text))
            self._sp.repaint()
        except Exception:
            pass


def _make_splash():
    """启动加载画面（设置里「启动时显示加载画面」开关控制）。"""
    try:
        from PySide6.QtWidgets import QSplashScreen
        sp = QSplashScreen(_splash_pixmap(0, "正在启动…"))
        sp.setWindowTitle("AQ Helper · 暗区突围无限小助手")
        sp.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        return sp
    except Exception:
        return None


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if "--bootrun" in argv or "--silent" in argv:
        return _run_bootrun_cli(argv)
    sched = "--schedrun" in argv
    if sched and _acquire_instance_mutex():
        return 0
    # 通知中心点通知（aqhelper:// → --from-toast）：已在跑就置前已有窗口，不再开新窗
    if "--from-toast" in argv and _acquire_instance_mutex():
        _activate_existing_window()
        return 0
    # ★ 普通 GUI 也持有单实例 mutex（同旧 Tk 版）：程序已开着时，计划任务「弹窗跑」
    #   的 --schedrun 才能检测到已有实例直接退出，不会重复开窗跑任务
    _acquire_instance_mutex()
    preview = "--ui-preview" in argv
    app = QApplication(argv)
    app.setApplicationName("暗区突围无限小助手")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    splash = None
    prog = None
    if not preview and not sched and bool(core.load_settings().get("splash_enabled", True)):
        splash = _make_splash()
        if splash is not None:
            splash.show()
            app.processEvents()
            prog = _SplashProgress(splash, splash_ms_of(core.load_settings()))
            prog.stage(10, "读取配置…")
            app.processEvents()
    if prog is not None:
        prog.stage(24, "准备界面…")
        app.processEvents()
    win = MainWindow(preview=preview)
    if sched:
        win._sched_mode = True
    if prog is not None:
        prog.stage(72, "界面就绪…")
        app.processEvents()
    win.show()
    if prog is not None:
        # 以前是主窗一 show 就 finish，加载画面实际只可见 ~550ms，一闪而过。
        # 现在补足「至少停留」，进度平滑推到 100% 再淡出；主窗准备得慢就不额外等。
        prog.stage(88, "即将进入主界面…")
        app.processEvents()
        prog.run_to_end(win)
    win.start_startup_checks()
    if sched:
        QTimer.singleShot(900, win.run_sched)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
