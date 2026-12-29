# -*- coding: utf-8 -*-
"""界面主题系统：一套语义色板 + ttk 样式 + 主题缩略图。

设计约定
--------
1. 界面代码不再写死颜色，全部读语义角色（head_bg / card / accent / ...），
   换主题 = 换一份色板 → 整界面自动变。
2. 角色说明见 _ROLES 注释；新增主题只要往 THEMES 里加一条，设置里的
   主题中心会自动多出一张卡。
3. 只用标准库 tkinter（不依赖 PIL）：渐变背景用 1 像素图 zoom 出来，
   打成 exe 也不会出现 PIL.ImageTk 的空图问题。

对外接口
--------
    ids()                      -> ["aq", "midnight", ...]
    get(tid)                   -> theme dict（含 colors / name / desc / dark）
    normalize(tid)             -> 保证返回一个存在的主题 id
    colors(tid)                -> 只取色板 dict
    apply_ttk(root, theme)     -> 把 ttk 的按钮/下拉/滚动条也刷成主题色
    gradient(w, h, c1, c2)     -> 生成横向渐变 PhotoImage
    paint_thumb(canvas, w, h, theme, active=False)  -> 画主题缩略图
"""

import re
import tkinter as tk
from tkinter import ttk

# ---------------------------------------------------------------- 字体
FONT_FAMILY = "Microsoft YaHei UI"
FONT_UI = (FONT_FAMILY, 10)
FONT_SM = (FONT_FAMILY, 9)
FONT_XS = (FONT_FAMILY, 8)
FONT_TITLE = (FONT_FAMILY, 16, "bold")
FONT_H2 = (FONT_FAMILY, 11, "bold")
FONT_BOLD = (FONT_FAMILY, 10, "bold")
FONT_MONO = ("Consolas", 10)
FONT_MONO_SM = ("Consolas", 9)

# 色板语义（每套主题都必须给全，缺了界面会掉回默认色）
_ROLES = (
    "head_bg", "head_bg2", "head_line", "head_txt", "head_sub", "clock",
    "bg", "card", "card_alt", "slot", "border", "divider",
    "text", "text_strong", "muted", "dim",
    "accent", "accent_hi", "accent_soft", "on_accent",
    "ok", "warn", "err", "info",
    "console_bg", "console_fg", "console_sel",
    "status_bg", "status_fg",
    "shadow", "chip_bg", "chip_fg", "chip_border", "sel_bg",
    "panel_bg", "panel_card", "panel_border", "panel_text", "panel_muted",
)


def _theme(tid, name, desc, dark, swatch=None, glass=False, **kw):
    """组装一套主题；swatch 是主题卡上显示的三个代表色。

    glass=True 表示「液态玻璃」家族：主界面会铺玻璃底图、卡片上沿加冷光高光、
    标题栏改用玻璃渐变（见 glass_backdrop）。
    """
    missing = [r for r in _ROLES if r not in kw]
    if missing:
        raise ValueError("主题 %s 缺少角色：%s" % (tid, ", ".join(missing)))
    d = {"id": tid, "name": name, "desc": desc, "dark": bool(dark),
         "glass": bool(glass),
         "colors": {r: kw[r] for r in _ROLES}}
    d["swatch"] = swatch or [kw["accent"], kw["card"], kw["head_bg"]]
    return d


# ---------------------------------------------------------------- 主题表
# ① 暗区橙 —— 默认。深蓝黑标题栏 + 浅灰底 + 暗区突围橙
_T_AQ = _theme(
    "aq", "暗区橙", "深色标题栏 · 白卡片 · 原版橙色", False,
    head_bg="#0e141d", head_bg2="#1b2738", head_line="#e8722a",
    head_txt="#ffffff", head_sub="#93b6e8", clock="#9fc3ff",
    bg="#f2f4f7", card="#ffffff", card_alt="#f6f8fb", slot="#eef1f5",
    border="#e2e7ef", divider="#edf0f5",
    text="#1f2937", text_strong="#0f172a", muted="#6b7280", dim="#9aa4b2",
    accent="#e8722a", accent_hi="#c95f1d", accent_soft="#fdeee3", on_accent="#ffffff",
    ok="#0f9d58", warn="#b45309", err="#d9534f", info="#1a5fd1",
    console_bg="#0f141c", console_fg="#c9d6e4", console_sel="#1e2b3d",
    status_bg="#eaeef4", status_fg="#374151",
    shadow="#d9dfe8", chip_bg="#eef2f8", chip_fg="#374151", chip_border="#dfe5ee",
    sel_bg="#e8f0fe",
    panel_bg="#0f141c", panel_card="#151e29", panel_border="#2a3644",
    panel_text="#dbe7f3", panel_muted="#8fa3b8",
)

# ② 午夜行动 —— 全深色，接近制造台的夜间风格
_T_MIDNIGHT = _theme(
    "midnight", "午夜行动", "全深色 · 适合夜间挂机", True,
    head_bg="#080d14", head_bg2="#122033", head_line="#e8722a",
    head_txt="#f4f8ff", head_sub="#8fa8c4", clock="#9fc3ff",
    bg="#0d1117", card="#151c26", card_alt="#1b2431", slot="#1d2735",
    border="#273140", divider="#1e2733",
    text="#c9d6e4", text_strong="#eef4fb", muted="#8b9cb0", dim="#5f6f80",
    accent="#e8722a", accent_hi="#ff8b3d", accent_soft="#2b1c11", on_accent="#ffffff",
    ok="#3fb950", warn="#d29922", err="#f85149", info="#79c0ff",
    console_bg="#070b10", console_fg="#b9c8d8", console_sel="#1a2634",
    status_bg="#111823", status_fg="#9fb0c2",
    shadow="#05080d", chip_bg="#1c2633", chip_fg="#c9d6e4", chip_border="#2b3647",
    sel_bg="#1f2c3d",
    panel_bg="#0a0f16", panel_card="#131b25", panel_border="#232d3a",
    panel_text="#d6e2ee", panel_muted="#8b9cb0",
)

