# 暗区突围无限小助手 · 自动签到（图形界面）
# 用法：python aq_app.py  （或双击 aq_app.pyw / 打包后的 exe）
# 依赖：Python 3.8+（tkinter 内置），无需第三方库

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import aq_theme

import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32
_user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
_user32.SetParent.restype = wintypes.HWND

# ★ 2026-12-29（v1.2.0 P1）：无边框窗口边缘拖拽缩放用到的 Win32 接口。
#   注意 argtypes：64 位下 HWND/LPARAM 是指针宽度，不声明会被默认 c_int 截断。
_WM_NCHITTEST = 0x0084
_WM_SETCURSOR = 0x0020
_WM_NCLBUTTONDOWN = 0x00A1
_WM_MOUSEMOVE = 0x0200
_WM_LBUTTONUP = 0x0202
_WM_CAPTURECHANGED = 0x0215
_HT_LEFT, _HT_RIGHT, _HT_TOP, _HT_BOTTOM = 10, 11, 12, 15
_HT_TOPLEFT, _HT_TOPRIGHT, _HT_BOTTOMLEFT, _HT_BOTTOMRIGHT = 13, 14, 16, 17
_RESIZE_HITS = frozenset((_HT_LEFT, _HT_RIGHT, _HT_TOP, _HT_BOTTOM,
                          _HT_TOPLEFT, _HT_TOPRIGHT, _HT_BOTTOMLEFT, _HT_BOTTOMRIGHT))
# 光标资源 ID（MAKEINTRESOURCE）：东西/南北/主对角/副对角
_RESIZE_CURSORS = {_HT_LEFT: 32644, _HT_RIGHT: 32644,
                   _HT_TOP: 32645, _HT_BOTTOM: 32645,
                   _HT_TOPLEFT: 32642, _HT_BOTTOMRIGHT: 32642,
                   _HT_TOPRIGHT: 32643, _HT_BOTTOMLEFT: 32643}
_EDGE_PX = 6
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_set_wndproc = getattr(_user32, "SetWindowLongPtrW", None) or _user32.SetWindowLongW
try:
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _user32.GetCursorPos.restype = wintypes.BOOL
    _user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     wintypes.UINT]
    _user32.SetWindowPos.restype = wintypes.BOOL
    _user32.SetCapture.argtypes = [wintypes.HWND]
    _user32.SetCapture.restype = wintypes.HWND
    _user32.ReleaseCapture.argtypes = []
    _user32.ReleaseCapture.restype = wintypes.BOOL
    _user32.GetCapture.argtypes = []
    _user32.GetCapture.restype = wintypes.HWND
    _user32.IsZoomed.argtypes = [wintypes.HWND]
    _user32.IsZoomed.restype = wintypes.BOOL
    _user32.IsIconic.argtypes = [wintypes.HWND]
    _user32.IsIconic.restype = wintypes.BOOL
    _user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    _user32.GetDpiForWindow.restype = wintypes.UINT
    _user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
    _user32.LoadCursorW.restype = ctypes.c_void_p
    _user32.SetCursor.argtypes = [ctypes.c_void_p]
    _user32.SetCursor.restype = ctypes.c_void_p
    _user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                        wintypes.WPARAM, wintypes.LPARAM]
    _user32.CallWindowProcW.restype = ctypes.c_ssize_t
    _set_wndproc.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    _set_wndproc.restype = ctypes.c_void_p
except Exception:
    pass


def find_window(title, visible_only=True):
    """按标题精确找窗口 HWND"""
    found = []

    def cb(hwnd, lparam):
        if visible_only and not _user32.IsWindowVisible(hwnd):
            return True
        n = _user32.GetWindowTextLengthW(hwnd)
        if n > 0:
            buf = ctypes.create_unicode_buffer(n + 1)
            _user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.strip() == title:
                found.append(hwnd)
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found[0] if found else None


def find_qq_window():
    """QQ 主窗口"""
    return find_window("QQ")


def find_qq_login_window():
    """QQ 登录窗口（标题 '腾讯QQ'），只有未登录/切换账号时才存在"""
    return find_window("腾讯QQ")

BASE_DIR = None


def _find_base_dir():
    """EXE 打包后 __file__ 在临时解压目录，需要从 exe 位置向上找 tools 目录"""
    if getattr(sys, "frozen", False):
        d = os.path.dirname(os.path.abspath(sys.executable))
    else:
        d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):
        if os.path.isdir(os.path.join(d, "tools")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = _find_base_dir()
TOOLS = os.path.join(BASE_DIR, "tools")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LOG_DIR = os.path.join(BASE_DIR, "logs")
# 优先用 PowerShell 7（pwsh）：5.1 不支持 System.Drawing.Common、读无 BOM UTF-8 会乱码
PS_EXE = shutil.which("pwsh") or "powershell"

if getattr(sys, "frozen", False):
    # 打包成 exe 后 sys.executable 是 exe 本身，需要找系统 python 来跑 tools 脚本。
    # ★ 2026-12-29 安装版：优先用安装包里自带的 runtime\python\python.exe（无需用户装 Python）
    import shutil
    _bundled_py = os.path.join(BASE_DIR, "runtime", "python", "python.exe")
    PY = (_bundled_py if os.path.isfile(_bundled_py)
          else (shutil.which("python") or shutil.which("py") or "python"))
else:
    PY = sys.executable
# 用 pythonw 时不弹黑窗
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# ★ 2026-12-29：主界面画风快切条用的短名（5 个玻璃变体）
_GLASS_SHORT = {"glass": "深空", "glass_aurora": "极光", "glass_rose": "绯樱",
                "glass_amber": "琥珀", "glass_frost": "冰霜"}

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

TASKS = [
    ("签到", "aq_sign_http.py"),
    ("刷新商店", "aq_refresh_shop.py"),
    ("领取任务", "aq_tasks.py"),
    ("活跃度奖励", "aq_week_rewards.py"),
]

# ---------- 版本号（2026-12-06 晚） ----------
# ★ 以后每次打包发版，这个号必须 +1，否则新版本检查永远说「已是最新」。
APP_VERSION = "1.2.0"
UPDATE_DIR = os.path.join(BASE_DIR, "updates")


_PROP_NAMES = None


def _prop_name(iid):
    """物品数字ID → 中文名（渲染兜底，不依赖商店脚本；旧缓存也能显示）

    数据源：assets/itemdb/id_name_map.json（由 tools/aq_prop_info.py 生成）
    查不到返回 None。
    """
    global _PROP_NAMES
    if not iid:
        return None
    if _PROP_NAMES is None:
        _PROP_NAMES = {}
        try:
            p = os.path.join(BASE_DIR, "assets", "itemdb", "id_name_map.json")
            if os.path.exists(p):
                _PROP_NAMES = json.load(open(p, encoding="utf-8")) or {}
        except Exception:
            _PROP_NAMES = {}
    v = _PROP_NAMES.get(str(iid))
    if isinstance(v, dict):
        return v.get("name")
    if isinstance(v, str):
        return v
    return None


def _name_or_id(iid, cached_name=""):
    """优先用数据里带的名字，其次查本地名表，最后回退 #ID"""
    n = (cached_name or "").strip()
    if n:
        return n
    return _prop_name(iid) or ("物品 #%s" % iid)


def _shop_cache_path(openid):
    d = os.path.join(BASE_DIR, "assets", "shop_cache")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "%s.json" % (openid or "default"))


def _shop_cache_read(openid):
    """读缓存：返回 (data, date_str, saved_at) ；没有则 (None, None, None)"""
    try:
        p = _shop_cache_path(openid)
        if not os.path.exists(p):
            return None, None, None
        d = json.load(open(p, encoding="utf-8"))
        return d.get("data"), d.get("date"), d.get("saved_at")
    except Exception:
        return None, None, None


def _shop_cache_write(openid, data, date_str):
    try:
        p = _shop_cache_path(openid)
        import datetime as _d
        json.dump({"date": date_str,
                   "saved_at": _d.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                   "data": data}, open(p, "w", encoding="utf-8"),
                  ensure_ascii=False)
    except Exception:
        pass


def _cfg_openid(path):
    """从配置读 openid"""
    try:
        cfg = json.load(open(path, encoding="utf-8"))
        m = re.search(r"openid=([0-9A-Za-z]+)", cfg.get("cookie") or "")
        return m.group(1) if m else None
    except Exception:
        return None


# ==================== 商店刷出钥匙提醒（2026-12-29） ====================
# 需求：「商店刷新出钥匙时提醒」。实现分三层：
#   ① 检测：_shop_key_items() 从 trades 里挑出卖的是「钥匙」的条目（名字含“钥匙”）
#   ② 去重：同一账号同一天、同一批钥匙只弹一次窗（指纹 = 钥匙 id+数量+库存）
#   ③ 展示：商店窗口顶部横幅 + 主界面日志/状态行 + 弹窗
_SHOP_KEY_STATE = os.path.join(BASE_DIR, "assets", "shop_cache", "key_alert_state.json")


def _shop_key_items(trades):
    """从商店 trades 里挑出卖的是「钥匙」的条目（按出现顺序）。

    每个元素：{"id","name","name_ok","num","remain","limit","sold"}
    ★ 只认「卖出的东西」（sell_name）是不是钥匙 —— 兑换物里出现钥匙不算“刷出钥匙”。
    """
    out = []
    for t in (trades or []):
        if not isinstance(t, dict):
            continue
        nm = (t.get("sell_name") or "").strip()
        ok = t.get("sell_name_ok")
        if not nm:
            nm = _prop_name(t.get("sell_id")) or ""
            ok = bool(nm)
        if "钥匙" not in nm:
            continue
        remain = t.get("remain")
        limit = t.get("limit")
        out.append({
            "id": t.get("sell_id"),
            "name": nm,
            "name_ok": True if ok is None else bool(ok),
            "num": t.get("sell_num"),
            "remain": remain,
            "limit": limit,
            "sold": (limit is not None and remain == 0),
        })
    return out


def _shop_key_sig(items):
    """钥匙清单指纹：同一批钥匙不重复提醒；换了钥匙/数量/库存就重新提醒。"""
    parts = []
    for it in (items or []):
        parts.append("%s:%s:%s:%s" % (it.get("id") or it.get("name"), it.get("num"),
                                       it.get("remain"), it.get("limit")))
    return "|".join(sorted(parts))


def _shop_key_already_notified(openid, sig):
    try:
        import datetime as _d
        d = json.load(open(_SHOP_KEY_STATE, encoding="utf-8"))
        rec = (d or {}).get(str(openid or "default")) or {}
        return (rec.get("sig") == sig
                and rec.get("date") == _d.date.today().isoformat())
    except Exception:
        return False


def _shop_key_mark_notified(openid, sig):
    try:
        import datetime as _d
        d = {}
        if os.path.exists(_SHOP_KEY_STATE):
            try:
                d = json.load(open(_SHOP_KEY_STATE, encoding="utf-8")) or {}
            except Exception:
                d = {}
        if not isinstance(d, dict):
            d = {}
        d[str(openid or "default")] = {
            "sig": sig,
            "date": _d.date.today().isoformat(),
            "at": _d.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        os.makedirs(os.path.dirname(_SHOP_KEY_STATE), exist_ok=True)
        json.dump(d, open(_SHOP_KEY_STATE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


def _auto_backup_config():
    """启动时把 config 里的账号文件备份一份到 backup/config-auto-<日期>/ ，防止被误删"""
    try:
        import datetime as _dt
        src = CONFIG_DIR
        if not os.path.isdir(src):
            return
        files = [f for f in os.listdir(src) if f.endswith(".json")]
        if not files:
            return
        dst = os.path.join(BASE_DIR, "backup",
                           "config-auto-%s" % _dt.date.today().isoformat())
        os.makedirs(dst, exist_ok=True)
        for f in files:
            s1 = os.path.join(src, f)
            s2 = os.path.join(dst, f)
            try:
                if (not os.path.exists(s2)) or os.path.getsize(s1) != os.path.getsize(s2):
                    import shutil as _sh
                    _sh.copy2(s1, s2)
            except Exception:
                pass
    except Exception:
        pass


def _detect_mini_program():
    """检测小程序进程是否在运行。返回 (running, 说明)。"""
    try:
        for exe, name in (("WeChatAppEx.exe", "微信小程序容器 WeChatAppEx"),
                          ("QQ.exe", "QQ")):
            try:
                r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + exe, "/FO", "CSV", "/NH"],
                                   capture_output=True, timeout=15)
                out = (r.stdout or b"").decode("gbk", "replace")
                if exe.split(".")[0].lower() in out.lower():
                    return True, "%s 已在运行" % name
            except Exception:
                continue
        return False, "没有检测到小程序进程（WeChatAppEx / QQ 都没在跑）"
    except Exception as e:
        return False, "进程检测失败：%r" % (e,)


def _resource_path(name):
    """打包后资源在 _MEIPASS 临时目录；源码运行时在脚本目录"""
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), name)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


