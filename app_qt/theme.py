# -*- coding: utf-8 -*-
"""液态玻璃配色变体（全站统一玻璃风 · 5 款）。

每套变体 = 背景渐变 + 柔光团 + 文字/控件配色 + liquidglass 光学参数。
Qt 侧用 QPainter 画渐变与光团；liquidglass 负责卡片/按钮/弹窗的真折射。
"""

# 默认光学参数（D3D11 着色器）：折射率 / 厚度 / 边缘斜面 / 色散 / 模糊 / 高光 / 吸收
DEFAULT_GLASS_PARAMS = dict(
    ior=1.78, thick=62.0, bevel=38.0, disp=0.085, blur=0.46,
    spec=1.75, absorb=0.25, merge=0.0, shadow=0.0,
)

THEMES = {
    "glass": {
        "id": "glass", "name": "深空玻璃", "short": "深空",
        "desc": "深空蓝 · 冷光折射", "dark": True,
        "stops": ["#050a18", "#0a1f4d", "#2a1a78", "#7a1d63"],
        "glows": [
            (0.84, 0.06, 0.56, "#3b82f6", 150),
            (0.06, 0.52, 0.52, "#8b5cf6", 120),
            (0.52, 1.02, 0.46, "#0ea5e9", 95),
        ],
        "accent": "#7dd3fc", "accent_soft": "#60a5fa",
        "text": "#f5f9ff", "text_strong": "#ffffff", "muted": "rgba(219,234,254,0.66)",
        "primary_bg": "#2563eb", "primary_hover": "#3b82f6",
        "soft_bg": "#1e3a8a", "ghost_bg": "#1e293b",
        "card_bg": "rgba(255,255,255,0.075)", "card_border": "rgba(255,255,255,0.22)",
        "bar_bg": "rgba(255,255,255,0.065)", "bar_border": "rgba(255,255,255,0.18)",
        "console_bg": "rgba(3,8,22,0.58)", "console_fg": "#dbeafe",
        "input_bg": "rgba(4,10,26,0.60)", "input_border": "rgba(147,197,253,0.35)",
        "chip_bg": "rgba(255,255,255,0.10)", "chip_active": "rgba(96,165,250,0.55)",
        "ok": "#34d399", "warn": "#fbbf24", "err": "#fb7185", "dim": "rgba(191,219,254,0.45)",
        "title_hover": "rgba(255,255,255,0.16)", "close_hover": "#e81123",
    },
    "glass_aurora": {
        "id": "glass_aurora", "name": "极光玻璃", "short": "极光",
        "desc": "青绿极光 · 极地玻璃", "dark": True,
        "stops": ["#02110f", "#053a33", "#0b5e63", "#1d3b9c"],
        "glows": [
            (0.82, 0.08, 0.56, "#2dd4bf", 155),
            (0.05, 0.58, 0.52, "#22c55e", 110),
            (0.55, 1.02, 0.46, "#38bdf8", 95),
        ],
        "accent": "#5eead4", "accent_soft": "#2dd4bf",
        "text": "#f0fdfa", "text_strong": "#ffffff", "muted": "rgba(204,251,241,0.66)",
        "primary_bg": "#0d9488", "primary_hover": "#14b8a6",
        "soft_bg": "#115e59", "ghost_bg": "#134e4a",
        "card_bg": "rgba(255,255,255,0.075)", "card_border": "rgba(153,246,228,0.22)",
        "bar_bg": "rgba(255,255,255,0.06)", "bar_border": "rgba(153,246,228,0.18)",
        "console_bg": "rgba(2,14,13,0.58)", "console_fg": "#ccfbf1",
        "input_bg": "rgba(2,14,13,0.60)", "input_border": "rgba(94,234,212,0.35)",
        "chip_bg": "rgba(255,255,255,0.10)", "chip_active": "rgba(45,212,191,0.50)",
        "ok": "#4ade80", "warn": "#fbbf24", "err": "#fb7185", "dim": "rgba(167,243,208,0.45)",
        "title_hover": "rgba(255,255,255,0.16)", "close_hover": "#e81123",
    },
    "glass_rose": {
        "id": "glass_rose", "name": "绯樱玻璃", "short": "绯樱",
        "desc": "绯樱磨砂 · 暖紫玻璃", "dark": True,
        "stops": ["#17050f", "#45115a", "#a61e63", "#f06292"],
        "glows": [
            (0.84, 0.06, 0.56, "#f472b6", 150),
            (0.05, 0.56, 0.52, "#c084fc", 120),
            (0.52, 1.02, 0.46, "#fb7185", 100),
        ],
        "accent": "#f9a8d4", "accent_soft": "#f472b6",
        "text": "#fff5fa", "text_strong": "#ffffff", "muted": "rgba(252,231,243,0.68)",
        "primary_bg": "#db2777", "primary_hover": "#ec4899",
        "soft_bg": "#831843", "ghost_bg": "#3b1030",
        "card_bg": "rgba(255,255,255,0.08)", "card_border": "rgba(251,207,232,0.24)",
        "bar_bg": "rgba(255,255,255,0.065)", "bar_border": "rgba(251,207,232,0.20)",
        "console_bg": "rgba(20,4,14,0.58)", "console_fg": "#fce7f3",
        "input_bg": "rgba(20,4,14,0.60)", "input_border": "rgba(249,168,212,0.35)",
        "chip_bg": "rgba(255,255,255,0.10)", "chip_active": "rgba(244,114,182,0.50)",
        "ok": "#4ade80", "warn": "#fbbf24", "err": "#fda4af", "dim": "rgba(251,207,232,0.46)",
        "title_hover": "rgba(255,255,255,0.16)", "close_hover": "#e81123",
    },
    "glass_amber": {
        "id": "glass_amber", "name": "琥珀玻璃", "short": "琥珀",
        "desc": "暖金柔光 · 琥珀玻璃", "dark": True,
        "stops": ["#150b03", "#4a1d08", "#a8420c", "#eab308"],
        "glows": [
            (0.84, 0.06, 0.56, "#fbbf24", 150),
            (0.05, 0.56, 0.52, "#f97316", 125),
            (0.52, 1.02, 0.46, "#fde047", 90),
        ],
        "accent": "#fcd34d", "accent_soft": "#fbbf24",
        "text": "#fffbeb", "text_strong": "#ffffff", "muted": "rgba(254,243,199,0.68)",
        "primary_bg": "#d97706", "primary_hover": "#f59e0b",
        "soft_bg": "#78350f", "ghost_bg": "#3b1d08",
        "card_bg": "rgba(255,255,255,0.075)", "card_border": "rgba(253,230,138,0.24)",
        "bar_bg": "rgba(255,255,255,0.06)", "bar_border": "rgba(253,230,138,0.20)",
        "console_bg": "rgba(18,8,2,0.58)", "console_fg": "#fef3c7",
        "input_bg": "rgba(18,8,2,0.60)", "input_border": "rgba(252,211,77,0.35)",
        "chip_bg": "rgba(255,255,255,0.10)", "chip_active": "rgba(251,191,36,0.50)",
        "ok": "#4ade80", "warn": "#fde047", "err": "#fb7185", "dim": "rgba(253,230,138,0.46)",
        "title_hover": "rgba(255,255,255,0.16)", "close_hover": "#e81123",
    },
    "glass_frost": {
        "id": "glass_frost", "name": "冰霜玻璃", "short": "冰霜",
        "desc": "冰霜白银 · 浅色磨砂玻璃", "dark": False,
        "stops": ["#eef5ff", "#d4e4fb", "#aec8f3", "#e6efff"],
        "glows": [
            (0.84, 0.06, 0.56, "#ffffff", 200),
            (0.05, 0.56, 0.52, "#93c5fd", 120),
            (0.52, 1.02, 0.46, "#c4b5fd", 90),
        ],
        "accent": "#1d4ed8", "accent_soft": "#3b82f6",
        "text": "#0b1b33", "text_strong": "#061226", "muted": "rgba(15,38,68,0.66)",
        "primary_bg": "#2563eb", "primary_hover": "#3b82f6",
        "soft_bg": "#93c5fd", "ghost_bg": "#dbeafe",
        "card_bg": "rgba(255,255,255,0.42)", "card_border": "rgba(255,255,255,0.78)",
        "bar_bg": "rgba(255,255,255,0.36)", "bar_border": "rgba(255,255,255,0.70)",
        "console_bg": "rgba(238,246,255,0.52)", "console_fg": "#0f2338",
        "input_bg": "rgba(255,255,255,0.52)", "input_border": "rgba(37,99,235,0.30)",
        "chip_bg": "rgba(255,255,255,0.45)", "chip_active": "rgba(59,130,246,0.28)",
        "ok": "#15803d", "warn": "#b45309", "err": "#dc2626", "dim": "rgba(15,38,68,0.45)",
        "title_hover": "rgba(15,38,68,0.10)", "close_hover": "#e81123",
    },
}