# ③ 军绿战术 —— 橄榄绿 + 暗卡其，战术地图味
_T_TACTICAL = _theme(
    "tactical", "军绿战术", "橄榄绿 · 战术地图味", True,
    head_bg="#11140d", head_bg2="#1f2614", head_line="#b5c95f",
    head_txt="#f2f4e6", head_sub="#a9b48c", clock="#d7e39b",
    bg="#161a11", card="#1e2317", card_alt="#252b1c", slot="#262d1f",
    border="#313a27", divider="#2a3121",
    text="#e3e6d5", text_strong="#f6f7ec", muted="#a4ad8e", dim="#7a8467",
    accent="#b5c95f", accent_hi="#cdd97a", accent_soft="#2d3420", on_accent="#1a1f10",
    ok="#7fc060", warn="#d9a441", err="#d9534f", info="#8fb4e8",
    console_bg="#0e1109", console_fg="#ccd4b9", console_sel="#1d2415",
    status_bg="#1a1f14", status_fg="#b9c1a2",
    shadow="#0a0d07", chip_bg="#262d1e", chip_fg="#dfe3d2", chip_border="#343d29",
    sel_bg="#2f3a22",
    panel_bg="#10140c", panel_card="#1a2013", panel_border="#2c3522",
    panel_text="#e2e6d2", panel_muted="#9aa484",
)

# ④ 极地白 —— 纯浅色、蓝色强调，最"办公软件"的一套
_T_ARCTIC = _theme(
    "arctic", "极地白", "纯浅色 · 干净蓝调", False,
    head_bg="#ffffff", head_bg2="#eff4fb", head_line="#2563eb",
    head_txt="#0f172a", head_sub="#5b6b82", clock="#2563eb",
    bg="#f5f7fb", card="#ffffff", card_alt="#f7f9fd", slot="#eef2f7",
    border="#e2e8f0", divider="#eef2f7",
    text="#1e293b", text_strong="#0b1220", muted="#64748b", dim="#94a3b8",
    accent="#2563eb", accent_hi="#1d4ed8", accent_soft="#e8f0ff", on_accent="#ffffff",
    ok="#16a34a", warn="#d97706", err="#dc2626", info="#0284c7",
    console_bg="#f8fafc", console_fg="#1e293b", console_sel="#e2e8f0",
    status_bg="#eef2f7", status_fg="#475569",
    shadow="#dfe6ef", chip_bg="#f1f5fb", chip_fg="#334155", chip_border="#dde5f0",
    sel_bg="#e8f0ff",
    panel_bg="#f4f7fb", panel_card="#ffffff", panel_border="#e2e8f0",
    panel_text="#1e293b", panel_muted="#64748b",
)

# ⑤ 晨雾樱 —— 暖粉浅色，柔和
_T_SAKURA = _theme(
    "sakura", "晨雾樱", "暖粉浅色 · 柔和", False,
    head_bg="#2a1d25", head_bg2="#422c37", head_line="#e0568a",
    head_txt="#fff6fa", head_sub="#dcb6c5", clock="#ffc2d6",
    bg="#fdf6f9", card="#ffffff", card_alt="#fbf1f5", slot="#f6eaf0",
    border="#f1dfe7", divider="#f7ebf1",
    text="#3d2b34", text_strong="#241820", muted="#8a6d78", dim="#b49aa5",
    accent="#e0568a", accent_hi="#c74476", accent_soft="#fde8f0", on_accent="#ffffff",
    ok="#2f9e6e", warn="#c47a1a", err="#d9534f", info="#7a6ad8",
    console_bg="#2a1d25", console_fg="#f0dbe4", console_sel="#3a2833",
    status_bg="#f8edf2", status_fg="#5c4550",
    shadow="#eedfe6", chip_bg="#fbf0f4", chip_fg="#5c4550", chip_border="#f0dde6",
    sel_bg="#fce6ef",
    panel_bg="#2a1d25", panel_card="#35242e", panel_border="#4a3340",
    panel_text="#f6e6ee", panel_muted="#cfb0bd",
)

# ⑥ 霓虹夜 —— 深紫 + 青色霓虹，赛博感
_T_CYBER = _theme(
    "cyber", "霓虹夜", "深紫霓虹 · 赛博感", True,
    head_bg="#06050e", head_bg2="#140f2c", head_line="#00e5ff",
    head_txt="#ecebff", head_sub="#9fa6ff", clock="#00e5ff",
    bg="#0a0913", card="#15132a", card_alt="#1b1836", slot="#1d1a3c",
    border="#2b2752", divider="#211e42",
    text="#dadaff", text_strong="#ffffff", muted="#9a9ac8", dim="#6c6c98",
    accent="#00e5ff", accent_hi="#63f2ff", accent_soft="#0f2740", on_accent="#04121a",
    ok="#35e08f", warn="#ffb020", err="#ff4d6d", info="#b388ff",
    console_bg="#04040b", console_fg="#c6c6ff", console_sel="#1a1740",
    status_bg="#12102a", status_fg="#a9a9dc",
    shadow="#04030b", chip_bg="#1b1838", chip_fg="#d8d8ff", chip_border="#2e2a58",
    sel_bg="#241f52",
    panel_bg="#080711", panel_card="#12102a", panel_border="#272350",
    panel_text="#e0e0ff", panel_muted="#9a9ac8",
)