class App:
    # ---------- UI 主题（2026-12-03 整体改版：暗区风格 + 统一配色/字号/间距） ----------
    C_HEAD_BG = "#10161f"     # 标题栏底（近黑蓝）
    C_HEAD_TXT = "#ffffff"
    C_HEAD_SUB = "#8fb4e8"    # 标题栏次要文字 / B 站署名
    C_BG = "#f2f4f7"          # 内容区底
    C_CARD = "#ffffff"        # 卡片底
    C_BORDER = "#e3e7ee"
    C_TEXT = "#1f2937"
    C_MUTED = "#6b7280"
    C_ACCENT = "#e8722a"      # 主色：暗区突围橙
    C_ACCENT_HI = "#c95f1d"
    C_CLOCK = "#9fc3ff"
    BILI_URL = "https://space.bilibili.com/3494374512004011"
    FONT_UI = ("Microsoft YaHei UI", 10)
    FONT_SM = ("Microsoft YaHei UI", 9)
    FONT_MONO = ("Consolas", 10)

    def _drop_topmost(self, win):
        """开窗 500ms 后取消置顶（配合 _place_child：既有置顶效果、又不跟随主窗口最小化）"""
        try:
            if win is not None and win.winfo_exists():
                win.attributes("-topmost", False)
        except Exception:
            pass

    def _reuse_child(self, key):
        """★ 单例复用：同一个按钮重复点，不新建窗口、不重复加载。

        返回 True 表示已有窗口、已抬到前面，调用方应直接 return 不再建新的。
        key 用字符串标识（"shop"/"rewards"/"tutorial"/"welcome"...）。
        """
        d = getattr(self, "_child_wins", None)
        if d is None:
            d = self._child_wins = {}
        w = d.get(key)
        if w is None:
            return False
        try:
            if not w.winfo_exists():
                d.pop(key, None)
                return False
            w.deiconify()
            w.lift()
            try:
                w.focus_force()
            except Exception:
                pass
            return True
        except Exception:
            d.pop(key, None)
            return False

    def _reg_child(self, key, win):
        """登记子窗口，销毁时自动注销（否则 _reuse_child 会拿到死窗口）"""
        d = getattr(self, "_child_wins", None)
        if d is None:
            d = self._child_wins = {}
        d[key] = win
        try:
            # ★ <Destroy> 会因为子控件销毁而冒泡到 Toplevel 的 bindtag 上，
            #   必须判断 event.widget 就是窗口本体，否则重绘内容（如赞助弹窗切步骤）
            #   会把登记表里的自己注销掉，之后关不掉、也复用不了。
            win.bind("<Destroy>", lambda e, k=key, w=win:
                     self._unreg_child(k, w) if e.widget is w else None, add="+")
        except Exception:
            pass

    def _unreg_child(self, key, win):
        d = getattr(self, "_child_wins", {})
        # <Destroy> 会为每个子控件各触发一次，只在窗口本体上注销
        try:
            if d.get(key) is win:
                d.pop(key, None)
        except Exception:
            pass

    def _place_child(self, win, w, h):
        """弹窗定位：相对主窗口居中 + 多窗口级联错开 + 始终压在主界面之上。

        ★ 2026-12-03（用户要求）：所有弹出的子窗口都要显示在主界面上面，
          并且不要全都堆在左上角。
          - transient(root)：Windows 会保证子窗口始终在父窗口之上，切走再切回来也不丢
          - 居中于主窗口 + 按已开窗口数做 26px 级联偏移，开多个也不会完全重叠
          - 最后再夹到屏幕范围内，避免超出屏幕看不见
        """
        try:
            # ★ 2026-12-06：删掉原来的 self.root.update_idletasks()（矩阵实验定位）。
            #   新 Toplevel 还没映射时先 update_idletasks，之后 geometry 的 +X+Y
            #   会被 Windows 丢弃——尺寸生效、位置落到 WM 级联位（开多了级联锚点
            #   还会重置，直接出现在屏幕左上角），「居中于主窗口」完全失效。
            #   去掉这一句后坐标全部生效；主窗口未完成布局的兜底由下面的
            #   rw<200 分支承担（映射后的 winfo 读数本来就是实时的）。
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            if rw < 200 or rh < 200:          # 主窗口还没完成布局
                rw, rh = 1000, 700
            n = getattr(self, "_child_seq", 0)
            self._child_seq = (n + 1) % 6
            off = n * 26
            x = rx + (rw - w) // 2 + off
            y = ry + (rh - h) // 2 + off
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            x = max(8, min(x, sw - w - 16))
            y = max(8, min(y, sh - h - 56))
            win.geometry("%dx%d+%d+%d" % (w, h, x, y))
            # ★ 不要 transient(root)：transient 会让子窗口在主窗口最小化时
            #   **一起被隐藏/收起**（用户明确反馈过）。
            #   改用「独立窗口 + 开窗瞬间短暂 topmost」，既有置顶效果又不跟随最小化：
            #   500ms 后自动取消 topmost，用户点主界面时子窗口不会一直压着。
            try:
                win.attributes("-topmost", True)
                win.after(500, lambda: self._drop_topmost(win))
            except Exception:
                pass
            win.lift()
            try:
                win.focus_force()
            except Exception:
                pass
        except Exception:
            try:
                win.geometry("%dx%d" % (w, h))
            except Exception:
                pass

    def _open_bili(self):
        """点标题栏署名 → 打开 B 站主页"""
        try:
            import webbrowser
            webbrowser.open(self.BILI_URL)
            self.append("🔗 已打开作者 B 站主页：%s" % self.BILI_URL)
        except Exception as e:
            self.append("⚠ 打开浏览器失败：%r" % (e,))

    def __init__(self, root, splash=None):
        self.root = root
        self._splash = splash                     # ★ 2026-12-29：启动加载画面（可为 None）
        self.silent_mode = "--silent" in sys.argv   # 开机静默跑：不显示窗口、跑完退出
        self._splash_set(12, "正在初始化…")
        self.root.title("暗区突围无限小助手 · 自动签到")
        # 窗口左上角 / 任务栏图标（tkinter 默认不带 exe 图标，必须手动设）
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                self.root.iconbitmap(default=ico)
        except Exception:
            pass
        self.root.geometry("1000x700")
        self.root.minsize(840, 600)
        # ★ 2026-12-29：自绘窗口控制区（去掉系统标题栏，最小化/最大化/关闭画在 header 右上角）
        try:
            self._init_window_chrome()
        except Exception:
            pass
        try:
            self.root.configure(bg=self.C_BG)
        except Exception:
            pass
        self.busy = False
        self._qq_state = None   # (hwnd, 原父窗口, 原位置) —— 嵌入 QQ 时记录，退出/关闭时还原

        # ★ 设置项（2026-12-05）：统一存 config\settings.json，窗口里改完点保存即刻生效。
        #   两个开机开关的 var 在 _build 里建（主界面也要用），这里只建新增的。
        _st = self._load_settings()
        # ★ 2026-12-29：启动加载画面可开可关（settings.json → splash_enabled）
        self.splash_enabled_var = tk.BooleanVar(
            master=root, value=bool(_st.get("splash_enabled", True)))
        self.cookie_check_var = tk.BooleanVar(master=root,
                                              value=bool(_st.get("check_cookie_on_start", True)))
        self.notify_done_var = tk.BooleanVar(master=root,
                                             value=bool(_st.get("notify_when_done", False)))
        _steps = _st.get("run_steps")
        if not isinstance(_steps, list) or not _steps:
            _steps = [lbl for lbl, _sc in TASKS]
        self.step_vars = {}
        for _lbl, _sc in TASKS:
            self.step_vars[_lbl] = tk.BooleanVar(master=root, value=_lbl in _steps)
        try:
            _zs = float(_st.get("zoom_sensitivity", 0.01) or 0.01)
        except Exception:
            _zs = 0.01
        if not (0.002 <= _zs <= 0.05):
            _zs = 0.01
        self.zoom_sens_var = tk.DoubleVar(master=root, value=_zs)

        # ★ 日志自动清理（2026-12-06）：默认每 30 天清一次、只留最近 30 天。
        #   两个值都可自定义；只删「文件名带日期且过期」的日志，
        #   run_history.json / cookie_status.json 这类状态文件永不动。
        self.log_clean_var = tk.BooleanVar(
            master=root, value=bool(_st.get("log_clean_enabled", True)))
        self.log_keep_var = tk.StringVar(
            master=root, value=str(self._norm_days(_st.get("log_keep_days"), 30)))
        self.log_every_var = tk.StringVar(
            master=root, value=str(self._norm_days(_st.get("log_clean_every_days"), 30)))

        # ★ 定时自动跑（2026-12-06）：走 Windows 计划任务 AQ_DailySign，
        #   关掉程序也会跑。三种模式：
        #     default = 现状（每天 12:30 起每 4 小时，到 20:30，静默）
        #     custom  = 自己定间隔 + 时间段
        #     off     = 停用计划任务
        #   跑法：静默（默认，--bootrun 无窗口）/ 弹窗（--schedrun 开窗跑完弹结果）。
        #   跑的内容与开机跑同口径：今天没跑过→全套，跑过→轻量（任务+活跃度）。
        _sm = str(_st.get("schedule_mode") or "default").strip().lower()
        if _sm not in ("off", "default", "custom"):
            _sm = "default"
        self.sched_mode_var = tk.StringVar(master=root, value=_sm)
        self.sched_min_var = tk.StringVar(
            master=root, value=str(self._norm_minutes(_st.get("schedule_interval_min"), 60)))
        self.sched_start_var = tk.StringVar(
            master=root, value=self._norm_hhmm(_st.get("schedule_start"), "08:00"))
        self.sched_end_var = tk.StringVar(
            master=root, value=self._norm_hhmm(_st.get("schedule_end"), "23:00"))
        self.sched_popup_var = tk.BooleanVar(
            master=root, value=bool(_st.get("schedule_popup", False)))

        # ================= 主题（2026-12-05） =================
        self._splash_set(24, "正在加载主题…")
        # 全界面颜色都来自 aq_theme 的色板：C_XXX 用 _bind_palette() 绑成实例属性，
        # 所以老代码里的 self.C_CARD 之类写法不用动；换主题 = 换色板 + 重建界面。
        # ★ 2026-12-06：多一套「自定义」，先把用户存的三色注册进去再 normalize，
        #   否则 theme_id=custom 会被当成不存在的 id 掉回默认主题。
        # ★ 自愈：custom_theme 缺失/被写成 null（老版本 _save_theme_setting 只写
        #   theme_id 留下的坑）且方案库里有货 → 拿最后存的那套顶上并写回文件，
        #   免得用户看到「主题显示自定义、颜色却是默认橙」以为配色丢了。
        _ct = _st.get("custom_theme")
        _ct_ok = (isinstance(_ct, dict)
                  and all(isinstance(_ct.get(k), str) and _ct.get(k)
                          for k in ("accent", "bg", "head_bg")))
        if (not _ct_ok) and _st.get("theme_id") == aq_theme.CUSTOM_ID:
            _sch = _st.get("custom_schemes")
            _pick = None
            if isinstance(_sch, list):
                for _it in reversed(_sch):
                    if isinstance(_it, dict) and _it.get("accent"):
                        _pick = _it
                        break
            if isinstance(_pick, dict):
                _ct = _pick
                _st["custom_theme"] = {k: _pick.get(k) for k in
                                       ("accent", "bg", "head_bg", "name")}
                try:
                    os.makedirs(CONFIG_DIR, exist_ok=True)
                    with open(self._settings_path(), "w", encoding="utf-8") as _f:
                        json.dump(_st, _f, ensure_ascii=False, indent=2)
                except Exception:
                    pass
        self._custom_cfg = aq_theme.custom_theme_cfg(_ct)
        aq_theme.register_custom(self._custom_cfg)
        # ★ 2026-12-29：1.1.0 起「整套界面换液态玻璃」—— 老用户第一次升上来自动切到玻璃主题一次；
        #   之后用户再自己换别的主题就尊重用户的选择（靠 theme_glass_migrated 标记）。
        try:
            if not _st.get("theme_glass_migrated"):
                _st["theme_id"] = getattr(aq_theme, "GLASS_ID", "glass")
                _st["theme_glass_migrated"] = True
                os.makedirs(CONFIG_DIR, exist_ok=True)
                with open(self._settings_path(), "w", encoding="utf-8") as _f:
                    json.dump(_st, _f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        self._theme_id = aq_theme.normalize(_st.get("theme_id"))
        self.T = aq_theme.get(self._theme_id)
        # ★ 2026-12-29：记住上次用的玻璃变体 —— 「经典 ⇄ 液态玻璃」快速切换时回到它
        _lg = _st.get("last_glass_theme")
        self._glass_last = _lg if aq_theme.is_glass(_lg) else aq_theme.GLASS_ID
        self._bind_palette()
        aq_theme.apply_ttk(root, self.T)
        self._glass_bg = None          # 液态玻璃底图（PhotoImage，挂 self 防 GC）
        self._glass_job = None

        # 会被反复重建的变量先建好：重建时不丢当前值
        self.account_var = tk.StringVar(master=root, value="（未检测）")
        self.status = tk.StringVar(master=root, value="就绪。点「一键全自动」开始。")
        self.clock_var = tk.StringVar(master=root, value="🕒 --:--:--")
        self.boot_status_var = tk.StringVar(master=root, value="")
        self.autorun_var = tk.BooleanVar(
            master=root,
            value=bool(_st.get("auto_run_on_boot", False)) and self._has_bootrun_task())
        self.autostart_var = tk.BooleanVar(master=root, value=self._is_autostart_on())
        # 版本与更新（2026-12-06 晚）
        self.update_url_var = tk.StringVar(
            master=root, value=str(_st.get("update_url") or ""))
        self.update_auto_var = tk.BooleanVar(
            master=root, value=bool(_st.get("update_auto_check", True)))

        self._preview_mode = "--ui-preview" in sys.argv   # tools\aq_ui_preview.py 截图用
        self._rebuilding = False
        self._pending_log = []
        self._theme_win = None
        self._head_job = None
        self._load_title_icon()

        # ★ 开机自启时（带 --autostart）才进入自动跑判定；预览截图时绝不触发
        if not self._preview_mode:
            try:
                self.root.after(800, self.maybe_boot_run)
            except Exception:
                pass

        self._splash_set(46, "正在构建界面…")
        self._build_ui()

        # 实时时钟：每秒对齐整秒刷新（原来在旧界面段里启动，2026-12-05 改版后挪到这）
        self._clock_alive = True
        self.root.after(300, self._main_clock_tick)

        self._splash_set(74, "正在读取账号配置…")
        self.load_accounts()
        self.append("程序已启动。账号配置目录：%s" % CONFIG_DIR)
        self.append("提示：每次运行前会自动检查 Cookie 是否失效，失效会提醒重新绑定。")
        self._splash_set(94, "正在收尾…")
        if not self._preview_mode:
            # 启动后自检：Cookie 有效性 + 开机任务自愈
            # （--schedrun 自己在跑前查，别在启动时重复弹一次）
            if "--schedrun" not in sys.argv:
                self.root.after(1200, self._startup_cookie_check)
            self.root.after(1800, self._heal_autostart)
            # 抓包异常退出会把系统代理留在 127.0.0.1:8080（全机断网观感），启动时自愈
            self.root.after(2400, self._heal_proxy)
            # 日志自动清理：默认每 30 天一次、只留最近 30 天（可在设置里改）
            self.root.after(3000, self._auto_clean_logs)
            # 定时跑自愈：设置说开着但计划任务被删了 → 按设置补建
            self.root.after(3600, self._sched_heal)
            # 新版本检查：启动 4 秒后静默拉一次（填了地址 + 开着自动检查才拉）
            self.root.after(4000, self._auto_check_update)
        # ★ --schedrun：计划任务「弹窗跑」入口 —— 开窗、跑一遍、弹结果。
        #   单实例保护在 main() 里（程序已开着就不再开第二个窗）。
        if "--schedrun" in sys.argv:
            self.root.after(2500, self._sched_run)
        # ★ 2026-12-29 液态玻璃：主窗口铺底图（主题是 glass 才画；换肤时在 _apply_theme 里重画）
        try:
            self.root.bind("<Configure>", self._schedule_glass, add="+")
            if self._glass_on():
                self._paint_glass_bg()
        except Exception:
            pass
        self._splash_set(100, "加载完成")

    def _splash_set(self, pct, text=None):
        """推进启动加载画面（没有 splash 时静默跳过）"""
        sp = getattr(self, "_splash", None)
        if sp is None:
            return
        try:
            sp.set(pct, text)
            sp.flush()
        except Exception:
            pass

    # ==================== 主题 / 界面构件 ====================
    def _bind_palette(self):
        """把主题色板绑成 self.C_XXX（老代码全部读这些名字）"""
        for k, v in self.T["colors"].items():
            setattr(self, "C_" + k.upper(), v)
        # 窗口自身的底色也要跟着换：主界面四周有 14px 外边距、卡片之间也有缝，
        # 这些地方露出来的就是 root 的 bg（以前固定成默认浅灰，深色皮肤会镶一圈白边）
        try:
            self.root.configure(bg=self.C_BG)
        except Exception:
            pass

    # ---------- 液态玻璃底图（2026-12-29） ----------
    def _glass_on(self):
        """当前是不是液态玻璃主题（5 款玻璃组件全部走 is_glass）"""
        return aq_theme.is_glass(getattr(self, "_theme_id", ""))

    def _paint_glass_bg(self):
        """把玻璃底图画到主窗口最底层（随窗口大小变化重画，防抖 60ms）"""
        self._glass_job = None
        if not self._glass_on():
            return
        try:
            w = self.root.winfo_width()
            h = self.root.winfo_height()
        except Exception:
            return
        if w < 200 or h < 200:
            w, h = 1000, 700
        try:
            ph = aq_theme.glass_backdrop(w, h, master=self.root, variant="app",
                                         tid=getattr(self, "_theme_id", None))
        except Exception:
            ph = None
        if ph is None:
            return
        self._glass_bg = ph
        try:
            cv = getattr(self, "_glass_cv", None)
            if cv is None or not cv.winfo_exists():
                self._glass_cv = tk.Canvas(self.root, bg=self.C_BG,
                                           highlightthickness=0, bd=0)
                cv = self._glass_cv
            cv.place(x=0, y=0, relwidth=1, relheight=1)
            cv.delete("all")
            cv.create_image(0, 0, image=ph, anchor="nw")
            # ★★ 必须用 Tcl 的 lower：Canvas.lower() 是 canvas 的 tag_lower（图元），
            #   不是控件的层叠顺序（实测它抛 TclError 被吞 → 底图盖住整个界面）。
            cv.tk.call("lower", cv._w)    # 压到最底层（所有内容都盖在它上面）
        except Exception:
            pass

    def _schedule_glass(self, *_a):
        if not self._glass_on():
            return
        # ★ <Configure> 会因子控件尺寸变化冒泡到 toplevel 的绑定上 ——
        #   只认主窗口自己的事件，否则任何子控件变化都触发整张底图重画（0.3s）。
        try:
            if _a and getattr(_a[0], "widget", None) is not None and _a[0].widget is not self.root:
                return
        except Exception:
            pass
        try:
            if getattr(self, "_glass_job", None) is not None:
                self.root.after_cancel(self._glass_job)
        except Exception:
            pass
        try:
            self._glass_job = self.root.after(60, self._paint_glass_bg)
        except Exception:
            self._glass_job = None

    # ---------- 自绘窗口控制区（2026-12-29） ----------
    def _init_window_chrome(self):
        """把主窗口变成无边框（overrideredirect），并修 Win32 样式让它能最小化/进任务栏。

        overrideredirect 的窗口：
          · root.iconify() 会抛 TclError（override-redirect 不能 iconify）→ 用 Win32 ShowWindow(SW_MINIMIZE)
          · 默认是 WS_EX_TOOLWINDOW（不进任务栏、Alt+Tab 看不到）→ 去掉并加 WS_EX_APPWINDOW
          · 默认没有 WS_MINIMIZEBOX / WS_MAXIMIZEBOX / WS_SYSMENU → 补上（任务栏右键菜单才有反应）
        """
        self._frameless = False
        self._hwnd = 0
        self._win_max = False
        self._win_before_max = None
        self._drag_dx = None
        self._drag_dy = None
        self._win_resizing = None
        self._wndproc_ref = None
        self._old_wndproc = None
        if sys.platform != "win32":
            return
        try:
            self.root.overrideredirect(True)
            self._frameless = True
        except Exception:
            self._frameless = False
            return
        try:
            self.root.update_idletasks()
            _user32.GetParent.argtypes = [wintypes.HWND]
            _user32.GetParent.restype = wintypes.HWND
            self._hwnd = _user32.GetParent(self.root.winfo_id())
        except Exception:
            self._hwnd = 0
        self._apply_win_style()
        # ★ 2026-12-29（v1.2.0 P1）：子类化窗口过程 → 四边/四角可拖拽改大小
        self._install_win_subclass()

    def _apply_win_style(self):
        if not getattr(self, "_frameless", False) or not getattr(self, "_hwnd", 0):
            return
        try:
            GWL_STYLE, GWL_EXSTYLE = -16, -20
            st = _user32.GetWindowLongW(self._hwnd, GWL_STYLE) & 0xFFFFFFFF
            ex = _user32.GetWindowLongW(self._hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
            st |= 0x00020000 | 0x00010000 | 0x00080000     # MINIMIZEBOX | MAXIMIZEBOX | SYSMENU
            ex = (ex & ~0x00000080) | 0x00040000           # 去 TOOLWINDOW、加 APPWINDOW（进任务栏）
            _user32.SetWindowLongW(self._hwnd, GWL_STYLE, st)
            _user32.SetWindowLongW(self._hwnd, GWL_EXSTYLE, ex)
        except Exception:
            pass

    # ---------- 无边框窗口边缘拖拽缩放（2026-12-29 v1.2.0 P1） ----------
    # 为什么不用 WS_THICKFRAME：实测 overrideredirect 窗口一加它就多出一圈系统边框
    # 并把客户区缩进 7px（画好的玻璃底图/标题栏整体错位）。所以保持无边框样式，
    # 自己子类化 wndproc 接管 WM_NCHITTEST（光标形状）+ WM_NCLBUTTONDOWN（缩放循环）。
    def _install_win_subclass(self):
        if not (getattr(self, "_frameless", False) and getattr(self, "_hwnd", 0)):
            return
        if getattr(self, "_wndproc_ref", None) is not None:
            return
        try:
            WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND,
                                         wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
            self._wndproc_ref = WNDPROC(self._wndproc)
            old = _set_wndproc(self._hwnd, -4,   # GWLP_WNDPROC
                               ctypes.cast(self._wndproc_ref, ctypes.c_void_p))
            if old:
                self._old_wndproc = old
            else:
                self._wndproc_ref = None
                self._old_wndproc = None
        except Exception:
            self._wndproc_ref = None
            self._old_wndproc = None

    def _wndproc(self, hwnd, msg, wparam, lparam):
        """子类化窗口过程：只拦缩放相关消息，其余一律交还 Tk 原窗口过程。"""
        try:
            r = self._win_msg(hwnd, msg, wparam, lparam)
            if r is not None:
                return r
        except Exception:
            pass
        try:
            old = getattr(self, "_old_wndproc", None)
            if old:
                return _user32.CallWindowProcW(old, hwnd, msg, wparam, lparam)
        except Exception:
            pass
        return 0

    def _win_msg(self, hwnd, msg, wparam, lparam):
        if msg == _WM_NCHITTEST:
            hit = self._hit_test_resize(lparam)
            return hit if hit else None         # None → 交还 Tk（HTCLIENT）
        if msg == _WM_SETCURSOR:
            cid = _RESIZE_CURSORS.get(lparam & 0xFFFF)
            if cid:
                try:
                    _user32.SetCursor(_user32.LoadCursorW(None, ctypes.c_void_p(cid)))
                    return 1                    # TRUE：光标已设，别再让 Tk 改
                except Exception:
                    return None
            return None
        if msg == _WM_NCLBUTTONDOWN:
            if (wparam in _RESIZE_HITS
                    and not getattr(self, "_win_max", False)):
                try:
                    pt = wintypes.POINT()
                    _user32.GetCursorPos(ctypes.byref(pt))
                    self._resize_begin_at(int(wparam), pt.x, pt.y)
                    return 0                    # 吃掉：不让系统进默认的非客户区循环
                except Exception:
                    return None
            return None
        if msg == _WM_MOUSEMOVE:
            if getattr(self, "_win_resizing", None):
                try:
                    pt = wintypes.POINT()
                    _user32.GetCursorPos(ctypes.byref(pt))
                    self._resize_to(pt.x, pt.y)
                except Exception:
                    pass
                return 0
        if msg == _WM_LBUTTONUP:
            if getattr(self, "_win_resizing", None):
                try:
                    pt = wintypes.POINT()
                    _user32.GetCursorPos(ctypes.byref(pt))
                    self._resize_to(pt.x, pt.y)
                except Exception:
                    pass
                self._resize_end()
                return 0
        if msg == _WM_CAPTURECHANGED:
            self._win_resizing = None
            return None
        return None

    def _edge_gap(self):
        """边缘热区宽度（按 DPI 缩放；96 DPI 下 6px）"""
        try:
            dpi = int(_user32.GetDpiForWindow(self._hwnd) or 96)
        except Exception:
            dpi = 96
        return max(4, int(round(_EDGE_PX * dpi / 96.0)))

    def _window_rect(self):
        try:
            r = wintypes.RECT()
            if _user32.GetWindowRect(self._hwnd, ctypes.byref(r)):
                return (int(r.left), int(r.top), int(r.right), int(r.bottom))
        except Exception:
            pass
        return None

    def _hit_test_resize(self, lparam):
        """lparam 里的屏幕坐标落在窗口四边/四角 → 返回 HT* 码；否则 0。

        最大化 / 最小化状态下不响应（和系统窗口行为一致）。
        """
        if not (getattr(self, "_frameless", False) and getattr(self, "_hwnd", 0)):
            return 0
        if getattr(self, "_win_max", False):
            return 0
        try:
            if _user32.IsZoomed(self._hwnd) or _user32.IsIconic(self._hwnd):
                return 0
            x = ctypes.c_short(lparam & 0xFFFF).value
            y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            r = self._window_rect()
            if not r:
                return 0
            L, T, R, B = r
            if R - L < 2 or B - T < 2:
                return 0
            b = self._edge_gap()
            left = L <= x < L + b
            right = R - b <= x < R
            top = T <= y < T + b
            bottom = B - b <= y < B
            if left and top:
                return _HT_TOPLEFT
            if right and top:
                return _HT_TOPRIGHT
            if left and bottom:
                return _HT_BOTTOMLEFT
            if right and bottom:
                return _HT_BOTTOMRIGHT
            if left:
                return _HT_LEFT
            if right:
                return _HT_RIGHT
            if top:
                return _HT_TOP
            if bottom:
                return _HT_BOTTOM
        except Exception:
            pass
        return 0

    def _resize_begin_at(self, hit, cx, cy):
        """按下边缘：记录起始窗口矩形和光标位置，并抓鼠标（拖出窗口外也继续跟）。"""
        if hit not in _RESIZE_HITS:
            return
        r = self._window_rect()
        if not r:
            return
        # ★ 先 SetCapture 再写状态：已经持有 capture 时再调 SetCapture 会同步发
        #   WM_CAPTURECHANGED 给自己，处理函数会把 _win_resizing 清掉（顺序反了会丢）。
        try:
            _user32.SetCapture(self._hwnd)
        except Exception:
            pass
        self._win_resizing = {"hit": int(hit), "rect": r,
                              "cx": int(cx), "cy": int(cy), "last": None}

    def _resize_to(self, cx, cy):
        """拖拽中：按光标位移算新矩形，最小尺寸用 root.minsize() 兜底，再 SetWindowPos。"""
        st = getattr(self, "_win_resizing", None)
        if not st:
            return
        L, T, R, B = st["rect"]
        dx = int(cx) - st["cx"]
        dy = int(cy) - st["cy"]
        hit = st["hit"]
        if hit in (_HT_LEFT, _HT_TOPLEFT, _HT_BOTTOMLEFT):
            L += dx
        elif hit in (_HT_RIGHT, _HT_TOPRIGHT, _HT_BOTTOMRIGHT):
            R += dx
        if hit in (_HT_TOP, _HT_TOPLEFT, _HT_TOPRIGHT):
            T += dy
        elif hit in (_HT_BOTTOM, _HT_BOTTOMLEFT, _HT_BOTTOMRIGHT):
            B += dy
        try:
            mw, mh = self.root.minsize()
        except Exception:
            mw, mh = 840, 600
        mw, mh = int(mw or 0), int(mh or 0)
        if R - L < mw:
            if hit in (_HT_LEFT, _HT_TOPLEFT, _HT_BOTTOMLEFT):
                L = R - mw
            else:
                R = L + mw
        if B - T < mh:
            if hit in (_HT_TOP, _HT_TOPLEFT, _HT_TOPRIGHT):
                T = B - mh
            else:
                B = T + mh
        out = (L, T, R - L, B - T)
        if out == st.get("last"):
            return
        st["last"] = out
        try:
            _user32.SetWindowPos(self._hwnd, None, out[0], out[1], out[2], out[3],
                                 _SWP_NOZORDER | _SWP_NOACTIVATE)
        except Exception:
            pass

    def _resize_end(self):
        self._win_resizing = None
        try:
            if _user32.GetCapture() == self._hwnd:
                _user32.ReleaseCapture()
        except Exception:
            pass
        try:
            self.root.after(0, self._redraw_header_all)
        except Exception:
            pass

    def _win_minimize(self):
        try:
            if getattr(self, "_frameless", False) and getattr(self, "_hwnd", 0):
                _user32.ShowWindow(self._hwnd, 6)          # SW_MINIMIZE
            else:
                self.root.iconify()
        except Exception:
            pass

    def _win_toggle_max(self):
        if not (getattr(self, "_frameless", False) and getattr(self, "_hwnd", 0)):
            try:
                self.root.state("zoomed" if self.root.state() != "zoomed" else "normal")
            except Exception:
                pass
            return
        try:
            if getattr(self, "_win_max", False):
                _user32.ShowWindow(self._hwnd, 9)          # SW_RESTORE
                self._win_max = False
                g = getattr(self, "_win_before_max", None)
                if g:
                    self.root.after(20, lambda gg=g: self._safe_geometry(gg))
            else:
                self._win_before_max = self.root.geometry()
                _user32.ShowWindow(self._hwnd, 3)          # SW_MAXIMIZE
                self._win_max = True
        except Exception:
            pass
        try:
            self.root.after(60, self._redraw_header_all)
        except Exception:
            pass

    def _safe_geometry(self, g):
        try:
            if not self._win_max:
                self.root.geometry(g)
        except Exception:
            pass

    def _redraw_header_all(self):
        """窗口尺寸/状态变了以后重画标题栏（按钮的「最大化/还原」图标要跟着变）"""
        try:
            self._draw_header()
        except Exception:
            pass
        try:
            self._schedule_glass()
        except Exception:
            pass

    def _title_drag_start(self, e):
        """按住标题栏空白处拖动窗口（按钮区 / B站链接不启动拖动）"""
        if not getattr(self, "_frameless", False):
            return
        try:
            w = e.widget.winfo_width()
        except Exception:
            w = 1000
        if e.y <= 44 and e.x >= w - 150:
            return
        try:
            cur = self.root.tk.call("find_withtag", "bili") and e.widget.find_withtag("current")
            if cur and "bili" in e.widget.gettags(cur[0]):
                return
        except Exception:
            pass
        self._drag_dx = e.x_root - self.root.winfo_rootx()
        self._drag_dy = e.y_root - self.root.winfo_rooty()

    def _title_drag_move(self, e):
        if getattr(self, "_drag_dx", None) is None:
            return
        if getattr(self, "_win_max", False):
            return
        try:
            self.root.geometry("+%d+%d" % (e.x_root - self._drag_dx, e.y_root - self._drag_dy))
        except Exception:
            pass

    def _title_drag_end(self, _e=None):
        self._drag_dx = None
        self._drag_dy = None

    def _wbtn_hover(self, cv, tag, kind):
        """按钮 hover：底色变色（关闭用红色）；离开恢复透明"""
        try:
            if kind is None:
                cv.itemconfigure(tag, fill="")
            elif kind == "close":
                cv.itemconfigure(tag, fill="#e81123")
            else:
                cv.itemconfigure(tag, fill=aq_theme.mix(self.C_HEAD_BG, self.C_HEAD_TXT, 0.16))
        except Exception:
            pass

    def _draw_win_buttons(self, cv, w, h):
        """在标题栏画布右上角画三个窗口控制按钮（— □ ✕）。"""
        BW, BH, GAP = 44, 30, 0
        x0 = w - 6 - BW * 3
        y0 = 8
        hover = aq_theme.mix(self.C_HEAD_BG, self.C_HEAD_TXT, 0.16)
        fg = self.C_HEAD_TXT
        for i, (name, tip) in enumerate((("min", "最小化"), ("max", "最大化/还原"), ("close", "关闭"))):
            bx = x0 + i * (BW + GAP)
            tag = "wbtn_" + name
            # 底块（透明：用标题栏底色 = 不留痕；hover 时才填色）
            cv.create_rectangle(bx + 2, y0, bx + BW - 2, y0 + BH, fill="", outline="", tags=(tag,))
            mx = bx + BW // 2
            my = y0 + BH // 2
            if name == "min":
                cv.create_line(mx - 6, my + 1, mx + 6, my + 1, fill=fg, width=1.4, tags=(tag,))
            elif name == "max":
                if getattr(self, "_win_max", False):
                    cv.create_rectangle(mx - 6, my - 5, mx + 2, my + 3, outline=fg, width=1.2, tags=(tag,))
                    cv.create_line(mx - 2, my - 5, mx - 2, my - 8, mx + 6, my - 8, mx + 6, my, fill=fg, width=1.2, tags=(tag,))
                else:
                    cv.create_rectangle(mx - 6, my - 5, mx + 6, my + 5, outline=fg, width=1.2, tags=(tag,))
            else:
                cv.create_line(mx - 6, my - 6, mx + 6, my + 6, fill=fg, width=1.4, tags=(tag,))
                cv.create_line(mx + 6, my - 6, mx - 6, my + 6, fill=fg, width=1.4, tags=(tag,))


    def _load_title_icon(self):
        """标题栏图标：tk 原生 PhotoImage（挂 self 防 GC，打包后也不会空白）"""
        self._title_icon = None
        for name, div in (("app_icon.png", 5), ("app_icon_38.png", 1)):
            try:
                p = _resource_path(name)
                if not os.path.exists(p):
                    continue
                im = tk.PhotoImage(file=p)
                if div > 1:
                    im = im.subsample(div, div)
                self._title_icon = im
                return
            except Exception:
                self._title_icon = None

    def _card(self, parent, fill="x", expand=False, padx=0, pady=0):
        """卡片容器：外框当投影，内框是真正的卡片。

        返回 (outer, body)。outer 已 pack 到 parent 上。
        """
        glass = aq_theme.is_glass(getattr(self, "_theme_id", ""))
        outer = tk.Frame(parent, bg=self.C_SHADOW)
        outer.pack(fill=fill, expand=expand, padx=padx, pady=pady)
        body = tk.Frame(outer, bg=self.C_CARD, highlightbackground=self.C_BORDER,
                        highlightthickness=1)
        body.pack(fill="both", expand=True, padx=(0, 2), pady=(0, 3))
        if glass:
            # ★ 液态玻璃（2026-12-29）：卡片上沿一条冷光高光 —— 模拟玻璃边折射的白边
            try:
                hl = aq_theme.mix(self.C_CARD, "#ffffff", 0.30)
                tk.Frame(outer, bg=hl, height=1).place(relx=0, rely=0, relwidth=1)
            except Exception:
                pass
        return outer, body

    def _card_title(self, body, title, hint="", pady=(10, 2), pad=14):
        """卡片标题行：左侧一条强调色竖线 + 标题（+ 灰色小字说明）"""
        hd = tk.Frame(body, bg=self.C_CARD)
        hd.pack(fill="x", padx=pad, pady=pady)
        tk.Frame(hd, bg=self.C_ACCENT, width=3, height=15).pack(side="left", padx=(0, 7))
        tk.Label(hd, text=title, bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_H2).pack(side="left")
        if hint:
            tk.Label(hd, text=hint, bg=self.C_CARD, fg=self.C_MUTED,
                     font=aq_theme.FONT_SM).pack(side="left", padx=(8, 0))
        return hd

    @staticmethod
    def _hover_btn(btn, color):
        try:
            if str(btn["state"]) != "disabled":
                btn.configure(bg=color)
        except Exception:
            pass

    def _btn(self, parent, text, command=None, kind="soft", font=None,
             bg=None, padx=12, pady=5):
        """扁平按钮（tk.Button 无圆角，但能完全按主题上色）。

        kind: primary(主色实心) / soft(浅色块) / ghost(透明感，只变字色)
        """
        if kind == "primary":
            base, fg, hover = self.C_ACCENT, self.C_ON_ACCENT, self.C_ACCENT_HI
        elif kind == "ghost":
            base = bg or self.C_CARD
            fg, hover = self.C_MUTED, self.C_CHIP_BG
        else:
            base, fg, hover = self.C_CHIP_BG, self.C_CHIP_FG, self.C_SEL_BG
        b = tk.Button(parent, text=text, command=command,
                      font=font or aq_theme.FONT_SM,
                      bg=base, fg=fg, activebackground=hover, activeforeground=fg,
                      relief="flat", bd=0, highlightthickness=0, cursor="hand2",
                      padx=padx, pady=pady, takefocus=0)
        b.bind("<Enter>", lambda e=None, b=b, h=hover: self._hover_btn(b, h))
        b.bind("<Leave>", lambda e=None, b=b, n=base: self._hover_btn(b, n))
        if kind == "ghost":
            b.configure(activebackground=base, fg=self.C_MUTED)
        return b

    def _check(self, parent, text, var, command=None, bg=None, font=None):
        """自绘勾选框（ttk 的 clam 主题勾上画的是个叉，很难看）。

        方块 + 对勾，颜色全跟主题；点方块或文字都能切换。
        """
        base_bg = bg or self.C_CARD
        box = tk.Frame(parent, bg=base_bg, cursor="hand2")
        cv = tk.Canvas(box, width=16, height=16, bg=base_bg,
                       highlightthickness=0, bd=0)
        cv.pack(side="left", padx=(0, 7))
        lb = tk.Label(box, text=text, bg=base_bg, fg=self.C_TEXT,
                      font=font or aq_theme.FONT_SM, cursor="hand2")
        lb.pack(side="left")

        def draw(*_a):
            try:
                if not cv.winfo_exists():
                    return
                cv.delete("all")
                on = bool(var.get())
                if on:
                    cv.create_rectangle(1, 1, 15, 15, fill=self.C_ACCENT,
                                        outline=self.C_ACCENT)
                    cv.create_line(4, 8, 7, 11, 12, 4, fill=self.C_ON_ACCENT,
                                   width=2, capstyle="round", joinstyle="round")
                else:
                    cv.create_rectangle(1, 1, 15, 15, fill=self.C_CARD_ALT,
                                        outline=self.C_CHIP_BORDER)
                lb.configure(fg=self.C_TEXT_STRONG if on else self.C_TEXT)
            except Exception:
                pass

        def toggle(_e=None):
            var.set(not bool(var.get()))
            draw()
            if command:
                try:
                    command()
                except Exception:
                    pass

        for w in (box, cv, lb):
            w.bind("<Button-1>", toggle)
        try:
            var.trace_add("write", draw)
        except Exception:
            pass
        draw()
        return box

    def _radio(self, parent, text, var, value, command=None, bg=None):
        """自绘单选圆点（同 _check，配套主题）"""
        base_bg = bg or self.C_CARD
        box = tk.Frame(parent, bg=base_bg, cursor="hand2")
        cv = tk.Canvas(box, width=16, height=16, bg=base_bg,
                       highlightthickness=0, bd=0)
        cv.pack(side="left", padx=(0, 6))
        lb = tk.Label(box, text=text, bg=base_bg, fg=self.C_TEXT,
                      font=aq_theme.FONT_SM, cursor="hand2")
        lb.pack(side="left")

        def draw(*_a):
            try:
                if not cv.winfo_exists():
                    return
                cv.delete("all")
                on = (var.get() == value)
                cv.create_oval(1, 1, 15, 15, fill=self.C_CARD,
                               outline=self.C_ACCENT if on else self.C_CHIP_BORDER,
                               width=2 if on else 1)
                if on:
                    cv.create_oval(5, 5, 11, 11, fill=self.C_ACCENT, outline="")
                lb.configure(fg=self.C_TEXT_STRONG if on else self.C_TEXT)
            except Exception:
                pass

        def pick(_e=None):
            var.set(value)
            draw()
            if command:
                try:
                    command()
                except Exception:
                    pass

        for w in (box, cv, lb):
            w.bind("<Button-1>", pick)
        try:
            var.trace_add("write", draw)
        except Exception:
            pass
        draw()
        return box

    # ---------- 标题栏（Canvas 渐变） ----------
    def _build_header(self, root):
        h = 88
        cv = tk.Canvas(root, height=h, bg=self.C_HEAD_BG, highlightthickness=0, bd=0)
        cv.pack(fill="x", side="top")
        self._head_cv = cv
        self._head_h = h
        self._ui_top.append(cv)
        cv.bind("<Configure>", lambda e: self._schedule_head_redraw())
        # ★ 2026-12-29 自绘窗口控制区：拖动标题栏移动窗口；三键的 tag 绑定只在这里绑一次
        try:
            cv.bind("<Button-1>", self._title_drag_start)
            cv.bind("<B1-Motion>", self._title_drag_move)
            cv.bind("<ButtonRelease-1>", self._title_drag_end)
            cv.tag_bind("wbtn_min", "<Button-1>", lambda e: self._win_minimize())
            cv.tag_bind("wbtn_max", "<Button-1>", lambda e: self._win_toggle_max())
            cv.tag_bind("wbtn_close", "<Button-1>", lambda e: self.on_exit())
            cv.tag_bind("wbtn_min", "<Enter>", lambda e: self._wbtn_hover(cv, "wbtn_min", "min"))
            cv.tag_bind("wbtn_min", "<Leave>", lambda e: self._wbtn_hover(cv, "wbtn_min", None))
            cv.tag_bind("wbtn_max", "<Enter>", lambda e: self._wbtn_hover(cv, "wbtn_max", "max"))
            cv.tag_bind("wbtn_max", "<Leave>", lambda e: self._wbtn_hover(cv, "wbtn_max", None))
            cv.tag_bind("wbtn_close", "<Enter>", lambda e: self._wbtn_hover(cv, "wbtn_close", "close"))
            cv.tag_bind("wbtn_close", "<Leave>", lambda e: self._wbtn_hover(cv, "wbtn_close", None))
        except Exception:
            pass
        self._draw_header()

    def _schedule_head_redraw(self):
        """窗口改大小时防抖重画（否则每一像素都重算渐变，白卡）"""
        try:
            if getattr(self, "_head_job", None) is not None:
                self.root.after_cancel(self._head_job)
        except Exception:
            pass
        try:
            self._head_job = self.root.after(40, self._draw_header)
        except Exception:
            self._head_job = None

    def _draw_header(self):
        cv = getattr(self, "_head_cv", None)
        self._head_job = None
        try:
            if cv is None or not cv.winfo_exists():
                return
            w = cv.winfo_width()
        except Exception:
            return
        if w < 80:
            w = 1000
        h = self._head_h
        cv.delete("all")
        _glass = aq_theme.is_glass(getattr(self, "_theme_id", ""))
        if _glass:
            # ★ 液态玻璃：标题栏铺 PIL 预合成的「深空渐变 + 冷光团」底图
            try:
                ph = aq_theme.glass_backdrop(w, h, master=cv, variant="header",
                                             tid=getattr(self, "_theme_id", None))
                if ph is not None:
                    self._head_grad = ph
                    cv.create_image(0, 0, image=ph, anchor="nw")
                else:
                    raise RuntimeError("no pil")
            except Exception:
                try:
                    self._head_grad = aq_theme.hgradient(w, h, self.C_HEAD_BG,
                                                         self.C_HEAD_BG2, master=cv)
                    cv.create_image(0, 0, image=self._head_grad, anchor="nw")
                except Exception:
                    cv.configure(bg=self.C_HEAD_BG)
            # 玻璃高光：顶部一条淡白细线
            try:
                cv.create_rectangle(0, 0, w, 1, fill=aq_theme.mix(self.C_HEAD_BG, "#ffffff", 0.22),
                                    outline="")
            except Exception:
                pass
        else:
            try:
                self._head_grad = aq_theme.hgradient(w, h, self.C_HEAD_BG, self.C_HEAD_BG2,
                                                     master=cv)
                cv.create_image(0, 0, image=self._head_grad, anchor="nw")
            except Exception:
                cv.configure(bg=self.C_HEAD_BG)
        # 底部强调线 + 左侧短竖条
        cv.create_rectangle(0, h - 2, w, h, fill=self.C_HEAD_LINE, outline="")
        cv.create_rectangle(0, int(h * 0.24), 4, int(h * 0.76), fill=self.C_ACCENT,
                            outline="")
        # 图标
        tx = 26
        try:
            if self._title_icon is not None:
                cv.create_image(24, h // 2, image=self._title_icon, anchor="w")
                tx = 24 + self._title_icon.width() + 14
        except Exception:
            pass
        cv.create_text(tx, h // 2 - 21, text="暗区突围无限小助手", anchor="w",
                       fill=self.C_HEAD_TXT,
                       font=(aq_theme.FONT_FAMILY, 17, "bold"))
        cv.create_text(tx, h // 2 + 2, anchor="w", fill=self.C_HEAD_SUB,
                       font=aq_theme.FONT_SM,
                       text="自动签到 · 商店刷新 · 任务领取 · 活跃度")
        cv.create_text(tx, h // 2 + 21, anchor="w", fill=self.C_HEAD_SUB,
                       font=aq_theme.FONT_XS, tags=("bili",),
                       text="B站：爱玩游戏的鱼干  ·  UID 3494374512004011")
        cv.tag_bind("bili", "<Button-1>", lambda e: self._open_bili())
        cv.tag_bind("bili", "<Enter>",
                    lambda e: (cv.itemconfigure("bili", fill=self.C_CLOCK),
                               cv.configure(cursor="hand2")))
        cv.tag_bind("bili", "<Leave>",
                    lambda e: (cv.itemconfigure("bili", fill=self.C_HEAD_SUB),
                               cv.configure(cursor="")))
        # 右侧：实时时钟（主题入口只留在设置里，主界面不再放🎨）
        # ★ 2026-12-29：右上角留给窗口控制按钮（3 × 44px），时钟左移到按钮左侧
        _right = 168 if getattr(self, "_frameless", False) else 24
        cv.create_text(w - _right, h // 2, anchor="e", fill=self.C_CLOCK,
                       font=("Consolas", 12, "bold"), tags=("clock",),
                       text=self.clock_var.get())
        # ★ 2026-12-29：右上角自绘窗口控制按钮
        if getattr(self, "_frameless", False):
            try:
                self._draw_win_buttons(cv, w, h)
            except Exception:
                pass

    def _set_clock(self, txt):
        cv = getattr(self, "_head_cv", None)
        try:
            if cv is not None and cv.winfo_exists():
                cv.itemconfigure("clock", text=txt)
                return
        except Exception:
            pass
        try:
            self._main_clock_lbl.configure(text=txt)
        except Exception:
            pass

    # ---------- 主界面 ----------
    def _build_ui(self):
        root = self.root
        self._ui_top = []
        self._head_job = None
        self._head_cv = None
        self._build_header(root)

        body = tk.Frame(root, bg=self.C_BG)
        body.pack(fill="x", padx=14, pady=(12, 0))
        self._ui_top.append(body)

        # ===== 0. 画风快切（2026-12-29）：一键在「经典画风 ⇄ 液态玻璃」之间切换 =====
        _, _sty = self._card(body, pady=(0, 10))
        _srow = tk.Frame(_sty, bg=self.C_CARD)
        _srow.pack(fill="x", padx=14, pady=7)
        tk.Label(_srow, text="🎨 画风", bg=self.C_CARD, fg=self.C_ACCENT,
                 font=aq_theme.FONT_BOLD).pack(side="left", padx=(0, 10))
        _is_g = aq_theme.is_glass(self._theme_id)
        if _is_g:
            _tg_t, _tg_txt = "aq", "⇄ 一键切换到经典画风"
        else:
            _tg_t = getattr(self, "_glass_last", None) or aq_theme.GLASS_ID
            _tg_txt = "⇄ 一键切换到液态玻璃"
        self._btn(_srow, _tg_txt, lambda t=_tg_t: self._apply_theme(t),
                  kind="primary").pack(side="left", padx=(0, 10))
        tk.Frame(_srow, bg=self.C_DIVIDER, width=1, height=22).pack(side="left", padx=(0, 10))
        # 直接点选：经典 + 5 款玻璃变体（短名）
        _b0 = self._btn(_srow, "经典", lambda: self._apply_theme("aq"),
                        kind="soft" if _is_g else "primary", padx=10, pady=4)
        _b0.pack(side="left", padx=(0, 5))
        for _gid in aq_theme.GLASS_IDS:
            _act = (self._theme_id == _gid)
            _gb = self._btn(_srow, _GLASS_SHORT.get(_gid, _gid),
                            lambda g=_gid: self._apply_theme(g),
                            kind="primary" if _act else "soft", padx=10, pady=4)
            _gb.pack(side="left", padx=(0, 5))

        # ===== 1. 账号卡片 =====
        _, acc = self._card(body, pady=(0, 10))
        r1 = tk.Frame(acc, bg=self.C_CARD)
        r1.pack(fill="x", padx=14, pady=10)
        tk.Label(r1, text="👤", bg=self.C_CARD, fg=self.C_ACCENT,
                 font=(aq_theme.FONT_FAMILY, 14)).pack(side="left")
        tk.Label(r1, text="当前账号", bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(side="left", padx=(7, 10))
        tk.Label(r1, textvariable=self.account_var, bg=self.C_CARD, fg=self.C_OK,
                 font=aq_theme.FONT_BOLD).pack(side="left")
        self._btn(r1, "✏️ 改名", self.rename_account, kind="ghost",
                  bg=self.C_CARD).pack(side="right", padx=(8, 0))
        self._btn(r1, "🔄 刷新账号", self.load_accounts,
                  kind="soft").pack(side="right")

        # ===== 2. 操作卡片 =====
        _, act = self._card(body, pady=(0, 10))
        pad = tk.Frame(act, bg=self.C_CARD)
        pad.pack(fill="x", padx=14, pady=12)

        self.big_btn = tk.Button(
            pad, text="▶   一键全自动（签到 · 商店 · 任务 · 活跃度）",
            font=(aq_theme.FONT_FAMILY, 12, "bold"),
            bg=self.C_ACCENT, fg=self.C_ON_ACCENT,
            activebackground=self.C_ACCENT_HI, activeforeground=self.C_ON_ACCENT,
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            pady=8, command=self.run_all)
        self.big_btn.pack(fill="x")
        self.big_btn.bind("<Enter>",
                          lambda e: self._hover_btn(self.big_btn, self.C_ACCENT_HI))
        self.big_btn.bind("<Leave>",
                          lambda e: self._hover_btn(self.big_btn, self.C_ACCENT))

        row = tk.Frame(pad, bg=self.C_CARD)
        row.pack(fill="x", pady=(10, 0))
        for i, (label, script) in enumerate(TASKS):
            b = self._btn(row, label,
                          lambda s=script, l=label: self.run_script(s, l), kind="soft")
            b.pack(side="left", expand=True, fill="x", padx=(0 if i == 0 else 5, 0))

        row2 = tk.Frame(pad, bg=self.C_CARD)
        row2.pack(fill="x", pady=(6, 0))
        acts2 = (
            ("🛒 商店商品", self.show_shop),
            ("🏆 签到奖励", self.show_rewards),
            ("📖 绑定教程", self.show_tutorial),
            ("🔑 登录账号", self.login_account),
            ("📋 粘贴 Cookie", self.paste_cookie),
            # ★ 2026-12-29 应用户要求隐藏「制造台」入口：
            #   代码与 aq_craft_tree.py 全部保留（show_craft_tree / 设置里的制造台卡片都在），
            #   只是主界面不再显示这个按钮。想恢复就把下面这行注释去掉。
            # ("🔬 制造台", self.show_craft_tree),
        )
        for i, (label, cmd) in enumerate(acts2):
            b = self._btn(row2, label, cmd, kind="soft")
            b.pack(side="left", expand=True, fill="x", padx=(0 if i == 0 else 5, 0))

        tk.Frame(pad, bg=self.C_DIVIDER, height=1).pack(fill="x", pady=(12, 9))

        # 两个【互相独立】的开机开关（2026-12-03 用户要求拆开）
        row3 = tk.Frame(pad, bg=self.C_CARD)
        row3.pack(fill="x")
        self._check(row3, "开机后自动跑一遍", self.autorun_var,
                    command=self._toggle_autorun).pack(side="left")
        self._check(row3, "开机自启动本程序", self.autostart_var,
                    command=self._toggle_autostart_only).pack(side="left", padx=(18, 0))
        tk.Label(row3, textvariable=self.boot_status_var, bg=self.C_CARD,
                 fg=self.C_MUTED, font=aq_theme.FONT_XS).pack(side="left", padx=(16, 0))
        self._refresh_boot_status()

        # ===== 3. 底部工具条（必须先 pack bottom，否则被日志吃光） =====
        bottom = tk.Frame(root, bg=self.C_BG)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(0, 10))
        self._ui_top.append(bottom)
        for txt, cmd, gap in (("📂 日志目录", self.open_logs, 0),
                              ("⚙ 配置目录", self.open_configs, 6),
                              ("🧹 清空日志", self.clear_log, 0),
                              ("🗑 删除账号", self.delete_account, 6),
                              ("⚙ 设置", self.show_settings, 0)):
            self._btn(bottom, txt, cmd, kind="ghost", bg=self.C_BG).pack(
                side="left", padx=(gap, 0))
        self._btn(bottom, "退出", self.on_exit, kind="soft").pack(side="right")

        # ===== 4. 状态条 =====
        sbar = tk.Frame(root, bg=self.C_STATUS_BG)
        sbar.pack(side="bottom", fill="x", padx=14, pady=(0, 6))
        self._ui_top.append(sbar)
        self._status_dot = tk.Label(sbar, text="●", bg=self.C_STATUS_BG, fg=self.C_OK,
                                    font=(aq_theme.FONT_FAMILY, 9))
        self._status_dot.pack(side="left", padx=(10, 6), pady=4)
        tk.Label(sbar, textvariable=self.status, bg=self.C_STATUS_BG,
                 fg=self.C_STATUS_FG, font=aq_theme.FONT_SM,
                 anchor="w").pack(side="left", fill="x", expand=True, pady=4)
        tk.Label(sbar, text="v%s · 纯 HTTP · 无模拟输入" % APP_VERSION,
                 bg=self.C_STATUS_BG, fg=self.C_DIM,
                 font=aq_theme.FONT_XS).pack(side="right", padx=10)

        # ===== 5. 运行日志卡片 =====
        _log_outer, logc = self._card(root, fill="both", expand=True, padx=14, pady=(0, 8))
        self._ui_top.append(_log_outer)
        lh = tk.Frame(logc, bg=self.C_CARD)
        lh.pack(fill="x", padx=14, pady=(9, 5))
        tk.Frame(lh, bg=self.C_ACCENT, width=3, height=15).pack(side="left", padx=(0, 7))
        tk.Label(lh, text="运行日志", bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_H2).pack(side="left")
        tk.Label(lh, text="可滚动、可复制 · 时钟每秒刷新", bg=self.C_CARD,
                 fg=self.C_MUTED, font=aq_theme.FONT_XS).pack(side="left", padx=(8, 0))
        self._btn(lh, "🧹 清空", self.clear_log, kind="ghost",
                  bg=self.C_CARD).pack(side="right")
        self.log = tk.Text(
            logc, wrap="word", font=aq_theme.FONT_MONO, state="disabled",
            bg=self.C_CONSOLE_BG, fg=self.C_CONSOLE_FG,
            insertbackground=self.C_CONSOLE_FG,
            selectbackground=self.C_CONSOLE_SEL, selectforeground=self.C_TEXT_STRONG,
            relief="flat", padx=12, pady=8, highlightthickness=0, bd=0)
        # ★ 用 ttk 滚动条：tk 自带的那根在 Windows 上永远是白底，深色主题里很扎眼
        self._log_sb = ttk.Scrollbar(logc, orient="vertical", command=self.log.yview,
                                     style="Vertical.TScrollbar")
        self.log.configure(yscrollcommand=self._log_sb.set)
        self._log_sb.pack(side="right", fill="y", pady=(0, 12), padx=(0, 4))
        self.log.pack(side="left", fill="both", expand=True, padx=(12, 0),
                      pady=(0, 12))

    def _rebuild_main(self):
        """换主题用：拆掉主界面所有顶层构件再建一遍（子窗口不动）"""
        txt = ""
        try:
            txt = self.log.get("1.0", "end-1c")
        except Exception:
            pass
        try:
            st, acc = self.status.get(), self.account_var.get()
        except Exception:
            st, acc = "", ""
        self._rebuilding = True
        try:
            for w in getattr(self, "_ui_top", []):
                try:
                    w.destroy()
                except Exception:
                    pass
            self._ui_top = []
            self._head_cv = None
            self._build_ui()
        finally:
            self._rebuilding = False
        try:
            if txt:
                self.log.configure(state="normal")
                self.log.insert("1.0", txt)
                self.log.see("end")
                self.log.configure(state="disabled")
        except Exception:
            pass
        try:
            if st:
                self.status.set(st)
            if acc:
                self.account_var.set(acc)
        except Exception:
            pass
        for line in getattr(self, "_pending_log", []):
            try:
                self.append(line)
            except Exception:
                pass
        self._pending_log = []
        try:
            self.root.after(60, self._draw_header)
        except Exception:
            pass
        # ★ 2026-12-29 重建后玻璃底图要重新压到最底层（重新建出来的控件是后加的，会盖住它）
        try:
            if self._glass_on():
                self._glass_bg = None
                self.root.after(40, self._paint_glass_bg)
        except Exception:
            pass

    # ---------- 主题切换与主题中心 ----------
    def _save_theme_setting(self):
        try:
            d = self._load_settings()
            d["theme_id"] = self._theme_id
            if aq_theme.is_glass(self._theme_id):
                d["last_glass_theme"] = self._theme_id
            # ★ 2026-12-06 补漏：切到「自定义」时三色必须一起落盘。
            #   以前这里只写 theme_id，用户点「应用并保存」当场变色是好的，
            #   但 custom_theme 从头到尾没写进 settings.json，
            #   一重启就回默认橙 —— 用户看到的就是「自定义没保存」。
            _c = getattr(self, "_custom_cfg", None)
            d["custom_theme"] = (dict(_c) if isinstance(_c, dict)
                                 else aq_theme.custom_theme_cfg(None))
            d["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception as e:
            try:
                self.append("⚠ 保存主题失败：%r" % (e,))
            except Exception:
                pass

    def _apply_theme(self, tid):
        """切换主题：写配置 → 刷新 ttk → 重建主界面 → 主题中心自己换色"""
        tid = aq_theme.normalize(tid)
        if tid == self._theme_id:
            self._render_theme_cards()
            return
        self._theme_id = tid
        self.T = aq_theme.get(tid)
        if aq_theme.is_glass(tid):
            self._glass_last = tid          # 记住当前玻璃变体，供「经典 ⇄ 玻璃」快速切换用
        self._bind_palette()
        # ★ 2026-12-29 液态玻璃：切到玻璃就画底图，切走就把底图藏掉（否则旧底图盖在新主题上）
        try:
            if aq_theme.is_glass(tid):
                self._paint_glass_bg()
            else:
                cv = getattr(self, "_glass_cv", None)
                if cv is not None and cv.winfo_exists():
                    cv.place_forget()
                self._glass_bg = None
        except Exception:
            pass
        self._save_theme_setting()
        aq_theme.apply_ttk(self.root, self.T)
        # 制造台是单例 + 自带深色画布，换肤后关掉，下次点开就是新强调色
        try:
            import aq_craft_tree
            inst = getattr(aq_craft_tree, "_INSTANCE", None)
            if inst is not None and getattr(inst, "win", None) is not None:
                inst.win.destroy()
            aq_craft_tree._INSTANCE = None
        except Exception:
            pass
        self._rebuild_main()
        self.append("🎨 已切换界面主题：%s（已写入 settings.json）" % self.T["name"])
        win = getattr(self, "_theme_win", None)
        geo = None
        try:
            if win is not None and win.winfo_exists():
                geo = win.geometry()
                win.destroy()
        except Exception:
            pass
        self._theme_win = None
        # 设置窗如果开着，也重新打开一遍（否则里面还是旧配色）
        st = getattr(self, "_child_wins", {}).get("settings")
        try:
            if st is not None and st.winfo_exists():
                st.destroy()
                self.root.after(80, self.show_settings)
        except Exception:
            pass
        self.root.after(80, lambda g=geo: self._reopen_theme_center(g))
        # 赞助弹窗开着的话直接关掉（换肤后它还是旧配色，重开一次更省事）
        sp = getattr(self, "_child_wins", {}).get("sponsor")
        try:
            if sp is not None and sp.winfo_exists():
                sp.destroy()
        except Exception:
            pass

    def _reopen_theme_center(self, geo=None):
        self.show_theme_center()
        try:
            if geo:
                self._theme_win.geometry(geo)
        except Exception:
            pass

    def show_theme_center(self):
        """🎨 主题中心：所有皮肤一览，点一下立即换（入口只在「设置 → 界面主题」）"""
        w = getattr(self, "_theme_win", None)
        try:
            if w is not None and w.winfo_exists():
                w.deiconify()
                w.lift()
                try:
                    w.focus_force()
                except Exception:
                    pass
                self._render_theme_cards()
                return
        except Exception:
            self._theme_win = None
        top = tk.Toplevel(self.root)
        self._theme_win = top
        top.title("🎨 界面主题中心")
        self._place_child(top, 800, 680)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass
        self._theme_head = tk.Frame(top, bg=self.C_HEAD_BG)
        self._theme_head.pack(fill="x")
        tk.Label(self._theme_head, text="🎨 界面主题中心", bg=self.C_HEAD_BG,
                 fg=self.C_HEAD_TXT,
                 font=(aq_theme.FONT_FAMILY, 13, "bold")).pack(side="left",
                                                              padx=16, pady=12)
        tk.Label(self._theme_head, text="点一下立即生效，自动记住；下次启动还是它",
                 bg=self.C_HEAD_BG, fg=self.C_HEAD_SUB,
                 font=aq_theme.FONT_SM).pack(side="left")
        self._theme_body = tk.Frame(top, bg=self.C_BG)
        self._theme_body.pack(fill="both", expand=True, padx=8, pady=8)
        bar = tk.Frame(top, bg=self.C_BG)
        bar.pack(fill="x", side="bottom", padx=14, pady=(0, 12))
        tk.Label(bar, text="保存位置：config\\settings.json → theme_id", bg=self.C_BG,
                 fg=self.C_MUTED, font=aq_theme.FONT_XS).pack(side="left")
        self._btn(bar, "关闭", top.destroy, kind="soft").pack(side="right")
        self._btn(bar, "恢复默认（暗区橙）",
                  lambda: self._apply_theme(aq_theme.DEFAULT_ID),
                  kind="ghost", bg=self.C_BG).pack(side="right", padx=8)
        self._render_theme_cards()

    def _render_theme_cards(self):
        body = getattr(self, "_theme_body", None)
        try:
            if body is None or not body.winfo_exists():
                return
        except Exception:
            return
        for w in body.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass
        for i in range(3):
            body.grid_columnconfigure(i, weight=1, uniform="themecol")
        # 内置主题按顺序铺；「自定义」单独一张，永远排在最后
        builtin = [t for t in aq_theme.ids() if t != aq_theme.CUSTOM_ID]
        for i, tid in enumerate(builtin):
            self._theme_card(body, aq_theme.get(tid), i % 3, i // 3)
        n = len(builtin)
        self._custom_theme_card(body, n % 3, n // 3)

    def _custom_theme_card(self, parent, col, row):
        """主题中心最后一张：自定义配色（点开调色窗，三色自己挑）。"""
        t = aq_theme.get(aq_theme.CUSTOM_ID)
        active = (self._theme_id == aq_theme.CUSTOM_ID)
        c = t["colors"]
        box = tk.Frame(parent, bg=self.C_CARD, highlightthickness=2,
                       highlightbackground=self.C_ACCENT if active else self.C_BORDER)
        box.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")
        thumb = tk.Canvas(box, width=218, height=104, bg=c["head_bg"],
                          highlightthickness=0, bd=0)
        thumb.pack(padx=1, pady=(1, 0))
        aq_theme.paint_thumb(thumb, 218, 104, t, active=active)
        foot = tk.Frame(box, bg=self.C_CARD)
        foot.pack(fill="x", padx=9, pady=(7, 1))
        tk.Label(foot, text="🎨 自定义", bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_BOLD).pack(side="left")
        if active:
            tk.Label(foot, text="✓ 使用中", bg=self.C_CARD, fg=self.C_ACCENT,
                     font=aq_theme.FONT_XS).pack(side="right")
        row2 = tk.Frame(box, bg=self.C_CARD)
        row2.pack(fill="x", padx=9, pady=(0, 8))
        for key, lab in (("accent", "强调"), ("bg", "背景"), ("head_bg", "标题")):
            tk.Label(row2, text=lab, bg=self.C_CARD, fg=self.C_MUTED,
                     font=aq_theme.FONT_XS).pack(side="left", padx=(0, 3))
            tk.Frame(row2, bg=self._custom_cfg[key], width=14, height=14,
                     highlightbackground=self.C_BORDER,
                     highlightthickness=1).pack(side="left", padx=(0, 8))
        self._btn(row2, "调色", self.show_custom_theme,
                  kind="soft").pack(side="right")

        def go(_e=None):
            self.show_custom_theme()

        for w in (box, thumb, foot):
            try:
                w.bind("<Button-1>", go)
            except Exception:
                pass

    def _theme_card(self, parent, t, col, row):
        active = (t["id"] == self._theme_id)
        c = t["colors"]
        box = tk.Frame(parent, bg=self.C_CARD, highlightthickness=2,
                       highlightbackground=self.C_ACCENT if active else self.C_BORDER)
        box.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")
        thumb = tk.Canvas(box, width=218, height=104, bg=c["head_bg"],
                          highlightthickness=0, bd=0)
        thumb.pack(padx=1, pady=(1, 0))
        aq_theme.paint_thumb(thumb, 218, 104, t, active=active)
        foot = tk.Frame(box, bg=self.C_CARD)
        foot.pack(fill="x", padx=9, pady=(7, 1))
        tk.Label(foot, text=t["name"], bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_BOLD).pack(side="left")
        if active:
            tk.Label(foot, text="✓ 使用中", bg=self.C_CARD, fg=self.C_ACCENT,
                     font=aq_theme.FONT_XS).pack(side="right")
        tk.Label(box, text=t["desc"], bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS, anchor="w").pack(fill="x", padx=9, pady=(0, 8))

        def go(_e=None, tid=t["id"]):
            self._apply_theme(tid)

        def enter(_e=None, b=box, tid=t["id"]):
            if tid != self._theme_id:
                b.configure(highlightbackground=self.C_ACCENT_HI)

        def leave(_e=None, b=box, tid=t["id"]):
            if tid != self._theme_id:
                b.configure(highlightbackground=self.C_BORDER)

        def bind_tree(w):
            try:
                w.bind("<Button-1>", go)
                w.bind("<Enter>", enter)
                w.bind("<Leave>", leave)
            except Exception:
                pass
            for ch in w.winfo_children():
                bind_tree(ch)

        bind_tree(box)

    # ---------- 自定义配色（2026-12-06） ----------
    # 方案库：settings.json → custom_schemes = [{"name","accent","bg","head_bg","saved_at"}]
    # 当前在用的三色单独存 custom_theme；方案只是"存起来的副本"，载入才生效。
    def _custom_schemes(self):
        d = self._load_settings()
        raw = d.get("custom_schemes")
        out = []
        if isinstance(raw, list):
            for it in raw:
                if not isinstance(it, dict):
                    continue
                cfg = aq_theme.custom_theme_cfg(it)
                cfg["name"] = str(it.get("name") or "未命名").strip()[:20] or "未命名"
                cfg["saved_at"] = str(it.get("saved_at") or "")
                out.append(cfg)
        return out

    def _write_custom_schemes(self, schemes):
        d = self._load_settings()
        d["custom_schemes"] = schemes
        d["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            self.append("❌ 保存配色方案失败：%r" % (e,))
            return False

    def _save_custom_scheme(self, name, cfg, parent=None):
        """存一套方案；同名视为更新（先问一句）。返回是否存成功。"""
        name = (name or "").strip()[:20] or time.strftime("方案 %m-%d %H:%M")
        schemes = self._custom_schemes()
        old = next((s for s in schemes if s["name"] == name), None)
        if old is not None:
            if not messagebox.askyesno(
                    "保存配色方案",
                    "已存在同名方案「%s」，要覆盖它吗？" % name, parent=parent):
                return False
            schemes = [s for s in schemes if s["name"] != name]
        item = dict(cfg)
        item["name"] = name
        item["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        schemes.append(item)
        if len(schemes) > 50:                      # 防无限膨胀，丢最旧的
            schemes = schemes[-50:]
        if self._write_custom_schemes(schemes):
            self.append("💾 已保存配色方案「%s」（共 %d 套）" % (name, len(schemes)))
            return True
        return False

    def _delete_custom_scheme(self, name, parent=None):
        schemes = self._custom_schemes()
        if not any(s["name"] == name for s in schemes):
            return False
        if not messagebox.askyesno(
                "删除配色方案",
                "删除方案「%s」？只删存起来的副本，不影响当前界面配色。" % name,
                parent=parent):
            return False
        schemes = [s for s in schemes if s["name"] != name]
        if self._write_custom_schemes(schemes):
            self.append("🗑 已删除配色方案「%s」" % name)
            return True
        return False

    def show_custom_theme(self):
        """🎨 自定义颜色：挑强调色 / 背景 / 标题栏三个色，实时预览，保存即换肤。"""
        # 换肤会销毁子窗口；登记若残留死窗口，_reuse_child 可能误判复用。
        # 这里再校验一次存活，死了就清掉重建。
        _old = getattr(self, "_child_wins", {}).get("customtheme")
        try:
            if _old is not None and _old.winfo_exists():
                _old.deiconify()
                _old.lift()
                fn = getattr(self, "_refresh_custom_schemes", None)
                if fn:
                    fn()
                return
        except Exception:
            pass
        if getattr(self, "_child_wins", None) is None:
            self._child_wins = {}
        self._child_wins.pop("customtheme", None)
        self._refresh_custom_schemes = None
        top = tk.Toplevel(self.root)
        top.title("🎨 自定义颜色")
        self._place_child(top, 640, 780)
        self._reg_child("customtheme", top)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        headf = tk.Frame(top, bg=self.C_HEAD_BG)
        headf.pack(fill="x")
        tk.Label(headf, text="🎨 自定义颜色", bg=self.C_HEAD_BG, fg=self.C_HEAD_TXT,
                 font=(aq_theme.FONT_FAMILY, 12, "bold")).pack(side="left",
                                                              padx=16, pady=11)
        tk.Label(headf, text="挑 3 个色，其余配色自动推导", bg=self.C_HEAD_BG,
                 fg=self.C_HEAD_SUB, font=aq_theme.FONT_SM).pack(side="left")
        tk.Frame(top, bg=self.C_HEAD_LINE, height=2).pack(fill="x")

        # 编辑中的三色（不直接改 self._custom_cfg，取消就不生效）
        draft = dict(self._custom_cfg)
        vars_ = {k: tk.StringVar(master=top, value=draft[k])
                 for k in ("accent", "bg", "head_bg")}

        body = tk.Frame(top, bg=self.C_BG)
        body.pack(fill="both", expand=True, padx=14, pady=10)

        outer = tk.Frame(body, bg=self.C_SHADOW)
        outer.pack(fill="x")
        box = tk.Frame(outer, bg=self.C_CARD, highlightbackground=self.C_BORDER,
                       highlightthickness=1)
        box.pack(fill="both", expand=True, padx=(0, 2), pady=(0, 3))
        inner = tk.Frame(box, bg=self.C_CARD)
        inner.pack(fill="x", padx=14, pady=12)

        preview = tk.Canvas(box, width=560, height=150, bg=self.C_CARD,
                            highlightthickness=0, bd=0)
        preview.pack(padx=14, pady=(0, 12))

        def redraw_preview():
            try:
                t = aq_theme.custom_theme(draft["accent"], draft["bg"], draft["head_bg"])
                aq_theme.paint_thumb(preview, 560, 150, t)
            except Exception:
                pass

        def set_color(key, val):
            val = aq_theme.norm_hex(val, draft[key])
            draft[key] = val
            vars_[key].set(val)
            try:
                swatches[key].configure(bg=val)
            except Exception:
                pass
            redraw_preview()

        def pick(key):
            try:
                from tkinter import colorchooser
                rgb, hx = colorchooser.askcolor(color=draft[key], parent=top,
                                                title="选择颜色")
                if hx:
                    set_color(key, hx)
            except Exception as e:
                self.append("⚠ 打开调色板失败：%r" % (e,))

        swatches = {}
        for key, label, hint in (
                ("accent", "强调色", "按钮、勾选、高亮线"),
                ("bg", "背景色", "内容区底色，决定深浅风格"),
                ("head_bg", "标题栏", "顶部标题栏底色")):
            r = tk.Frame(inner, bg=self.C_CARD)
            r.pack(fill="x", pady=4)
            tk.Label(r, text=label, bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                     font=aq_theme.FONT_BOLD, width=7, anchor="w").pack(side="left")
            sw = tk.Frame(r, bg=draft[key], width=30, height=22, cursor="hand2",
                          highlightbackground=self.C_BORDER, highlightthickness=1)
            sw.pack(side="left", padx=(0, 8))
            sw.pack_propagate(False)
            swatches[key] = sw
            sw.bind("<Button-1>", lambda e, k=key: pick(k))
            ent = tk.Entry(r, textvariable=vars_[key], width=10,
                           bg=self.C_CARD_ALT, fg=self.C_TEXT,
                           insertbackground=self.C_TEXT, relief="flat",
                           highlightthickness=1, highlightbackground=self.C_BORDER,
                           highlightcolor=self.C_ACCENT, font=aq_theme.FONT_MONO_SM)
            ent.pack(side="left", padx=(0, 8))
            ent.bind("<Return>", lambda e, k=key: set_color(k, vars_[k].get()))
            ent.bind("<FocusOut>", lambda e, k=key: set_color(k, vars_[k].get()))
            self._btn(r, "选色…", lambda k=key: pick(k), kind="soft").pack(side="left")
            tk.Label(r, text=hint, bg=self.C_CARD, fg=self.C_MUTED,
                     font=aq_theme.FONT_XS).pack(side="left", padx=(10, 0))

        tk.Label(inner, text="输入 #RRGGBB 后回车即可预览；背景越暗自动走深色皮肤，"
                             "文字/边框/控制台颜色都会跟着推导",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS, anchor="w").pack(fill="x", pady=(6, 0))

        # 快捷预设：拿内置主题的三色当起点，省得从零挑
        pr = tk.Frame(body, bg=self.C_BG)
        pr.pack(fill="x", pady=(10, 0))
        tk.Label(pr, text="从现有皮肤取色：", bg=self.C_BG, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(side="left", padx=(0, 6))

        def take(tid):
            c = aq_theme.colors(tid)
            for k in ("accent", "bg", "head_bg"):
                set_color(k, c[k])

        for tid in ("aq", "midnight", "arctic", "sakura", "cyber", "paper"):
            self._btn(pr, aq_theme.get(tid)["name"], lambda t=tid: take(t),
                      kind="ghost", bg=self.C_BG, padx=8).pack(side="left", padx=2)

        # ---------- 我的配色方案（2026-12-06）：存多套、点载入、可删除 ----------
        sch_outer = tk.Frame(body, bg=self.C_SHADOW)
        sch_outer.pack(fill="both", expand=True, pady=(10, 0))
        sch_box = tk.Frame(sch_outer, bg=self.C_CARD,
                           highlightbackground=self.C_BORDER, highlightthickness=1)
        sch_box.pack(fill="both", expand=True, padx=(0, 2), pady=(0, 3))
        hd = tk.Frame(sch_box, bg=self.C_CARD)
        hd.pack(fill="x", padx=14, pady=(10, 2))
        tk.Frame(hd, bg=self.C_ACCENT, width=3, height=15).pack(side="left", padx=(0, 7))
        tk.Label(hd, text="我的配色方案", bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_H2).pack(side="left")
        tk.Label(hd, text="存起来随时切换；点一行载入预览，删除只删副本",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(side="left", padx=(8, 0))
        name_row = tk.Frame(sch_box, bg=self.C_CARD)
        name_row.pack(fill="x", padx=14, pady=(2, 6))
        tk.Label(name_row, text="方案名", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        scheme_name_var = tk.StringVar(master=top, value="")
        tk.Entry(name_row, textvariable=scheme_name_var, width=16,
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER, highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)

        def save_scheme():
            for k in ("accent", "bg", "head_bg"):
                draft[k] = aq_theme.norm_hex(vars_[k].get(), draft[k])
                vars_[k].set(draft[k])
            nm = scheme_name_var.get().strip()
            if self._save_custom_scheme(nm, draft, parent=top):
                scheme_name_var.set("")
                render_schemes()

        self._btn(name_row, "💾 保存当前为方案", save_scheme,
                  kind="soft").pack(side="left", padx=(4, 0))
        tk.Label(name_row, text="同名会问是否覆盖", bg=self.C_CARD, fg=self.C_DIM,
                 font=aq_theme.FONT_XS).pack(side="left", padx=(8, 0))

        list_wrap = tk.Frame(sch_box, bg=self.C_CARD)
        list_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        sch_cv = tk.Canvas(list_wrap, bg=self.C_CARD, highlightthickness=0, bd=0,
                           height=150)
        sch_sb = ttk.Scrollbar(list_wrap, orient="vertical", command=sch_cv.yview)
        sch_cv.configure(yscrollcommand=sch_sb.set)
        sch_sb.pack(side="right", fill="y")
        sch_cv.pack(side="left", fill="both", expand=True)
        sch_inner = tk.Frame(sch_cv, bg=self.C_CARD)
        sch_win = sch_cv.create_window((0, 0), window=sch_inner, anchor="nw")
        sch_inner.bind("<Configure>",
                       lambda e: sch_cv.configure(scrollregion=sch_cv.bbox("all")))
        sch_cv.bind("<Configure>",
                    lambda e: sch_cv.itemconfigure(sch_win, width=e.width))

        def load_scheme(cfg):
            for k in ("accent", "bg", "head_bg"):
                set_color(k, cfg[k])
            scheme_name_var.set(cfg["name"])
            self.append("🎨 已载入方案「%s」到预览（点「应用并保存」才生效）"
                        % cfg["name"])

        def render_schemes():
            for w in sch_inner.winfo_children():
                try:
                    w.destroy()
                except Exception:
                    pass
            schemes = self._custom_schemes()
            if not schemes:
                tk.Label(sch_inner, text="还没有存过方案：上面挑好色，起个名点「保存当前为方案」",
                         bg=self.C_CARD, fg=self.C_DIM,
                         font=aq_theme.FONT_SM).pack(anchor="w", pady=8)
                return
            for cfg in schemes:
                row = tk.Frame(sch_inner, bg=self.C_CARD_ALT, cursor="hand2")
                row.pack(fill="x", pady=2)
                for key in ("accent", "bg", "head_bg"):
                    tk.Frame(row, bg=cfg[key], width=16, height=16,
                             highlightbackground=self.C_BORDER,
                             highlightthickness=1).pack(side="left", padx=(6, 2), pady=4)
                lb = tk.Label(row, text=cfg["name"], bg=self.C_CARD_ALT,
                              fg=self.C_TEXT_STRONG, font=aq_theme.FONT_SM,
                              cursor="hand2")
                lb.pack(side="left", padx=(6, 4))
                tk.Label(row, text=cfg.get("saved_at", ""), bg=self.C_CARD_ALT,
                         fg=self.C_DIM, font=aq_theme.FONT_XS).pack(side="left")
                def del_scheme(n=cfg["name"]):
                    if self._delete_custom_scheme(n, parent=top):
                        render_schemes()

                self._btn(row, "删除", del_scheme,
                          kind="ghost", bg=self.C_CARD_ALT, padx=8).pack(
                    side="right", padx=4, pady=2)
                self._btn(row, "载入", lambda c=cfg: load_scheme(c),
                          kind="soft", padx=8).pack(side="right", pady=2)
                for w in (row, lb):
                    w.bind("<Button-1>", lambda e, c=cfg: load_scheme(c))

        render_schemes()
        # 复用/抬到前台时重读方案库（别处刚保存的也能看到）
        self._refresh_custom_schemes = render_schemes

        bar = tk.Frame(top, bg=self.C_BG)
        bar.pack(fill="x", side="bottom", padx=14, pady=(0, 12))

        def apply_now():
            for k in ("accent", "bg", "head_bg"):
                draft[k] = aq_theme.norm_hex(vars_[k].get(), draft[k])
            self._custom_cfg = dict(draft)
            aq_theme.register_custom(self._custom_cfg)
            # 名字对应一套已存方案时，把改后的三色同步回方案库（不弹窗）
            nm = scheme_name_var.get().strip()
            schemes = self._custom_schemes()
            if nm and any(s["name"] == nm for s in schemes):
                for s in schemes:
                    if s["name"] == nm:
                        s.update({k: draft[k] for k in ("accent", "bg", "head_bg")})
                        s["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                self._write_custom_schemes(schemes)
            # ★ 已经在用「自定义」时，_apply_theme 会因为 id 没变而直接 return，
            #   改了颜色也不刷新。先把 id 置空强制走完整换肤流程。
            self._theme_id = ""
            self._apply_theme(aq_theme.CUSTOM_ID)
            self.append("🎨 已应用自定义配色：强调 %s / 背景 %s / 标题栏 %s"
                        % (draft["accent"], draft["bg"], draft["head_bg"]))
            try:
                top.destroy()
            except Exception:
                pass

        self._btn(bar, "应用并保存", apply_now, kind="primary").pack(side="right")
        self._btn(bar, "取消", top.destroy, kind="soft").pack(side="right", padx=8)
        tk.Label(bar, text="保存位置：config\\settings.json → custom_theme",
                 bg=self.C_BG, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(side="left")
        redraw_preview()

    # ---------- 账号 ----------
    # ---------- 主界面实时时钟 ----------
    def _main_clock_state(self):
        """从第一个有商店记录的账号取：时差 + 冷却终点 + 剩余次数"""
        st = {"offset": 0, "next_ts": 0, "remain": None, "name": ""}
        try:
            files = self._account_files()
        except Exception:
            files = []
        for f in files:
            try:
                d = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            sr = d.get("shop_refresh")
            if not isinstance(sr, dict):
                continue
            st["offset"] = int(sr.get("clock_offset") or 0)
            st["next_ts"] = int(sr.get("next_allowed_ts") or 0)
            st["remain"] = sr.get("remain")
            st["name"] = d.get("alias") or d.get("account") or ""
            break
        return st

    def _main_clock_tick(self):
        """每秒：日期 + 北京时间。

        ★ 2026-12-03 修正两处不准：
          1. 以前用 `time.time() + clock_offset`，而 clock_offset 是**历史快照**
             （取样时没做 RTT 补偿，之后还会随两边时钟漂移）→ 越用越偏。
             主界面显示的是「本机现在几点」，直接用系统时间才是准的
             （Windows 有自动对时），不该让商店接口的时差污染它。
          2. 以前 `after(1000)` 链式递归：每拍实际耗时 >1000ms，误差会**累积**，
             开一小时能偏好几秒。改成「对齐到下一个整秒」调度，永不漂移。
        """
        if not getattr(self, "_clock_alive", False):
            return
        try:
            import datetime as _dtt
            now_dt = _dtt.datetime.now()          # ← 本地系统时间，不叠加任何偏移
            wd = "一二三四五六日"[now_dt.weekday()]
            txt = "🕒 %s  星期%s  %s" % (
                now_dt.strftime("%Y-%m-%d"), wd, now_dt.strftime("%H:%M:%S"))
            if not hasattr(self, "_last_clock_txt") or self._last_clock_txt != txt:
                self._last_clock_txt = txt
                self.clock_var.set(txt)
                self._set_clock(txt)
        except Exception:
            pass
        # 对齐下一个整秒再刷新：now 的毫秒部分越大，等得越短 → 长期零漂移
        try:
            if getattr(self, "_clock_alive", False):
                ms = int(time.time() * 1000) % 1000
                self.root.after(max(50, 1000 - ms), self._main_clock_tick)
        except Exception:
            pass

    # ---------- 日志自动清理（2026-12-06） ----------
    #   规则：每 N 天清一次，只保留最近 M 天。判定「过期」优先看文件名里的日期
    #   （aq-run-20261206.log），没有日期的看修改时间；
    #   run_history.json / cookie_status.json 是运行状态，永远保留。
    _LOG_DATE_RE = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})")
    _LOG_KEEP_ALWAYS = ("run_history.json", "cookie_status.json")

    @staticmethod
    def _norm_days(v, default):
        try:
            n = int(float(v))
        except Exception:
            return default
        return max(1, min(3650, n))

    def _log_file_date(self, name, path):
        """取一个日志的"归属日期"：先认文件名里的日期，再退回文件修改时间。"""
        m = self._LOG_DATE_RE.search(name)
        if m:
            try:
                import datetime as _dt
                return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except Exception:
                pass
        try:
            import datetime as _dt
            return _dt.date.fromtimestamp(os.path.getmtime(path))
        except Exception:
            return None

    def clean_old_logs(self, keep_days=None, force=False, quiet=False):
        """清掉超过保留期的日志。

        force=True 时无视「距上次清理是否够 N 天」，用于界面上手动点「立即清理」。
        返回 (删除数, 释放字节)；没到清理周期返回 (0, 0)。
        """
        keep = self._norm_days(keep_days if keep_days is not None
                               else self.log_keep_var.get(), 30)
        every = self._norm_days(self.log_every_var.get(), 30)
        d = self._load_settings()
        last = str(d.get("log_clean_last") or "")
        import datetime as _dt
        today = _dt.date.today()
        if not force and last:
            try:
                y, mo, dd = (int(x) for x in last.split("-"))
                if (today - _dt.date(y, mo, dd)).days < every:
                    return (0, 0)
            except Exception:
                pass
        if not os.path.isdir(LOG_DIR):
            return (0, 0)
        cutoff = today - _dt.timedelta(days=keep)
        removed, freed, names = 0, 0, []
        for name in sorted(os.listdir(LOG_DIR)):
            if name in self._LOG_KEEP_ALWAYS:
                continue
            path = os.path.join(LOG_DIR, name)
            if not os.path.isfile(path):
                continue
            if not name.lower().endswith((".log", ".txt")):
                continue
            day = self._log_file_date(name, path)
            if day is None or day >= cutoff:
                continue
            try:
                size = os.path.getsize(path)
                os.remove(path)
                removed += 1
                freed += size
                names.append(name)
            except Exception:
                continue
        # 记下这次清理时间（无论删没删到，都算跑过一轮，避免每次启动都扫）
        try:
            d["log_clean_last"] = today.strftime("%Y-%m-%d")
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        if removed and not quiet:
            self.append("🧹 已清理 %d 个超过 %d 天的日志，释放 %.1f KB"
                        % (removed, keep, freed / 1024.0))
        elif not quiet and force:
            self.append("🧹 没有超过 %d 天的日志，无需清理" % keep)
        return (removed, freed)

    def _auto_clean_logs(self):
        """启动后自动清理（受设置里的开关控制）。"""
        try:
            if not self.log_clean_var.get():
                return
            self.clean_old_logs()
        except Exception:
            pass

    # ---------- 设置与开机自启 ----------
    def _settings_path(self):
        return os.path.join(CONFIG_DIR, "settings.json")

    def _load_settings(self):
        try:
            with open(self._settings_path(), encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def save_settings(self):
        d = self._load_settings()
        try:
            d["auto_run_on_boot"] = bool(self.autorun_var.get())
            d["autostart"] = bool(self.autostart_var.get())
        except Exception:
            pass
        # ★ 2026-12-05 新增的设置项
        try:
            d["check_cookie_on_start"] = bool(self.cookie_check_var.get())
            d["notify_when_done"] = bool(self.notify_done_var.get())
            d["run_steps"] = [l for l, v in self.step_vars.items() if v.get()]
            d["zoom_sensitivity"] = round(float(self.zoom_sens_var.get()), 4)
            # ★ 这里**故意不写 theme_id**：主题有自己的落盘入口
            #   `_save_theme_setting()`（_apply_theme 时调用）。
            #   两者都写会出现这样的坑：某个测试/临时流程把内存里的
            #   self._theme_id 改成别的皮肤（比如遍历主题做冒烟），
            #   随后只要有人点一次「保存」，这个临时值就被固化进配置，
            #   用户的实际主题（暖樱）当场丢失 —— 2026-12-06 连踩两次。
            # 防御：_custom_cfg 万一是 None（老版本写过 null 的坑），也绝不落 null
            _c = getattr(self, "_custom_cfg", None)
            d["custom_theme"] = (dict(_c) if isinstance(_c, dict)
                                 else aq_theme.custom_theme_cfg(None))
            d["splash_enabled"] = bool(self.splash_enabled_var.get())
            d["log_clean_enabled"] = bool(self.log_clean_var.get())
            d["log_keep_days"] = self._norm_days(self.log_keep_var.get(), 30)
            d["log_clean_every_days"] = self._norm_days(self.log_every_var.get(), 30)
            d["schedule_mode"] = self.sched_mode_var.get()
            d["schedule_interval_min"] = self._norm_minutes(self.sched_min_var.get(), 60)
            d["schedule_start"] = self._norm_hhmm(self.sched_start_var.get(), "08:00")
            d["schedule_end"] = self._norm_hhmm(self.sched_end_var.get(), "23:00")
            d["schedule_popup"] = bool(self.sched_popup_var.get())
            # 版本与更新（2026-12-06 晚）
            d["update_url"] = (self.update_url_var.get() or "").strip()
            d["update_auto_check"] = bool(self.update_auto_var.get())
        except Exception:
            pass
        d["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.append("❌ 保存设置失败：%r" % (e,))

    @staticmethod
    def _exe_path():
        if getattr(sys, "frozen", False):
            return sys.executable
        return os.path.abspath(sys.argv[0])

    @staticmethod
    def _run_subkey():
        # 用 chr(92) 避开转义坑
        return ("Software" + chr(92) + "Microsoft" + chr(92) + "Windows" + chr(92)
                + "CurrentVersion" + chr(92) + "Run")

    def _is_autostart_on(self):
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run_subkey(), 0, winreg.KEY_READ)
            try:
                winreg.QueryValueEx(key, "AQ_DailySign_GUI")
                return True
            except FileNotFoundError:
                return False
            finally:
                winreg.CloseKey(key)
        except Exception:
            return False

    @staticmethod
    def _autostart_cmd():
        """写入 Run 键的命令行 = 「开机自启动本程序」用的，只打开窗口、不跑任务。"""
        if getattr(sys, "frozen", False):
            return '"%s"' % sys.executable
        return '"%s" "%s"' % (PY or "python", os.path.abspath(sys.argv[0]))

    def _set_autostart(self, want):
        """写/删 Run 键（= 开机自启动本程序），返回是否成功。"""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run_subkey(), 0, winreg.KEY_SET_VALUE)
            try:
                if want:
                    cmd = self._autostart_cmd()
                    winreg.SetValueEx(key, "AQ_DailySign_GUI", 0, winreg.REG_SZ, cmd)
                    self.append("✅ 已开启开机自启动（只会打开程序窗口）：%s" % cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "AQ_DailySign_GUI")
                    except FileNotFoundError:
                        pass
                    self.append("⏸ 已关闭开机自启动")
            finally:
                winreg.CloseKey(key)
            return True
        except Exception as e:
            self.append("❌ 修改开机自启动失败：%r" % (e,))
            return False

    # ---------- 开关 A：开机后自动跑一遍（独立 Run 键 + --bootrun 无窗口模式） ----------
    #   ★ 2026-12-03 用户要求与「程序自启动」彻底拆开：
    #     A 写 Run 键 AQ_DailySign_BootRun = "<exe>" --bootrun  → 开机后台跑任务，不建窗口
    #     B 写 Run 键 AQ_DailySign_GUI     = "<exe>"           → 开机打开程序窗口
    #   两条键互不依赖，也不需要管理员权限（不像计划任务 /SC ONSTART）。
    BOOTRUN_VALUE = "AQ_DailySign_BootRun"

    @staticmethod
    def _bootrun_cmd():
        if getattr(sys, "frozen", False):
            return '"%s" --bootrun' % sys.executable
        return '"%s" "%s" --bootrun' % (PY or "python", os.path.abspath(sys.argv[0]))

    def _has_bootrun_task(self):
        """开机自动跑 是否已开（查 Run 键 AQ_DailySign_BootRun）"""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run_subkey())
            try:
                winreg.QueryValueEx(key, self.BOOTRUN_VALUE)
                return True
            except FileNotFoundError:
                return False
            finally:
                winreg.CloseKey(key)
        except Exception:
            return False

    def _set_bootrun_task(self, want):
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run_subkey(),
                                 0, winreg.KEY_SET_VALUE)
            try:
                if want:
                    cmd = self._bootrun_cmd()
                    winreg.SetValueEx(key, self.BOOTRUN_VALUE, 0, winreg.REG_SZ, cmd)
                    self.append("✅ 已开启「开机后自动跑一遍」：%s" % cmd)
                    self.append("   （开机后后台跑任务，不会弹出程序窗口；与「程序自启动」互不影响）")
                else:
                    try:
                        winreg.DeleteValue(key, self.BOOTRUN_VALUE)
                    except FileNotFoundError:
                        pass
                    self.append("⏸ 已关闭「开机后自动跑一遍」")
            finally:
                winreg.CloseKey(key)
            return True
        except Exception as e:
            self.append("❌ 操作开机自动跑失败：%r" % (e,))
            return False

    @staticmethod
    def _decode_txt(b):
        if not b:
            return ""
        for enc in ("utf-8", "gbk", "cp936"):
            try:
                return b.decode(enc, "replace")[:300]
            except Exception:
                continue
        return str(b)[:300]

    def _toggle_autorun(self):
        want = bool(self.autorun_var.get())
        ok = self._set_bootrun_task(want)
        if want and not ok:
            self.autorun_var.set(False)
        self.save_settings()
        self._refresh_boot_status()

    # ---------- 开关 B：开机自启动本程序（Run 键，只开窗口） ----------
    def _toggle_autostart_only(self):
        want = bool(self.autostart_var.get())
        ok = self._set_autostart(want)
        if want and not ok:
            self.autostart_var.set(False)
        self.save_settings()
        self._refresh_boot_status()

    def _refresh_boot_status(self):
        """把两个开关的「实际生效状态」用一句话说清楚（键在不在，比勾没勾更重要）"""
        try:
            on_a = bool(self.autorun_var.get()) and self._has_bootrun_task()
            on_b = self._is_autostart_on()
            parts = []
            if on_a:
                parts.append("✅ 开机静默跑（不弹窗）")
            if on_b:
                parts.append("✅ 开机开窗口")
            txt = "  ·  ".join(parts) if parts else "⭕ 开机不做任何事"
            self.boot_status_var.set(txt)
        except Exception:
            pass

    # ---------- Cookie 失效检查（用户要求：每一次跑都要检查） ----------
    def _check_cookies(self):
        """调 aq_check_cookie.py --json，返回状态 dict 或 None"""
        tool = os.path.join(TOOLS, "aq_check_cookie.py")
        if not os.path.exists(tool):
            return None
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            r = subprocess.run([PY, tool, "--json"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120,
                               creationflags=NO_WINDOW, env=env)
            for line in reversed((r.stdout or "").strip().splitlines()):
                line = line.strip()
                if line.startswith("{"):
                    try:
                        return json.loads(line)
                    except Exception:
                        continue
        except Exception:
            return None
        return None

    def _verify_saved_cookie(self, oid, alias=""):
        """刚存完 / 覆盖完 Cookie，立刻复检一次到底通不通。

        ★ 2026-12-05 加：以前覆盖完直接打「✅ 完成」，可如果抓到的是小程序
          缓存里的旧请求、或者新 Cookie 本身也被风控，用户以为好了，下次启动
          又弹失效 —— 白折腾一轮。这里当场把真实结果说出来。
        """
        want = "账号_" + (oid or "")[:8]
        self.append("⏳ 正在复检新 Cookie（几秒）...")
        st = self._check_cookies()
        if not st:
            self.append("ℹ 已保存，但复检没跑起来，下次启动会自动再查")
            return None
        for a in (st.get("accounts") or []):
            if (a.get("label") or "") == want:
                ok = a.get("ok")
                if ok is True:
                    self.append("✅ 复检通过：Cookie 有效，可以正常签到")
                elif ok is False:
                    self.append("⚠ 复检仍判失效：%s" % (a.get("msg") or ""))
                    self.append("   → 多半抓到的是小程序缓存里的旧请求。请【完全退出】小程序，")
                    self.append("     重新打开后点一下底部「商店」，再回来重抓一次")
                else:
                    self.append("❓ 复检没结论（%s），下次启动会自动再查"
                                % (a.get("msg") or ""))
                return ok
        self.append("ℹ 已保存；复检没匹配到这个账号，下次启动会再查")
        return None

    def _guard_cookies(self, interactive=True):
        """检查 Cookie 有效性；有失效 → 提醒是否重新绑定。

        返回 True = 继续跑；False = 用户选择去重新绑定（本次不跑）。
        """
        st = self._check_cookies()
        if not st:
            return True
        bad = st.get("invalid") or []
        if not bad:
            return True
        lines = ["  • %s：%s" % (a.get("label") or a.get("file"), a.get("msg")) for a in bad]
        self.append("⚠ 发现 %d 个账号 Cookie 已失效：" % len(bad))
        for ln in lines:
            self.append(ln)
        self.boot_status_var.set("⚠ %d 个账号失效" % len(bad))
        if not interactive:
            return True
        total = st.get("total") or 0
        txt = ("以下账号的 Cookie 已失效，今天没法签到 / 刷新商店：\n\n%s\n\n" % "\n".join(lines))
        if total and len(bad) >= total:
            txt += "⚠ 全部账号都失效了。\n\n"
        txt += ("点「是」→ 现在重新绑定（打开「绑定教程」重新抓 Cookie）\n"
                "点「否」→ 先跑其他还有效的账号\n\n"
                "💡 如果这个号你已经不用了（换号后留下的旧记录），别反复重新绑定，\n"
                "   点「否」，然后在主界面底部点「🗑 删除账号」把它清掉即可。")
        try:
            if messagebox.askyesno("账号已失效，要重新绑定吗？", txt, parent=self.root):
                # ★ 不再弹绑定教程：已经绑过一次的人不需要再学一遍，
                #   直接进抓包（抓包流程自己会提示「打开小程序 → 点商店」）。
                self.append("▶ 跳过教程，直接开始抓包换新 Cookie...")
                self.root.after(80, self._do_login_capture)
                return False
        except Exception:
            pass
        self.append("ℹ 已跳过绑定，继续跑（失效账号会失败）")
        return True

    def _startup_cookie_check(self):
        """程序启动后自动查一次（静默模式不弹，交给 aq_boot_auto 提醒）"""
        if getattr(self, "silent_mode", False):
            return
        if hasattr(self, "cookie_check_var") and not self.cookie_check_var.get():
            self.append("ℹ 已按「设置」跳过启动时的 Cookie 检查"
                        "（真跑任务前仍会检查）")
            return
        self._guard_cookies(interactive=True)

    def _heal_autostart(self):
        """自愈：设置里开了「开机后自动跑」但计划任务被删 → 自动补建。"""
        try:
            if not self._load_settings().get("auto_run_on_boot", False):
                return
            if self._has_bootrun_task():
                return
            self.autorun_var.set(True)
            if self._set_bootrun_task(True):
                self.append("🔧 检测到「开机后自动跑一遍」已开启但计划任务缺失 → 已自动补建")
                self._refresh_boot_status()
        except Exception:
            pass

    def _heal_proxy(self):
        """自愈：上次抓包异常退出（程序被杀 / 抓包脚本超时）可能把系统代理
        留在 127.0.0.1:8080，全机流量会指向一个已经不存在的 mitmproxy。
        启动后检查一次：代理指向本机 8080 且 mitmproxy 没在跑 → 判定为抓包
        遗留，自动关闭；mitmproxy 还在跑则不动（可能是正在抓包）。
        """
        try:
            if getattr(self, "busy", False):
                return                      # 正在抓包流程里，别添乱
            enable, server = self._proxy_state()
            if not (enable and server
                    and "127.0.0.1" in server and "8080" in server):
                return                      # 代理没开，或不是本工具的签名（别乱关别人的）
            if self._mitm_running():
                self.append("ℹ 系统代理指向 127.0.0.1:8080 且 mitmproxy 正在运行，"
                            "可能是抓包进行中，不做处理")
                return
            ok, msg = self._set_proxy(False)
            if ok:
                self.append("🔧 自愈：检测到上次抓包遗留的系统代理"
                            "（127.0.0.1:8080）→ 已自动关闭")
            else:
                self.append("⚠ 自愈失败：%s" % msg)
        except Exception:
            pass

    @staticmethod
    def _proxy_state():
        """读当前系统代理。返回 (ProxyEnable, ProxyServer)；读不到按 (0, "")。"""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 "Software\\Microsoft\\Windows\\CurrentVersion"
                                 "\\Internet Settings", 0, winreg.KEY_READ)
            try:
                enable = winreg.QueryValueEx(key, "ProxyEnable")[0]
            except FileNotFoundError:
                enable = 0
            try:
                server = str(winreg.QueryValueEx(key, "ProxyServer")[0] or "")
            except FileNotFoundError:
                server = ""
            winreg.CloseKey(key)
            return int(enable or 0), server
        except Exception:
            return 0, ""

    @staticmethod
    def _mitm_running():
        """mitmdump / mitmweb 是否在运行（在跑就不动代理）"""
        try:
            for exe in ("mitmdump.exe", "mitmweb.exe"):
                r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + exe,
                                    "/FO", "CSV", "/NH"],
                                   capture_output=True, timeout=15)
                out = (r.stdout or b"").decode("gbk", "replace")
                if exe.split(".")[0].lower() in out.lower():
                    return True
        except Exception:
            pass
        return False

    def maybe_boot_run(self):
        if "--autostart" not in sys.argv:
            return
        st = self._load_settings()
        # ★ 默认 False：用户没勾就不跑
        if not st.get("auto_run_on_boot", False):
            self.append("ℹ 未勾选「开机自动跑一遍」，本次不执行")
            if getattr(self, "silent_mode", False):
                self._silent_exit(0.5)      # 静默模式没活干 → 直接退，不留在后台
            return
        self.root.after(2500, self._do_boot_run)

    def _do_boot_run(self):
        def worker():
            try:
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                tool = os.path.join(TOOLS, "aq_boot_auto.py")
                if not os.path.exists(tool):
                    self.append("❌ 找不到 aq_boot_auto.py")
                    return
                self.append("")
                self.append("=== 🔌 开机自动任务 ===")
                self.append("  正在读取运行记录、核对日期...")
                r = subprocess.run([PY, tool, "--json"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=600,
                                   creationflags=NO_WINDOW, env=env)
                info = None
                for line in reversed((r.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        info = json.loads(line)
                        break
                if not info:
                    self.append("  ❌ 判定失败：%s" % ((r.stdout or r.stderr or "")[:200]))
                    return
                mode = info.get("mode")
                ok = info.get("ok")
                self.append("  📋 %s" % (info.get("reason") or ""))
                self.append("  ▶ 模式：%s" % (
                    "全套（签到+商店+任务+活跃度）" if mode == "full"
                    else "轻量（任务+活跃度）"))
                tail = (info.get("tail") or "").strip()
                if tail:
                    for ln in tail.splitlines()[-10:]:
                        self.append("    " + ln)
                self.append("  %s 开机自动任务%s" % (
                    "✅" if ok else "❌", "完成" if ok else "失败"))
                self.root.after(0, lambda m=mode, o=ok: self.boot_status_var.set(
                    "开机任务：%s %s" % (
                        "完成" if o else "失败",
                        "全套" if m == "full" else "轻量")))
            except Exception as e:
                self.append("  ❌ 开机自动任务异常：%r" % (e,))
            finally:
                # ★ 静默模式（开机自启）：跑完自动退出，不常驻、不留窗口
                if getattr(self, "silent_mode", False):
                    self._silent_exit(2.0)

        threading.Thread(target=worker, daemon=True).start()

    def _silent_exit(self, delay=0.0):
        """静默模式下退出程序（延迟 delay 秒，留给日志落盘）"""
        def _bye():
            try:
                self._clock_alive = False
            except Exception:
                pass
            try:
                self.root.destroy()
            except Exception:
                try:
                    os._exit(0)
                except Exception:
                    pass
        try:
            self.root.after(int(delay * 1000), _bye)
        except Exception:
            pass

    # ---------- 定时自动跑（2026-12-06） ----------
    # 设计：
    #   · 走 Windows 计划任务 AQ_DailySign —— 关掉程序也会跑，这才是真自动。
    #   · 三种模式：default（现状：每天 12:30 起每 4 小时、8 小时窗口，
    #     即 12:30/16:30/20:30）/ custom（自定间隔+时间段）/ off（停用任务）。
    #   · 静默跑（默认）：任务动作 = "<exe>" --bootrun，无窗口、写
    #     logs\aq-bootrun.log、跑完退出（与开机跑同一执行体）。
    #     弹窗跑：动作 = "<exe>" --schedrun，开窗跑一遍弹结果；
    #     程序已开着时 --schedrun 检测到单实例 mutex 直接退出，不重复开窗。
    #   · 跑的内容 = aq_boot_auto.py（full/lite 口径），不读 run_steps。
    #   · 用 schtasks /Create /XML 建任务：触发器=每天 <start> + 重复 <间隔>
    #     + 持续 <end-start>，与现有任务 XML 同构（记忆里的 PT4H/PT8H 配方）。
    SCHED_TASK = "AQ_DailySign"
    SCHTASKS_EXE = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                "System32", "schtasks.exe")

    @staticmethod
    def _norm_minutes(v, default=60):
        """间隔分钟数规整：5~1440（最短 5 分钟防刷接口，最长一天）"""
        try:
            n = int(float(v))
        except Exception:
            return default
        return max(5, min(1440, n))

    @staticmethod
    def _norm_hhmm(v, default):
        """时间点规整成 'HH:MM'；允许 24:00 表示一天结束，其余越界回默认。"""
        try:
            s = str(v or "").strip().replace("：", ":")
            hh, mm = s.split(":")
            hh, mm = int(hh), int(mm)
            if 0 <= hh <= 24 and 0 <= mm <= 59 and (hh < 24 or mm == 0):
                return "%02d:%02d" % (hh, mm)
        except Exception:
            pass
        return default

    @staticmethod
    def _hhmm_min(s):
        hh, mm = s.split(":")
        return int(hh) * 60 + int(mm)

    @staticmethod
    def _iso_dur(minutes):
        """分钟 → ISO8601 时长（计划任务 XML 用）：240→PT4H、90→PT1H30M"""
        h, m = divmod(int(minutes), 60)
        if h and m:
            return "PT%dH%dM" % (h, m)
        if h:
            return "PT%dH" % h
        return "PT%dM" % m

    def _sched_action_cmd(self):
        """任务动作命令行：静默=--bootrun，弹窗=--schedrun（都用本程序自身）"""
        flag = "--schedrun" if self.sched_popup_var.get() else "--bootrun"
        if getattr(sys, "frozen", False):
            return '"%s" %s' % (sys.executable, flag), sys.executable, flag
        return ('"%s" "%s" %s' % (PY or "python", os.path.abspath(sys.argv[0]), flag),
                PY or "python", '"%s" %s' % (os.path.abspath(sys.argv[0]), flag))

    def _sched_build_xml(self, mode=None):
        """按计划生成任务 XML；返回 (xml文本, 描述文字) 或 (None, 错误原因)。"""
        mode = mode or self.sched_mode_var.get()
        if mode == "default":
            start, interval, dur = "12:30", 240, 480
        else:
            start = self._norm_hhmm(self.sched_start_var.get(), "08:00")
            end = self._norm_hhmm(self.sched_end_var.get(), "23:00")
            interval = self._norm_minutes(self.sched_min_var.get(), 60)
            dur = self._hhmm_min(end) - self._hhmm_min(start)
            if dur <= 0:
                return None, "结束时间要晚于开始时间（不支持跨午夜，请拆成两段或选白天）"
            if dur < interval:
                return None, "时间段比间隔还短，一次都跑不到；请把时间段拉长或间隔缩短"
        _cmd, exe, args = self._sched_action_cmd()
        import datetime as _dt
        off = time.strftime("%z")                     # +0800
        off = (off[:3] + ":" + off[3:]) if len(off) == 5 else "+08:00"
        sb = "%sT%s:00%s" % (_dt.date.today().isoformat(), start, off)
        # 与现有任务同构：InteractiveToken / 电池不限 / 错过补跑 / 忽略新实例
        xml = (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            '<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
            '  <RegistrationInfo><URI>\\%s</URI></RegistrationInfo>\n'
            '  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType>'
            '<RunLevel>LeastPrivilege</RunLevel></Principal></Principals>\n'
            '  <Settings>\n'
            '    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n'
            '    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n'
            '    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\n'
            '    <StartWhenAvailable>true</StartWhenAvailable>\n'
            '    <Enabled>true</Enabled>\n'
            '    <UseUnifiedSchedulingEngine>true</UseUnifiedSchedulingEngine>\n'
            '  </Settings>\n'
            '  <Triggers><CalendarTrigger>\n'
            '    <StartBoundary>%s</StartBoundary>\n'
            '    <Repetition><Interval>%s</Interval><Duration>%s</Duration>'
            '<StopAtDurationEnd>true</StopAtDurationEnd></Repetition>\n'
            '    <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>\n'
            '    <Enabled>true</Enabled>\n'
            '  </CalendarTrigger></Triggers>\n'
            '  <Actions Context="Author"><Exec>\n'
            '    <Command>%s</Command>\n'
            '    <Arguments>%s</Arguments>\n'
            '  </Exec></Actions>\n'
            '</Task>\n'
        ) % (self.SCHED_TASK, sb, self._iso_dur(interval), self._iso_dur(dur),
             exe, args)
        last = self._hhmm_min(start) + dur
        desc = "每天 %s 起每 %d 分钟，到 %02d:%02d（%s）" % (
            start, interval, last // 60, last % 60,
            "弹窗跑" if self.sched_popup_var.get() else "静默跑")
        return xml, desc

    def _schtasks(self, args, timeout=60):
        """跑 schtasks.exe，返回 (ok, 输出文本)。
        /XML 输出是 UTF-16（带 BOM），其余按系统命令行代码页 GBK 解。"""
        def _dec(b):
            if not b:
                return ""
            if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
                return b.decode("utf-16", "replace")
            return b.decode("gbk", "replace")
        try:
            r = subprocess.run([self.SCHTASKS_EXE] + args, capture_output=True,
                               timeout=timeout, creationflags=NO_WINDOW)
            out = (_dec(r.stdout) + _dec(r.stderr)).strip()
            return r.returncode == 0, out
        except Exception as e:
            return False, repr(e)

    def _sched_query_xml(self):
        ok, out = self._schtasks(["/Query", "/TN", self.SCHED_TASK, "/XML"])
        return out if ok and "<Task" in out else None

    def _sched_apply(self, log=True):
        """把当前模式落到计划任务。返回 (ok, 说明)。"""
        mode = self.sched_mode_var.get()
        if mode == "off":
            xml = self._sched_query_xml()
            if xml is None:
                return True, "定时跑：关（任务本来就不在）"
            ok, out = self._schtasks(["/Change", "/TN", self.SCHED_TASK, "/DISABLE"])
            if ok:
                return True, "⏸ 定时跑已停用（任务保留，随时可再开）"
            return False, "❌ 停用计划任务失败：%s" % out[:200]
        xml, desc = self._sched_build_xml(mode)
        if xml is None:
            return False, desc
        tmp = os.path.join(LOG_DIR, "_sched_task.xml")
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            with open(tmp, "w", encoding="utf-16") as f:   # schtasks 要 UTF-16
                f.write(xml)
        except Exception as e:
            return False, "❌ 写任务 XML 失败：%r" % (e,)
        ok, out = self._schtasks(["/Create", "/TN", self.SCHED_TASK, "/XML", tmp, "/F"])
        try:
            os.remove(tmp)
        except Exception:
            pass
        if ok:
            return True, "✅ 定时跑已设置：%s" % desc
        return False, "❌ 建计划任务失败：%s" % out[:200]

    def _sched_heal(self):
        """启动自愈：设置说开着但任务被删了 → 按设置补建（任务在就不动它）"""
        try:
            if self.sched_mode_var.get() == "off":
                return
            if self._sched_query_xml() is not None:
                return
            ok, msg = self._sched_apply(log=False)
            self.append("🔧 定时跑自愈：%s" % msg)
        except Exception:
            pass

    def _sched_status_text(self):
        """读任务 XML 给设置窗显示一行现状（读不到就说读不到）

        ★ Interval/Duration 必须只在 <Repetition> 块里找：原始任务有
          <IdleSettings><Duration>PT10M</Duration>，全局搜会把它当成重复窗口，
          显示成「持续 PT10M」（实际是 PT8H），2026-12-06 踩过。
        """
        xml = self._sched_query_xml()
        if xml is None:
            return "当前没有定时任务"
        if "<Enabled>false</Enabled>" in xml:
            return "任务已停用"
        rep = re.search(r"<Repetition>(.*?)</Repetition>", xml, re.S)
        blk = rep.group(1) if rep else xml
        m = re.search(r"<StartBoundary>([^<]+)</StartBoundary>", xml)
        mi = re.search(r"<Interval>([^<]+)</Interval>", blk)
        md = re.search(r"<Duration>([^<]+)</Duration>", blk)
        act = "弹窗跑" if "--schedrun" in xml else "静默跑"
        st = m.group(1)[11:16] if m else "?"
        return "每天 %s 起 · 间隔 %s · 持续 %s · %s" % (
            st, mi.group(1) if mi else "?", md.group(1) if md else "?", act)

    def _sched_run(self):
        """--schedrun 入口：开窗跑一遍（full/lite），跑完弹结果。

        点掉结果框后自动关窗退出（释放单实例 mutex），否则窗口一直开着，
        下一个整点的任务会被 mutex 挡掉、永远只跑第一次。
        """
        self.append("\n" + "=" * 70)
        self.append("⏰ 定时自动跑到点（弹窗跑）")
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass
        # Cookie 每次跑前都查（硬要求）；用户选「去重新绑定」→ 本次跳过，
        # 窗口留着给用户抓包，不自动关。
        if not self._guard_cookies(interactive=True):
            self.append("⏰ 本次定时跑跳过（转去重新绑定 Cookie）")
            return
        self.set_busy(True, "⏰ 定时自动跑执行中...")

        def finish(ok, msg):
            def _dlg():
                if ok:
                    messagebox.showinfo("⏰ 定时自动跑", msg, parent=self.root)
                else:
                    messagebox.showwarning("⏰ 定时自动跑", msg, parent=self.root)
                if "--schedrun" in sys.argv:
                    self.root.after(400, self.root.destroy)
            self.root.after(0, _dlg)

        def worker():
            try:
                tool = os.path.join(TOOLS, "aq_boot_auto.py")
                if not os.path.exists(tool):
                    self.append("❌ 找不到 aq_boot_auto.py，定时跑本次跳过")
                    finish(False, "找不到 aq_boot_auto.py，本次没跑。")
                    return
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                r = subprocess.run([PY, tool, "--json"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=600,
                                   creationflags=NO_WINDOW, env=env)
                info = None
                for line in reversed((r.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        try:
                            info = json.loads(line)
                        except Exception:
                            continue
                        break
                if not info:
                    self.append("  ❌ 定时跑判定失败：%s"
                                % ((r.stdout or r.stderr or "")[:200]))
                    finish(False, "定时跑判定失败，详情看日志文件。")
                    return
                mode, ok = info.get("mode"), info.get("ok")
                mtxt = "全套" if mode == "full" else "轻量（任务+活跃度）"
                self.append("  📋 %s" % (info.get("reason") or ""))
                self.append("  ▶ 模式：%s" % mtxt)
                tail = (info.get("tail") or "").strip()
                if tail:
                    for ln in tail.splitlines()[-10:]:
                        self.append("    " + ln)
                self.append("  %s 定时自动跑%s（%s）"
                            % ("✅" if ok else "❌", "完成" if ok else "失败", mtxt))
                self.status.set("⏰ 定时跑%s（%s）" % ("完成" if ok else "失败", mtxt))
                finish(bool(ok), "定时自动跑%s。\n\n模式：%s\n%s"
                       % ("完成" if ok else "失败", mtxt,
                          "" if ok else "有步骤报错，详情看日志文件。"))
            except Exception as e:
                self.append("  ❌ 定时自动跑异常：%r" % (e,))
                finish(False, "定时自动跑异常：%r" % (e,))
            finally:
                self.set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    # ---------- 版本与更新检查（2026-12-06 晚） ----------
    # 远端 version.json（放任意能公网访问的地方，raw 文本即可）：
    # {
    #   "version": "1.0.1",
    #   "url": "https://example.com/暗区小助手.exe",
    #   "notes": "1. 修了 xxx\n2. 加了 yyy",
    #   "min_version": ""        // 可选，低于它的旧版强制更新
    # }
    @staticmethod
    def _ver_tuple(s):
        """'v1.2.3' / '1.2' / '1.2.3-beta' → (1,2,3)；解析不出返回 ()

        尾部 0 要去掉：'1.2' 和 '1.2.0' 必须是同一个版本号，
        否则 (1,2,0) == (1,2) 会判 False，「1.2 和 1.2.0 谁新」就成了玄学。
        """
        m = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(s or ""))
        if not m:
            return ()
        t = tuple(int(x or 0) for x in m.groups())
        while len(t) > 1 and t[-1] == 0:
            t = t[:-1]
        return t

    def _update_url(self):
        try:
            return (self._load_settings().get("update_url") or "").strip()
        except Exception:
            return ""

    def check_update(self, manual=False, _inline=False):
        """拉 version.json 比版本号。manual=True 时无论结果都给反馈。

        _inline=True 只给测试用：不起线程，直接在调用线程里跑完
        （测试进程没有 mainloop，跨线程 root.after 会抛
        RuntimeError: main thread is not in main loop）。
        """
        if getattr(self, "_checking_update", False):
            return
        url = self._update_url()
        if not url:
            if manual:
                messagebox.showinfo(
                    "检查更新",
                    "还没填更新地址。\n\n"
                    "⚙ 设置 →「版本与更新」→ 更新地址，填 version.json 的网址。\n"
                    "文件格式见 docs\\更新说明.md。",
                    parent=self.root)
            return
        self._checking_update = True
        if manual:
            self.append("🔍 正在检查新版本…")

        def worker():
            info, err = None, None
            try:
                import urllib.request
                req = urllib.request.Request(
                    url, headers={"User-Agent": "AQHelper/%s" % APP_VERSION})
                with urllib.request.urlopen(req, timeout=8) as r:
                    raw = r.read(262144).decode("utf-8", "replace")
                d = json.loads(raw)
                # 兼容外面包了一层 {"code":0,"data":{...}} 的写法
                if isinstance(d, dict) and "version" not in d and isinstance(d.get("data"), dict):
                    d = d["data"]
                if not isinstance(d, dict) or not d.get("version"):
                    raise ValueError("version.json 里没有 version 字段")
                info = d
            except Exception as e:
                err = e
            if _inline:
                self._on_update_checked(info, err, manual)
            else:
                self.root.after(0, lambda: self._on_update_checked(info, err, manual))

        if _inline:
            worker()
        else:
            threading.Thread(target=worker, daemon=True).start()

    def _on_update_checked(self, info, err, manual):
        self._checking_update = False
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            d = self._load_settings()
            d["update_last_check"] = now
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        if err is not None or not info:
            if manual:
                self.append("❌ 检查更新失败：%r" % (err,))
                messagebox.showwarning(
                    "检查更新",
                    "检查失败：%r\n\n常见原因：没联网 / 地址填错 / 文件不是合法 JSON"
                    % (err,), parent=self.root)
            return
        remote = str(info.get("version") or "")
        rv, lv = self._ver_tuple(remote), self._ver_tuple(APP_VERSION)
        if not rv or rv <= lv:
            if manual:
                self.append("✅ 已是最新版本 v%s" % APP_VERSION)
                messagebox.showinfo("检查更新",
                                    "已经是最新版本（v%s）。" % APP_VERSION,
                                    parent=self.root)
            return
        # 非手动检查时，用户点过「跳过这个版本」就不再骚扰
        if not manual:
            skip = (self._load_settings().get("update_skip_version") or "")
            if skip and self._ver_tuple(skip) >= rv:
                return
        self.append("🎁 发现新版本 v%s（当前 v%s）" % (remote, APP_VERSION))
        self.show_update_win(info)

    def show_update_win(self, info):
        # ★ _reuse_child 返回的是 True/False（已存在并抬到前面），不是窗口对象。
        #   写成 `if win is not None` 会永远成立 → 窗口根本建不出来（2026-12-06 踩过）。
        if self._reuse_child("update"):
            return
        remote = str(info.get("version") or "")
        notes = str(info.get("notes") or "").strip() or "（作者没写更新说明）"
        minv = str(info.get("min_version") or "")
        force = bool(minv) and self._ver_tuple(APP_VERSION) < self._ver_tuple(minv)
        dl = str(info.get("url") or "").strip()

        top = tk.Toplevel(self.root)
        top.withdraw()
        top.title("发现新版本")
        top.configure(bg=self.C_BG)
        top.resizable(False, False)
        self._reg_child("update", top)

        headf = tk.Frame(top, bg=self.C_HEAD_BG)
        headf.pack(fill="x")
        tk.Label(headf, text="发现新版本", bg=self.C_HEAD_BG, fg=self.C_HEAD_TXT,
                 font=aq_theme.FONT_H2).pack(side="left", padx=16, pady=12)
        tk.Frame(top, bg=self.C_HEAD_LINE, height=2).pack(fill="x")

        pad = tk.Frame(top, bg=self.C_BG)
        pad.pack(fill="both", expand=True, padx=16, pady=12)

        tk.Label(pad, text="v%s  →  v%s" % (APP_VERSION, remote), bg=self.C_BG,
                 fg=self.C_TEXT_STRONG, font=aq_theme.FONT_H2).pack(anchor="w")
        if force:
            tk.Label(pad, text="⚠ 这个版本必须更新才能继续用", bg=self.C_BG,
                     fg=self.C_WARN, font=aq_theme.FONT_SM).pack(anchor="w", pady=(4, 0))

        box = tk.Frame(pad, bg=self.C_CARD, highlightbackground=self.C_BORDER,
                       highlightthickness=1)
        box.pack(fill="both", expand=True, pady=(10, 0))
        tk.Label(box, text="更新内容", bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(anchor="w", padx=10, pady=(8, 0))
        txt = tk.Text(box, height=7, width=52, bg=self.C_CARD, fg=self.C_TEXT,
                      relief="flat", wrap="word", font=aq_theme.FONT_UI,
                      highlightthickness=0, bd=0)
        txt.pack(fill="both", expand=True, padx=10, pady=(2, 10))
        txt.insert("1.0", notes)
        txt.configure(state="disabled")

        if not dl:
            tk.Label(pad, text="（version.json 里没写下载地址，只能自己去下载）",
                     bg=self.C_BG, fg=self.C_WARN, font=aq_theme.FONT_XS).pack(anchor="w", pady=(6, 0))

        bar = tk.Frame(top, bg=self.C_BG)
        bar.pack(fill="x", side="bottom", padx=16, pady=(0, 12))

        def _skip():
            try:
                d = self._load_settings()
                d["update_skip_version"] = remote
                with open(self._settings_path(), "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
            self.append("已跳过 v%s，下次不再提醒" % remote)
            top.destroy()

        def _later():
            top.destroy()

        def _go():
            top.destroy()
            self._do_update(info)

        self._btn(bar, "稍后再说", _later, kind="soft", bg=self.C_BG).pack(side="right", padx=(8, 0))
        if not force:
            self._btn(bar, "跳过这个版本", _skip, kind="ghost", bg=self.C_BG).pack(side="left")
        if dl:
            self._btn(bar, "立即更新", _go, kind="primary").pack(side="right")

        self._place_child(top, 520, 400)
        top.deiconify()

    def _do_update(self, info):
        """下载 → 校验 → 写替换脚本 → 重启。失败一律保留旧版，不动原 exe。"""
        url = str(info.get("url") or "").strip()
        remote = str(info.get("version") or "")
        if not url:
            messagebox.showwarning("更新", "没有下载地址，只能手动去下载。", parent=self.root)
            return
        exe = self._exe_path()
        if not getattr(sys, "frozen", False):
            messagebox.showinfo("更新",
                                "当前是源码模式（不是打包后的 exe），不自动替换。\n"
                                "请手动更新代码。", parent=self.root)
            return
        os.makedirs(UPDATE_DIR, exist_ok=True)
        dst = os.path.join(UPDATE_DIR, "暗区小助手-v%s.exe" % re.sub(r"[^\w.\-]", "", remote))

        top = tk.Toplevel(self.root)
        top.withdraw()
        top.title("正在更新")
        top.configure(bg=self.C_BG)
        top.resizable(False, False)
        self._reg_child("update_dl", top)
        headf = tk.Frame(top, bg=self.C_HEAD_BG)
        headf.pack(fill="x")
        tk.Label(headf, text="正在下载 v%s …" % remote, bg=self.C_HEAD_BG,
                 fg=self.C_HEAD_TXT, font=aq_theme.FONT_H2).pack(
                     side="left", padx=16, pady=8)
        lab = tk.Label(top, text="0%", bg=self.C_BG, fg=self.C_MUTED,
                       font=aq_theme.FONT_SM)
        lab.pack(pady=(16, 4))
        pb = ttk.Progressbar(top, length=380, mode="determinate", maximum=100)
        pb.pack(padx=20)
        self._place_child(top, 440, 150)
        top.deiconify()

        def _pct(p):
            try:
                pb.configure(value=p)
                lab.configure(text="%d%%" % p)
            except Exception:
                pass

        def worker():
            ok, msg = self._download_update(
                url, dst, on_pct=lambda p: self.root.after(0, lambda q=p: _pct(q)))
            self.root.after(0, lambda: _finish(ok, msg))

        def _finish(ok, msg):
            try:
                top.destroy()
            except Exception:
                pass
            if not ok:
                self.append("❌ 更新下载失败：%s" % msg)
                messagebox.showwarning("更新失败",
                                       "下载失败：\n%s\n\n原版本没动，可以继续用。" % msg,
                                       parent=self.root)
                try:
                    if os.path.exists(dst):
                        os.remove(dst)
                except Exception:
                    pass
                return
            self.append("✅ 已下载 v%s（%s），准备替换…" % (remote, msg))
            self._apply_update(dst, exe, remote)

        threading.Thread(target=worker, daemon=True).start()

    def _download_update(self, url, dst, on_pct=None, min_mb=10, retries=2):
        """下载 + 校验，返回 (ok, msg)。校验不过会删掉半截文件。

        两个硬性校验，缺一不可：
          · 大小 ≥ min_mb（否则八成是下了个网页/错误页）
          · 前两字节是 MZ（PE 文件头，否则就是个 HTML/JSON）

        为什么要重试：GitHub 的 release 直链会 302 到
        release-assets.githubusercontent.com，首次连接偶尔在 TLS 握手后
        就不吐数据了，撑满 30 秒 socket 超时直接失败；紧接着再连一次
        往往就正常（实测第 1 次 30 秒超时、第 2 次 16 秒下完、sha256 一致）。
        所以失败后清掉半截文件、歇 1.5 秒重来，最多 retries 次。
        """
        import time as _t
        import urllib.request

        last = ""
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": "AQHelper/%s" % APP_VERSION,
                    "Range": "bytes=0-",   # 显式要整段，走 206 分支更稳
                })
                with urllib.request.urlopen(req, timeout=30) as r, open(dst, "wb") as f:
                    total = int(r.headers.get("Content-Length") or 0)
                    got = 0
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        if on_pct and total:
                            on_pct(min(99, int(got * 100.0 / total)))
                sz = os.path.getsize(dst)
                with open(dst, "rb") as f:
                    head = f.read(2)
                if sz < min_mb * 1024 * 1024:
                    raise ValueError("下载的文件太小（%.1f MB），不像完整的 exe"
                                     % (sz / 1048576.0))
                if head != b"MZ":
                    raise ValueError("下载的不是 Windows 程序（缺 MZ 头），地址可能填错了")
                return True, "%d MB" % round(sz / 1048576.0, 1)
            except Exception as e:
                last = repr(e)
                try:
                    if os.path.exists(dst):
                        os.remove(dst)
                except Exception:
                    pass
                if attempt < retries:
                    if on_pct:
                        on_pct(0)
                    _t.sleep(1.5)
                    continue
        return False, last

    def _build_update_bat(self, old_exe, new_exe):
        """生成替换脚本内容（不写盘、不执行，方便测试直接验文本）。

        做的事：等本进程退出 → 旧 exe 改名为 .new → 新 exe 复制过去
        → 成功就删 .new 并启动，失败就把 .new 改回来并启动旧版。
        用 move 而不是直接 copy，是为了「原文件还在」时有退路。
        """
        lg = os.path.join(LOG_DIR, "update.log")
        lines = [
            "@echo off",
            "setlocal",
            'echo update start >> "%s"' % lg,
            ":wait",
            'tasklist /FI "IMAGENAME eq 暗区小助手.exe" 2>nul | find /I "暗区小助手.exe" >nul',
            "if not errorlevel 1 (",
            "  ping -n 2 127.0.0.1 >nul",
            "  goto wait",
            ")",
            "ping -n 3 127.0.0.1 >nul",
            'move /y "%s" "%s.new" >nul 2>&1' % (old_exe, old_exe),
            'copy /y "%s" "%s" >nul 2>&1' % (new_exe, old_exe),
            "if errorlevel 1 (",
            '  echo copy failed, rollback >> "%s"' % lg,
            '  move /y "%s.new" "%s" >nul 2>&1' % (old_exe, old_exe),
            '  start "" "%s"' % old_exe,
            '  del "%~f0"',
            "  exit /b",
            ")",
            'echo copy ok >> "%s"' % lg,
            'del "%s.new" >nul 2>&1' % old_exe,
            'del "%s" >nul 2>&1' % new_exe,
            'start "" "%s"' % old_exe,
            'del "%~f0"',
        ]
        return "\r\n".join(lines) + "\r\n"

    def _apply_update(self, new_exe, old_exe, remote):
        """写替换 bat 并重启：等本进程退出 → 备份旧 exe → 覆盖 → 启动 → 自删。"""
        if not messagebox.askyesno(
                "准备更新",
                "新版本已下载完成（v%s）。\n\n"
                "点「是」：程序会自动关掉、替换文件、再启动新版本（约 5 秒）。\n"
                "旧版本会备份到 backup\\ 目录，替换失败会自动回滚。" % remote,
                parent=self.root):
            return
        bak_dir = os.path.join(BASE_DIR, "backup")
        try:
            os.makedirs(bak_dir, exist_ok=True)
        except Exception:
            pass
        bak = os.path.join(bak_dir, "暗区小助手-v%s-更新前.exe" % APP_VERSION)
        try:
            shutil.copy2(old_exe, bak)
        except Exception as e:
            messagebox.showwarning("更新", "备份旧版本失败：%r\n\n为了安全，这次不自动替换了。" % (e,),
                                   parent=self.root)
            return
        bat = os.path.join(UPDATE_DIR, "_apply_update.bat")
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
        except Exception:
            pass
        lines = self._build_update_bat(old_exe, new_exe)
        try:
            # ★ 必须 GBK：cmd 默认按系统代码页(936)解 bat，UTF-8 写会让中文路径变乱码
            with open(bat, "w", encoding="gbk", errors="replace") as f:
                f.write(lines)
        except Exception as e:
            messagebox.showwarning("更新", "写替换脚本失败：%r" % (e,), parent=self.root)
            return
        try:
            subprocess.Popen(["cmd.exe", "/c", bat], creationflags=NO_WINDOW,
                             cwd=UPDATE_DIR)
        except Exception as e:
            messagebox.showwarning("更新", "启动替换脚本失败：%r" % (e,), parent=self.root)
            return
        self.append("🔄 正在重启并替换为新版本 v%s …" % remote)
        self.root.after(600, self.root.destroy)

    def _auto_check_update(self):
        """启动后的静默检查：没填地址 / 关了自动检查 就直接跳过。"""
        try:
            d = self._load_settings()
            if not bool(d.get("update_auto_check", True)):
                return
            if not (d.get("update_url") or "").strip():
                return
        except Exception:
            return
        self.check_update(manual=False)

    def _check_update_clicked(self):
        """设置里的「立即检查」：先把输入框里的地址存进配置，再查。"""
        try:
            d = self._load_settings()
            d["update_url"] = (self.update_url_var.get() or "").strip()
            d["update_auto_check"] = bool(self.update_auto_var.get())
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        self.check_update(manual=True)

    def _update_status_text(self):
        """设置卡里那行现状：当前版本 + 上次检查时间"""
        d = self._load_settings()
        last = (d.get("update_last_check") or "").strip()
        skip = (d.get("update_skip_version") or "").strip()
        s = "当前 v%s" % APP_VERSION
        if last:
            s += " · 上次检查 %s" % last[5:16]
        else:
            s += " · 还没检查过"
        if skip:
            s += " · 已跳过 v%s" % skip
        return s

    def load_accounts(self):
        try:
            _auto_backup_config()      # ★ 每次读账号前先自动备份
        except Exception:
            pass
        # ★ 清掉 1 小时前遗留的抓包临时文件（抓包被中断就会留下）
        try:
            for _t in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie__tmp_*.json")):
                if time.time() - os.path.getmtime(_t) > 3600:
                    os.remove(_t)
        except Exception:
            pass
        files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
        self._acc_files = files
        names = []
        for f in files:
            names.append(self._account_label(f))
        self.account_var.set("、".join(names) if names else "（没有账号配置，需要先抓包）")
        self.append("检测到 %d 个账号配置" % len(files))

    @staticmethod
    def _decode_unicode_escapes(t):
        """把 "\u6bcf\u65e5" 这种字面量还原成中文"""
        try:
            if not t or "\\u" not in t:
                return t
            return t.encode("ascii", "backslashreplace").decode("unicode_escape")
        except Exception:
            return t

    @staticmethod
    def _account_label(f):
        """账号显示名：备注名 > 嗅探到的角色名 > openid 前 8 位"""
        try:
            cfg = json.load(open(f, encoding="utf-8"))
        except Exception:
            return os.path.basename(f)
        alias = (cfg.get("alias") or "").strip()
        nick = (cfg.get("nick") or "").strip()
        acc = cfg.get("account") or os.path.splitext(os.path.basename(f))[0]
        short = acc.replace("aq_cookie_", "")
        if alias:
            return "%s（%s）" % (alias, short)
        if nick:
            return "%s（%s）" % (nick, short)
        return short

    def rename_account(self):
        """给账号起个备注名（存进配置 alias 字段）"""
        files = getattr(self, "_acc_files", [])
        if not files:
            self.append("没有账号可改名")
            return
        top = tk.Toplevel(self.root)
        top.title("✏️ 账号备注名")
        self._place_child(top, 460, 260)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        ttk.Label(top, text="选一个账号：", padding=(14, 12, 14, 4)).pack(anchor="w")
        labels = [self._account_label(f) for f in files]
        cb = ttk.Combobox(top, values=labels, state="readonly", width=46)
        cb.current(0)
        cb.pack(padx=14, pady=4, fill="x")

        ttk.Label(top, text="新备注名（留空 = 清除备注）：", padding=(14, 10, 14, 4)).pack(anchor="w")
        name_var = tk.StringVar()
        ent = ttk.Entry(top, textvariable=name_var, width=46)
        ent.pack(padx=14, pady=4, fill="x")
        ent.focus_set()

        def _fill(_e=None):
            i = cb.current()
            if 0 <= i < len(files):
                try:
                    cfg = json.load(open(files[i], encoding="utf-8"))
                    name_var.set(cfg.get("alias") or cfg.get("nick") or "")
                except Exception:
                    name_var.set("")

        cb.bind("<<ComboboxSelected>>", _fill)
        _fill()

        def _save():
            i = cb.current()
            if not (0 <= i < len(files)):
                return
            try:
                cfg = json.load(open(files[i], encoding="utf-8"))
            except Exception:
                cfg = {}
            cfg["alias"] = name_var.get().strip()
            with open(files[i], "w", encoding="utf-8") as fp:
                json.dump(cfg, fp, ensure_ascii=False, indent=2)
            self.append("账号备注已保存：%s -> %s" % (
                self._account_label(files[i]), cfg["alias"] or "（已清除）"))
            top.destroy()
            self.load_accounts()

        bar = ttk.Frame(top, padding=(14, 12))
        bar.pack(fill="x")
        ttk.Button(bar, text="保存", width=10, command=_save).pack(side="right")
        ttk.Button(bar, text="取消", width=10, command=top.destroy).pack(side="right", padx=8)
        ent.bind("<Return>", lambda e: _save())

    def delete_account(self):
        """删掉一个账号配置（失效的旧号、换号后的僵尸记录都靠这个清）。

        ★ 为什么要有：以前只能加不能删。换号 / 重新绑定换了 openid 时程序会
          新建一个配置，旧的那个失效文件永远留在 config 里，于是每次启动都弹
          「有账号已失效 → 要不要重新绑定」，重新绑也没用 —— 弹的是那个幽灵。
        删之前备份到 config\\_deleted\\，删错了能捞回来。
        """
        files = getattr(self, "_acc_files", [])
        if not files:
            self.append("没有账号可删除")
            return
        top = tk.Toplevel(self.root)
        top.title("🗑 删除账号")
        self._place_child(top, 480, 300)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        ttk.Label(top, text="选要删除的账号：", padding=(14, 12, 14, 4)).pack(anchor="w")
        labels = [self._account_label(f) for f in files]
        cb = ttk.Combobox(top, values=labels, state="readonly", width=48)
        cb.current(0)
        cb.pack(padx=14, pady=4, fill="x")

        info = tk.StringVar(value="")
        tk.Label(top, textvariable=info, bg=self.C_CARD, fg=self.C_MUTED,
                 font=self.FONT_SM, justify="left", anchor="w",
                 wraplength=430).pack(fill="x", padx=14, pady=(6, 0))

        def _show(_e=None):
            i = cb.current()
            if not (0 <= i < len(files)):
                return
            f = files[i]
            try:
                cfg = json.load(open(f, encoding="utf-8"))
            except Exception:
                cfg = {}
            ck = cfg.get("cookie") or ""
            m = re.search(r"openid=([0-9A-Za-z]+)", ck)
            oid = (m.group(1)[:10] + "...") if m else "（无 openid）"
            info.set("文件：%s\nopenid：%s\n保存时间：%s"
                     % (os.path.basename(f), oid, cfg.get("saved_at") or "（未知）"))

        cb.bind("<<ComboboxSelected>>", _show)
        _show()

        tk.Label(top, text="删除后这个账号不再参与签到；文件会先备份到 config\\_deleted\\。",
                 bg=self.C_CARD, fg=self.C_WARN, font=self.FONT_SM,
                 wraplength=430, justify="left", anchor="w").pack(fill="x", padx=14, pady=(10, 0))

        def _do():
            i = cb.current()
            if not (0 <= i < len(files)):
                return
            f = files[i]
            lab = self._account_label(f)
            if not messagebox.askyesno(
                    "确认删除",
                    "确定要删除这个账号吗？\n\n%s\n\n（文件会备份到 config\\_deleted\\，"
                    "之后想恢复可以手动拷回来）" % lab, parent=top):
                return
            try:
                bak_dir = os.path.join(CONFIG_DIR, "_deleted")
                os.makedirs(bak_dir, exist_ok=True)
                stamp = time.strftime("%Y%m%d-%H%M%S")
                bak = os.path.join(bak_dir, "%s.%s.bak" % (
                    os.path.splitext(os.path.basename(f))[0], stamp))
                shutil.copy2(f, bak)
                os.remove(f)
                self.append("🗑 已删除账号：%s（备份 → %s）"
                            % (lab, os.path.basename(bak)))
            except Exception as e:
                messagebox.showerror("删除失败", repr(e), parent=top)
                return
            top.destroy()
            self.load_accounts()
            self.append("ℹ 现在剩 %d 个账号" % len(getattr(self, "_acc_files", [])))

        bar = ttk.Frame(top, padding=(14, 12))
        bar.pack(fill="x", side="bottom")
        ttk.Button(bar, text="删除", width=10, command=_do).pack(side="right")
        ttk.Button(bar, text="取消", width=10, command=top.destroy).pack(side="right", padx=8)

    # ---------- 日志 ----------
    def append(self, text):
        # 换主题重建界面时 log 正在被销毁，先存起来，重建完再补进去
        if getattr(self, "_rebuilding", False):
            try:
                self._pending_log.append(text)
            except Exception:
                pass
            return
        try:
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        except Exception:
            pass

    def clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    # ---------- 运行 ----------
    def set_busy(self, busy, msg=""):
        self.busy = busy
        try:
            self.big_btn.configure(state="disabled" if busy else "normal",
                                   bg=self.C_ACCENT_HI if busy else self.C_ACCENT)
        except Exception:
            pass
        try:
            self._status_dot.configure(fg=self.C_WARN if busy else self.C_OK)
        except Exception:
            pass
        if msg:
            self.status.set(msg)

    def run_all(self):
        if self.busy:
            return
        # ★ 每次跑之前先查 Cookie（用户要求：每一次跑都要检查）
        if not self._guard_cookies(interactive=True):
            self.status.set("已转去重新绑定，本次未执行")
            return
        self.set_busy(True, "正在执行全自动流程...")
        self.append("\n" + "=" * 70)
        self.append("开始一键全自动")
        threading.Thread(target=self._run_all_worker, daemon=True).start()

    def _run_all_worker(self):
        try:
            steps = [(l, s) for l, s in TASKS
                     if self.step_vars.get(l) is not None and self.step_vars[l].get()]
            if not steps:
                self.append("⚠ 「设置」里一个步骤都没勾 → 本次不执行")
                self.append("   到主界面底部点「⚙ 设置」，在「一键全自动要跑哪些」里至少勾一个")
                self.status.set("没有要执行的步骤")
                return
            if len(steps) < len(TASKS):
                self.append("（按设置只跑 %d 步：%s）"
                            % (len(steps), " / ".join(l for l, _ in steps)))
            codes = {}
            for label, script in steps:
                self._run_one(script, label)
                codes[label] = self._last_code
            ok = all(c == 0 for c in codes.values())
            self.status.set("全自动完成" if ok else "部分步骤有异常，请查看日志")
            self.append("全自动流程结束：%s" % ("全部成功" if ok else "有异常"))
            # ★ 手动点了「一键全自动」= 今天已完整跑过 → 记账，
            #   否则晚上开机 / 计划任务会再跑一遍全套（2026-12-03 统一口径）
            self._mark_full_done(ok)
            if any(sc == "aq_refresh_shop.py" for _, sc in steps):
                try:
                    self._notify_shop_keys_async()
                except Exception:
                    pass
            if self.notify_done_var.get():
                msg = ("全部步骤执行成功：\n\n%s" % "、".join(l for l, _ in steps)
                       if ok else "有步骤报错了，详情看主界面日志。")
                self.root.after(0, lambda m=msg: messagebox.showinfo(
                    "一键全自动 · 完成", m, parent=self.root))
        finally:
            self.set_busy(False)

    def _mark_full_done(self, ok):
        """把「今天已跑完全套」写进 logs\\run_history.json（只记账，不执行）"""
        try:
            tool = os.path.join(TOOLS, "aq_boot_auto.py")
            if not os.path.exists(tool):
                return
            args = [PY, tool, "--mark-full"]
            if not ok:
                args.append("--fail")
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            subprocess.run(args, capture_output=True, timeout=60,
                           creationflags=NO_WINDOW, env=env)
            self.append("  📝 已记入今日运行记录（开机/计划任务不会再重复跑全套）")
        except Exception as e:
            self.append("  ⚠ 写运行记录失败：%r" % (e,))

    def http_sign(self):
        """纯 HTTP 签到（不模拟任何点击）"""
        if self.busy:
            return
        self.set_busy(True, "正在 HTTP 签到...")
        self.append("\n" + "=" * 70)
        self.append("开始 HTTP 签到（纯接口，不模拟点击）")

        def worker():
            try:
                r = subprocess.run([PY, "-u", os.path.join(TOOLS, "aq_sign_http.py")],
                                   cwd=TOOLS, capture_output=True, timeout=180)
                out = (r.stdout or b"").decode("utf-8", "replace")
                err = (r.stderr or b"").decode("utf-8", "replace")
                for line in (out + err).strip().splitlines():
                    self.append("  " + line)
                self.append("完成，退出码=%d" % r.returncode)
            except Exception as e:
                self.append("异常: %r" % (e,))
            finally:
                self.root.after(0, lambda: self.set_busy(False, "就绪"))

        threading.Thread(target=worker, daemon=True).start()

    def run_script(self, script, label):
        if self.busy:
            return
        self.set_busy(True, "正在执行：%s" % label)
        self.append("\n" + "=" * 70)
        self.append("开始：%s" % label)
        threading.Thread(target=self._single_worker, args=(script, label), daemon=True).start()

    def _single_worker(self, script, label):
        try:
            self._run_one(script, label)
            self.status.set("%s 完成（exit=%s）" % (label, self._last_code))
        finally:
            self.set_busy(False)

    def _run_one(self, script, label):
        path = os.path.join(TOOLS, script)
        if not os.path.exists(path):
            self.append("[错误] 找不到脚本：%s" % path)
            self._last_code = 1
            return
        files = sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])
        if not files:
            self.append("[错误] 没有账号配置，请先抓包")
            self._last_code = 1
            return
        self._last_code = 0
        for f in files:
            args = [PY, path, f] if script != "aq_sign_http.py" else [PY, path, f]
            self.append("→ %s %s" % (script, os.path.basename(f)))
            try:
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace",
                                        creationflags=NO_WINDOW, env=env)
                for line in proc.stdout:
                    self.append("  " + line.rstrip())
                proc.wait()
                if proc.returncode != 0:
                    self._last_code = proc.returncode
                    self.append("  [exit=%s]" % proc.returncode)
            except Exception as e:
                self._last_code = 1
                self.append("  [异常] %r" % (e,))
        # ★★ 2026-12-29：跑完「刷新商店」→ 后台查一次今天商店有没有刷出钥匙，
        #   刷出就提示（不需要商店窗口开着）。同一批钥匙只提示一次。
        if script == "aq_refresh_shop.py":
            try:
                self._notify_shop_keys_async()
            except Exception:
                pass

    # ---------- 商店 ----------
    def _account_files(self):
        return sorted([f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)])

    def _show_key_alert(self, keys, parent=None):
        """主界面提示：商店刷出钥匙（日志 + 状态行 + 响铃 + 弹窗）"""
        names = "、".join("%s ×%s" % (k["name"], k["num"]) for k in keys)
        try:
            self.append("🔑 商店刷出钥匙 %d 件：%s" % (len(keys), names))
            self.status.set("🔑 商店刷出钥匙 %d 件：%s" % (len(keys), names))
        except Exception:
            pass
        try:
            self.root.bell()
        except Exception:
            pass
        msg = "今日商店刷出了 %d 件钥匙：\n\n%s" % (len(keys), names)
        try:
            messagebox.showinfo("🔑 商店刷出钥匙", msg,
                                parent=parent or self.root)
        except Exception:
            pass

    def _notify_shop_keys_async(self, path=None):
        """后台看一眼商店：刷出钥匙就提示（用于「刷新商店」任务跑完 / 一键全自动跑完）。

        ★ 不需要商店窗口开着 —— 刷新脚本跑在子进程里，只有这里主动查询才知道刷出了什么。
        同一个账号、同一天、同一批钥匙只提示一次（_shop_key_already_notified）。
        """
        def work():
            try:
                p = path
                if not p:
                    files = self._account_files()
                    if not files:
                        return
                    p = files[0]
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                out = subprocess.run(
                    [PY, os.path.join(TOOLS, "aq_shop_view.py"), p, "--json"],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=NO_WINDOW, env=env, timeout=90)
                data = None
                for line in reversed((out.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        data = json.loads(line)
                        break
                if not data:
                    return
                keys = _shop_key_items(data.get("trades") or [])
                if not keys:
                    return
                openid = _cfg_openid(p)
                sig = _shop_key_sig(keys)
                if _shop_key_already_notified(openid, sig):
                    return
                _shop_key_mark_notified(openid, sig)
                self.root.after(0, lambda k=keys: self._show_key_alert(k))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def show_shop(self):
        # ★ 单例：重复点不新建窗口、不重复加载；已开着就抬到前面
        if self._reuse_child("shop"):
            return
        win = tk.Toplevel(self.root)
        self._reg_child("shop", win)
        win.title("🛒 每日商店商品")
        self._place_child(win, 1080, 700)
        win.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                win.iconbitmap(default=ico)
        except Exception:
            pass

        bar = ttk.Frame(win, padding=(8, 8, 8, 4))
        bar.pack(fill="x")
        ttk.Label(bar, text="账号：").pack(side="left")
        files = self._account_files()
        labels = [self._account_label(f) for f in files] or ["（无账号）"]
        acc = ttk.Combobox(bar, values=labels, state="readonly", width=32)
        acc.pack(side="left")
        if files:
            acc.current(0)

        status = ttk.Label(bar, text="", foreground=self.C_MUTED)
        status.pack(side="left", padx=10)

        # 滚动区：Canvas + 内嵌 Frame
        holder = ttk.Frame(win)
        holder.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        canvas = tk.Canvas(holder, bg=self.C_BG, highlightthickness=0)
        vsb = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg=self.C_BG)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_cfg(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfigure(win_id, width=canvas.winfo_width())

        inner.bind("<Configure>", _on_cfg)
        canvas.bind("<Configure>", _on_cfg)
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"), add="+")

        self._shop_imgs = []   # 防 GC

        def clear():
            for w in inner.winfo_children():
                w.destroy()
            self._shop_imgs.clear()

        def add_card(idx, t, row=0, col=0):
            _ex_tasks = []      # ★ 收集兑换物图任务，别在这里下载
            card = tk.Frame(inner, bg=self.C_CARD, bd=1, relief="solid",
                            highlightbackground=self.C_BORDER)
            # ★ 3 列网格
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            # 顶部：序号 + 大图（横排）
            toprow = tk.Frame(card, bg=self.C_CARD)
            toprow.pack(fill="x", pady=(6, 2))
            tk.Label(toprow, text=str(idx), bg=self.C_CARD, fg=self.C_DIM,
                     font=(aq_theme.FONT_FAMILY, 9, "bold"), width=2).pack(side="left", padx=(4, 0))
            # ★ tk.Label 的 width/height 是【字符】单位（72字符≈576px），必须用固定尺寸 Frame 包
            img_box = tk.Frame(toprow, width=76, height=76, bg=self.C_SLOT,
                               highlightthickness=0)
            img_box.pack(side="left", padx=(2, 4))
            img_box.pack_propagate(False)          # 锁死 76x76，不让子控件撑开
            img_lbl = tk.Label(img_box, bg=self.C_SLOT, text="…",
                               font=(aq_theme.FONT_FAMILY, 8), fg=self.C_DIM)
            img_lbl.pack(fill="both", expand=True)
            # 名字/ID 放图片右侧
            right = tk.Frame(toprow, bg=self.C_CARD)
            right.pack(side="left", fill="both", expand=True, padx=(0, 4))
            sid = t.get("sell_id")
            sname = (t.get("sell_name") or "").strip()
            sok = t.get("sell_name_ok")
            # ★ 渲染兜底：缓存里没名字时，本地名表补上（旧缓存也能显示）
            if not sname:
                sname = _prop_name(sid) or ""
                sok = bool(sname)
            title = sname if sname else "物品 #%s" % sid
            if sname and not sok:
                title = "?" + sname          # 不确定的加问号
            title = "%s  ×%s" % (title, t.get("sell_num"))
            tk.Label(right, text=title, bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                     font=(aq_theme.FONT_FAMILY, 10, "bold"), anchor="w",
                     wraplength=180, justify="left").pack(fill="x")
            tk.Label(right, text="#%s" % sid, bg=self.C_CARD, fg=self.C_DIM,
                     font=(aq_theme.FONT_FAMILY, 8), anchor="w").pack(fill="x")
            # ---- 兑换物：竖排，每种占一行（3 列窄，横排会溢出） ----
            ex = t.get("exchange") or []
            ex_imgs = t.get("ex_imgs") or []
            ex_head = tk.Frame(right, bg=self.C_CARD)
            ex_head.pack(fill="x", pady=(4, 1), anchor="w")
            tk.Label(ex_head, text="需要：", bg=self.C_CARD, fg=self.C_MUTED,
                     font=(aq_theme.FONT_FAMILY, 8)).pack(side="left")
            if not ex:
                tk.Label(ex_head, text="—", bg=self.C_CARD, fg=self.C_DIM,
                         font=(aq_theme.FONT_FAMILY, 9)).pack(side="left")
            for i2, e in enumerate(ex):
                er = tk.Frame(right, bg=self.C_CARD)
                er.pack(fill="x", anchor="w", pady=(1, 0))
                th_box = tk.Frame(er, width=22, height=22, bg=self.C_SLOT,
                                  highlightthickness=0)
                th_box.pack(side="left", padx=(2, 4))
                th_box.pack_propagate(False)
                th = tk.Label(th_box, bg=self.C_SLOT, text="·",
                              font=(aq_theme.FONT_FAMILY, 6), fg=self.C_DIM)
                th.pack(fill="both", expand=True)
                en = (e.get("name") or "").strip()
                eok = e.get("name_ok")
                if not en:
                    en = _prop_name(e.get("id")) or ""
                    eok = bool(en)
                if en and not eok:
                    en = "?" + en
                tk.Label(er, text=(en or "#%s" % e.get("id")),
                         bg=self.C_CARD, fg=self.C_TEXT, anchor="w",
                         font=(aq_theme.FONT_FAMILY, 8)).pack(side="left")
                tk.Label(er, text=" ×%s" % e.get("num"), bg=self.C_CARD, fg=self.C_WARN,
                         font=(aq_theme.FONT_FAMILY, 8, "bold")).pack(side="left")
                url2 = ex_imgs[i2] if i2 < len(ex_imgs) else ""
                if url2:
                    _ex_tasks.append((th, [url2], 22))
            remain = t.get("remain")
            limit = t.get("limit")
            st = "剩余 %s/%s" % (remain, limit)
            if t.get("server_total"):
                st += "   全服 %s/%s" % (t.get("server_remain"), t.get("server_total"))
            sold = (limit is not None and remain == 0)
            tk.Label(right, text=st + ("   （已售罄）" if sold else ""), bg=self.C_CARD,
                     fg=self.C_ERR if sold else self.C_OK,
                     font=(aq_theme.FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(2, 0))
            urls = t.get("imgs") or ([t.get("img")] if t.get("img") else [])
            return img_lbl, urls, _ex_tasks

        def load_one(img_lbl, urls, size=72):
            """下载图片 -> PIL 缩放 -> 用 after 贴回主线程（本函数只允许在后台线程跑）"""
            if isinstance(urls, str):
                urls = [urls] if urls else []
            if not urls:
                return
            try:
                from PIL import Image, ImageTk
                import urllib.request
                raw = None
                for url in urls:
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                        with urllib.request.urlopen(req, timeout=15) as r:
                            raw = r.read()
                        if raw:
                            break
                    except Exception:
                        continue
                if not raw:
                    raise RuntimeError("所有候选地址都 404")
                import io as _io
                im = Image.open(_io.BytesIO(raw)).convert("RGBA")
                # ★ 严格按调用方给的 size 缩放（之前 max(size,44) 会把 26px 的材料小图
                #   强行拉到 44px，导致「材料贴图太大」）。只保留一个极小的下限防 0。
                tw = max(1, min(int(size), 80))
                im.thumbnail((tw, tw), Image.LANCZOS)
                # 缩略图尺寸小，补一层细边框让它在米色底上更清晰
                if tw <= 32:
                    im = im.convert("RGBA")
                # 贴到米色底上避免透明变黑
                bg = Image.new("RGBA", im.size, aq_theme.rgb255(self.C_SLOT) + (255,))
                bg.alpha_composite(im)
                photo = ImageTk.PhotoImage(bg.convert("RGB"))

                def _set():
                    try:
                        img_lbl.configure(image=photo, text="", width=0, height=0)
                        img_lbl.image = photo
                        self._shop_imgs.append(photo)
                    except Exception:
                        pass
                img_lbl.after(0, _set)
            except Exception:
                def _fail():
                    try:
                        img_lbl.configure(text="无图", fg=self.C_ERR)
                    except Exception:
                        pass
                img_lbl.after(0, _fail)

        def render_data(data, cdate=None, key_pop=False):
            """渲染一份数据（缓存或实时的都行）；key_pop=True 时刷出钥匙会额外弹窗"""

            try:
                self._shop_imgs.clear()      # ★ 释放上一批图片对象
            except Exception:
                self._shop_imgs = []
            clear()
            trades = data.get("trades") or []
            tag = ("  · 缓存 %s" % cdate) if cdate else ""
            status.configure(text="今天已刷新：%s    共 %d 件%s" % (data.get("has_refreshed"), len(trades), tag))
            # ★★ 2026-12-29 新增：今天商店刷出钥匙 → 横幅 + 弹窗提醒（同一账号同一天同一批只弹一次）
            try:
                _keys = _shop_key_items(trades)
                if _keys:
                    _knames = "、".join("%s ×%s" % (k["name"], k["num"]) for k in _keys)
                    _banner = tk.Frame(inner, bg=self.C_ACCENT_SOFT, highlightbackground=self.C_ACCENT,
                                       highlightthickness=1)
                    _banner.grid(row=0, column=0, columnspan=3, sticky="ew", padx=4, pady=(0, 4))
                    tk.Label(_banner, text="🔑 今日商店刷出钥匙 %d 件：%s" % (len(_keys), _knames),
                             bg=self.C_ACCENT_SOFT, fg=self.C_ACCENT, anchor="w",
                             font=(aq_theme.FONT_FAMILY, 10, "bold")).pack(side="left", padx=10, pady=6)
                    self.append("🔑 商店刷出钥匙 %d 件：%s" % (len(_keys), _knames))
                    if key_pop:
                        try:
                            messagebox.showinfo(
                                "🔑 商店刷出钥匙",
                                "今日商店刷出了 %d 件钥匙：\n\n%s\n\n打开「🛒 商店商品」可看兑换所需材料。"
                                % (len(_keys), _knames), parent=win)
                        except Exception:
                            pass
                    _kgrid = 1
                else:
                    _kgrid = 0
            except Exception:
                _kgrid = 0
                _keys = []
            if not trades:
                tk.Label(inner, text="今天没有商品", bg=self.C_BG,
                         font=(aq_theme.FONT_FAMILY, 11)).pack(pady=30)
                return
            COLS = 3
            # 让 3 列等宽
            try:
                for _c in range(COLS):
                    inner.grid_columnconfigure(_c, weight=1, uniform="shopcol")
            except Exception:
                pass
            tasks = []
            for i, t in enumerate(trades, 1):
                lbl, urls, ex_tasks = add_card(i, t, row=(i - 1) // COLS + _kgrid, col=(i - 1) % COLS)
                if urls:
                    tasks.append((lbl, urls, 72))
                tasks.extend(ex_tasks)
            _on_cfg()

            # ★ 所有图片交给【一个】后台线程串行下载，主线程立刻空闲
            if tasks:
                def _download_all(todo=tasks):
                    for _lbl, _urls, _sz in todo:
                        try:
                            load_one(_lbl, _urls, _sz)
                        except Exception:
                            pass
                threading.Thread(target=_download_all, daemon=True).start()

        def refresh(force=False):
            clear()
            idx = acc.current()
            if not files or not (0 <= idx < len(files)):
                ttk.Label(inner, text="没有账号配置", background=self.C_BG).pack(pady=20)
                status.configure(text="")
                return
            path = files[idx]
            openid = _cfg_openid(path)
            cached, cdate, csaved = _shop_cache_read(openid)

            import datetime as _dt2
            _today = _dt2.date.today().isoformat()
            _refreshed = cached and cached.get("has_refreshed") in (True, 1, "true", "True")

            # ★★ 核心规则：今天【已经刷新过】-> 数据不会再变，直接吃缓存，一次请求都不发
            if (not force) and cached and cdate == _today and _refreshed:
                try:
                    render_data(cached, cdate, key_pop=True)
                except Exception:
                    status.configure(text="渲染缓存失败")
                    return
                _ts = csaved or cdate or "?"
                status.configure(text="✅ 今天 %s 刷新过 · 直接显示缓存，不重新请求" % _ts)
                return

            # 还没刷新过（或强制刷新）-> 显示缓存垫底，然后去请求
            if cached:
                try:
                    render_data(cached, cdate)
                except Exception:
                    pass
                status.configure(text="正在检查…（上方是 %s 的缓存）" % (csaved or cdate or "上次"))
            else:
                status.configure(text="加载中…")
            win.update()

            def work():
                try:
                    env = dict(os.environ)
                    env["PYTHONIOENCODING"] = "utf-8"
                    out = subprocess.run([PY, os.path.join(TOOLS, "aq_shop_view.py"), path, "--json"],
                                         capture_output=True, text=True, encoding="utf-8",
                                         errors="replace", creationflags=NO_WINDOW, env=env, timeout=90)
                    raw = (out.stdout or "").strip().splitlines()
                    data = None
                    for line in reversed(raw):
                        line = line.strip()
                        if line.startswith("{"):
                            data = json.loads(line)
                            break
                    if not data:
                        raise RuntimeError((out.stderr or out.stdout or "无输出")[:400])

                    # ★ 写缓存（按日期）
                    try:
                        import datetime as _dt
                        _shop_cache_write(openid, data, _dt.date.today().isoformat())
                    except Exception:
                        pass

                    def render():
                        _refreshed_now = data.get("has_refreshed") in (True, 1, "true", "True")
                        render_data(data, None, key_pop=_refreshed_now)
                    win.after(0, render)
                except Exception as e:
                    _e = e  # except 块退出时 e 会被解绑，延迟回调必须用副本，否则 NameError
                    def err():
                        if not cached:
                            clear()
                            ttk.Label(inner, text="出错：%r" % (_e,), background=self.C_BG,
                                      foreground=self.C_ERR, font=(aq_theme.FONT_FAMILY, 10)).pack(pady=30, anchor="w")
                            status.configure(text="加载失败")
                        else:
                            status.configure(text="刷新失败（上方是 %s 缓存）" % (csaved or cdate or "上次"))
                    win.after(0, err)

            threading.Thread(target=work, daemon=True).start()

        ttk.Button(bar, text="强制刷新", command=lambda: refresh(True)).pack(side="left", padx=6)
        ttk.Button(bar, text="🔄 手动刷新商店",
                   command=lambda: self.manual_refresh_shop(path=files[acc.current()] if files else None,
                                                            on_done=lambda: refresh(True))).pack(side="left", padx=6)
        # ★ 剩余次数就显示在按钮旁边（先读本地，再后台核对云端）
        shop_remain_lbl = tk.Label(bar, text="剩余 ? 次", fg=self.C_MUTED,
                                   font=(aq_theme.FONT_FAMILY, 9, "bold"))
        shop_remain_lbl.pack(side="left", padx=(2, 6))

        def _update_remain(path_now):
            """先显示本地记忆，再后台核对云端并刷新标签"""
            def _worker():
                local = self._shop_local_state(path_now)
                # ① 本地秒显
                if local:
                    r0 = local.get("remain")
                    nx0 = (local.get("next_allowed") or "")[5:16]
                    if r0 is not None:
                        txt0 = "剩余 %s 次" % r0
                        if nx0:
                            txt0 += " · 下次 %s" % nx0
                        self.root.after(0, lambda t=txt0: shop_remain_lbl.configure(
                            text=t, fg=(self.C_OK if int(r0) > 0 else self.C_ERR)))
                # ② 云端核对
                info = self._shop_cloud_check(path_now)
                if info and info.get("ok"):
                    r = int(info.get("remain_before") or 0)
                    cd = int(info.get("cooldown_left") or 0)
                    nx = (self._shop_local_state(path_now) or {}).get("next_allowed") or ""
                    if cd > 0:
                        txt = "剩余 %d 次 · 冷却中 %d分" % (r, cd // 60)
                        col = self.C_WARN
                    elif r > 0:
                        txt = "剩余 %d 次 · 现在可刷" % r
                        col = self.C_OK
                    else:
                        txt = "今天已刷完"
                        col = self.C_ERR
                    if nx and cd <= 0:
                        txt += " · 下次 %s" % nx[5:16]
                    self.root.after(0, lambda t=txt, c=col: shop_remain_lbl.configure(text=t, fg=c))
                elif not local:
                    self.root.after(0, lambda: shop_remain_lbl.configure(
                        text="剩余 ? 次（点一下刷新查询）", fg=self.C_DIM))

            threading.Thread(target=_worker, daemon=True).start()

        # 切账号 / 打开窗口 / 刷新完都刷新标签
        _orig_refresh = refresh

        def refresh(force=False):  # noqa: F811
            _orig_refresh(force)
            try:
                if files:
                    _update_remain(files[acc.current()])
            except Exception:
                pass
        acc.bind("<<ComboboxSelected>>", lambda e: refresh(False))
        win.after(80, lambda: refresh(False))

    # ---------- 系统代理开关（抓包前必须先开，否则重建的连接还是直连） ----------
    def _set_proxy(self, on=True, server="127.0.0.1:8080"):
        """改注册表 + 通知系统刷新。返回 (ok, msg)"""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                                 0, winreg.KEY_SET_VALUE | winreg.KEY_READ)
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1 if on else 0)
            if on:
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, server)
                winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ,
                                  "localhost;127.*;10.*;172.16.*;172.17.*;172.18.*;172.19.*;"
                                  "172.20.*;172.21.*;172.22.*;172.23.*;172.24.*;172.25.*;"
                                  "172.26.*;172.27.*;172.28.*;172.29.*;172.30.*;172.31.*;"
                                  "192.168.*;<local>")
            winreg.CloseKey(key)
            # 通知系统设置已变（INTERNET_OPTION_SETTINGS_CHANGED=39 / REFRESH=37）
            try:
                import ctypes
                wininet = ctypes.WinDLL("wininet.dll")
                wininet.InternetSetOptionW(0, 39, 0, 0)
                wininet.InternetSetOptionW(0, 37, 0, 0)
            except Exception:
                pass
            return True, ("已开启代理 %s" % server) if on else "已关闭代理"
        except Exception as e:
            return False, "改代理失败 %r" % (e,)

    # ---------- 断开 QQ/微信 的既有连接（逼它们重建 -> 走代理） ----------
    def _kill_conns(self, log=None):
        """返回 (ok, msg)。需要管理员权限时自动弹 UAC。"""
        import ctypes
        tool = os.path.join(TOOLS, "aq_kill_conn.py")
        if not os.path.exists(tool):
            return False, "找不到 aq_kill_conn.py"
        try:
            is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            is_admin = False

        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"

        if is_admin:
            # 已是管理员，直接跑
            try:
                out = subprocess.run([PY, tool, "--json"], capture_output=True, text=True,
                                     encoding="utf-8", errors="replace",
                                     creationflags=NO_WINDOW, env=env, timeout=60)
                for line in reversed((out.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        j = json.loads(line)
                        return True, "断开 %s 条（失败 %s）" % (j.get("killed"), j.get("failed"))
                return False, (out.stderr or out.stdout or "无输出")[:200]
            except Exception as e:
                return False, "执行异常 %r" % (e,)

        # 非管理员：弹 UAC 提权执行（用户点「是」）
        outfile = os.path.join(BASE_DIR, "tools", "_kill_result.txt")
        try:
            if os.path.exists(outfile):
                os.remove(outfile)
        except Exception:
            pass
        cmdline = '/c "%s" "%s" --json > "%s" 2>&1' % (PY, tool, outfile)
        ps = ('Start-Process -FilePath "cmd.exe" -ArgumentList \'%s\' '
              '-Verb RunAs -Wait -WindowStyle Hidden') % (cmdline,)
        try:
            subprocess.run([PS_EXE, "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", creationflags=NO_WINDOW, env=env, timeout=120)
        except Exception as e:
            return False, "提权执行失败 %r" % (e,)
        time.sleep(0.6)
        try:
            if os.path.exists(outfile):
                txt = open(outfile, encoding="utf-8", errors="replace").read().strip()
                os.remove(outfile)
                for line in reversed(txt.splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        j = json.loads(line)
                        return True, "断开 %s 条（失败 %s）" % (j.get("killed"), j.get("failed"))
                return False, txt[:200]
        except Exception:
            pass
        return False, "没拿到结果（UAC 可能被取消）"

    # ---------- 手动粘贴 Cookie（抓包失败时的终极兜底） ----------
    def paste_cookie(self):
        """弹窗让用户粘贴 Cookie 文本，解析验证后存成账号。"""
        dlg = tk.Toplevel(self.root)
        dlg.title("粘贴 Cookie")
        self._place_child(dlg, 820, 560)
        dlg.configure(bg=self.C_BG)

        tk.Label(dlg, text="① 把微信/QQ 小程序里的 Cookie 整条粘贴到下面",
                 font=(aq_theme.FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x", padx=12, pady=(12, 2))
        tk.Label(dlg, text="格式必须包含：openid=... acctype=qc appid=102093957 access_token=...",
                 fg=self.C_MUTED, font=(aq_theme.FONT_FAMILY, 9), anchor="w").pack(fill="x", padx=12)

        txt = tk.Text(dlg, height=5, font=("Consolas", 9), wrap="char",
                      bg=self.C_CARD, fg=self.C_TEXT, relief="flat",
                      insertbackground=self.C_TEXT,
                      highlightthickness=1,
                      highlightbackground=self.C_BORDER)
        txt.pack(fill="x", padx=12, pady=8)

        hint = tk.Label(dlg, text="", fg=self.C_ERR, font=(aq_theme.FONT_FAMILY, 9),
                        anchor="w", justify="left", wraplength=780)
        hint.pack(fill="x", padx=12)

        tk.Label(dlg, text="② 怎么拿到 Cookie？（推荐用 mitmweb 网页界面）",
                 font=(aq_theme.FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        howto = (
            "方法1（推荐）：程序目录下跑  mitmdump --listen-port 8080 -w tools\\capture.jsonl  ，"
            "系统代理指 127.0.0.1:8080，然后在小程序里点几下，"
            "用 Fiddler / Charles / mitmproxy 的界面看 comm.ams.game.qq.com 的请求，"
            "复制它的 Cookie 请求头。\n"
            "方法2：如果你有别人给的 Cookie（包含 openid + access_token），直接粘贴。\n"
            "方法3：本程序「🔑 登录账号」抓到的临时文件也会自动出现在下面（如果有）。"
        )
        tk.Label(dlg, text=howto, fg=self.C_TEXT, font=(aq_theme.FONT_FAMILY, 9),
                 anchor="w", justify="left", wraplength=780).pack(fill="x", padx=12)

        # 自动把最近一次的临时抓包 cookie 填进来（省得用户找不到）
        try:
            import glob as _g4
            tmps = _g4.glob(os.path.join(CONFIG_DIR, "aq_cookie__tmp_*.json"))
            if tmps:
                tmps.sort(key=os.path.getmtime, reverse=True)
                d = json.load(open(tmps[0], encoding="utf-8"))
                if d.get("cookie"):
                    txt.insert("1.0", d["cookie"])
                    hint.configure(text="已自动填入最近一次抓到的 Cookie（来自 %s），确认无误可直接保存"
                                        % os.path.basename(tmps[0]), fg=self.C_OK)
        except Exception:
            pass

        btns = tk.Frame(dlg, bg=self.C_BG)
        btns.pack(fill="x", padx=12, pady=10, side="bottom")

        def _save():
            raw = txt.get("1.0", "end").strip()
            if not raw:
                hint.configure(text="请先粘贴 Cookie", fg=self.C_ERR)
                return
            # 统一成 OpenID / Acctype / Appid / AccessToken 四项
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
                hint.configure(text="缺少字段：%s\n（粘贴的内容里必须同时有这四项）" % "、".join(miss), fg=self.C_ERR)
                return
            cookie = "; ".join("%s=%s" % (k, parts[k]) for k in need)
            oid = parts["openid"]
            name = "账号_" + oid[:8]
            path = os.path.join(CONFIG_DIR, "aq_cookie_%s.json" % name)

            # 先验证：拿它查一次商店
            hint.configure(text="正在验证 Cookie…", fg=self.C_MUTED)
            dlg.update()

            def _verify():
                try:
                    env = dict(os.environ)
                    env["PYTHONIOENCODING"] = "utf-8"
                    tmpj = os.path.join(CONFIG_DIR, "_verify_%s.json" % name)
                    json.dump({"cookie": cookie, "account": name}, open(tmpj, "w", encoding="utf-8"),
                              ensure_ascii=False)
                    try:
                        out = subprocess.run(
                            [PY, os.path.join(TOOLS, "aq_shop_view.py"), tmpj, "--json"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", creationflags=NO_WINDOW, env=env, timeout=90)
                    finally:
                        try:
                            os.remove(tmpj)
                        except Exception:
                            pass
                    ok = False
                    msg = ""
                    for line in reversed((out.stdout or "").strip().splitlines()):
                        line = line.strip()
                        if line.startswith("{"):
                            j = json.loads(line)
                            ok = bool(j.get("ok"))
                            msg = j.get("msg") or ""
                            break
                    if not ok:
                        self.root.after(0, lambda: hint.configure(
                            text="❌ 这个 Cookie 无效或已过期：%s" % (msg or (out.stderr or "")[:150]),
                            fg=self.C_ERR))
                        return
                    # 验证通过 -> 写入配置（保留已有 alias/nick）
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
                    json.dump(cfg, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                    self.root.after(0, lambda: hint.configure(
                        text="✅ 验证通过，已保存为 %s（openid %s…）" % (name, oid[:8]), fg=self.C_OK))
                    self.append("✅ 手动粘贴 Cookie 成功：%s" % os.path.basename(path))
                    self.root.after(0, self.load_accounts)
                except Exception as e:
                    _e = e  # 同上：after 是延迟执行，直接用 e 会 NameError
                    self.root.after(0, lambda: hint.configure(text="❌ 验证异常：%r" % (_e,), fg=self.C_ERR))

            threading.Thread(target=_verify, daemon=True).start()

        def _from_capture():
            """从 capture.jsonl 里扫最后一次 AMS 的 cookie 填进来"""
            cap = os.path.join(TOOLS, "capture.jsonl")
            best = None
            try:
                for line in open(cap, encoding="utf-8", errors="replace"):
                    line = line.strip()
                    if not line or "ams.game.qq.com" not in line:
                        continue
                    r = json.loads(line)
                    h = r.get("req_headers") or {}
                    ck = None
                    for k, v in h.items():
                        if k.lower() == "cookie":
                            ck = v
                            break
                    if ck and "openid=" in ck:
                        best = (r.get("t") or "", ck)
                if best:
                    txt.delete("1.0", "end")
                    txt.insert("1.0", best[1])
                    hint.configure(text="已从抓包记录填入（时间 %s）" % best[0], fg=self.C_OK)
                else:
                    hint.configure(text="抓包记录里没有能找到 Cookie 的 AMS 请求", fg=self.C_ERR)
            except Exception as e:
                hint.configure(text="读抓包记录失败：%r" % (e,), fg=self.C_ERR)

        ttk.Button(btns, text="📥 从抓包记录提取", command=_from_capture).pack(side="left", padx=4)
        ttk.Button(btns, text="✅ 验证并保存", command=_save).pack(side="right", padx=4)
        ttk.Button(btns, text="取消", command=dlg.destroy).pack(side="right", padx=4)

    # ---------- 商店刷新状态：本地记忆 + 云端核对 ----------
    def _shop_local_state(self, path):
        """读 config 里的 shop_refresh（本地记忆，秒开不用网络）"""
        try:
            d = json.load(open(path, encoding="utf-8"))
            st = d.get("shop_refresh")
            return st if isinstance(st, dict) else None
        except Exception:
            return None

    def _shop_cloud_check(self, path):
        """调 aq_refresh_all.py --dry-run 拿云端真实状态。返回 dict 或 None"""
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            out = subprocess.run(
                [PY, os.path.join(TOOLS, "aq_refresh_all.py"), path, "--dry-run"],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", creationflags=NO_WINDOW, env=env, timeout=90)
            for line in reversed((out.stdout or "").strip().splitlines()):
                line = line.strip()
                if line.startswith("{"):
                    return json.loads(line)
        except Exception:
            pass
        return None

    def _shop_state_text(self, st, cloud=None):
        """把状态渲染成一句人话"""
        if not st and not cloud:
            return "还没查过"
        src = cloud or {}
        remain = src.get("remain_before", (st or {}).get("remain"))
        cd = src.get("cooldown_left")
        nx = (st or {}).get("next_allowed") or ""
        parts = []
        if remain is not None:
            parts.append("剩余 %s 次" % remain)
        if cd is not None:
            if cd > 0:
                parts.append("冷却中 %d 分 %d 秒" % (cd // 60, cd % 60))
            else:
                parts.append("现在可刷")
        if nx:
            parts.append("下次 %s" % nx[5:16])
        return " · ".join(parts) if parts else "状态未知"

    # ---------- 手动刷新商店（用完剩余次数） ----------
    def manual_refresh_shop(self, path=None, on_done=None):
        """先查还剩几次，弹窗问用户，再循环刷完。path=None 用第一个账号。"""
        if self.busy:
            return
        if path is None:
            files = self._account_files()
            if not files:
                messagebox.showwarning("提示", "还没有账号。请先点「登录账号」。")
                return
            path = files[0]
        self.set_busy(True, "正在查剩余刷新次数...")
        self.append("")
        self.append("=== 手动刷新商店 ===")

        def done_cb():
            # 刷完通知商店窗口刷新
            if on_done:
                try:
                    self.root.after(0, on_done)
                except Exception:
                    pass

        def worker():
            try:
                # 1) 先读本地记忆（秒开）
                local = self._shop_local_state(path)
                if local:
                    self.append("      💾 本地记忆：剩余 %s 次·下次 %s" % (
                        local.get("remain"), (local.get("next_allowed") or "")[5:16]))
                else:
                    self.append("      💾 本地还没有记忆，直接问云端")

                # 2) 云端核对（以云端为准）
                self.append("      🌐 正在向服务器核对...")
                info = self._shop_cloud_check(path)
                if not info or not info.get("ok"):
                    msg = (info or {}).get("msg") or "查询失败"
                    self.append("      ❌ 云端核对失败：%s" % str(msg)[:120])
                    self.root.after(0, lambda m=msg: messagebox.showwarning(
                        "查询失败", "拿不到商店状态：%s" % str(m)[:300]))
                    return

                remain = int(info.get("remain_before") or 0)
                cd = int(info.get("cooldown_left") or 0)
                can = bool(info.get("can_refresh"))

                # 3) 对比本地 vs 云端
                if local is not None:
                    lr = local.get("remain")
                    if lr is not None and int(lr) != remain:
                        self.append("      ⚠ 不一致：本地说 %s 次，云端说 %s 次→以云端为准" % (lr, remain))
                    else:
                        self.append("      ✅ 本地与云端一致（剩余 %d 次）" % remain)

                if remain <= 0:
                    self.append("      今天已经刷完了")
                    self.root.after(0, lambda: messagebox.showinfo(
                        "今天刷完了", "这个账号今天的商店次数已用完。\n明天再来。"))
                    return

                if cd > 0:
                    nx = (local or {}).get("next_allowed") or ""
                    self.append("      ⏳ 冷却中：还需 %d 分 %d 秒" % (cd // 60, cd % 60))
                    self.root.after(0, lambda c=cd, n=nx: messagebox.showinfo(
                        "还在冷却中",
                        "上次刷新还不到 1 小时。\n\n还需等 %d 分 %d 秒%s" % (
                            c // 60, c % 60, ("\n到 %s 可再刷" % n) if n else "")))
                    return

                # 4) 可以刷 → 弹窗确认（只刷 1 次）
                ask = {"v": False}
                ev = threading.Event()

                def _ask():
                    try:
                        ask["v"] = messagebox.askyesno(
                            "刷新商店",
                            "今天剩余 %d 次可刷。\n\n"
                            "✅ 现在可以刷（冷却已过）\n"
                            "⏱ 刷完需再等 1 小时才能刷下一次\n\n"
                            "现在刷 1 次吗？" % remain)
                    except Exception:
                        ask["v"] = False
                    finally:
                        ev.set()

                self.root.after(0, _ask)
                ev.wait(180)
                if ask["v"] is not True:
                    self.append("      ⏭ 已取消")
                    return

                # 5) 真刷 1 次
                self.append("      正在刷新（1 次）...")
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                out2 = subprocess.run(
                    [PY, os.path.join(TOOLS, "aq_refresh_all.py"), path],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=NO_WINDOW, env=env, timeout=180)
                r2 = None
                for line in reversed((out2.stdout or "").strip().splitlines()):
                    line = line.strip()
                    if line.startswith("{"):
                        r2 = json.loads(line)
                        break

                if not r2 or not r2.get("ok"):
                    msg = (r2 or {}).get("msg") or (out2.stderr or "")[:150] or "刷新失败"
                    self.append("      ❌ %s" % msg)
                    self.root.after(0, lambda m=msg: messagebox.showwarning("刷新失败", str(m)[:300]))
                    return

                after = r2.get("remain_after")
                nxt = r2.get("next_allowed") or ""
                self.append("      ✅ 刷新成功！剩余 %s 次" % after)
                if nxt:
                    self.append("      ⏱ 下次可刷：%s" % nxt)

                # 6) 清缓存 + 刷新商店窗口
                try:
                    for cf in glob.glob(os.path.join(BASE_DIR, "assets", "shop_cache", "*.json")):
                        try:
                            os.remove(cf)
                        except Exception:
                            pass
                except Exception:
                    pass

                tip = "✅ 刷新成功！\n\n剩余 %s 次" % after
                if nxt:
                    tip += "\n下次可刷：%s\n（每次刷完需等 1 小时）" % nxt
                self.root.after(0, lambda t=tip: messagebox.showinfo("刷新完成", t))
                done_cb()
            except Exception as e:
                self.append("      ❌ 异常：%r" % (e,))
            finally:
                self.root.after(0, lambda: self.set_busy(False))

        threading.Thread(target=worker, daemon=True).start()


    def show_rewards(self):
        # ★ 单例：重复点不新建窗口、不重复加载；已开着就抬到前面
        if self._reuse_child("rewards"):
            return
        win = tk.Toplevel(self.root)
        self._reg_child("rewards", win)
        win.title("🏆 签到 / 活跃度 奖励")
        self._place_child(win, 900, 680)
        win.configure(bg=self.C_PANEL_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                win.iconbitmap(default=ico)
        except Exception:
            pass

        # ---------- 顶栏 ----------
        bar = tk.Frame(win, bg=self.C_PANEL_CARD)
        bar.pack(fill="x")
        tk.Label(bar, text="账号：", bg=self.C_PANEL_CARD, fg=self.C_PANEL_TEXT,
                 font=(aq_theme.FONT_FAMILY, 9)).pack(side="left", padx=(12, 0))
        files = self._account_files()
        names = [os.path.basename(f) for f in files] or ["（无账号）"]
        acc = ttk.Combobox(bar, values=names, state="readonly", width=26)
        acc.pack(side="left", pady=7)
        if names:
            acc.current(0)
        status = tk.StringVar(value="")
        tk.Label(bar, textvariable=status, bg=self.C_PANEL_CARD, fg=self.C_PANEL_MUTED,
                 font=(aq_theme.FONT_FAMILY, 9)).pack(side="left", padx=10)
        ttk.Button(bar, text="刷新", command=lambda: refresh()).pack(side="left", padx=6)

        # ---------- 主体：可滚动画布 ----------
        body = tk.Frame(win, bg=self.C_PANEL_BG)
        body.pack(fill="both", expand=True)
        cv = tk.Canvas(body, bg=self.C_PANEL_BG, highlightthickness=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)

        self._reward_imgs = {}
        COL_W, GAP, CARD_H = 200, 10, 168

        def icon_img(fn, size=84):
            """礼包图：assets\\rewards 里是 168px（正好 subsample(2) 到 84）"""
            key = (fn, size)
            if key in self._reward_imgs:
                return self._reward_imgs[key]
            for p in (_resource_path(os.path.join("rewards", fn)),
                      os.path.join(BASE_DIR, "assets", "rewards", fn)):
                if os.path.exists(p):
                    try:
                        im = tk.PhotoImage(file=p)
                        k = max(1, int(round(im.width() / float(size))))
                        if k > 1:
                            im = im.subsample(k, k)
                        self._reward_imgs[key] = im
                        return im
                    except Exception:
                        pass
            return None

        def rrect(x1, y1, x2, y2, r, fill, outline):
            pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
                   x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
                   x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
            cv.create_polygon(pts, smooth=True, splinesteps=10,
                              fill=fill, outline=outline, width=1)

        def card(x, y, item, kind):
            st = item.get("state")
            if st == "got":
                edge, badge, btext = self.C_OK, aq_theme.darken(self.C_OK, 0.45), "✅ 已领"
            elif st == "today":
                edge, badge, btext = self.C_WARN, aq_theme.darken(self.C_WARN, 0.55), "👉 今天"
            elif st == "can":
                edge, badge, btext = self.C_WARN, aq_theme.darken(self.C_WARN, 0.55), "🎁 可领"
            else:
                edge, badge, btext = self.C_PANEL_BORDER, aq_theme.darken(self.C_PANEL_BG, 0.35), "未领取"
            rrect(x, y, x + COL_W, y + CARD_H, 10, self.C_PANEL_CARD, edge)
            # 标题行：第N天 / 活跃度门槛
            head = ("第 %d 天" % item["day"]) if kind == "sign" else ("活跃度 %d" % item["th"])
            cv.create_text(x + 10, y + 12, text=head, anchor="nw",
                           fill=self.C_PANEL_MUTED, font=(aq_theme.FONT_FAMILY, 8))
            rrect(x + COL_W - 62, y + 8, x + COL_W - 8, y + 26, 6, badge, edge)
            cv.create_text(x + COL_W - 35, y + 17, text=btext,
                           fill=self.C_PANEL_TEXT, font=(aq_theme.FONT_FAMILY, 8))
            # 礼包图
            im = icon_img(item.get("icon") or "")
            if im is not None:
                cv.create_image(x + COL_W // 2, y + 64, image=im)
            else:
                cv.create_text(x + COL_W // 2, y + 64, text="（无图）",
                               fill=self.C_PANEL_MUTED, font=(aq_theme.FONT_FAMILY, 8))
            # 名称（Tk 自动折行，这里不是性能敏感路径）
            cv.create_text(x + COL_W // 2, y + 108, text=item.get("name") or "",
                           width=COL_W - 18, justify="center", anchor="n",
                           fill=self.C_PANEL_TEXT, font=(aq_theme.FONT_FAMILY, 9))
            if kind == "week" and st == "need":
                cv.create_text(x + COL_W // 2, y + CARD_H - 16,
                               text="还差 %d" % item.get("need", 0),
                               fill=self.C_PANEL_MUTED, font=(aq_theme.FONT_FAMILY, 8))

        def section(y, text, tint):
            cv.create_text(20, y, text=text, anchor="nw", fill=tint,
                           font=(aq_theme.FONT_FAMILY, 10, "bold"))
            return y + 28

        def done(data):
            cv.delete("all")
            if not data or data.get("error"):
                status.set("")
                cv.create_text(24, 24, text=(data or {}).get("error") or "没有数据",
                               anchor="nw", fill=self.C_ERR,
                               font=(aq_theme.FONT_FAMILY, 10))
                return
            days, today = data.get("signinDays", 0), data.get("isSigninToday", 0)
            score = data.get("activeScore", 0)
            status.set("已签 %d 天 · 活跃度 %d" % (days, score))

            vw = max(cv.winfo_width(), 400)
            cols = max(3, (vw - 40) // (COL_W + GAP))
            x0 = max(20, (vw - (cols * COL_W + (cols - 1) * GAP)) // 2)
            y = 16
            y = section(y, "【签到奖励】已签 %d 天%s" % (days, "（今天已签）" if today else "（今天未签）"),
                        self.C_ACCENT)
            for i, it in enumerate(data.get("sign") or []):
                r, c = divmod(i, cols)
                card(x0 + c * (COL_W + GAP), y + r * (CARD_H + GAP), it, "sign")
            rows = (len(data.get("sign") or []) + cols - 1) // cols
            y += rows * (CARD_H + GAP) + 14
            y = section(y, "【活跃度奖励】当前活跃度 %d" % score, self.C_INFO)
            for i, it in enumerate(data.get("week") or []):
                r, c = divmod(i, cols)
                card(x0 + c * (COL_W + GAP), y + r * (CARD_H + GAP), it, "week")
            rows = (len(data.get("week") or []) + cols - 1) // cols
            y += rows * (CARD_H + GAP) + 18
            cv.configure(scrollregion=(0, 0, max(vw, 400), y))

        def refresh(*_):
            sel = acc.get()
            if not sel or sel == "（无账号）":
                done({"error": "没有账号配置"})
                return
            path = os.path.join(CONFIG_DIR, sel)
            status.set("查询中…")
            box = {}

            def work():
                try:
                    env = dict(os.environ)
                    env["PYTHONIOENCODING"] = "utf-8"
                    out = subprocess.run(
                        [PY, os.path.join(TOOLS, "aq_rewards_info.py"), path, "--json"],
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", creationflags=NO_WINDOW, env=env, timeout=60)
                    raw = (out.stdout or "").strip().splitlines()
                    raw = raw[-1] if raw else "{}"
                    box["data"] = json.loads(raw)
                except Exception as e:
                    box["data"] = {"error": "查询失败：%r" % (e,)}

            threading.Thread(target=work, daemon=True).start()

            # ★ 不能在工作线程里直接碰 Tk（after/configure 都不是线程安全的，
            #   跨线程调用会被 Tcl 静默丢掉，表现就是界面一直卡在「查询中…」）。
            #   这里由主线程定时轮询结果容器。
            def poll():
                if "data" in box:
                    try:
                        done(box.pop("data"))
                    except Exception as e:
                        status.set("渲染失败：%r" % (e,))
                    return
                try:
                    win.after(120, poll)
                except Exception:
                    pass

            win.after(120, poll)

        def on_wheel(e):
            cv.yview_scroll(int(-e.delta / 120), "units")

        acc.bind("<<ComboboxSelected>>", refresh)
        cv.bind("<MouseWheel>", on_wheel)
        win.after(60, refresh)

    # ---------- ⚙ 设置 ----------
    def show_settings(self):
        """所有开关集中在这里（2026-12-05）。

        「启动做什么 / 全自动跑哪几步 / 跑完提不提醒 / 制造台滚轮多快 /
        界面用哪套皮肤」都收进这里，改完点保存即时生效，不用重启。
        """
        if self._reuse_child("settings"):
            return
        top = tk.Toplevel(self.root)
        top.title("⚙ 设置")
        # 卡片多了之后按屏幕高度收着点，别把底部按钮顶出屏幕
        _h = min(1030, max(700, top.winfo_screenheight() - 90))
        self._place_child(top, 830, _h)
        self._reg_child("settings", top)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        # 顶部说明
        headf = tk.Frame(top, bg=self.C_HEAD_BG)
        headf.pack(fill="x")
        tk.Label(headf, text="⚙ 设置", bg=self.C_HEAD_BG, fg=self.C_HEAD_TXT,
                 font=(aq_theme.FONT_FAMILY, 12, "bold")).pack(side="left",
                                                               padx=16, pady=12)
        tk.Label(headf, text="改完点「保存」，立即生效，不用重启",
                 bg=self.C_HEAD_BG, fg=self.C_HEAD_SUB,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Frame(top, bg=self.C_HEAD_LINE, height=2).pack(fill="x")

        # ★ 顺序很重要：底部按钮条必须比 body 先 pack（side="bottom"）。
        #   body 是 expand 的，先 pack 会把剩余高度全吃掉，后 pack 的 bottom 条
        #   被挤成 0 高、整排「保存 / 取消」直接消失（2026-12-06 实际踩过）。
        bar = tk.Frame(top, bg=self.C_BG)
        bar.pack(fill="x", side="bottom", padx=14, pady=(0, 12))
        # 卡片区放进可滚动画布：7 张卡在 1080p 屏塞不下，窗口矮了也能滚到底
        _wrap = tk.Frame(top, bg=self.C_BG)
        _wrap.pack(fill="both", expand=True)
        _cv = tk.Canvas(_wrap, bg=self.C_BG, highlightthickness=0, bd=0)
        _sb = ttk.Scrollbar(_wrap, orient="vertical", command=_cv.yview)
        _cv.configure(yscrollcommand=_sb.set)
        _sb.pack(side="right", fill="y")
        _cv.pack(side="left", fill="both", expand=True)
        body = tk.Frame(_cv, bg=self.C_BG)
        _bwid = _cv.create_window((0, 0), window=body, anchor="nw")

        def _on_body_cfg(_e=None):
            try:
                _cv.configure(scrollregion=_cv.bbox("all"))
                _cv.itemconfigure(_bwid, width=max(_cv.winfo_width(), 200))
            except Exception:
                pass

        body.bind("<Configure>", _on_body_cfg)
        _cv.bind("<Configure>", _on_body_cfg)

        def _wheel(e):
            try:
                _cv.yview_scroll(int(-e.delta / 120), "units")
            except Exception:
                pass

        def _bind_wheel(w):
            try:
                w.bind("<MouseWheel>", _wheel, add="+")
            except Exception:
                pass
            for _ch in w.winfo_children():
                _bind_wheel(_ch)

        tk.Frame(body, bg=self.C_BG, height=10).pack()

        def card(title, hint=""):
            outer = tk.Frame(body, bg=self.C_SHADOW)
            outer.pack(fill="x", pady=(0, 10), padx=14)
            box = tk.Frame(outer, bg=self.C_CARD, highlightbackground=self.C_BORDER,
                           highlightthickness=1)
            box.pack(fill="both", expand=True, padx=(0, 2), pady=(0, 3))
            hd = tk.Frame(box, bg=self.C_CARD)
            hd.pack(fill="x", padx=14, pady=(10, 2))
            tk.Frame(hd, bg=self.C_ACCENT, width=3, height=15).pack(side="left",
                                                                   padx=(0, 7))
            tk.Label(hd, text=title, bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                     font=aq_theme.FONT_H2).pack(side="left")
            if hint:
                tk.Label(hd, text=hint, bg=self.C_CARD, fg=self.C_MUTED,
                         font=aq_theme.FONT_SM).pack(side="left", padx=(8, 0))
            inner = tk.Frame(box, bg=self.C_CARD)
            inner.pack(fill="x", padx=14, pady=(2, 12))
            return inner

        # 开机与启动
        c1 = card("开机与启动")
        self._check(c1, "开机后自动跑一遍（后台静默，不弹窗口）",
                    self.autorun_var,
                    command=self._toggle_autorun).pack(anchor="w", pady=2)
        self._check(c1, "开机自启动本程序（只打开窗口，不跑任务）",
                    self.autostart_var,
                    command=self._toggle_autostart_only).pack(anchor="w", pady=2)
        self._check(c1, "启动时检查 Cookie，失效就提醒我",
                    self.cookie_check_var).pack(anchor="w", pady=2)
        tk.Label(c1, text="（不管这里勾没勾，真正点「一键全自动」之前都会再查一次）",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(anchor="w", pady=(0, 2))

        # 定时自动跑（2026-12-06）：Windows 计划任务，关掉程序也会跑
        c7 = card("⏰ 定时自动跑", "走 Windows 计划任务，关掉程序也会到点跑")
        mr = tk.Frame(c7, bg=self.C_CARD)
        mr.pack(anchor="w", pady=2)
        self._radio(mr, "默认节奏（12:30 / 16:30 / 20:30）",
                    self.sched_mode_var, "default").pack(side="left", padx=(0, 14))
        self._radio(mr, "自定义", self.sched_mode_var, "custom").pack(
            side="left", padx=(0, 14))
        self._radio(mr, "关闭定时跑", self.sched_mode_var, "off").pack(side="left")
        ir = tk.Frame(c7, bg=self.C_CARD)
        ir.pack(anchor="w", pady=(4, 2))
        tk.Label(ir, text="自定义：每隔", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Entry(ir, textvariable=self.sched_min_var, width=5, justify="center",
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER, highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)
        tk.Label(ir, text="分钟跑一次", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        for _txt, _m in (("30分", 30), ("1小时", 60), ("2小时", 120), ("4小时", 240)):
            self._btn(ir, _txt, lambda v=_m: self.sched_min_var.set(str(v)),
                      kind="ghost", bg=self.C_CARD, padx=6).pack(side="left", padx=2)
        wr = tk.Frame(c7, bg=self.C_CARD)
        wr.pack(anchor="w", pady=2)
        tk.Label(wr, text="只在", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Entry(wr, textvariable=self.sched_start_var, width=6, justify="center",
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER, highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)
        tk.Label(wr, text="到", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Entry(wr, textvariable=self.sched_end_var, width=6, justify="center",
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER, highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)
        tk.Label(wr, text="之间跑（结束要晚于开始；间隔 5~1440 分钟）",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(side="left", padx=(6, 0))
        pr = tk.Frame(c7, bg=self.C_CARD)
        pr.pack(anchor="w", pady=2)
        self._radio(pr, "静默跑（默认，后台无窗口，只写日志）",
                    self.sched_popup_var, False).pack(side="left", padx=(0, 14))
        self._radio(pr, "弹窗跑（到点开窗跑，点掉结果自动关窗）",
                    self.sched_popup_var, True).pack(side="left")
        try:
            _st_txt = self._sched_status_text()
        except Exception:
            _st_txt = ""
        tk.Label(c7, text="现状：%s　·　跑的内容与开机跑一致：今天没跑过→全套，"
                          "跑过→轻量（任务+活跃度）；弹窗跑时程序已开着就不会重复开窗"
                 % _st_txt,
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(anchor="w", pady=(2, 0))

        # 全自动跑哪几步
        c2 = card("「一键全自动」要跑哪些",
                  "取消勾选就跳过；只影响手动点的这次，开机静默跑仍是全套")
        row = tk.Frame(c2, bg=self.C_CARD)
        row.pack(anchor="w", pady=2)
        for lbl, _sc in TASKS:
            self._check(row, lbl, self.step_vars[lbl]).pack(side="left",
                                                            padx=(0, 18))

        # 跑完之后
        c3 = card("跑完之后")
        self._check(c3, "弹出结果提示框（关掉就只看日志）",
                    self.notify_done_var).pack(anchor="w", pady=2)

        # 制造台
        c4 = card("制造台", "滚轮一格缩放的幅度")
        zr = tk.Frame(c4, bg=self.C_CARD)
        zr.pack(anchor="w", pady=2)
        for txt, val in (("慢（0.6%/格）", 0.006), ("标准（1%/格）", 0.01),
                         ("快（1.6%/格）", 0.016)):
            self._radio(zr, txt, self.zoom_sens_var, val).pack(side="left",
                                                              padx=(0, 16))
        tk.Label(c4, text="改完下次打开制造台生效；按住 Shift 滚轮才是上下滚动",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(anchor="w", pady=(4, 0))

        # 日志清理（2026-12-06）
        c6 = card("日志清理", "只清 logs 目录里过期的日志，运行记录不动")
        self._check(c6, "自动清理过期日志", self.log_clean_var).pack(anchor="w", pady=2)
        lr = tk.Frame(c6, bg=self.C_CARD)
        lr.pack(anchor="w", pady=(4, 2))
        tk.Label(lr, text="只保留最近", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Entry(lr, textvariable=self.log_keep_var, width=5, justify="center",
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER,
                 highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)
        tk.Label(lr, text="天，每", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        tk.Entry(lr, textvariable=self.log_every_var, width=5, justify="center",
                 bg=self.C_CARD_ALT, fg=self.C_TEXT, insertbackground=self.C_TEXT,
                 relief="flat", highlightthickness=1,
                 highlightbackground=self.C_BORDER,
                 highlightcolor=self.C_ACCENT,
                 font=aq_theme.FONT_SM).pack(side="left", padx=6)
        tk.Label(lr, text="天清理一次", bg=self.C_CARD, fg=self.C_TEXT,
                 font=aq_theme.FONT_SM).pack(side="left")
        self._btn(lr, "🧹 立即清理", lambda: self._clean_logs_now(top),
                  kind="soft").pack(side="left", padx=(12, 0))
        tk.Label(c6, text="默认保留 30 天、每 30 天清一次（都可改，1~3650）；"
                          "run_history.json、cookie_status.json 永远保留",
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(anchor="w", pady=(2, 0))

        # 界面主题
        c5 = card("界面主题", "%d 套皮肤，所有窗口统一换色" % len(aq_theme.ids()))
        trow = tk.Frame(c5, bg=self.C_CARD)
        trow.pack(fill="x", pady=(2, 4))
        tk.Label(trow, text="当前", bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(side="left", padx=(0, 6))
        for key in ("head_bg", "card", "accent", "console_bg"):
            tk.Frame(trow, bg=self.T["colors"][key], width=18, height=18,
                     highlightbackground=self.C_BORDER,
                     highlightthickness=1).pack(side="left", padx=(0, 4))
        tk.Label(trow, text=self.T["name"], bg=self.C_CARD, fg=self.C_TEXT_STRONG,
                 font=aq_theme.FONT_BOLD).pack(side="left", padx=(6, 14))
        self._btn(trow, "🎨 打开主题中心", self.show_theme_center,
                  kind="primary").pack(side="left")
        tk.Label(c5, text=" / ".join(aq_theme.get(t)["name"] for t in aq_theme.ids()),
                 bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_XS).pack(anchor="w")
        # ★ 2026-12-29：启动加载画面可开可关（settings.json → splash_enabled）
        self._check(c5, "启动时显示加载画面（关掉就直接进主界面）",
                    self.splash_enabled_var).pack(anchor="w", pady=(6, 0))

        # 版本与更新（2026-12-06 晚）
        c7 = card("版本与更新", "启动时自动看有没有新版")
        urow = tk.Frame(c7, bg=self.C_CARD)
        urow.pack(fill="x", pady=(2, 4))
        tk.Label(urow, text="更新地址", bg=self.C_CARD, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(side="left", padx=(0, 6))
        tk.Entry(urow, textvariable=self.update_url_var, bg=self.C_CARD_ALT,
                 fg=self.C_TEXT, insertbackground=self.C_TEXT, relief="flat",
                 font=aq_theme.FONT_SM, width=54).pack(side="left", ipady=3)
        self._btn(urow, "立即检查", self._check_update_clicked,
                  kind="soft").pack(side="left", padx=(8, 0))
        self._check(c7, "启动时自动检查（查到新版本会提示，静默失败不打扰）",
                    self.update_auto_var).pack(anchor="w", pady=2)
        tk.Label(c7, text=self._update_status_text(), bg=self.C_CARD,
                 fg=self.C_MUTED, font=aq_theme.FONT_XS).pack(anchor="w", pady=(2, 0))

        # 底部按钮（bar 在函数开头已建好并 pack 到底部，这里只往里放控件）
        def _reset():
            self.cookie_check_var.set(True)
            self.notify_done_var.set(False)
            self.update_auto_var.set(True)
            for v in self.step_vars.values():
                v.set(True)
            self.zoom_sens_var.set(0.01)
            self.log_clean_var.set(True)
            self.log_keep_var.set("30")
            self.log_every_var.set("30")
            self.sched_mode_var.set("default")
            self.sched_min_var.set("60")
            self.sched_start_var.set("08:00")
            self.sched_end_var.set("23:00")
            self.sched_popup_var.set(False)
            self.append("ℹ 已恢复默认值（还要点「保存」才写进去）")

        def _save():
            if not any(v.get() for v in self.step_vars.values()):
                messagebox.showwarning(
                    "设置", "「一键全自动」至少要勾一个步骤，否则点了什么都不会跑。",
                    parent=top)
                return
            # 天数框是手输的，先规整回输入框（写坏的值回默认 30）
            self.log_keep_var.set(str(self._norm_days(self.log_keep_var.get(), 30)))
            self.log_every_var.set(str(self._norm_days(self.log_every_var.get(), 30)))
            # 定时跑三个手输框同样规整（间隔 5~1440；时间点 HH:MM）
            self.sched_min_var.set(str(self._norm_minutes(self.sched_min_var.get(), 60)))
            self.sched_start_var.set(self._norm_hhmm(self.sched_start_var.get(), "08:00"))
            self.sched_end_var.set(self._norm_hhmm(self.sched_end_var.get(), "23:00"))
            # 自定义模式先校验时间段，不合法就别写配置也别动任务
            if self.sched_mode_var.get() == "custom":
                _x, _err = self._sched_build_xml("custom")
                if _x is None:
                    messagebox.showwarning("定时自动跑", _err, parent=top)
                    return
            self.save_settings()
            self._toggle_autorun()          # 两个开机开关要落到注册表
            self._toggle_autostart_only()
            _ok, _msg = self._sched_apply()  # 定时跑落到 Windows 计划任务
            self.append(_msg)
            if not _ok:
                messagebox.showwarning("定时自动跑", _msg, parent=top)
                return
            _z = round(float(self.zoom_sens_var.get()), 3)
            _ztxt = {0.006: "慢", 0.01: "标准", 0.016: "快"}.get(_z, "%.3f" % _z)
            self.append("✅ 设置已保存"
                        "（步骤：%s；启动查 Cookie：%s；完成提示：%s；滚轮：%s）"
                        % (" / ".join(l for l, v in self.step_vars.items() if v.get()),
                           "开" if self.cookie_check_var.get() else "关",
                           "开" if self.notify_done_var.get() else "关",
                           _ztxt))
            top.destroy()

        self._btn(bar, "恢复默认", _reset, kind="ghost", bg=self.C_BG).pack(side="left")
        self._btn(bar, "❤ 赞助", self.show_sponsor, kind="ghost",
                  bg=self.C_BG).pack(side="left", padx=(6, 0))
        self._btn(bar, "保存", _save, kind="primary").pack(side="right")
        self._btn(bar, "取消", top.destroy, kind="soft").pack(side="right", padx=8)
        tk.Label(bar, text="配置文件：config\\settings.json", bg=self.C_BG,
                 fg=self.C_MUTED, font=aq_theme.FONT_XS).pack(side="left",
                                                             padx=(12, 0))
        # 滚轮绑到卡片区里所有控件（不用 bind_all，免得盖掉制造台的滚轮）
        try:
            _bind_wheel(body)
        except Exception:
            pass

    def _clean_logs_now(self, parent=None):
        """设置里点「立即清理」：先算出要删哪些，确认后才真删。"""
        keep = self._norm_days(self.log_keep_var.get(), 30)
        import datetime as _dt
        cutoff = _dt.date.today() - _dt.timedelta(days=keep)
        targets = []
        try:
            for name in sorted(os.listdir(LOG_DIR)):
                if name in self._LOG_KEEP_ALWAYS:
                    continue
                p = os.path.join(LOG_DIR, name)
                if not os.path.isfile(p) or not name.lower().endswith((".log", ".txt")):
                    continue
                day = self._log_file_date(name, p)
                if day is not None and day < cutoff:
                    targets.append(name)
        except Exception:
            pass
        if not targets:
            messagebox.showinfo("日志清理",
                                "没有超过 %d 天的日志，不用清理。" % keep, parent=parent)
            return
        if not messagebox.askyesno(
                "日志清理",
                "将删除 %d 个 %d 天前的日志（%s 之前）：\n\n%s\n\n"
                "删除后无法恢复，确定继续吗？"
                % (len(targets), keep, cutoff.strftime("%Y-%m-%d"),
                   "\n".join(targets[:12]) + ("\n…" if len(targets) > 12 else "")),
                parent=parent):
            return
        self.clean_old_logs(keep_days=keep, force=True)

    # ---------- 个人赞助（彩蛋：不收钱，只要一个关注） ----------
    def show_sponsor(self):
        """设置里的「个人赞助」：确认后也不收钱，只请你去 B 站点个关注。"""
        if self._reuse_child("sponsor"):
            return
        top = tk.Toplevel(self.root)
        top.title("❤ 个人赞助")
        self._place_child(top, 450, 262)
        self._reg_child("sponsor", top)
        top.configure(bg=self.C_BG)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        headf = tk.Frame(top, bg=self.C_HEAD_BG)
        headf.pack(fill="x")
        tk.Label(headf, text="❤ 个人赞助", bg=self.C_HEAD_BG, fg=self.C_HEAD_TXT,
                 font=(aq_theme.FONT_FAMILY, 12, "bold")).pack(side="left",
                                                              padx=16, pady=11)
        tk.Frame(top, bg=self.C_HEAD_LINE, height=2).pack(fill="x")

        body = tk.Frame(top, bg=self.C_BG)
        body.pack(fill="both", expand=True, padx=18, pady=14)
        self._sponsor_body = body
        self._sponsor_step(body, 1)

    def _sponsor_step(self, body, step):
        """赞助弹窗的两步：① 真的要赞助我吗？ ② 不用打钱，点个关注就行。"""
        for w in body.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass
        top = body.winfo_toplevel()
        try:
            top.geometry("450x%d" % (262 if step == 1 else 300))
        except Exception:
            pass

        if step == 1:
            tk.Label(body, text="❤", bg=self.C_BG, fg=self.C_ACCENT,
                     font=(aq_theme.FONT_FAMILY, 26)).pack(pady=(10, 0))
            tk.Label(body, text="真的要赞助我吗？", bg=self.C_BG,
                     fg=self.C_TEXT_STRONG,
                     font=(aq_theme.FONT_FAMILY, 14, "bold")).pack(pady=(10, 12))
            row = tk.Frame(body, bg=self.C_BG)
            row.pack(pady=(18, 0))
            self._btn(row, "确认", lambda: self._sponsor_step(body, 2),
                      kind="primary").pack(side="left", padx=(0, 10))
            self._btn(row, "取消", top.destroy, kind="soft").pack(side="left")
            return

        tk.Label(body, text="🙏", bg=self.C_BG, fg=self.C_ACCENT,
                 font=(aq_theme.FONT_FAMILY, 26)).pack(pady=(4, 0))
        tk.Label(body, text="说真的，不用打钱", bg=self.C_BG,
                 fg=self.C_TEXT_STRONG,
                 font=(aq_theme.FONT_FAMILY, 14, "bold")).pack(pady=(6, 4))
        tk.Label(body, text="真想支持我的话，帮我点个 B 站关注就行了。\n"
                           "不花钱，但对我来说比钱实在。",
                 bg=self.C_BG, fg=self.C_MUTED, font=aq_theme.FONT_SM,
                 justify="center").pack()
        tk.Label(body, text="B站：爱玩游戏的鱼干 · UID 3494374512004011",
                 bg=self.C_BG, fg=self.C_DIM,
                 font=aq_theme.FONT_XS).pack(pady=(8, 0))
        row = tk.Frame(body, bg=self.C_BG)
        row.pack(pady=(16, 0))
        self._btn(row, "去 B 站关注", self._sponsor_follow,
                  kind="primary").pack(side="left", padx=(0, 10))
        self._btn(row, "下次一定", top.destroy, kind="soft").pack(side="left")

    def _sponsor_follow(self):
        """打开 B 站主页并道谢（真正的"赞助"就是关注）"""
        top = getattr(self, "_child_wins", {}).get("sponsor")
        try:
            self._open_bili()
        except Exception:
            pass
        self.append("🙏 谢谢支持！B 站：爱玩游戏的鱼干（UID 3494374512004011）")
        try:
            if top is not None and top.winfo_exists():
                top.destroy()
        except Exception:
            pass

    # ---------- 打开 QQ 切号 ----------
    def show_craft_tree(self):
        """制造台科技树：tkinter 内嵌窗口，不需要浏览器

        数据来自 craft_data/recipes.json（tools\\aq_craft_data.py --update 生成）
        物品小图标来自 craft_data/icons/（展示每条研究成果涉及「消耗/产出」什么）
        """
        try:
            import aq_craft_tree
            w = aq_craft_tree.open_craft_tree(self.root, BASE_DIR, on_log=self.append,
                                              accent=self.C_ACCENT,
                                              accent_hi=self.C_ACCENT_HI)
            if w:
                self.append("已打开制造台（配方墙 + 研究成果树，物品图标已内嵌）")
        except Exception as e:
            self.append("打开制造台失败：%r" % (e,))
            try:
                messagebox.showerror("打开制造台失败", repr(e))
            except Exception:
                pass

    def show_tutorial(self, on_continue=None):
        """绑定教程：5 步图文。第 2/3 步 QQ 和 微信两张图并排，点哪张放大哪张。
        on_continue 不为空时，底部显示「我已完成 → 开始登录」按钮。"""
        # ★ 单例：重复点不新建窗口、不重复加载；已开着就抬到前面
        #   注意：带 on_continue 时是「看完教程自动登录」流程，不能复用旧窗口
        #   （旧窗口没有这个回调），所以只在纯浏览时复用。
        if on_continue is None and self._reuse_child("tutorial"):
            return
        win = tk.Toplevel(self.root)
        self._reg_child("tutorial", win)
        win.title("📖 绑定教程 · 暗区突围无限小程序")
        self._place_child(win, 820, 820)
        win.minsize(700, 640)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                win.iconbitmap(default=ico)
        except Exception:
            pass

        idx = [0]
        title_var = tk.StringVar()
        desc_var = tk.StringVar()
        page_var = tk.StringVar()

        ttk.Label(win, textvariable=title_var,
                  font=(aq_theme.FONT_FAMILY, 14, "bold"),
                  foreground=self.C_ACCENT, padding=(16, 12, 16, 4)).pack(fill="x")

        img_frame = tk.Frame(win, bg=self.C_SLOT)
        img_frame.pack(fill="both", expand=True, padx=16, pady=4)

        ttk.Label(win, textvariable=desc_var, wraplength=770, justify="left",
                  font=(aq_theme.FONT_FAMILY, 11), padding=(16, 8, 16, 2)).pack(fill="x")
        ttk.Label(win, text="💡 点图片可以用系统程序打开原图",
                  foreground=self.C_MUTED, font=(aq_theme.FONT_FAMILY, 9),
                  padding=(16, 0, 16, 4)).pack(fill="x")

        nav = ttk.Frame(win, padding=(16, 6, 16, 14))
        nav.pack(fill="x")
        prev_btn = ttk.Button(nav, text="◀ 上一步", width=12)
        prev_btn.pack(side="left")
        ttk.Button(nav, text="关闭", width=8, command=win.destroy).pack(side="right")
        # 「开始登录」始终存在（on_continue 时才有回调）
        go_btn = None
        if on_continue is not None:
            def _go_on():
                win.destroy()
                on_continue()
            go_btn = ttk.Button(nav, text="✅ 我已完成绑定 → 开始登录", width=26,
                                command=_go_on)
            go_btn.pack(side="right", padx=8)
        # 「下一步」也始终显示（方便翻到第 6 步再点开始）
        next_btn = ttk.Button(nav, text="下一步 ▶", width=12, command=lambda: go(1))
        next_btn.pack(side="right", padx=8)
        ttk.Label(nav, textvariable=page_var, font=(aq_theme.FONT_FAMILY, 10),
                  foreground=self.C_MUTED).pack(side="right", padx=10)

        def render():
            i = idx[0]
            title, desc, files = TUTORIAL_STEPS[i]
            title_var.set(title)
            desc_var.set(desc)
            page_var.set("%d / %d" % (i + 1, len(TUTORIAL_STEPS)))

            # 清空旧的图片块
            for w in img_frame.winfo_children():
                w.destroy()

            base = os.path.dirname(_resource_path("app.ico"))
            for fname, lab in files:
                col = tk.Frame(img_frame, bg=self.C_SLOT)
                col.pack(side="left", padx=6, anchor="n", expand=True)
                if lab:
                    tk.Label(col, text=lab, font=(aq_theme.FONT_FAMILY, 12, "bold"),
                             fg=self.C_ACCENT, bg=self.C_SLOT).pack(pady=(0, 2))
                p = os.path.join(base, "tutorial", fname)
                lb = tk.Label(col, bg=self.C_SLOT, cursor="hand2")
                lb.pack()
                if os.path.exists(p):
                    try:
                        photo = tk.PhotoImage(file=p)
                        lb.configure(image=photo)
                        lb.image = photo          # 防 GC
                        lb.bind("<Button-1>", lambda e, pp=p: self._show_big_image(pp))
                    except Exception as e:
                        lb.configure(text="图片加载失败 %r" % (e,), fg="red")
                else:
                    lb.configure(text="缺少 %s" % fname, fg="red")

            prev_btn.configure(state="normal" if i > 0 else "disabled")
            next_btn.configure(state="normal" if i < len(TUTORIAL_STEPS) - 1 else "disabled")
            # 走到最后一步时，「开始登录」按钮高亮提示
            if go_btn is not None:
                if i == len(TUTORIAL_STEPS) - 1:
                    go_btn.configure(text="✅ 看完了 → 开始登录（第 6 步）")
                else:
                    go_btn.configure(text="✅ 我已完成绑定 → 开始登录")

        def go(delta):
            idx[0] = max(0, min(len(TUTORIAL_STEPS) - 1, idx[0] + delta))
            render()

        prev_btn.configure(command=lambda: go(-1))
        win.bind("<Left>", lambda e: go(-1))
        win.bind("<Right>", lambda e: go(1))
        render()

    def _show_big_image(self, path):
        """点图片 -> 程序内弹大窗口，图片按屏幕 90% 放大显示（PIL 高质量缩放）"""
        if not path or not os.path.exists(path):
            self.append("图片不存在：%s" % path)
            return

        # 1) 优先用 tutorial\orig\ 里的高清原图
        orig_dir = os.path.join(os.path.dirname(path), "orig")
        cand = os.path.join(orig_dir, os.path.basename(path))
        if os.path.isdir(orig_dir) and os.path.exists(cand):
            path = cand

        top = tk.Toplevel(self.root)
        top.title("🖼 " + os.path.basename(path))
        top.configure(bg=self.C_CONSOLE_BG)
        sw, sh = top.winfo_screenwidth(), top.winfo_screenheight()
        W, H = int(sw * 0.92), int(sh * 0.88)
        self._place_child(top, W, H)
        try:
            ico = _resource_path("app.ico")
            if os.path.exists(ico):
                top.iconbitmap(default=ico)
        except Exception:
            pass

        maxw, maxh = W - 60, H - 110
        photo = None
        # 2) 有 Pillow 就高质量缩放（能放也能缩）
        try:
            from PIL import Image, ImageTk
            im = Image.open(path).convert("RGB")
            im.thumbnail((maxw, maxh), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
        except Exception:
            photo = None

        # 3) 没 Pillow 就用 tkinter 整数倍缩放兜底
        if photo is None:
            try:
                photo = tk.PhotoImage(file=path)
                # 太大 -> 整数倍缩小
                f = 1
                while photo.width() // f > maxw or photo.height() // f > maxh:
                    f += 1
                if f > 1:
                    photo = photo.subsample(f, f)
                # 太小 -> 整数倍放大
                else:
                    z = 1
                    while photo.width() * (z + 1) <= maxw and photo.height() * (z + 1) <= maxh and z < 4:
                        z += 1
                    if z > 1:
                        photo = photo.zoom(z, z)
            except Exception as e:
                self.append("图片加载失败：%r" % (e,))
                top.destroy()
                return

        lbl = tk.Label(top, image=photo, bg=self.C_CONSOLE_BG)
        lbl.image = photo      # 防 GC
        lbl.pack(expand=True, fill="both")

        bar = tk.Frame(top, bg=self.C_CONSOLE_BG)
        bar.pack(fill="x")
        tk.Label(bar, text="%s   %d×%d" % (os.path.basename(path), photo.width(),
                            photo.height()),
                 bg=self.C_CONSOLE_BG, fg=self.C_MUTED,
                 font=aq_theme.FONT_SM).pack(side="left")
        ttk.Button(bar, text="关闭", width=10, command=top.destroy).pack(side="right")
        top.bind("<Escape>", lambda e: top.destroy())

    def login_account(self):
        """点「登录账号」→ 第一步先看绑定教程，看完再开始抓包"""
        self.append("\n" + "=" * 70)
        self.append("【第 1 步】先看绑定教程：在微信/QQ 里搜索「暗区突围无限小助手」并绑定角色")
        self.append("        看完后点教程窗口里的「✅ 我已完成绑定 → 开始登录」")
        self.show_tutorial(on_continue=self._do_login_capture)

    def _do_login_capture(self):
        """教程看完后的实际抓包流程"""
        if self.busy:
            return
        self.set_busy(True, "正在登录账号（打开小程序 + 抓包）...")
        self.append("【第 2 步】开始抓包")

        def worker():
            try:
                # ★ 记录本次抓包的起始时刻（只认这之后的请求，防止用旧记录）
                cap_since = time.strftime("%H:%M:%S")
                self.append("      （只接受 %s 之后的新请求）" % cap_since)

                # ★★ 关键顺序：必须【先开系统代理】，再断开连接
                #    否则断开后它们立刻重连，那时代理还没开 → 新连接仍是直连（白干）
                pok, pmsg = self._set_proxy(True)
                self.append("      🌐 %s" % pmsg)
                if not pok:
                    self.append("      ⚠ 代理开启失败，抓包大概率无效")

                # 再断开 QQ/微信 的既有连接，逼它们下次请求时重建（重建时会读刚开的代理）
                self.append("      ⚡ 正在断开 QQ/微信 的既有连接（可能弹 UAC，请点「是」）...")
                kok, kmsg = self._kill_conns()
                if kok:
                    self.append("      ✅ %s → 它们重建连接时会走代理" % kmsg)
                else:
                    self.append("      ⚠ 断开失败：%s（不致命，继续抓包）" % kmsg)
                time.sleep(3)
                # 1) 检查小程序进程（不再找桌面快捷方式）
                self.append("[1/3] 检查小程序进程...")
                running, why = _detect_mini_program()
                if running:
                    self.append("      ✅ %s" % why)
                    self.append("      ⚠ 小程序已在运行（热启动可能抓不到 AMS 请求）")
                    self.append("      → 建议：先【完全关闭】小程序，再重新打开（冷启动才会走代理）")
                    self.append("      → 现在如果你愿意，也可以直接在小程序里点「商店」试试")
                    self.append("      → 抓包等你 30 秒...")
                    time.sleep(30)
                else:
                    self.append("      ⚠ %s" % why)
                    self.append("      ★ 请现在【打开】微信/QQ 里的「暗区突围无限小助手」并登录")
                    self.append("      ★ 打开后【点一下底部「商店」】，让它发请求")
                    self.append("      ★ 程序等你 45 秒（冷启动才会走系统代理）...")
                    time.sleep(45)
                self.append("      继续抓包")

                # 2) 抓包
                tmp_name = "_tmp_%d" % int(time.time())
                ps_cap = os.path.join(TOOLS, "aq-refresh-cookie.ps1")
                self.append("[2/3] 抓包中（约 30-60 秒）...")
                r = subprocess.run(
                    [PS_EXE, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_cap,
                     "-Account", tmp_name, "-Since", cap_since],
                    cwd=TOOLS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
                out = (r.stdout or b"").decode("utf-8", "replace")
                for line in out.strip().splitlines()[-6:]:
                    self.append("      " + line.strip())

                # 3) 自动命名
                tmp_file = os.path.join(CONFIG_DIR, "aq_cookie_%s.json" % tmp_name)
                if not os.path.exists(tmp_file):
                    self.append("")
                    self.append("❌ 抓包失败：从 %s 之后没抓到新请求" % cap_since)
                    self.append("   → 请打开小程序「暗区突围无限小助手」并登录")
                    self.append("   → 然后在小程序里【点一下底部「商店」】触发请求")
                    self.append("   → 再回来点「登录账号」重试（点完等 2~3 秒）")
                    return
                cfg = json.load(open(tmp_file, encoding="utf-8"))
                cookie = cfg.get("cookie", "")
                m = re.search(r"openid=([0-9A-Za-z]+)", cookie)
                oid = m.group(1) if m else "unknown"

                # ★ 按 openid 查重（不只看文件名，防手工改过名）
                dup_path, dup_cfg = None, None
                for f2 in [f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json")) if "_tmp_" not in os.path.basename(f)]:
                    if "_tmp_" in os.path.basename(f2):   # ★ 跳过自己的临时文件
                        continue
                    if os.path.abspath(f2) == os.path.abspath(tmp_file):
                        continue
                    try:
                        c2 = json.load(open(f2, encoding="utf-8"))
                    except Exception:
                        continue
                    m2 = re.search(r"openid=([0-9A-Za-z]+)", c2.get("cookie") or "")
                    if m2 and m2.group(1) == oid:
                        dup_path, dup_cfg = f2, c2
                        break

                if dup_path:
                    alias = (dup_cfg.get("alias") or dup_cfg.get("nick")
                             or dup_cfg.get("account") or os.path.basename(dup_path))
                    alias = self._decode_unicode_escapes(alias)
                    # ★ 先比对 Cookie 是否完全一样：一样就说明没换号，直接跳过
                    old_ck = (dup_cfg.get("cookie") or "").strip()
                    new_ck = (cookie or "").strip()
                    if old_ck and new_ck and old_ck == new_ck:
                        self.append("ℹ 这个账号已经登录过了（Cookie 一模一样），无需重复添加")
                        self.append("   账号：%s" % alias)
                        try:
                            os.remove(tmp_file)
                        except Exception:
                            pass
                        self.append("✅ 完成！直接点「一键全自动」就行")
                        return
                    self.append("⚠ 这个账号已经在列表里了：%s" % alias)
                    # 弹窗询问（必须在主线程）
                    ans = {"v": None}
                    ev = threading.Event()

                    def _ask():
                        try:
                            ans["v"] = messagebox.askyesno(
                                "账号已存在",
                                "这个账号已经在列表里了：\n\n%s\n\n要继续添加（覆盖它的 Cookie）吗？\n\n"
                                "选「是」= 用新 Cookie 覆盖\n选「否」= 不添加，保留原来的" % alias)
                        except Exception:
                            ans["v"] = False
                        finally:
                            ev.set()

                    self.root.after(0, _ask)
                    ev.wait(180)
                    if ans["v"] is not True:
                        self.append("⏭ 已跳过：不重复添加（%s 保持原样）" % alias)
                        try:
                            os.remove(tmp_file)
                        except Exception:
                            pass
                        return
                    # 覆盖：保留原备注名/昵称
                    keep_alias = dup_cfg.get("alias")
                    keep_nick = dup_cfg.get("nick")
                    dup_cfg["cookie"] = cookie
                    dup_cfg["saved_at"] = cfg.get("saved_at") or dup_cfg.get("saved_at")
                    dup_cfg["source"] = cfg.get("source") or dup_cfg.get("source")
                    if keep_alias:
                        dup_cfg["alias"] = keep_alias
                    if keep_nick:
                        dup_cfg["nick"] = keep_nick
                    json.dump(dup_cfg, open(dup_path, "w", encoding="utf-8"),
                              ensure_ascii=False, indent=2)
                    try:
                        os.remove(tmp_file)
                    except Exception:
                        pass
                    self.append("♻ 已覆盖更新：%s（openid=%s...）" % (alias, oid[:8]))
                    self._verify_saved_cookie(oid, alias)
                    self.append("✅ 完成！现在可以点「一键全自动」了")
                    return

                try:
                    if cfg.get("nick"):
                        cfg["nick"] = self._decode_unicode_escapes(cfg["nick"])
                except Exception:
                    pass
                name = "账号_" + oid[:8]
                new_file = os.path.join(CONFIG_DIR, "aq_cookie_%s.json" % name)
                cfg["account"] = name
                json.dump(cfg, open(new_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                try:
                    os.remove(tmp_file)
                except Exception:
                    pass
                self.append("[3/3] 已添加新账号：%s（openid=%s...）" % (name, oid[:8]))
                self._verify_saved_cookie(oid, name)
                self.append("✅ 完成！现在可以点「一键全自动」了")
            except subprocess.TimeoutExpired:
                self.append("❌ 超时：小程序或抓包没在 5 分钟内完成")
            except Exception as e:
                self.append("❌ 异常: %r" % (e,))
            finally:
                self.root.after(0, lambda: self.set_busy(False, "就绪"))
                self.root.after(0, self.load_accounts)

        threading.Thread(target=worker, daemon=True).start()

    def _restore_qq(self):
        if not self._qq_state:
            return
        qq, parent, rect = self._qq_state
        try:
            _user32.SetParent(qq, parent or 0)
            _user32.MoveWindow(qq, rect[0], rect[1], rect[2], rect[3], True)
            _user32.ShowWindow(qq, 9)
        except Exception:
            pass
        self._qq_state = None

    def on_exit(self):
        self._restore_qq()
        self.root.destroy()

    # ---------- 打开 QQ 切号（仅拉到前台） ----------
    def open_qq(self):
        ps = (
            "Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;"
            "public class QQWin{[DllImport(\"user32.dll\")]public static extern bool ShowWindow(IntPtr h,int n);"
            "[DllImport(\"user32.dll\")]public static extern bool SetForegroundWindow(IntPtr h);}';"
            "$q = Get-Process QQ -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1;"
            "if ($q) { [QQWin]::ShowWindow($q.MainWindowHandle, 9) | Out-Null;"
            "[QQWin]::SetForegroundWindow($q.MainWindowHandle) | Out-Null; 'OK' } else { 'NOQQ' }"
        )
        try:
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            out = subprocess.run([PS_EXE, "-ExecutionPolicy", "Bypass", "-NoProfile",
                                  "-Command", ps],
                                 capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", creationflags=NO_WINDOW, env=env, timeout=30)
            txt = (out.stdout or "").strip()
        except Exception as e:
            txt = "ERR %r" % (e,)
        if "OK" in txt:
            self.append("已把 QQ 窗口拉到前台。请在 QQ 里：点左下角菜单 → 切换账号 → 登录目标账号。")
            self.append("登录完成后，点「➕ 添加账号（抓包登录）」输入账号名，剩下全自动（程序会自己打开小程序并抓包）。")
            messagebox.showinfo("已打开 QQ", "QQ 已拉到前台。\n\n请在 QQ 里切换/登录目标账号（扫码或输密码都行）。\n"
                                            "登录完成后回到本程序，点「➕ 添加账号（抓包登录）」。\n\n"
                                            "说明：QQ 登录框是网页渲染 + 有验证码，程序无法代填密码，需要你本人在 QQ 窗口完成登录。")
        else:
            self.append("没找到 QQ 窗口（%s），请先启动 QQ。" % txt)
            messagebox.showwarning("没找到 QQ", "没找到 QQ 主窗口，请先启动 QQ 并登录。")

    # ---------- 添加账号 ----------
    def add_account(self):
        name = simpledialog.askstring(
            "➕ 添加账号",
            "输入账号名（例如：就你会玩91）\n\n"
            "请先在 QQ 里登录目标账号，并打开「暗区突围无限小助手」小程序，然后点确定。\n"
            "程序会自动抓包并保存 Cookie（约 30 秒）。",
            parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip()
        self.append("\n=== 添加账号：%s ===" % name)
        self.append("开始抓包：会自动启动 mitmproxy、设置系统代理、点击小程序「我的」触发请求...")
        self.set_busy(True, "正在抓包添加账号...")

        def work():
            ps = os.path.join(TOOLS, "aq-refresh-cookie.ps1")
            try:
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                proc = subprocess.run(
                    [PS_EXE, "-ExecutionPolicy", "Bypass", "-NoProfile",
                     "-File", ps, "-Account", name],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=NO_WINDOW, env=env, timeout=300)
                out = (proc.stdout or "") + (proc.stderr or "")
                for line in out.splitlines():
                    self.append("  " + line)
                self.append("抓包结束（exit=%s）" % proc.returncode)
                self.root.after(0, self.load_accounts)
            except Exception as e:
                self.append("  异常：%r" % (e,))
            finally:
                self.root.after(0, lambda: self.set_busy(False, "就绪"))

        threading.Thread(target=work, daemon=True).start()

    # ---------- 目录 ----------
    def open_logs(self):
        os.makedirs(LOG_DIR, exist_ok=True)
        os.startfile(LOG_DIR)

    def open_configs(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        os.startfile(CONFIG_DIR)


def _run_bootrun_cli():
    """--bootrun：开机后台跑一次任务，完全不创建窗口，跑完退出。

    这是「开机后自动跑一遍」开关的实际执行体（与「程序自启动」完全解耦）。
    """
    tool = os.path.join(TOOLS, "aq_boot_auto.py")
    if not os.path.exists(tool):
        return 1
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([PY, tool], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800,
                           creationflags=NO_WINDOW, env=env)
        log = os.path.join(os.path.dirname(TOOLS), "logs", "aq-bootrun.log")
        try:
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write("[%s] bootrun exit=%s\n%s\n" % (
                    time.strftime("%Y-%m-%d %H:%M:%S"), r.returncode,
                    (r.stdout or "")[-3000:]))
        except Exception:
            pass
        return r.returncode
    except Exception:
        return 1


_INSTANCE_MUTEX = None


def _acquire_instance_mutex():
    """拿单实例 mutex。返回是否「已经有别的实例拿着」。

    普通 GUI 启动：拿不到也照常开窗（保持老行为，用户爱开几个开几个）。
    --schedrun（计划任务弹窗跑）：已有实例 → 直接退出，不重复开窗跑任务。
    """
    global _INSTANCE_MUTEX
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = wintypes.HANDLE
        h = k32.CreateMutexW(None, False, "AQ_DailySign_SingleInstance")
        held = (k32.GetLastError() == 183)      # ERROR_ALREADY_EXISTS
        if h:
            _INSTANCE_MUTEX = h                 # 挂全局，进程活着就一直持有
        return held
    except Exception:
        return False


def _read_settings_raw():
    """不依赖 App 实例读 settings.json（main() 里在建界面之前就要用）"""
    try:
        with open(os.path.join(CONFIG_DIR, "settings.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _splash_enabled():
    """启动加载画面开关：settings.json → splash_enabled（默认开）"""
    return bool(_read_settings_raw().get("splash_enabled", True))


def _splash_theme():
    """启动画面跟随当前玻璃变体（不是玻璃主题就用默认深空）"""
    tid = _read_settings_raw().get("theme_id")
    return tid if aq_theme.is_glass(tid) else None


def main():
    # ★ 开机后台跑：不建窗口、不加载界面
    if "--bootrun" in sys.argv:
        sys.exit(_run_bootrun_cli())
    # ★ 计划任务「弹窗跑」：程序已开着就别再开一个窗（任务内容会重复跑）
    if "--schedrun" in sys.argv and _acquire_instance_mutex():
        sys.exit(0)
    _acquire_instance_mutex()
    root = tk.Tk()
    silent = "--silent" in sys.argv          # 兼容旧 Run 键：后台跑，不弹窗
    if silent:
        try:
            root.withdraw()
        except Exception:
            pass
    # ★★ 2026-12-29 启动加载画面（用户要求）：先显示带进度的启动画面，加载完再进主窗口。
    #   静默模式（--silent）和截图预览（--ui-preview）不弹。
    splash = None
    if not silent and "--ui-preview" not in sys.argv and _splash_enabled():
        try:
            root.withdraw()                  # 先藏住空主窗，等加载完再露出来
            import aq_splash
            splash = aq_splash.Splash(root, APP_VERSION, tid=_splash_theme())
        except Exception:
            splash = None
            try:
                root.deiconify()
            except Exception:
                pass
    app = App(root, splash=splash)
    if not silent:
        try:
            root.deiconify()
            root.lift()
        except Exception:
            pass
    if splash is not None:
        try:
            root.after(420, splash.close)    # 让「加载完成」露一下脸再收
        except Exception:
            splash.close()
    if silent:
        try:
            app.silent_mode = True
            app.append("ℹ 静默模式：本窗口不会显示，跑完自动退出")
        except Exception:
            pass
    root.mainloop()


if __name__ == "__main__":
    main()