ORDER = ["glass", "glass_aurora", "glass_rose", "glass_amber", "glass_frost"]
DEFAULT_ID = "glass"
CUSTOM_ID = "custom"
CUSTOM_DEFAULT = {"accent": "#e8722a", "bg": "#f2f4f7", "head_bg": "#0e141d", "name": "自定义配色"}
_CUSTOM = None


# ---------------------------------------------------------------- 自定义配色
def _rgb(h):
    h = str(h or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except Exception:
        return 0, 0, 0


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(c1, c2, t):
    a, b = _rgb(c1), _rgb(c2)
    t = max(0.0, min(1.0, float(t)))
    return _hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def luma(c):
    r, g, b = _rgb(c)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def norm_hex(v, fallback):
    s = str(v or "").strip()
    if not s.startswith("#"):
        s = "#" + s
    if len(s) == 4 and all(ch in "0123456789abcdefABCDEF" for ch in s[1:]):
        s = "#" + "".join(ch * 2 for ch in s[1:])
    if len(s) == 7 and all(ch in "0123456789abcdefABCDEF" for ch in s[1:]):
        return s.lower()
    return fallback


def custom_cfg(raw=None):
    raw = raw if isinstance(raw, dict) else {}
    return {
        "accent": norm_hex(raw.get("accent"), CUSTOM_DEFAULT["accent"]),
        "bg": norm_hex(raw.get("bg"), CUSTOM_DEFAULT["bg"]),
        "head_bg": norm_hex(raw.get("head_bg"), CUSTOM_DEFAULT["head_bg"]),
        "name": str(raw.get("name") or "").strip() or CUSTOM_DEFAULT["name"],
    }


def custom_from_cfg(raw=None):
    """用 3 个主色（强调色 / 背景色 / 标题栏色）推导出整套玻璃主题。"""
    cfg = custom_cfg(raw)
    accent, bg, head = cfg["accent"], cfg["bg"], cfg["head_bg"]
    dark = luma(bg) < 0.5
    on_primary = "#0b1220" if luma(accent) > 0.64 else "#ffffff"
    head_dark = luma(head) < 0.5
    if dark:
        stops = [mix(head, bg, 0.25), mix(bg, accent, 0.16), mix(bg, accent, 0.36), mix(bg, head, 0.35)]
        glows = [
            (0.84, 0.06, 0.56, accent, 140),
            (0.06, 0.55, 0.52, mix(head, accent, 0.45), 110),
            (0.52, 1.02, 0.46, mix(accent, "#ffffff", 0.25), 85),
        ]
        text, text_strong = "#f5f9ff", "#ffffff"
        muted, dim = "rgba(225,235,255,0.66)", "rgba(200,215,245,0.45)"
        card_bg, card_border = "rgba(255,255,255,0.075)", "rgba(255,255,255,0.22)"
        bar_bg, bar_border = "rgba(255,255,255,0.065)", "rgba(255,255,255,0.18)"
        console_bg, console_fg = "rgba(4,8,20,0.58)", mix(accent, "#ffffff", 0.72)
        input_bg, input_border = "rgba(4,10,26,0.60)", mix(accent, "#ffffff", 0.35)
        chip_bg, chip_active = "rgba(255,255,255,0.10)", mix(accent, bg, 0.25)
        soft_bg, ghost_bg = mix(bg, accent, 0.42), mix(bg, accent, 0.22)
        ok, warn, err = "#34d399", "#fbbf24", "#fb7185"
        title_hover = "rgba(255,255,255,0.16)"
    else:
        stops = [mix(bg, "#ffffff", 0.30), bg, mix(bg, accent, 0.18), mix(bg, accent, 0.40)]
        glows = [
            (0.84, 0.06, 0.56, mix(accent, "#ffffff", 0.25), 105),
            (0.06, 0.55, 0.52, mix(bg, head, 0.35), 85),
            (0.52, 1.02, 0.46, mix(accent, "#ffffff", 0.45), 90),
        ]
        text, text_strong = "#0b1b33", "#061226"
        muted, dim = "rgba(15,38,68,0.66)", "rgba(15,38,68,0.45)"
        card_bg, card_border = "rgba(255,255,255,0.45)", "rgba(255,255,255,0.82)"
        bar_bg, bar_border = "rgba(255,255,255,0.38)", "rgba(255,255,255,0.74)"
        console_bg, console_fg = "rgba(255,255,255,0.55)", "#0f2338"
        input_bg, input_border = "rgba(255,255,255,0.55)", mix(accent, "#ffffff", 0.25)
        chip_bg, chip_active = "rgba(255,255,255,0.46)", mix(accent, "#ffffff", 0.52)
        soft_bg, ghost_bg = mix(bg, accent, 0.30), mix(bg, accent, 0.15)
        ok, warn, err = "#15803d", "#b45309", "#dc2626"
        title_hover = "rgba(15,38,68,0.10)"
    return {
        "id": CUSTOM_ID, "name": cfg["name"], "short": "自定义",
        "desc": "自定义三色 · 玻璃配色", "dark": dark,
        "stops": stops, "glows": glows,
        "header_band": head,
        "header_text": "#ffffff" if head_dark else "#0b1b33",
        "header_sub": mix(head, "#ffffff" if head_dark else "#000000", 0.65),
        "header_line": accent,
        "accent": accent, "accent_soft": mix(accent, "#ffffff", 0.28),
        "on_primary": on_primary,
        "text": text, "text_strong": text_strong, "muted": muted, "dim": dim,
        "primary_bg": accent, "primary_hover": mix(accent, "#ffffff", 0.16),
        "soft_bg": soft_bg, "ghost_bg": ghost_bg,
        "card_bg": card_bg, "card_border": card_border,
        "bar_bg": bar_bg, "bar_border": bar_border,
        "console_bg": console_bg, "console_fg": console_fg,
        "input_bg": input_bg, "input_border": input_border,
        "chip_bg": chip_bg, "chip_active": chip_active,
        "ok": ok, "warn": warn, "err": err,
        "title_hover": title_hover, "close_hover": "#e81123",
        "_cfg": cfg,
    }


def register_custom(raw=None):
    global _CUSTOM
    _CUSTOM = custom_from_cfg(raw)
    return _CUSTOM


def get(tid):
    if tid == CUSTOM_ID:
        return _CUSTOM or register_custom(None)
    return THEMES.get(tid) or THEMES[DEFAULT_ID]


def normalize(tid):
    """旧配置里的 aq/classic 等统一落到深空玻璃；custom 保留。"""
    if tid in THEMES or tid == CUSTOM_ID:
        return tid
    return DEFAULT_ID


def short(tid):
    return get(tid)["short"]


def to_qcolor(spec):
    """把 #rrggbb / rgba(...) 转成 QColor。"""
    from PySide6.QtGui import QColor
    if isinstance(spec, QColor):
        return QColor(spec)
    s = str(spec or "").strip()
    if s.startswith("rgba(") and s.endswith(")"):
        parts = [p.strip() for p in s[5:-1].split(",")]
        if len(parts) == 4:
            r, g, b = (int(float(x)) for x in parts[:3])
            a = parts[3]
            alpha = float(a[:-1]) / 100.0 if a.endswith("%") else float(a)
            return QColor(r, g, b, max(0, min(255, int(round(alpha * 255)))))
    c = QColor(s)
    return c if c.isValid() else QColor("#ffffff")