# ⑦ 旧纸 —— 米黄纸感 + 棕色，温和不刺眼
_T_PAPER = _theme(
    "paper", "旧纸", "米黄纸感 · 温和护眼", False,
    head_bg="#fbf6ec", head_bg2="#f3e9d7", head_line="#a9773f",
    head_txt="#3a3226", head_sub="#7b6a52", clock="#a9773f",
    bg="#f7f2e7", card="#fffdf8", card_alt="#faf4e9", slot="#f2eadb",
    border="#e8dcc6", divider="#f0e7d6",
    text="#3b3327", text_strong="#241f16", muted="#7c6b52", dim="#a2917a",
    accent="#b3702e", accent_hi="#8f5720", accent_soft="#f7e9d8", on_accent="#ffffff",
    ok="#4f8a3d", warn="#a8730f", err="#b4423a", info="#3d6f9e",
    console_bg="#332c20", console_fg="#e6dbc4", console_sel="#443a2b",
    status_bg="#f1e8d8", status_fg="#584a36",
    shadow="#e6dac4", chip_bg="#f7efe0", chip_fg="#4a3f2e", chip_border="#e8dcc6",
    sel_bg="#f3e7d2",
    panel_bg="#332c20", panel_card="#3f362a", panel_border="#55493a",
    panel_text="#efe5cf", panel_muted="#b8a98f",
)

# ⑧ 液态玻璃（2026-12-29）—— 深空蓝紫磨砂 + 冰蓝冷光。
#    tkinter 没有真 alpha，所以「玻璃感」由三件事叠出来：
#      ① 窗口底层铺一张 PIL 预合成背景（深色渐变 + 柔光团 + 细噪点，见 glass_backdrop）
#      ② 卡片用「背景色的提亮版」做底色 —— 视觉上就是半透明磨砂打在背景上的合成结果
#      ③ 卡片上沿一条 1px 冷光高光、外框一圈更暗的投影
_T_GLASS = _theme(
    "glass", "液态玻璃", "磨砂半透明 · 冷光玻璃质感", True,
    glass=True,
    swatch=["#7dd3fc", "#161d2e", "#0d1220"],
    head_bg="#0d1220", head_bg2="#1a2440", head_line="#7dd3fc",
    head_txt="#eef4ff", head_sub="#9fb3d1", clock="#7dd3fc",
    bg="#0a0e18", card="#161d2e", card_alt="#1c2438", slot="#222c44",
    border="#2e3a56", divider="#1f2637",
    text="#dfe8f8", text_strong="#ffffff", muted="#93a4bf", dim="#6b7c96",
    accent="#7dd3fc", accent_hi="#a5e3ff", accent_soft="#123048", on_accent="#04121c",
    ok="#4ade80", warn="#fbbf24", err="#f87171", info="#a78bfa",
    console_bg="#05070d", console_fg="#c7d6ea", console_sel="#1a2536",
    status_bg="#131a29", status_fg="#a9bad2",
    shadow="#05070c", chip_bg="#1e2840", chip_fg="#dfe8f8", chip_border="#33405e",
    sel_bg="#243356",
    panel_bg="#070b13", panel_card="#121a29", panel_border="#25324a",
    panel_text="#dbe6f7", panel_muted="#93a4bf",
)

# ⑨ 极光玻璃（2026-12-29）—— 青绿极光 + 深松绿底。
_T_GLASS_AURORA = _theme(
    "glass_aurora", "极光玻璃", "青绿极光 · 极地玻璃", True,
    glass=True,
    swatch=["#5eead4", "#0f2a26", "#07201e"],
    head_bg="#07201e", head_bg2="#0d3a33", head_line="#5eead4",
    head_txt="#eafffb", head_sub="#8fc7bd", clock="#5eead4",
    bg="#051614", card="#0f2a26", card_alt="#143530", slot="#1c463f",
    border="#1f5a50", divider="#16403a",
    text="#d5f5ee", text_strong="#ffffff", muted="#86b8ae", dim="#5c9088",
    accent="#5eead4", accent_hi="#8af2e2", accent_soft="#0d3d38", on_accent="#04201c",
    ok="#4ade80", warn="#fbbf24", err="#fb7185", info="#38bdf8",
    console_bg="#03100e", console_fg="#bfe6dd", console_sel="#123a35",
    status_bg="#0c2420", status_fg="#9ad0c5",
    shadow="#020c0a", chip_bg="#12352f", chip_fg="#d5f5ee", chip_border="#215a51",
    sel_bg="#17473f",
    panel_bg="#04120f", panel_card="#0b2320", panel_border="#1c4f46",
    panel_text="#cfeae3", panel_muted="#86b8ae",
)

# ⑩ 绯樱玻璃 —— 玫瑰紫红 + 夜紫底。
_T_GLASS_ROSE = _theme(
    "glass_rose", "绯樱玻璃", "绯樱磨砂 · 暖紫玻璃", True,
    glass=True,
    swatch=["#f9a8d4", "#2a1424", "#1f0b1a"],
    head_bg="#1f0b1a", head_bg2="#3d1230", head_line="#f9a8d4",
    head_txt="#fff0f6", head_sub="#d3a3bb", clock="#f9a8d4",
    bg="#14080f", card="#2a1424", card_alt="#331a2c", slot="#3e2236",
    border="#573048", divider="#3a1f32",
    text="#f8dfec", text_strong="#ffffff", muted="#c297ae", dim="#946d84",
    accent="#f9a8d4", accent_hi="#ffc7e3", accent_soft="#4a1e3a", on_accent="#26091a",
    ok="#4ade80", warn="#fbbf24", err="#fb7185", info="#c084fc",
    console_bg="#0f050c", console_fg="#e6c6d8", console_sel="#3a1f33",
    status_bg="#24101f", status_fg="#cfa6bc",
    shadow="#0a0307", chip_bg="#33192c", chip_fg="#f8dfec", chip_border="#5a3350",
    sel_bg="#4b2240",
    panel_bg="#12060e", panel_card="#220f1c", panel_border="#4a2740",
    panel_text="#f0d5e3", panel_muted="#c297ae",
)

# ⑪ 琥珀玻璃 —— 暖金琥珀 + 深棕底。
_T_GLASS_AMBER = _theme(
    "glass_amber", "琥珀玻璃", "暖金柔光 · 琥珀玻璃", True,
    glass=True,
    swatch=["#fcd34d", "#2a1d0e", "#1d1307"],
    head_bg="#1d1307", head_bg2="#3b2309", head_line="#fcd34d",
    head_txt="#fff7e6", head_sub="#d6b98a", clock="#fcd34d",
    bg="#120c05", card="#2a1d0e", card_alt="#332411", slot="#3f2d16",
    border="#5a4220", divider="#3b2a14",
    text="#f7e9d2", text_strong="#ffffff", muted="#c2a67a", dim="#93795a",
    accent="#fcd34d", accent_hi="#fde68a", accent_soft="#4a3208", on_accent="#241704",
    ok="#4ade80", warn="#fb923c", err="#f87171", info="#60a5fa",
    console_bg="#0e0802", console_fg="#e3d0b0", console_sel="#3a2a14",
    status_bg="#251a0b", status_fg="#d0b689",
    shadow="#0a0602", chip_bg="#33240f", chip_fg="#f7e9d2", chip_border="#5c4523",
    sel_bg="#4a3414",
    panel_bg="#110b04", panel_card="#22180a", panel_border="#4d3a1c",
    panel_text="#eedcc0", panel_muted="#c2a67a",
)

# ⑫ 冰霜玻璃 —— 浅色白玻璃 + 冷银蓝（light=True，白天看起来是另一套东西）。
_T_GLASS_FROST = _theme(
    "glass_frost", "冰霜玻璃", "冰霜白银 · 浅色磨砂玻璃", False,
    glass=True,
    swatch=["#2563eb", "#f7faff", "#cfdcf0"],
    head_bg="#cfdcf0", head_bg2="#e9f1fc", head_line="#3b82f6",
    head_txt="#0f2338", head_sub="#3f5a7a", clock="#2563eb",
    bg="#e8eef7", card="#f7faff", card_alt="#eef4fc", slot="#dde7f5",
    border="#c3d3ea", divider="#d8e2f0",
    text="#16283c", text_strong="#0a1626", muted="#4f6580", dim="#7b8ea6",
    accent="#2563eb", accent_hi="#3b82f6", accent_soft="#d6e4ff", on_accent="#ffffff",
    ok="#15803d", warn="#b45309", err="#dc2626", info="#7c3aed",
    console_bg="#f4f8ff", console_fg="#1e3049", console_sel="#d3e2fa",
    status_bg="#e1eaf6", status_fg="#35506e",
    shadow="#c9d6e8", chip_bg="#e2ebf8", chip_fg="#1c3149", chip_border="#c3d3ea",
    sel_bg="#d3e3fb",
    panel_bg="#eef3fa", panel_card="#ffffff", panel_border="#c9d6e8",
    panel_text="#1b2f45", panel_muted="#4f6580",
)

THEMES = {t["id"]: t for t in (
    _T_GLASS, _T_GLASS_AURORA, _T_GLASS_ROSE, _T_GLASS_AMBER, _T_GLASS_FROST,
    _T_AQ, _T_MIDNIGHT, _T_TACTICAL, _T_ARCTIC, _T_SAKURA, _T_CYBER, _T_PAPER,
)}
DEFAULT_ID = "glass"
GLASS_ID = "glass"
GLASS_IDS = tuple(t["id"] for t in THEMES.values() if t.get("glass"))


def is_glass(tid):
    """这套主题是不是「液态玻璃」家族（主界面铺底图 + 标题栏玻璃渐变）。"""
    t = THEMES.get(tid)
    return bool(t and t.get("glass"))

# ---------------------------------------------------------------- 自定义配色
# ⑧ 自定义：用户自己挑 3 个主色（强调色 / 背景 / 标题栏），其余 30 多个语义角色
#   全部按明暗关系推导出来，保证任何配色都能读得清、不出现"字和底同色"。
CUSTOM_ID = "custom"
CUSTOM_DEFAULT = {"accent": "#e8722a", "bg": "#f2f4f7", "head_bg": "#0e141d"}
_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


def norm_hex(c, fallback="#000000"):
    """把用户输入规整成 '#rrggbb'；不合法就回退（支持不带 # 的写法）。"""
    if not isinstance(c, str):
        return fallback
    s = c.strip()
    if not _HEX_RE.match(s):
        return fallback
    if not s.startswith("#"):
        s = "#" + s
    return s.lower()


def is_hex(c):
    return isinstance(c, str) and bool(_HEX_RE.match(c.strip()))


def _lum(c):
    r, g, b = _rgb(c)
    return 0.299 * r + 0.587 * g + 0.114 * b


def custom_theme(accent=None, bg=None, head_bg=None, name="自定义"):
    """按 3 个主色推导出一整套色板（返回值结构与内置主题完全一致）。

    深浅由 bg 的亮度决定：bg 亮 → 浅色皮肤（深字浅卡），bg 暗 → 深色皮肤。
    """
    accent = norm_hex(accent, CUSTOM_DEFAULT["accent"])
    bg = norm_hex(bg, CUSTOM_DEFAULT["bg"])
    head_bg = norm_hex(head_bg, CUSTOM_DEFAULT["head_bg"])
    dark = _lum(bg) < 128
    # 卡片比背景更"跳"一点：浅色往白走，深色往亮走
    card = lighten(bg, 0.75) if not dark else lighten(bg, 0.06)
    card_alt = mix(card, bg, 0.35)
    slot = mix(bg, card, 0.45)
    text = "#e8eef6" if dark else "#1f2937"
    text_strong = "#ffffff" if dark else "#0f172a"
    muted = mix(text, bg, 0.42)
    dim = mix(text, bg, 0.62)
    border = mix(card, text, 0.16)
    divider = mix(card, text, 0.08)
    head_dark = _lum(head_bg) < 128
    head_txt = "#ffffff" if head_dark else "#0f172a"
    head_sub = mix(head_txt, head_bg, 0.38)
    console_bg = darken(bg, 0.06) if dark else "#0f141c"
    console_fg = "#c9d6e4" if _lum(console_bg) < 128 else "#1e293b"
    return _theme(
        CUSTOM_ID, name, "自定义配色 · 强调色 %s" % accent.upper(), dark,
        swatch=[accent, card, head_bg],
        head_bg=head_bg, head_bg2=lighten(head_bg, 0.10), head_line=accent,
        head_txt=head_txt, head_sub=head_sub, clock=mix(head_txt, accent, 0.55),
        bg=bg, card=card, card_alt=card_alt, slot=slot,
        border=border, divider=divider,
        text=text, text_strong=text_strong, muted=muted, dim=dim,
        accent=accent, accent_hi=darken(accent, 0.16) if not dark else lighten(accent, 0.16),
        accent_soft=mix(bg, accent, 0.14), on_accent=readable_on(accent),
        ok="#3fb950" if dark else "#0f9d58",
        warn="#d29922" if dark else "#b45309",
        err="#f85149" if dark else "#d9534f",
        info="#79c0ff" if dark else "#1a5fd1",
        console_bg=console_bg, console_fg=console_fg,
        console_sel=mix(console_bg, console_fg, 0.18),
        status_bg=card_alt, status_fg=muted,
        shadow=darken(bg, 0.10) if not dark else darken(bg, 0.45),
        chip_bg=slot, chip_fg=text, chip_border=border,
        sel_bg=mix(card, accent, 0.16),
        panel_bg=console_bg, panel_card=mix(console_bg, console_fg, 0.07),
        panel_border=mix(console_bg, console_fg, 0.20),
        panel_text=console_fg, panel_muted=mix(console_fg, console_bg, 0.38),
    )


def custom_theme_cfg(raw):
    """规整 settings.json 里存的自定义三色；缺项/写坏了都回退默认值。"""
    raw = raw if isinstance(raw, dict) else {}
    return {
        "accent": norm_hex(raw.get("accent"), CUSTOM_DEFAULT["accent"]),
        "bg": norm_hex(raw.get("bg"), CUSTOM_DEFAULT["bg"]),
        "head_bg": norm_hex(raw.get("head_bg"), CUSTOM_DEFAULT["head_bg"]),
        "name": (raw.get("name") or "自定义"),
    }


def register_custom(cfg):
    """把自定义配色注册进 THEMES（这样 ids()/get()/normalize() 都认它）。

    cfg 是 settings.json 里的 custom_theme dict；None/不合法时用默认三色。
    返回注册好的主题 dict。
    """
    cfg = cfg if isinstance(cfg, dict) else {}
    t = custom_theme(cfg.get("accent"), cfg.get("bg"), cfg.get("head_bg"),
                     name=cfg.get("name") or "自定义")
    THEMES[CUSTOM_ID] = t
    return t


def ids():
    return list(THEMES.keys())


def get(tid):
    return THEMES.get(tid) or THEMES[DEFAULT_ID]


def normalize(tid):
    return tid if tid in THEMES else DEFAULT_ID


def colors(tid):
    return get(tid)["colors"]


# ---------------------------------------------------------------- 颜色工具
def _rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def rgb255(c):
    """'#rrggbb' -> (r, g, b)，给 PIL 的 Image.new 之类用"""
    return _rgb(c)


def mix(c1, c2, t):
    """c1、c2 之间线性插值，t=0 得 c1，t=1 得 c2"""
    a, b = _rgb(c1), _rgb(c2)
    return _hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def lighten(c, t=0.12):
    return mix(c, "#ffffff", t)


def darken(c, t=0.12):
    return mix(c, "#000000", t)


def readable_on(bg, dark="#111111", light="#ffffff"):
    """按亮度挑一个能看清的文字色（用于徽章、强调块）"""
    r, g, b = _rgb(bg)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return dark if lum > 150 else light


def gradient(w, h, c1, c2, axis="x", master=None):
    """生成渐变 PhotoImage（纯 tk 实现：1 像素图 + zoom）。

    axis="x" 左→右，axis="y" 上→下。宽度/高度至少 1。
    """
    w, h = max(1, int(w)), max(1, int(h))
    if axis == "y":
        base = tk.PhotoImage(master=master, width=w, height=1)
        for x in range(w):
            base.put(mix(c1, c2, x / float(max(1, w - 1))), (x, 0))
        return base.zoom(1, h) if h > 1 else base
    base = tk.PhotoImage(master=master, width=1, height=h)
    for y in range(h):
        base.put(mix(c1, c2, y / float(max(1, h - 1))), (0, y))
    return base.zoom(w, 1) if w > 1 else base


def hgradient(w, h, c1, c2, master=None):
    """横向渐变（左→右），高频用于标题栏。"""
    w, h = max(1, int(w)), max(1, int(h))
    base = tk.PhotoImage(master=master, width=w, height=1)
    for x in range(w):
        base.put(mix(c1, c2, x / float(max(1, w - 1))), (x, 0))
    return base.zoom(1, h) if h > 1 else base


# ---------------------------------------------------------------- 液态玻璃
# tkinter 没有 per-pixel alpha，也没有背景模糊 —— 所以「玻璃质感」靠预合成：
#   · 一张深空渐变底图（左上一个冷蓝柔光团、右下一点紫光、细噪点防色带）
#   · 卡片本身用比背景更亮的实色（= 半透明磨砂叠在底图上的视觉结果）
#   · 卡片上沿 1px 高光 + 外框投影
# 全部用 PIL 生成，再转成 tk.PhotoImage（挂到调用方对象上防 GC）。
_GLASS_CACHE = {}


# 每个玻璃变体一套底图色板：
#   "app" / "header" / "splash" 各自 (渐变顶色, 渐变底色, [柔光团 (fx, fy, fr, (r,g,b), 强度)])
_GLASS_PALETTES = {
    "glass": {
        "app": ((7, 10, 20), (13, 19, 34), [
            (0.88, 0.06, 1.05, (70, 130, 230), 0.42),
            (0.06, 0.55, 0.95, (130, 80, 220), 0.30),
            (0.55, 1.05, 0.90, (40, 140, 190), 0.26),
        ]),
        "header": ((13, 20, 38), (18, 28, 52), [
            (0.72, 0.30, 0.95, (90, 160, 255), 0.55),
            (0.18, 0.80, 0.85, (150, 110, 255), 0.40),
        ]),
        "splash": ((7, 10, 20), (14, 22, 44), [
            (0.50, 0.42, 0.70, (100, 190, 255), 0.70),
            (0.22, 0.78, 0.55, (150, 110, 255), 0.50),
            (0.80, 0.20, 0.50, (60, 200, 220), 0.35),
        ]),
    },
    "glass_aurora": {
        "app": ((4, 16, 15), (8, 30, 27), [
            (0.86, 0.08, 1.05, (40, 190, 160), 0.42),
            (0.05, 0.62, 0.95, (20, 130, 150), 0.30),
            (0.55, 1.05, 0.90, (30, 160, 100), 0.26),
        ]),
        "header": ((6, 28, 26), (12, 52, 46), [
            (0.70, 0.30, 0.95, (70, 220, 190), 0.50),
            (0.20, 0.82, 0.85, (40, 150, 120), 0.40),
        ]),
        "splash": ((5, 20, 18), (10, 40, 35), [
            (0.50, 0.42, 0.70, (80, 230, 200), 0.65),
            (0.22, 0.78, 0.55, (40, 160, 130), 0.50),
            (0.80, 0.20, 0.50, (60, 200, 120), 0.32),
        ]),
    },
    "glass_rose": {
        "app": ((14, 6, 12), (28, 12, 24), [
            (0.86, 0.06, 1.05, (210, 80, 160), 0.40),
            (0.06, 0.60, 0.95, (130, 60, 190), 0.30),
            (0.55, 1.05, 0.90, (190, 60, 120), 0.24),
        ]),
        "header": ((28, 10, 24), (56, 18, 44), [
            (0.72, 0.30, 0.95, (250, 140, 200), 0.50),
            (0.18, 0.80, 0.85, (160, 90, 220), 0.40),
        ]),
        "splash": ((16, 6, 14), (34, 14, 30), [
            (0.50, 0.42, 0.70, (255, 150, 210), 0.65),
            (0.22, 0.78, 0.55, (170, 90, 230), 0.48),
            (0.80, 0.20, 0.50, (220, 110, 150), 0.35),
        ]),
    },
    "glass_amber": {
        "app": ((14, 9, 4), (28, 18, 8), [
            (0.86, 0.06, 1.05, (230, 160, 50), 0.40),
            (0.06, 0.60, 0.95, (180, 70, 30), 0.28),
            (0.55, 1.05, 0.90, (200, 140, 40), 0.24),
        ]),
        "header": ((30, 18, 6), (58, 34, 10), [
            (0.72, 0.30, 0.95, (255, 200, 90), 0.50),
            (0.18, 0.80, 0.85, (210, 110, 40), 0.38),
        ]),
        "splash": ((18, 11, 4), (36, 22, 9), [
            (0.50, 0.42, 0.70, (255, 210, 110), 0.62),
            (0.22, 0.78, 0.55, (210, 120, 40), 0.46),
            (0.80, 0.20, 0.50, (230, 160, 60), 0.32),
        ]),
    },
    "glass_frost": {
        "app": ((236, 242, 251), (215, 226, 243), [
            (0.86, 0.06, 1.05, (200, 220, 255), 0.30),
            (0.06, 0.58, 0.95, (190, 210, 250), 0.22),
            (0.55, 1.05, 0.90, (220, 235, 250), 0.20),
        ]),
        "header": ((214, 226, 244), (240, 246, 254), [
            (0.72, 0.30, 0.95, (255, 255, 255), 0.35),
            (0.18, 0.80, 0.85, (180, 205, 245), 0.30),
        ]),
        "splash": ((232, 240, 252), (208, 222, 242), [
            (0.50, 0.42, 0.70, (255, 255, 255), 0.40),
            (0.22, 0.78, 0.55, (180, 210, 250), 0.30),
            (0.80, 0.20, 0.50, (200, 225, 255), 0.25),
        ]),
    },
}


def glass_backdrop(w, h, master=None, variant="app", tid=None):
    """生成液态玻璃背景 PhotoImage。

    variant: "app"（主窗口底色）/ "header"（标题栏，更亮一点）/ "splash"（启动画面）
    tid: 玻璃变体 id（glass / glass_aurora / glass_rose / glass_amber / glass_frost），
         不给就用默认 glass 色板。
    """
    w, h = max(1, int(w)), max(1, int(h))
    pal = _GLASS_PALETTES.get(tid) or _GLASS_PALETTES["glass"]
    key = (w, h, variant, tid or "glass")
    if key in _GLASS_CACHE:
        try:
            return _GLASS_CACHE[key]
        except Exception:
            _GLASS_CACHE.pop(key, None)
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except Exception:
        return None
    try:
        top, bot, glows = pal.get(variant) or pal["app"]
        img = Image.new("RGB", (w, h), top)
        px = img.load()
        for y in range(h):
            t = y / float(max(1, h - 1))
            c = (int(top[0] + (bot[0] - top[0]) * t),
                 int(top[1] + (bot[1] - top[1]) * t),
                 int(top[2] + (bot[2] - top[2]) * t))
            for x in range(w):
                px[x, y] = c
        # 柔光团：径向衰减（用缩小图 + 放大做便宜的高斯柔化）
        glow = Image.new("RGB", (w, h), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for (fx, fy, fr, col, k) in glows:
            cx, cy = int(w * fx), int(h * fy)
            r = int(max(w, h) * fr)
            steps = 14
            for i in range(steps, 0, -1):
                rr = int(r * i / steps)
                a = k * (1.0 - i / steps + 1.0 / steps) ** 2
                gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr),
                           fill=(int(col[0] * a), int(col[1] * a), int(col[2] * a)))
        glow = glow.filter(ImageFilter.GaussianBlur(max(8, max(w, h) // 18)))
        from PIL import ImageChops
        img = ImageChops.add(img, glow)
        # 细噪点：打散 8bit 渐变的色带（步长 3，省时）
        import random
        rnd = random.Random(20261229)
        q = img.quantize(colors=64).convert("RGB")
        qp = q.load()
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                d = rnd.randint(-3, 3)
                r, g, b = qp[x, y]
                qp[x, y] = (max(0, min(255, r + d)),
                            max(0, min(255, g + d)),
                            max(0, min(255, b + d)))
        q = q.filter(ImageFilter.GaussianBlur(0.6))
        # 转 tk PhotoImage（PIL 12 没有 PPM 编码器 → 用 PNG 字节喂给 Tk）
        import io as _io
        buf = _io.BytesIO()
        q.save(buf, format="PNG")
        ph = tk.PhotoImage(master=master, data=buf.getvalue(), format="png")
        # 只保留最近 12 张（窗口拖动大小时尺寸会变，不无限增长）
        try:
            while len(_GLASS_CACHE) >= 12:
                _GLASS_CACHE.pop(next(iter(_GLASS_CACHE)))
        except Exception:
            _GLASS_CACHE.clear()
        _GLASS_CACHE[key] = ph
        return ph
    except Exception:
        return None


def glass_available():
    """PIL 是否可用（可用才开液态玻璃主题的底图）"""
    try:
        import PIL  # noqa: F401
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- ttk 样式
def apply_ttk(root, theme):
    """把 ttk 控件（按钮/勾选/下拉/滚动条/表格）刷成主题色。

    clam 是 tk 自带的、能自由配色的主题；vista 主题很多颜色改不动，
    所以统一用 clam 再手工上色。
    """
    c = theme["colors"]
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except Exception:
        pass
    try:
        st.configure(".", background=c["bg"], foreground=c["text"], font=FONT_UI)
        st.configure("TFrame", background=c["bg"])
        st.configure("Card.TFrame", background=c["card"])
        st.configure("TLabel", background=c["bg"], foreground=c["text"])
        st.configure("Card.TLabel", background=c["card"], foreground=c["text"])
        st.configure("Muted.TLabel", background=c["card"], foreground=c["muted"])
        st.configure("Dim.TLabel", background=c["bg"], foreground=c["muted"])
        st.configure("TButton",
                     background=c["card_alt"], foreground=c["text"],
                     bordercolor=c["chip_border"], lightcolor=c["card_alt"],
                     darkcolor=c["card_alt"], focuscolor=c["accent"],
                     relief="flat", padding=(12, 5), font=FONT_UI)
        st.map("TButton",
               background=[("disabled", c["card_alt"]), ("pressed", c["sel_bg"]),
                           ("active", c["chip_bg"])],
               foreground=[("disabled", c["dim"])],
               bordercolor=[("focus", c["accent"])])
        st.configure("Accent.TButton",
                     background=c["accent"], foreground=c["on_accent"],
                     bordercolor=c["accent"], lightcolor=c["accent"],
                     darkcolor=c["accent"], focuscolor=c["accent_hi"],
                     relief="flat", padding=(14, 6), font=FONT_BOLD)
        st.map("Accent.TButton",
               background=[("pressed", c["accent_hi"]), ("active", c["accent_hi"]),
                           ("disabled", c["dim"])],
               foreground=[("disabled", c["card"])])
        st.configure("TCheckbutton", background=c["card"], foreground=c["text"],
                     focuscolor=c["card"], font=FONT_SM, padding=(2, 3))
        st.map("TCheckbutton",
               background=[("active", c["card"])],
               foreground=[("disabled", c["dim"])],
               indicatorbackground=[("selected", c["accent"]), ("!selected", c["card_alt"])],
               indicatorforeground=[("selected", c["on_accent"])])
        st.configure("TRadiobutton", background=c["card"], foreground=c["text"],
                     focuscolor=c["card"], font=FONT_SM, padding=(2, 3))
        st.map("TRadiobutton",
               background=[("active", c["card"])],
               foreground=[("disabled", c["dim"])],
               indicatorbackground=[("selected", c["accent"]), ("!selected", c["card_alt"])])
        st.configure("TScrollbar", background=c["chip_bg"], troughcolor=c["bg"],
                     bordercolor=c["bg"], arrowcolor=c["muted"],
                     lightcolor=c["chip_bg"], darkcolor=c["chip_bg"],
                     gripcount=0, relief="flat", arrowsize=12)
        st.map("TScrollbar", background=[("active", c["dim"]), ("pressed", c["accent"])],
               arrowcolor=[("active", c["text"])])
        st.configure("Vertical.TScrollbar",
                     background=c["chip_bg"], troughcolor=c["bg"],
                     bordercolor=c["bg"], arrowcolor=c["muted"],
                     lightcolor=c["chip_bg"], darkcolor=c["chip_bg"],
                     arrowsize=12, relief="flat", width=10)
        st.map("Vertical.TScrollbar",
               background=[("active", c["dim"]), ("pressed", c["accent"])],
               arrowcolor=[("active", c["text"])])
        # 去掉两端箭头：只留一条细滑块，深色界面里更像现代滚动条
        try:
            st.layout("Vertical.TScrollbar", [
                ("Vertical.Scrollbar.trough", {
                    "sticky": "ns",
                    "children": [("Vertical.Scrollbar.thumb",
                                  {"expand": "1", "sticky": "nswe"})],
                }),
            ])
            st.layout("Horizontal.TScrollbar", [
                ("Horizontal.Scrollbar.trough", {
                    "sticky": "ew",
                    "children": [("Horizontal.Scrollbar.thumb",
                                  {"expand": "1", "sticky": "nswe"})],
                }),
            ])
        except Exception:
            pass
        st.configure("TEntry", fieldbackground=c["card_alt"], foreground=c["text"],
                     bordercolor=c["border"], lightcolor=c["border"],
                     darkcolor=c["border"], insertcolor=c["text"], padding=(6, 4))
        st.map("TEntry", bordercolor=[("focus", c["accent"])])
        st.configure("TCombobox", fieldbackground=c["card_alt"], background=c["card_alt"],
                     foreground=c["text"], arrowcolor=c["muted"],
                     bordercolor=c["border"], lightcolor=c["border"],
                     darkcolor=c["border"], padding=(6, 3))
        st.map("TCombobox",
               fieldbackground=[("readonly", c["card_alt"])],
               foreground=[("readonly", c["text"])],
               selectbackground=[("readonly", c["card_alt"])],
               selectforeground=[("readonly", c["text"])],
               bordercolor=[("focus", c["accent"])])
        try:
            root.option_add("*TCombobox*Listbox.background", c["card"])
            root.option_add("*TCombobox*Listbox.foreground", c["text"])
            root.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
            root.option_add("*TCombobox*Listbox.selectForeground", c["on_accent"])
        except Exception:
            pass
        st.configure("Treeview", background=c["card"], fieldbackground=c["card"],
                     foreground=c["text"], bordercolor=c["border"], rowheight=24)
        st.configure("Treeview.Heading", background=c["card_alt"], foreground=c["text"],
                     relief="flat", font=FONT_SM)
        st.map("Treeview", background=[("selected", c["accent"])],
               foreground=[("selected", c["on_accent"])])
        st.configure("TNotebook", background=c["bg"], bordercolor=c["border"])
        st.configure("TNotebook.Tab", background=c["card_alt"], foreground=c["muted"],
                     padding=(14, 6), font=FONT_SM)
        st.map("TNotebook.Tab",
               background=[("selected", c["card"])],
               foreground=[("selected", c["accent"])])
        st.configure("TLabelframe", background=c["card"], bordercolor=c["border"],
                     relief="solid")
        st.configure("TLabelframe.Label", background=c["card"], foreground=c["muted"],
                     font=FONT_SM)
        st.configure("TSeparator", background=c["divider"])
    except Exception:
        # 任何一条样式设不上都不该让界面起不来
        pass


# ---------------------------------------------------------------- 主题缩略图
def paint_thumb(cv, w, h, theme, active=False):
    """在 Canvas 上画一张"迷你界面"当主题预览（纯矩形，不用图片）。

    结构：标题栏（含强调线）→ 浅底 → 两张卡片 → 强调按钮 → 深色控制台。
    """
    c = theme["colors"]
    cv.delete("all")
    cv.configure(bg=c["head_bg"], highlightthickness=0)
    # 标题栏渐变（分 12 段近似，缩略图不需要很细）
    steps = 14
    for i in range(steps):
        x1 = int(w * i / steps)
        x2 = int(w * (i + 1) / steps) + 1
        cv.create_rectangle(x1, 0, x2, 26, fill=mix(c["head_bg"], c["head_bg2"], i / (steps - 1.0)),
                            outline="")
    cv.create_rectangle(0, 25, w, 27, fill=c["head_line"], outline="")
    # 标题栏里的图标与文字
    cv.create_rectangle(9, 8, 19, 18, fill=c["head_line"], outline="")
    cv.create_rectangle(25, 9, 78, 13, fill=c["head_txt"], outline="")
    cv.create_rectangle(25, 16, 58, 19, fill=mix(c["head_bg"], c["head_sub"], 0.7), outline="")
    cv.create_rectangle(w - 46, 10, w - 9, 16, fill=c["clock"], outline="")
    # 内容底
    cv.create_rectangle(0, 27, w, h, fill=c["bg"], outline="")
    # 卡片 1
    top = 36
    cv.create_rectangle(10, top, w - 22, top + 34, fill=c["shadow"], outline="")
    cv.create_rectangle(9, top, w - 23, top + 33, fill=c["card"], outline=c["border"])
    cv.create_rectangle(16, top + 8, 52, top + 11, fill=c["muted"], outline="")
    cv.create_rectangle(16, top + 17, 120, top + 26, fill=c["card_alt"], outline=c["border"])
    # 强调按钮
    cv.create_rectangle(w - 92, top + 8, w - 32, top + 25, fill=c["accent"], outline="")
    # 卡片 2（更矮）
    top2 = top + 42
    cv.create_rectangle(10, top2, w - 22, top2 + 26, fill=c["shadow"], outline="")
    cv.create_rectangle(9, top2, w - 23, top2 + 25, fill=c["card"], outline=c["border"])
    for i, key in enumerate(("chip_bg", "chip_bg", "chip_bg")):
        x = 16 + i * 34
        cv.create_rectangle(x, top2 + 8, x + 28, top2 + 18, fill=c[key], outline=c["chip_border"])
    # 控制台
    top3 = top2 + 33
    if top3 + 16 < h:
        cv.create_rectangle(9, top3, w - 9, h - 8, fill=c["console_bg"], outline=c["border"])
        for i, key in enumerate(("console_fg", "console_fg", "console_fg")):
            cv.create_rectangle(15, top3 + 7 + i * 7, 15 + (46 + i * 18), top3 + 10 + i * 7,
                                fill=mix(c["console_bg"], c[key], 0.55), outline="")
    if active:
        cv.create_rectangle(1, 1, w - 1, h - 1, outline=c["accent"], width=2)
