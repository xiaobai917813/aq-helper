# -*- coding: utf-8 -*-
"""Qt 版核心工具：路径、配置、账号、日志清理。只依赖标准库（不 import tkinter）。"""
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

from app_qt import theme


def _find_base_dir():
    # ★ frozen 时必须用 exe 自己的目录：可写、进程退出不会被删。
    #   旧实现从 exe 目录往上找带 tools 的目录，安装目录没有 tools 就回落到
    #   _MEIPASS（PyInstaller 解包临时目录），Cookie / 设置 / 日志全写进临时目录，
    #   程序一关就被系统清掉 —— 表现为「每次打开都要重新绑定」。
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    d = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _ in range(5):
        if os.path.isdir(os.path.join(d, "tools")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = _find_base_dir()
# 随包只读资源所在处：onefile 是 _MEIPASS 解包目录，源码运行时就是仓库根。
BUNDLE_DIR = (getattr(sys, "_MEIPASS", BASE_DIR)
              if getattr(sys, "frozen", False) else BASE_DIR)
TOOLS = os.path.join(BASE_DIR, "tools")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LOG_DIR = os.path.join(BASE_DIR, "logs")
ASSETS = os.path.join(BASE_DIR, "assets")
UPDATE_DIR = os.path.join(BASE_DIR, "updates")


def uninstaller_path():
    """安装版卸载程序的位置；源码运行 / 绿色版直接跑 exe 时返回空串。

    NSIS 把 uninstall.exe 写在安装目录（就是 BASE_DIR）。它会先结束本进程再删文件，
    并且只删程序自己的东西，config 里的账号绑定/Cookie/设置一律保留。
    """
    if not getattr(sys, "frozen", False):
        return ""
    p = os.path.join(BASE_DIR, "uninstall.exe")
    return p if os.path.isfile(p) else ""


def _bundle_version():
    try:
        with open(os.path.join(BUNDLE_DIR, "version.json"), encoding="utf-8") as f:
            return str(json.load(f).get("version") or "").strip()
    except Exception:
        return ""


# 跟着程序版本走的东西：升级后必须刷新，否则 exe 是新的、业务脚本还是旧的
_VERSIONED_SEED = ("tools", "runtime", "assets/itemdb", "assets/craft",
                   "assets/item_names.json")
# 只补缺失、永不覆盖：用户自己的设置模板可能改过
_KEEP_SEED = ("config/settings.example.json",)


def _seed_from_bundle(force=False):
    """把随包只读数据释放到 exe 目录，让绿色版/安装版自带脚本与物品库。

    ★ 用 .seed_version 记已释放的版本：版本变了就覆盖刷新 _VERSIONED_SEED，
      不然「低版本升到高版本」只换了 exe，tools/runtime 还是旧的。
    force=True 供「修复和检查」用：文件被杀毒删了/手动删了，版本号没变也要补回来。
    用户数据（Cookie / settings.json / 缓存）一概不碰。
    目录不可写时静默跳过，不让界面起不来。
    """
    if not getattr(sys, "frozen", False) or BUNDLE_DIR == BASE_DIR:
        return
    ver = _bundle_version()
    stamp = os.path.join(BASE_DIR, ".seed_version")
    try:
        with open(stamp, encoding="utf-8") as f:
            old = f.read().strip()
    except Exception:
        old = ""
    refresh = bool(force) or (bool(ver) and old != ver)
    for rel in _VERSIONED_SEED + _KEEP_SEED:
        src = os.path.join(BUNDLE_DIR, rel.replace("/", os.sep))
        dst = os.path.join(BASE_DIR, rel.replace("/", os.sep))
        try:
            if not os.path.exists(src):
                continue
            if os.path.exists(dst) and not (refresh and rel in _VERSIONED_SEED):
                continue
            os.makedirs(os.path.dirname(dst) or BASE_DIR, exist_ok=True)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
        except Exception:
            pass
    if refresh:
        try:
            with open(stamp, "w", encoding="utf-8") as f:
                f.write(ver)
        except Exception:
            pass


_seed_from_bundle()

def _pick_py():
    """选解释器。随包运行时优先；修复补回 runtime 后要重新选一次。"""
    if getattr(sys, "frozen", False):
        cands = [os.path.join(BASE_DIR, "runtime", "aq-helper.exe"),
                 os.path.join(BASE_DIR, "runtime", "python", "python.exe"),
                 os.path.join(BASE_DIR, "runtime", "python.exe")]
        return (next((p for p in cands if os.path.isfile(p)), None)
                or shutil.which("python") or shutil.which("py") or "python")
    return sys.executable


# 随包运行时优先：没装 Python 的电脑也能跑 tools 里的业务脚本。
PY = _pick_py()
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

TASKS = [
    ("签到", "aq_sign_http.py"),
    ("刷新商店", "aq_refresh_shop.py"),
    ("领取任务", "aq_tasks.py"),
    ("活跃度奖励", "aq_week_rewards.py"),
]


def _read_version():
    # 先读随包那份（onefile 在 _MEIPASS），再读 exe 目录可能存在的覆盖版。
    for base in (BUNDLE_DIR, BASE_DIR):
        try:
            with open(os.path.join(base, "version.json"), encoding="utf-8") as f:
                v = str(json.load(f).get("version") or "").strip()
            if v:
                return v
        except Exception:
            continue
    return "0.0.0"


APP_VERSION = _read_version()


def resource_path(name):
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), name)
    return os.path.join(BASE_DIR, "app", name)


# ------------------------------------------------------------------ 配置
# ★ 主线程（设置窗/换肤/勾开机）和后台线程（启动清日志写 log_clean_last、
#   更新检查写 update_last_check）都会读改写 settings.json；没有锁时后写的会把
#   先写的改动整个盖掉（丢设置）。用可重入锁把「读-合并-写」串起来。
_SETTINGS_LOCK = threading.RLock()


def settings_path():
    return os.path.join(CONFIG_DIR, "settings.json")


def write_json_atomic(path, data, indent=2):
    """先写 .tmp 再 os.replace 原子替换：写到一半被杀/断电不会留下半截 JSON，
    也不会让并发读到的其它进程/线程读到残缺文件。目标被占用时短暂重试，最后退回直接写。"""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    for _ in range(5):
        try:
            os.replace(tmp, path)
            return True
        except PermissionError:
            time.sleep(0.04)
        except Exception:
            break
    ok = False
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        ok = True
    except Exception:
        ok = False
    try:
        os.remove(tmp)
    except Exception:
        pass
    return ok


def load_settings():
    try:
        with _SETTINGS_LOCK:
            with open(settings_path(), encoding="utf-8") as f:
                d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(patch=None):
    """读取-合并-写回，保留所有旧键（旧版 Tk 程序共用同一份 settings.json）。"""
    try:
        with _SETTINGS_LOCK:
            d = load_settings()
            if patch:
                d.update(patch)
            d["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            try:
                os.makedirs(CONFIG_DIR, exist_ok=True)
                write_json_atomic(settings_path(), d, indent=2)
            except Exception:
                pass
            return d
    except Exception:
        return {}


def current_theme_id():
    d = load_settings()
    tid = str(d.get("theme_id") or "")
    if tid == theme.CUSTOM_ID:
        return theme.CUSTOM_ID
    if tid in theme.THEMES:
        return tid
    lg = str(d.get("last_glass_theme") or "")
    if lg in theme.THEMES:
        return lg
    return theme.DEFAULT_ID


def save_theme_id(tid):
    tid = theme.normalize(tid)
    if tid == theme.CUSTOM_ID:
        save_settings({"theme_id": theme.CUSTOM_ID})
    else:
        save_settings({"theme_id": tid, "last_glass_theme": tid})
    return tid


# ------------------------------------------------------------------ 自定义三色主题
def load_custom_cfg():
    """settings.json 的 custom_theme（与旧 Tk 版兼容），缺省/损坏时用默认三色。"""
    return theme.custom_cfg(load_settings().get("custom_theme"))


def save_custom_theme(cfg, apply=True):
    """保存自定义三色；apply=True 同时把 theme_id 切到 custom。"""
    c = theme.custom_cfg(cfg)
    patch = {"custom_theme": c}
    if apply:
        patch["theme_id"] = theme.CUSTOM_ID
    save_settings(patch)
    theme.register_custom(c)
    return c


def load_custom_schemes():
    d = load_settings().get("custom_schemes")
    out = []
    if isinstance(d, list):
        for it in d:
            if isinstance(it, dict) and it.get("accent"):
                out.append(theme.custom_cfg(it))
    return out


def save_custom_scheme(name, cfg):
    """同名覆盖，否则追加；返回更新后的方案列表。"""
    c = theme.custom_cfg(cfg)
    c["name"] = (name or "").strip() or "我的方案"
    schemes = [x for x in load_custom_schemes() if x.get("name") != c["name"]]
    schemes.append(c)
    save_settings({"custom_schemes": schemes})
    return schemes


def delete_custom_scheme(name):
    schemes = [x for x in load_custom_schemes() if x.get("name") != name]
    save_settings({"custom_schemes": schemes})
    return schemes


def run_steps_setting():
    d = load_settings()
    steps = d.get("run_steps")
    if not isinstance(steps, list) or not steps:
        return [lbl for lbl, _sc in TASKS]
    return [lbl for lbl, _sc in TASKS if lbl in steps]


# ------------------------------------------------------------------ 账号
def account_files():
    try:
        for t in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie__tmp_*.json")):
            if time.time() - os.path.getmtime(t) > 3600:
                os.remove(t)
    except Exception:
        pass
    return sorted(f for f in glob.glob(os.path.join(CONFIG_DIR, "aq_cookie*.json"))
                  if "_tmp_" not in os.path.basename(f))


def account_label(path):
    """备注名 > 角色名 > openid 前 8 位。"""
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        return os.path.basename(path)
    alias = str(cfg.get("alias") or "").strip()
    nick = str(cfg.get("nick") or "").strip()
    acc = str(cfg.get("account") or os.path.splitext(os.path.basename(path))[0])
    short_id = acc.replace("aq_cookie_", "")
    if alias:
        return "%s（%s）" % (alias, short_id)
    if nick:
        return "%s（%s）" % (nick, short_id)
    return short_id


def auto_backup_config():
    """每次读账号前把 config 里的 json 备份到 backup/config-auto-<日期>/（同旧 Tk 版）。"""
    try:
        import datetime as _dt
        if not os.path.isdir(CONFIG_DIR):
            return
        files = [f for f in os.listdir(CONFIG_DIR) if f.endswith(".json")]
        if not files:
            return
        dst = os.path.join(BASE_DIR, "backup", "config-auto-%s" % _dt.date.today().isoformat())
        os.makedirs(dst, exist_ok=True)
        for f in files:
            s1, s2 = os.path.join(CONFIG_DIR, f), os.path.join(dst, f)
            try:
                if (not os.path.exists(s2)) or os.path.getsize(s1) != os.path.getsize(s2):
                    shutil.copy2(s1, s2)
            except Exception:
                pass
    except Exception:
        pass


def load_accounts():
    try:
        auto_backup_config()
    except Exception:
        pass
    files = account_files()
    return [{"path": f, "name": account_label(f), "file": os.path.basename(f)} for f in files]


def _safe_file_tag(s, limit=24):
    """把备注名压成能进文件名的短标签（去掉非法字符/首尾空白）。"""
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "", str(s or "")).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:limit].strip()


def rename_account(path, alias):
    """改备注名：写进 cfg.alias，并把备注名同步进配置文件名，
    这样在 config 目录的「配置列表」里也能一眼认出哪个文件是哪个号。

    文件名规则：有备注 → aq_cookie_<备注>_<账号ID>.json；清空备注 → aq_cookie_<账号ID>.json。
    账号ID（cfg.account）保持不变，openid/商店缓存/提醒状态都不受影响。
    """
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        alias = (alias or "").strip()
        cfg["alias"] = alias
        base_id = str(cfg.get("account") or
                      os.path.splitext(os.path.basename(path))[0].replace("aq_cookie_", ""))
        tag = _safe_file_tag(alias)
        new_name = ("aq_cookie_%s_%s.json" % (tag, base_id)) if tag else ("aq_cookie_%s.json" % base_id)
        new_path = os.path.join(os.path.dirname(path), new_name)
        if not write_json_atomic(path, cfg, indent=2):
            return False, "写入失败"
        if os.path.abspath(new_path) != os.path.abspath(path):
            if os.path.exists(new_path):
                # 同名冲突：别名已写入，但不动文件名（避免覆盖别人的配置）
                return True, "%s（已有同名配置，文件名保持不变）" % os.path.basename(path)
            try:
                os.replace(path, new_path)
            except Exception as e:
                return False, "别名已写入，但改文件名失败：%r" % (e,)
        return True, os.path.basename(new_path)
    except Exception as e:
        return False, repr(e)


def delete_account(path):
    """删除前备份到 config/_deleted/，返回 (ok, 备份文件名或错误)。"""
    try:
        bak_dir = os.path.join(CONFIG_DIR, "_deleted")
        os.makedirs(bak_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        bak = os.path.join(bak_dir, "%s.%s.bak" % (os.path.splitext(os.path.basename(path))[0], stamp))
        shutil.copy2(path, bak)
        os.remove(path)
        return True, os.path.basename(bak)
    except Exception as e:
        return False, repr(e)


def cfg_openid(path):
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        m = re.search(r"openid=([0-9A-Za-z]+)", str(cfg.get("cookie") or ""))
        return m.group(1) if m else None
    except Exception:
        return None


# ------------------------------------------------------------------ 子进程 / 工具
def tool_env():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def popen_tool(args, cwd=None):
    return subprocess.Popen(
        [PY, "-u"] + list(args),
        cwd=cwd or TOOLS,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
        env=tool_env(),
    )


def run_tool_json(args, timeout=90):
    """同步跑工具脚本并取最后一条 JSON 行（只应在后台线程调用）。"""
    try:
        r = subprocess.run([PY] + list(args), cwd=TOOLS, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW, env=tool_env())
        for line in reversed((r.stdout or "").strip().splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                # 只接受 JSON 对象：脚本偶尔会打出 JSON 数组/字符串，交给界面 .get() 会崩
                if isinstance(obj, dict):
                    return obj
    except Exception:
        pass
    return None


def check_cookies():
    return run_tool_json([os.path.join(TOOLS, "aq_check_cookie.py"), "--json"], timeout=120)


def mark_full_done(ok):
    try:
        tool = os.path.join(TOOLS, "aq_boot_auto.py")
        if not os.path.exists(tool):
            return False
        args = [tool, "--mark-full"] + ([] if ok else ["--fail"])
        r = subprocess.run([PY] + args, capture_output=True, timeout=60,
                           creationflags=NO_WINDOW, env=tool_env())
        return r.returncode == 0
    except Exception:
        return False


# ------------------------------------------------------------------ 商店钥匙提醒（移植自 Tk 版）
def _shop_key_state_path():
    # 每次按当前 ASSETS 拼路径（不写死模块常量：测试/换目录时能跟着走）
    return os.path.join(ASSETS, "shop_cache", "key_alert_state.json")


def shop_cache_path(openid):
    d = os.path.join(ASSETS, "shop_cache")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "%s.json" % (openid or "default"))


# ------------------------------------------------------------------ 物品名称修正表
# 官方静态资料里少量物品只给代号（如 AMB17 / RPK16），或旧缓存里的名字和游戏内不一致。
# 统一在这里「按 ID / 按原名」补正；用户可在 config/item_name_aliases.json 里自行追加覆盖。
_NAME_ALIASES = None
_NAME_ALIAS_LOCK = threading.Lock()
_NAME_ALIAS_BUILTIN = {
    "891019801": "AMB-17突击步枪",
    "801050101": "RPK16轻机枪",
    "AMB17": "AMB-17突击步枪",
    "RPK16": "RPK16轻机枪",
}


def name_aliases():
    """返回 {ID 或 原名: 修正后的名字}；内置缺省 + assets 表 + config 用户表（config 优先）。"""
    global _NAME_ALIASES
    with _NAME_ALIAS_LOCK:
        if _NAME_ALIASES is not None:
            return _NAME_ALIASES
        m = dict(_NAME_ALIAS_BUILTIN)
        for p in (os.path.join(ASSETS, "itemdb", "name_aliases.json"),
                  os.path.join(CONFIG_DIR, "item_name_aliases.json")):
            try:
                if not os.path.exists(p):
                    continue
                d = json.load(open(p, encoding="utf-8"))
                if isinstance(d, dict):
                    for k, v in d.items():
                        if str(k).strip() and isinstance(v, str) and v.strip():
                            m[str(k).strip()] = v.strip()
            except Exception:
                pass
        _NAME_ALIASES = m
        return m


def fix_item_name(name, iid=None):
    """按修正表把显示名换成正确名字（找不到就原样返回）。"""
    try:
        m = name_aliases()
        if not m:
            return name
        if iid is not None:
            v = m.get(str(iid))
            if isinstance(v, str) and v.strip():
                return v.strip()
        key = str(name or "").strip().lstrip("?")   # 兜底名字可能带不可信前缀 "?"
        v = m.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    except Exception:
        pass
    return name


def shop_key_items(trades, only_available=False):
    """从商店 trades 里挑出钥匙。

    only_available=True：只留「还没兑换完」的（remain>0）。remain 缺失时无法判断，
    按还能兑换处理，宁可多提醒一次也不漏。给钥匙提醒用；商店窗横幅仍用默认 False，
    照常列出今天刷出过的全部钥匙（含已兑完的）。
    """
    out = []
    for t in (trades or []):
        if not isinstance(t, dict):
            continue
        nm = str(t.get("sell_name") or "").strip()
        if not nm:
            nm = prop_name(t.get("sell_id")) or ""
        nm = fix_item_name(nm, t.get("sell_id"))
        if "钥匙" not in nm:
            continue
        remain, limit = t.get("remain"), t.get("limit")
        sold = remain is not None and remain <= 0
        if only_available and sold:
            continue
        out.append({"id": t.get("sell_id"), "name": nm, "num": t.get("sell_num"),
                    "remain": remain, "limit": limit, "sold": sold})
    return out


def shop_key_sig(items):
    parts = ["%s:%s:%s:%s" % (i.get("id") or i.get("name"), i.get("num"),
                               i.get("remain"), i.get("limit")) for i in (items or [])]
    return "|".join(sorted(parts))


def _shop_key_today_rec(openid):
    try:
        data = json.load(open(_shop_key_state_path(), encoding="utf-8"))
        rec = (data or {}).get(str(openid or "default")) or {}
        if not isinstance(rec, dict) or rec.get("date") != time.strftime("%Y-%m-%d"):
            return {}
        return rec
    except Exception:
        return {}


def shop_key_notified_ids(openid):
    """今天已经提醒过的钥匙 id 集合。

    ★ 改成按「钥匙 id」去重，不再用整批签名：以前签名里带 remain，用户兑换一次
      remain 就变、签名跟着变，同一把钥匙会被当成新钥匙反复提醒，兑换完的也照样
      再报一次。现在每把钥匙当天只提醒一次，兑完的根本不进名单。
    兼容旧记录（只有 sig 没有 ids）：从 sig 的 "id:num:remain:limit" 里取 id。
    """
    rec = _shop_key_today_rec(openid)
    ids = rec.get("ids")
    if isinstance(ids, (list, tuple)):
        return {str(i) for i in ids}
    out = set()
    for part in str(rec.get("sig") or "").split("|"):
        head = part.split(":")[0].strip()
        if head:
            out.add(head)
    return out


def shop_key_already_notified(openid, sig):
    """兼容旧调用：sig 里的钥匙今天是否全都提醒过了。"""
    done = shop_key_notified_ids(openid)
    want = {p.split(":")[0].strip() for p in str(sig or "").split("|") if p.strip()}
    return bool(want) and want.issubset(done)


def shop_key_mark_notified(openid, keys):
    """标记「今天已提醒」。keys 为钥匙 dict 列表，也兼容旧的 sig 字符串。

    ★ 只在提醒真正发出后才调用（弹窗弹出那一刻，或关掉弹窗提示时写完日志/状态行）。
      以前在查到钥匙时就写，弹窗被别的模态窗挡住、排队超时被丢掉，状态却已标记，
      今天就再也不提醒了——用户「明明刷到钥匙却没提示」就是这么来的。
    """
    try:
        if isinstance(keys, str):
            ids = {p.split(":")[0].strip() for p in keys.split("|") if p.strip()}
            sig = keys
        else:
            items = [k for k in (keys or []) if isinstance(k, dict)]
            ids = {str(k.get("id") or k.get("name") or "") for k in items}
            ids.discard("")
            sig = shop_key_sig(items)
        merged = shop_key_notified_ids(openid) | ids
        p = _shop_key_state_path()
        d = {}
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding="utf-8")) or {}
            except Exception:
                d = {}
        if not isinstance(d, dict):
            d = {}
        d[str(openid or "default")] = {"sig": sig, "ids": sorted(merged),
                                       "date": time.strftime("%Y-%m-%d"),
                                       "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        os.makedirs(os.path.dirname(p), exist_ok=True)
        write_json_atomic(p, d, indent=None)
    except Exception:
        pass


def check_shop_keys(path=None, mark=True, timeout=90, only_available=True):
    """查商店里有没有刷出钥匙（后台线程调用）→ 返回 keys 列表或 None（所有账号都查不到数据）。

    ★ 修复：以前只取第一个有数据的账号就 break，第二/第三个账号刷出钥匙永远检测不到
      （用户反馈从没见过钥匙提示就是这个原因）。现在逐个账号查询，返回的每项带
      account（账号显示名）和 oid（供界面提醒后回写状态）。
    ★ only_available=True（默认）：只报「还没兑换完」的钥匙，remain==0 的已兑完不再提醒。
    ★ mark=True：只按「今天已提醒过的钥匙 id」过滤，**不在这里写状态**。
      写状态挪到界面真正弹出提醒之后（main._ui_keys），避免弹窗被丢弃却已标记。
    ★ mark=False：只「看一眼」，既不过滤也不写状态（给 --bootrun 的完成通知用），
      这样通知里报过钥匙后，主界面的钥匙弹窗仍能正常弹。
    """
    files = [path] if path else account_files()
    out = []
    any_ok = False
    for f in files:
        data = run_tool_json([os.path.join(TOOLS, "aq_shop_view.py"), f, "--json"], timeout=timeout)
        if not isinstance(data, dict):
            continue
        any_ok = True
        keys = shop_key_items(data.get("trades") or [], only_available=only_available)
        if not keys:
            continue
        oid = cfg_openid(f)
        if mark:
            try:
                done = shop_key_notified_ids(oid)
                keys = [k for k in keys
                        if str(k.get("id") or k.get("name") or "") not in done]
            except Exception:
                pass
            if not keys:
                continue
        label = account_label(f)
        for k in keys:
            kk = dict(k)
            kk["account"] = label
            kk["oid"] = oid
            out.append(kk)
    if not any_ok:
        return None
    return out


# ------------------------------------------------------------------ 日志清理（保底实现，沿用 Tk 版口径）
def _norm_days(v, default=30):
    try:
        n = int(str(v).strip())
    except Exception:
        return default
    if n < 1:
        return 1
    if n > 3650:
        return 3650
    return n


_LOG_KEEP_ALWAYS = ("run_history.json", "cookie_status.json")
_LOG_DATE_RE = re.compile(r"(20\d{2})(\d{2})(\d{2})")


def _log_file_date(name, path):
    m = _LOG_DATE_RE.search(name)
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


def clean_old_logs(keep_days=None, force=False, quiet=False):
    """清掉超过保留期的日志；返回删除数量。

    force=True 无视「距上次清理是否够 N 天」（手动立即清理用）。
    ★ 修复：旧版 Qt 移植时把 quiet 当成「不写 log_clean_last」，导致启动自动清理
      每回都重跑；且周期判断错写成「今天清过就跳过」。现按旧 Tk 版语义：
      按 log_clean_every_days 周期判断，无论删没删到都记一次清理时间。
    """
    import datetime as _dt
    d = load_settings()
    if keep_days is None:
        keep_days = _norm_days(d.get("log_keep_days"), 30)
    keep_days = _norm_days(keep_days, 30)
    every = _norm_days(d.get("log_clean_every_days"), 30)
    last = str(d.get("log_clean_last") or "")
    today = _dt.date.today()
    if not force and last:
        try:
            y, mo, dd = (int(x) for x in last.split("-"))
            if (today - _dt.date(y, mo, dd)).days < every:
                return 0
        except Exception:
            pass
    if not os.path.isdir(LOG_DIR):
        return 0
    cutoff = today - _dt.timedelta(days=keep_days)
    removed = 0
    for name in sorted(os.listdir(LOG_DIR)):
        if name in _LOG_KEEP_ALWAYS:
            continue
        p = os.path.join(LOG_DIR, name)
        if not os.path.isfile(p) or not name.lower().endswith((".log", ".txt")):
            continue
        day = _log_file_date(name, p)
        if day is None or day >= cutoff:
            continue
        try:
            os.remove(p)
            removed += 1
        except Exception:
            pass
    # 无论删没删到都记一轮清理时间（避免每次启动都扫）
    try:
        save_settings({"log_clean_last": today.strftime("%Y-%m-%d")})
    except Exception:
        pass
    return removed


# ------------------------------------------------------------------ 开机自启 / 开机静默跑（移植自 Tk 版）
RUN_SUBKEY = "Software" + chr(92) + "Microsoft" + chr(92) + "Windows" + chr(92) + "CurrentVersion" + chr(92) + "Run"
BOOTRUN_VALUE = "AQ_DailySign_BootRun"
GUI_VALUE = "AQ_DailySign_GUI"


def _entry_script():
    return os.path.join(BASE_DIR, "app_qt", "main.py")


def pe_subsystem(path):
    """读 PE 可选头的 Subsystem：2=GUI（不弹控制台），3=控制台（会弹黑窗）。

    改名不改子系统：把 python.exe 复制成 aq-helper.exe 仍然是控制台程序，
    Windows 直接拉起它（Run 键 / 协议 / 计划任务）就会多一个黑窗。
    """
    try:
        import struct
        with open(path, "rb") as f:
            f.seek(0x3C)
            pe = struct.unpack("<I", f.read(4))[0]
            f.seek(pe + 4 + 20 + 68)      # PE 签名 + 文件头 + 可选头里 Subsystem 的偏移
            return struct.unpack("<H", f.read(2))[0]
    except Exception:
        return None


def _gui_launcher():
    """拉起「本程序窗口」用的可执行文件，必须是不带控制台的那种。

    打包版 sys.executable 就是 console=False 的 GUI exe；
    源码运行要用 pythonw.exe，不能用 python.exe，否则开机跑和点通知都会弹黑窗。

    ★ 不能只看 sys.executable 同目录：随包 runtime 里只有改名后的
      aq-helper.exe（控制台），同目录没有 pythonw，只看同目录会退回控制台版，
      于是 Run 键/通知协议被写成控制台解释器，且一键修复因「新旧相同」修不动。
      所以按优先级多找几处，并且优先用解释器自己目录里的 GUI 版。
    """
    exe = sys.executable
    if getattr(sys, "frozen", False):
        return exe
    here = os.path.dirname(exe)
    parent = os.path.dirname(here)
    cands = [
        os.path.join(here, "aq-helperw.exe"),      # 随包 runtime 自带的 GUI 启动器
        os.path.join(here, "pythonw.exe"),
        os.path.join(parent, "Scripts", "pythonw.exe"),   # .venv_qt/runtime → .venv_qt/Scripts
        os.path.join(parent, "pythonw.exe"),
        os.path.join(sys.prefix, "Scripts", "pythonw.exe"),
        os.path.join(sys.prefix, "pythonw.exe"),
        os.path.join(sys.base_prefix, "Scripts", "pythonw.exe"),
        os.path.join(sys.base_prefix, "pythonw.exe"),
    ]
    seen = set()
    for c in cands:
        k = os.path.normcase(os.path.abspath(c))
        if k in seen:
            continue
        seen.add(k)
        if os.path.isfile(c) and pe_subsystem(c) == 2:
            return c
    if pe_subsystem(exe) == 2:
        return exe
    # 兜底：实在找不到 GUI 解释器，就退回原样（至少还能启动）
    return exe


def launch_cmd(flag=""):
    """返回 (exe, args)：Run 键/计划任务/命令行启动本 Qt 版程序的命令。"""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        args = flag
    else:
        exe = _gui_launcher()
        args = '"%s"%s' % (_entry_script(), (" " + flag) if flag else "")
    return exe, args


def swap_console_launcher(cmd):
    """把命令里的控制台解释器换成 GUI 解释器，参数原样不动。

    只换解释器、不改指向的脚本，所以不会把安装版的自启改指到源码上。
    返回 (新命令, 是否改过)。
    """
    exe = _cmd_exe_path(cmd)
    if not exe or pe_subsystem(exe) != 3:
        return cmd, False
    gui = _gui_launcher()
    if gui == exe or pe_subsystem(gui) != 2:
        return cmd, False
    head = '"%s"' % exe
    rest = cmd[cmd.index(head) + len(head):] if head in cmd else cmd[len(exe):]
    return ('"%s"%s' % (gui, rest)), True


def _reg_get(name):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, winreg.KEY_READ) as key:
            try:
                winreg.QueryValueEx(key, name)
                return True
            except FileNotFoundError:
                return False
    except Exception:
        return False


def _reg_get_value(name):
    """读 Run 键里存的命令行（用来判断旧命令要不要补 --src= 标记）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, winreg.KEY_READ) as key:
            v, _ = winreg.QueryValueEx(key, name)
            return str(v or "")
    except Exception:
        return ""


def _reg_set(name, want, value=""):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, winreg.KEY_SET_VALUE) as key:
            if want:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
            else:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def is_autostart_on():
    return _reg_get(GUI_VALUE)


def set_autostart(want):
    exe, args = launch_cmd("")
    cmd = ('"%s" %s' % (exe, args)).strip()
    ok = _reg_set(GUI_VALUE, want, cmd)
    return ok, (("已开启开机自启动：" + cmd) if want else "已关闭开机自启动") if ok else "修改开机自启动失败"


def has_bootrun_task():
    return _reg_get(BOOTRUN_VALUE)


def set_bootrun_task(want):
    # --src=boot：让完成通知能明确写「开机跑完成」，而不是笼统的「后台跑完成」
    exe, args = launch_cmd("--bootrun --src=boot")
    cmd = ('"%s" %s' % (exe, args)).strip()
    ok = _reg_set(BOOTRUN_VALUE, want, cmd)
    return ok, (("已开启开机后自动跑一遍：" + cmd) if want else "已关闭开机后自动跑一遍") if ok else "操作开机自动跑失败"


def bootrun_cmd_tag_ok():
    """开机跑 Run 键是不是带 --src=boot 的新命令（旧命令需要自愈重写一次）。"""
    return "--src=boot" in _reg_get_value(BOOTRUN_VALUE)


# ------------------------------------------------------------------ 定时自动跑（Windows 计划任务）
SCHED_TASK = "AQ_DailySign"
SCHTASKS_EXE = os.path.join(os.environ.get("SystemRoot", r"C:/Windows"), "System32", "schtasks.exe")


def norm_minutes(v, default=60):
    try:
        n = int(float(v))
    except Exception:
        return default
    return max(5, min(1440, n))


def norm_hhmm(v, default):
    try:
        s = str(v or "").strip().replace("：", ":")
        hh, mm = s.split(":")
        hh, mm = int(hh), int(mm)
        if 0 <= hh <= 24 and 0 <= mm <= 59 and (hh < 24 or mm == 0):
            return "%02d:%02d" % (hh, mm)
    except Exception:
        pass
    return default


def hhmm_min(s):
    hh, mm = s.split(":")
    return int(hh) * 60 + int(mm)


def iso_dur(minutes):
    h, m = divmod(int(minutes), 60)
    if h and m:
        return "PT%dH%dM" % (h, m)
    if h:
        return "PT%dH" % h
    return "PT%dM" % m


def _xml_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def sched_build_xml(mode="default", start="08:00", end="23:00", interval=60, popup=False):
    """按计划生成任务 XML；返回 (xml, desc) 或 (None, 错误原因)。"""
    if mode == "default":
        start, interval, dur = "12:30", 240, 480
    else:
        start = norm_hhmm(start, "08:00")
        end = norm_hhmm(end, "23:00")
        interval = norm_minutes(interval, 60)
        dur = hhmm_min(end) - hhmm_min(start)
        if dur <= 0:
            return None, "结束时间要晚于开始时间（不支持跨午夜，请拆成两段或选白天）"
        if dur < interval:
            return None, "时间段比间隔还短，一次都跑不到；请把时间段拉长或间隔缩短"
    exe, args = launch_cmd("--schedrun" if popup else "--bootrun --src=sched")
    import datetime as _dt
    off = time.strftime("%z")
    off = (off[:3] + ":" + off[3:]) if len(off) == 5 else "+08:00"
    sb = "%sT%s:00%s" % (_dt.date.today().isoformat(), start, off)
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
    ) % (SCHED_TASK, sb, iso_dur(interval), iso_dur(dur),
         _xml_escape(exe), _xml_escape(args))
    last = hhmm_min(start) + dur
    desc = "每天 %s 起每 %d 分钟，到 %02d:%02d（%s）" % (
        start, interval, last // 60, last % 60, "弹窗跑" if popup else "静默跑")
    return xml, desc


def schtasks(args, timeout=60):
    def _dec(b):
        if not b:
            return ""
        if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return b.decode("utf-16", "replace")
        return b.decode("gbk", "replace")
    try:
        r = subprocess.run([SCHTASKS_EXE] + args, capture_output=True, timeout=timeout,
                           creationflags=NO_WINDOW)
        return r.returncode == 0, (_dec(r.stdout) + _dec(r.stderr)).strip()
    except Exception as e:
        return False, repr(e)


def sched_query_xml():
    # 查询给设置窗/启动自愈在 UI 线程同步调用：超时压短（20s），别让 schtasks 卡死界面
    ok, out = schtasks(["/Query", "/TN", SCHED_TASK, "/XML"], timeout=20)
    return out if ok and "<Task" in out else None


def sched_apply(mode="default", start="08:00", end="23:00", interval=60, popup=False):
    """把当前模式落到计划任务，返回 (ok, 说明)。"""
    if mode == "off":
        if sched_query_xml() is None:
            return True, "定时跑：关（任务本来就不在）"
        ok, out = schtasks(["/Change", "/TN", SCHED_TASK, "/DISABLE"])
        if ok:
            return True, "⏸ 定时跑已停用（任务保留，随时可再开）"
        return False, "❌ 停用计划任务失败：%s" % out[:200]
    xml, desc = sched_build_xml(mode, start, end, interval, popup)
    if xml is None:
        return False, desc
    tmp = os.path.join(LOG_DIR, "_sched_task.xml")
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(tmp, "w", encoding="utf-16") as f:
            f.write(xml)
    except Exception as e:
        return False, "❌ 写任务 XML 失败：%r" % (e,)
    ok, out = schtasks(["/Create", "/TN", SCHED_TASK, "/XML", tmp, "/F"])
    try:
        os.remove(tmp)
    except Exception:
        pass
    if ok:
        return True, "✅ 定时跑已设置：%s" % desc
    return False, "❌ 建计划任务失败：%s" % out[:200]


def sched_status_text():
    xml = sched_query_xml()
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


# ------------------------------------------------------------------ 版本与更新
def ver_tuple(s):
    """'v1.2.3' / '1.2' / '1.2.3-beta' / '1.2.0.1' → 元组；尾部 0 去掉（1.2 == 1.2.0）。

    ★ 旧正则只抓 3 段：'1.2.0.1' 会被当成 (1,2) 跟 '1.2.0' 相等；改成抓任意多段数字。
    """
    m = re.search(r"\d+(?:\.\d+)*", str(s or ""))
    if not m:
        return ()
    t = tuple(int(x) for x in m.group(0).split("."))
    while len(t) > 1 and t[-1] == 0:
        t = t[:-1]
    return t


# ------------------------------------------------------------------ 网络就绪
# ★ 开机跑最常见的失败原因是「开机那一刻还没连上网」：Run 键在登录时就触发，
#   WiFi / 拨号往往还要几秒到几十秒才通。以前不管有没有网直接跑，业务请求全失败，
#   白跑一趟还弹一条「开机跑有异常」。这里提供探测 + 等待，供开机跑开跑前把关。
NET_PROBE_HOST = "comm.ams.game.qq.com"   # 业务真正要连的域名，不是随便找个网站
NET_PROBE_PORT = 443


def net_ready(timeout=3.0):
    """能不能连上业务服务器。只建 TCP 连接、不发业务请求，不消耗任何次数。

    ★ 不用「网卡是否连接」判断：连上路由器但没有外网（欠费 / 认证门户）时网卡是通的，
      那样判断会误判成有网，照样白跑。直接连业务域名才作数。
    """
    try:
        with socket.create_connection((NET_PROBE_HOST, NET_PROBE_PORT), timeout=timeout):
            return True
    except Exception:
        return False


def wait_for_network(interval=5.0, on_tick=None, should_stop=None):
    """一直等到能连上业务服务器为止（按用户要求不设上限）。

    on_tick(已等秒数, 已探次数) 每轮没探通时调用，供调用方写日志；
    should_stop() 返回 True 时提前退出并返回 False（留给关窗 / 取消用）。
    返回 True 表示网络已就绪，可以开跑。
    """
    t0 = time.time()
    n = 0
    while True:
        if should_stop is not None:
            try:
                if should_stop():
                    return False
            except Exception:
                pass
        n += 1
        if net_ready():
            return True
        try:
            if on_tick is not None:
                on_tick(int(time.time() - t0), n)
        except Exception:
            pass
        time.sleep(max(1.0, float(interval)))


# 出厂默认更新地址。★ 不能只靠 settings.json：新装用户没有这个文件，
# update_url() 返回空串，main.py 的启动检查又是 `and core.update_url()`，
# 结果自动更新永远不触发（发布版实测 update_url 就是空的）。
DEFAULT_UPDATE_URL = ("https://raw.githubusercontent.com/"
                      "xiaobai917813/aq-helper/main/version.json")
# 直连失败时依次尝试的加速前缀（实测直连 3 次超时 1 次，镜像 3/3 且 1 秒内）
UPDATE_MIRRORS = ("https://gh-proxy.com/",)


def update_url():
    return str(load_settings().get("update_url") or DEFAULT_UPDATE_URL).strip()


def _url_candidates(url):
    """GitHub 直连在国内经常卡到超时；失败时自动换加速镜像再试一次。"""
    yield url
    if "github.com" in url or "githubusercontent.com" in url:
        for m in UPDATE_MIRRORS:
            if not url.startswith(m):
                yield m + url


def fetch_update_info(url=None):
    """拉 version.json 并解析，返回 (info_dict, err)。阻塞，调用方放线程里。"""
    url = url or update_url()
    if not url:
        return None, "还没填更新地址"
    import urllib.request
    last = None
    for u in _url_candidates(url):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "AQHelper/%s" % APP_VERSION})
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read(262144).decode("utf-8", "replace")
            d = json.loads(raw)
            if isinstance(d, dict) and "version" not in d and isinstance(d.get("data"), dict):
                d = d["data"]
            if not isinstance(d, dict) or not d.get("version"):
                raise ValueError("version.json 里没有 version 字段")
            return d, None
        except Exception as e:
            last = e
    return None, last


def download_update(url, dest, progress=None, timeout=120):
    """流式下载更新包到 dest（先写 .part 再原子改名），返回 (ok, err, size)。

    progress(done_bytes, total_bytes) 可选回调（total 可能为 0=未知）。
    """
    import urllib.request
    tmp = dest + ".part"
    last = ""
    for u in _url_candidates(url):
        try:
            os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
            req = urllib.request.Request(u, headers={"User-Agent": "AQHelper/%s" % APP_VERSION})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                total = 0
                try:
                    total = int(r.headers.get("Content-Length") or 0)
                except Exception:
                    total = 0
                done = 0
                with open(tmp, "wb") as f:
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if progress:
                            try:
                                progress(done, total)
                            except Exception:
                                pass
            if done <= 0:
                raise ValueError("下载内容为空")
            os.replace(tmp, dest)
            return True, "", done
        except Exception as e:
            last = repr(e)
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
    return False, last, 0


def write_apply_bat(new_exe, target_exe, pid, relaunch_args=""):
    """写 _apply_update.bat：暂存新包 → 校验 → 改名替换 → 重启 → 自删。

    旧实现三个坑，都会表现成「提示更新成功但版本没变」：
    1) 只按 PID 等一轮就 copy，不看结果，失败也照样删新包并重启旧版；
    2) 用 timeout 做重试延时，而本函数以 NO_WINDOW 拉起 cmd（无控制台），
       timeout 直接报错返回，30 次重试几毫秒跑完，等于没等；
    3) 直接 copy 覆盖目标，写一半失败会留下损坏的 exe。
    现在：先 copy 到同目录 .newtmp（无人占用）→ 比字节数 → move 改名替换，
    被占用时 move 干净失败、原文件完好；延时用 ping（无控制台也能用），
    最多重试 30 次；只有替换成功才删新包，失败保留新包供手动安装。
    """
    bat = os.path.join(os.path.dirname(target_exe) or ".", "_apply_update.bat")
    # 批处理里全是 % 号，不能用 % 格式化（相邻字面量会被合并导致 %~f0 被当占位符）
    # ★ 绝不直接 copy 覆盖目标：写一半失败会把正在用的 exe 写坏。
    #   先 copy 到同目录 .newtmp（没人占用）→ 校验字节数 → move 改名替换。
    #   move 是同卷改名，目标被占用时干净失败，原文件完好。
    tpl = (
        "@echo off\r\n"
        "setlocal enabledelayedexpansion\r\n"
        'copy /Y "@NEW@" "@TMP@" >nul 2>nul\r\n'
        "if errorlevel 1 goto giveup\r\n"
        'for %%A in ("@NEW@") do set SZ_NEW=%%~zA\r\n'
        'for %%A in ("@TMP@") do set SZ_TMP=%%~zA\r\n'
        'if not "!SZ_NEW!"=="!SZ_TMP!" goto giveup\r\n'
        "set /a N=0\r\n"
        ":again\r\n"
        "set /a N+=1\r\n"
        'move /Y "@TMP@" "@TARGET@" >nul 2>nul\r\n'
        "if errorlevel 1 (\r\n"
        "  if !N! GEQ 30 goto giveup\r\n"
        "  ping -n 2 127.0.0.1 >nul 2>nul\r\n"
        "  goto again\r\n"
        ")\r\n"
        'del /F /Q "@NEW@" >nul 2>nul\r\n'
        'start "" "@TARGET@" @ARGS@\r\n'
        'del /F /Q "%~f0" >nul 2>nul\r\n'
        "exit /b 0\r\n"
        ":giveup\r\n"
        'del /F /Q "@TMP@" >nul 2>nul\r\n'
        'start "" "@TARGET@" @ARGS@\r\n'
        'del /F /Q "%~f0" >nul 2>nul\r\n'
        "exit /b 1\r\n"
    )
    tmp = target_exe + ".newtmp"
    script = (tpl.replace("@NEW@", new_exe)
                 .replace("@TMP@", tmp)
                 .replace("@TARGET@", target_exe)
                 .replace("@ARGS@", relaunch_args or ""))
    with open(bat, "w", encoding="gbk", errors="replace") as f:
        f.write(script)
    return bat


def write_self_remove_bat(pid=None):
    """绿色版/便携版自删脚本：等本进程退出 → 删程序文件 → 清快捷方式与登记 → 自删。

    只删程序自己的东西，**config 一律保留**（账号绑定/Cookie/设置/桌面存档），
    和安装版卸载同一个口径；最后用非递归 rmdir，目录里还剩 config 就不会被删掉。
    延时用 ping 而不是 timeout：本脚本以 NO_WINDOW 拉起，没有控制台 timeout 会直接报错。
    """
    exe = sys.executable
    d = BASE_DIR
    name = os.path.basename(exe)
    pid = int(pid or os.getpid())
    bat = os.path.join(tempfile.gettempdir(), "aq_self_remove_%d.bat" % pid)
    tpl = (
        "@echo off\r\n"
        "setlocal enabledelayedexpansion\r\n"
        "set /a N=0\r\n"
        ":wait\r\n"
        'tasklist /FI "PID eq @PID@" 2>nul | find "@PID@" >nul 2>nul\r\n'
        "if errorlevel 1 goto clean\r\n"
        "set /a N+=1\r\n"
        "if !N! GEQ 60 goto clean\r\n"
        "ping -n 2 127.0.0.1 >nul 2>nul\r\n"
        "goto wait\r\n"
        ":clean\r\n"
        # 等满 60 轮还没退（卡死/托盘残留）就强杀，跟安装版卸载同一手；
        # 删 exe 再重试 30 轮：句柄释放有延迟，一次删不掉就放弃会留下删不掉的文件夹
        'taskkill /F /IM "@NAME@" >nul 2>nul\r\n'
        "ping -n 2 127.0.0.1 >nul 2>nul\r\n"
        "set /a M=0\r\n"
        ":delexe\r\n"
        'del /F /Q "@DIR@\\@NAME@" >nul 2>nul\r\n'
        'if not exist "@DIR@\\@NAME@" goto rest\r\n'
        "set /a M+=1\r\n"
        "if !M! GEQ 30 goto rest\r\n"
        "ping -n 2 127.0.0.1 >nul 2>nul\r\n"
        "goto delexe\r\n"
        ":rest\r\n"
        'del /F /Q "@DIR@\\@NAME@.newtmp" >nul 2>nul\r\n'
        'del /F /Q "@DIR@\\_apply_update.bat" >nul 2>nul\r\n'
        'del /F /Q "@DIR@\\.seed_version" >nul 2>nul\r\n'
        'del /F /Q "@DIR@\\uninstall.exe" >nul 2>nul\r\n'
        'rmdir /S /Q "@DIR@\\tools" >nul 2>nul\r\n'
        'rmdir /S /Q "@DIR@\\runtime" >nul 2>nul\r\n'
        'rmdir /S /Q "@DIR@\\assets" >nul 2>nul\r\n'
        'rmdir /S /Q "@DIR@\\updates" >nul 2>nul\r\n'
        'rmdir /S /Q "@DIR@\\logs" >nul 2>nul\r\n'
        'del /F /Q "%USERPROFILE%\\Desktop\\暗区突围无限小助手.lnk" >nul 2>nul\r\n'
        'del /F /Q "%USERPROFILE%\\Desktop\\卸载 暗区突围无限小助手.lnk" >nul 2>nul\r\n'
        'rmdir /S /Q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\暗区突围无限小助手" >nul 2>nul\r\n'
        'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AqHelperQt" /f >nul 2>nul\r\n'
        'reg delete "HKCU\\Software\\AqHelperQt" /f >nul 2>nul\r\n'
        # 通知身份和 aqhelper:// 协议也是程序自己注册的，不清掉会留下指向已删 exe 的死命令
        'reg delete "HKCU\\Software\\Classes\\AppUserModelId\\AQDailySign.LiquidGlass.Helper" /f >nul 2>nul\r\n'
        'reg delete "HKCU\\Software\\Classes\\aqhelper" /f >nul 2>nul\r\n'
        'rmdir "@DIR@" >nul 2>nul\r\n'
        'del /F /Q "%~f0" >nul 2>nul\r\n'
        "exit /b 0\r\n"
    )
    script = (tpl.replace("@DIR@", d)
                 .replace("@NAME@", name)
                 .replace("@PID@", str(pid)))
    with open(bat, "w", encoding="gbk", errors="replace") as f:
        f.write(script)
    return bat


def portable_uninstall():
    """绿色版卸载：先清掉指向自己的开机项/计划任务，再拉起自删脚本。

    返回 (ok, msg)。源码运行一律拒绝——那是仓库，不能删。
    只清「命令确实指向本 exe」的自启项和计划任务，别误删安装版留下的那一份。
    """
    if not getattr(sys, "frozen", False):
        return False, "源码运行模式不能自删（那是代码仓库）"
    exe = os.path.normcase(sys.executable)
    removed = []
    for value, setter in ((BOOTRUN_VALUE, set_bootrun_task), (GUI_VALUE, set_autostart)):
        try:
            cmd = _reg_get_value(value)
            if cmd and os.path.normcase(_cmd_exe_path(cmd)) == exe:
                setter(False)
                removed.append(value)
        except Exception:
            pass
    try:
        xml = sched_query_xml()
        m = re.search(r"<Command>([^<]*)</Command>", xml or "")
        if m and os.path.normcase(_xml_unescape(m.group(1)).strip()) == exe:
            subprocess.run(["schtasks", "/delete", "/tn", SCHED_TASK, "/f"],
                           capture_output=True, timeout=20, creationflags=NO_WINDOW)
            removed.append(SCHED_TASK)
    except Exception:
        pass
    bat = write_self_remove_bat()
    subprocess.Popen(["cmd.exe", "/c", bat], creationflags=NO_WINDOW, close_fds=True)
    return True, "已清掉 %d 项系统设置，退出后自动删除程序文件（config 保留）" % len(removed)


def apply_update_and_restart(new_exe, relaunch_args=""):
    """frozen 模式：写 bat 并拉起它，然后调用方退出进程让 bat 完成替换+重启。"""
    target = sys.executable
    bat = write_apply_bat(new_exe, target, os.getpid(), relaunch_args)
    subprocess.Popen(["cmd.exe", "/c", bat], creationflags=NO_WINDOW,
                     close_fds=True)
    return bat


def update_status_text():
    d = load_settings()
    last = str(d.get("update_last_check") or "").strip()
    skip = str(d.get("update_skip_version") or "").strip()
    s = "当前 v%s" % APP_VERSION
    s += (" · 上次检查 %s" % last[5:16]) if last else " · 还没检查过"
    if skip:
        s += " · 已跳过 v%s" % skip
    return s


# ------------------------------------------------------------------ 商店缓存 / 物品名 / 抓包辅助
_PROP_NAMES = None


def prop_name(iid):
    global _PROP_NAMES
    if not iid:
        return None
    if _PROP_NAMES is None:
        _PROP_NAMES = {}
        try:
            p = os.path.join(ASSETS, "itemdb", "id_name_map.json")
            if os.path.exists(p):
                _PROP_NAMES = json.load(open(p, encoding="utf-8")) or {}
        except Exception:
            _PROP_NAMES = {}
    v = _PROP_NAMES.get(str(iid))
    nm = v.get("name") if isinstance(v, dict) else (v if isinstance(v, str) else None)
    return fix_item_name(nm, iid) if nm else None


def prop_desc(iid):
    """物品描述（id_name_map.json 的 desc 字段），查不到给 ""。"""
    if not iid:
        return ""
    if _PROP_NAMES is None:
        prop_name(iid)      # 顺带加载缓存
    v = _PROP_NAMES.get(str(iid))
    if isinstance(v, dict):
        return str(v.get("desc") or "")
    return ""


def shop_stock_text(remain, total):
    """库存文案，与小程序详情面板同口径：>=70% 非常充足 / >30% 较为充足 / >0 即将售罄 / 0 已售罄。"""
    try:
        remain = int(remain)
        total = int(total)
    except Exception:
        return "非常充足"
    if total <= 0:
        return "非常充足"
    if remain <= 0:
        return "已售罄"
    r = remain / float(total)
    if r >= 0.7:
        return "非常充足"
    if r > 0.3:
        return "较为充足"
    return "即将售罄"


def shop_goods_prices(path, ids, timeout=40):
    """查一批物品的当前市场最低总价（Shop.FindShopGoodsInfo）。

    ids = [{"item_id": ID, "num": 数量}, ...]；返回 {ID(str): 价格(int)} 或 None（失败）。
    返回值已按 num 计总价，直接相加就是「所需物当前市场最低价」。
    """
    if not path or not ids:
        return None
    data = run_tool_json([os.path.join(TOOLS, "aq_shop_price.py"), os.path.abspath(path),
                          "--ids", json.dumps(ids, ensure_ascii=False)], timeout=timeout)
    if not isinstance(data, dict) or not data.get("ok"):
        return None
    prices = data.get("item_price_datas") or {}
    out = {}
    for k, v in prices.items():
        try:
            out[str(k)] = int(v)
        except Exception:
            pass
    return out


def shop_cache_read(openid):
    try:
        p = shop_cache_path(openid)
        if not os.path.exists(p):
            return None, None, None
        d = json.load(open(p, encoding="utf-8"))
        if not isinstance(d, dict):
            return None, None, None
        data = d.get("data")
        if data is not None and not isinstance(data, dict):
            data = None
        return data, d.get("date"), d.get("saved_at")
    except Exception:
        return None, None, None


# ------------------------------------------------------------------ 提示设置（4 类提示 / 后台跑通知）
def tip_shop_key_enabled():
    """提示 1：每日商店手动刷新出钥匙时，在「商店商品」窗口里提示（横幅 + 刷新成功提示里带钥匙名）。默认开。"""
    return bool(load_settings().get("tip_shop_key", True))


def tip_key_popup_enabled():
    """提示 2：一键全自动 / 刷新商店检测到账号有钥匙时，弹窗提醒是什么钥匙。默认开。"""
    return bool(load_settings().get("tip_key_popup", True))


def topmost_mode():
    """窗口置顶策略：\"off\"（默认不置顶）/ \"force\"（强制置顶，压住游戏加加等 topmost 悬浮窗）。"""
    v = str(load_settings().get("window_topmost") or "off").strip().lower()
    return v if v in ("off", "force") else "off"


# ---- Windows 风格自绘通知（右下角）：停留秒数默认 7 秒
WIN_TOAST_SEC_DEF = 7
WIN_TOAST_SEC_MIN, WIN_TOAST_SEC_MAX = 1, 120


def win_toast_sec():
    return norm_ios_toast_sec(load_settings().get("win_toast_sec", WIN_TOAST_SEC_DEF))


def bootrun_notify_style():
    """提示 3/4：后台/开机静默跑完成通知的样式 —— "win"（Windows 系统通知，默认）/ "ios"（iOS 顶部大通知）/ "off"。"""
    v = str(load_settings().get("bootrun_notify") or "win").strip().lower()
    return v if v in ("win", "ios", "off") else "win"


# ---- iOS 顶部大通知：尺寸 / 停留时间（默认 480×92、停 7 秒；设置窗可自由调）
IOS_TOAST_W_DEF, IOS_TOAST_H_DEF, IOS_TOAST_SEC_DEF = 480, 92, 7
IOS_TOAST_W_MIN, IOS_TOAST_W_MAX = 300, 1600
IOS_TOAST_H_MIN, IOS_TOAST_H_MAX = 64, 400
IOS_TOAST_SEC_MIN, IOS_TOAST_SEC_MAX = 1, 120


def _clamp_int(v, lo, hi, default):
    try:
        if isinstance(v, bool):
            raise ValueError("bool")
        n = int(round(float(v)))
        if n != n:          # NaN
            raise ValueError("nan")
    except Exception:
        n = int(default)
    return max(lo, min(hi, n))


def norm_ios_toast_w(v):
    return _clamp_int(v, IOS_TOAST_W_MIN, IOS_TOAST_W_MAX, IOS_TOAST_W_DEF)


def norm_ios_toast_h(v):
    return _clamp_int(v, IOS_TOAST_H_MIN, IOS_TOAST_H_MAX, IOS_TOAST_H_DEF)


def norm_ios_toast_sec(v):
    return _clamp_int(v, IOS_TOAST_SEC_MIN, IOS_TOAST_SEC_MAX, IOS_TOAST_SEC_DEF)


def ios_toast_size():
    """(宽, 高)：iOS 顶部通知尺寸（px），来自 settings 的 ios_toast_w / ios_toast_h。"""
    st = load_settings()
    return norm_ios_toast_w(st.get("ios_toast_w", IOS_TOAST_W_DEF)), \
        norm_ios_toast_h(st.get("ios_toast_h", IOS_TOAST_H_DEF))


def ios_toast_sec():
    """iOS 顶部通知停留秒数（settings 的 ios_toast_sec，默认 7 秒，1~120）。"""
    return norm_ios_toast_sec(load_settings().get("ios_toast_sec", IOS_TOAST_SEC_DEF))


def ios_toast_hold_ms():
    """iOS 顶部通知停留毫秒数（含淡出前展示时间）。"""
    return int(ios_toast_sec()) * 1000


def _toast_esc(x):
    # PowerShell 单引号字符串转义（交给 CreateTextNode，XML 转义由它自己做）
    return "'" + str(x).replace("'", "''") + "'"


def get_foreground_window():
    """当前前台窗口句柄（0=取不到）。用于弹通知后把焦点还给原来的窗口/游戏。"""
    try:
        import ctypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = ctypes.c_void_p
        return int(u.GetForegroundWindow() or 0)
    except Exception:
        return 0


def restore_foreground(hwnd):
    """把前台窗口还给 hwnd（之前记录的前台窗口/游戏），避免弹通知后第一次点击只是抢回焦点。"""
    try:
        if not hwnd:
            return False
        import ctypes
        u = ctypes.windll.user32
        if get_foreground_window() == int(hwnd):
            return True
        u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        u.SetForegroundWindow.restype = ctypes.c_bool
        return bool(u.SetForegroundWindow(ctypes.c_void_p(int(hwnd))))
    except Exception:
        return False


def foreground_is_fullscreen():
    """前台窗口是否全屏（全屏游戏 / 全屏视频）：是的话通知不弹出来挡点击、不抢焦点。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.GetShellWindow.restype = ctypes.c_void_p
        u.GetDesktopWindow.restype = ctypes.c_void_p
        hwnd = int(u.GetForegroundWindow() or 0)
        if not hwnd:
            return False
        if hwnd in (int(u.GetShellWindow() or 0), int(u.GetDesktopWindow() or 0)):
            return False
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        if pid.value == os.getpid():
            return False
        if not u.IsWindowVisible(ctypes.c_void_p(hwnd)) or u.IsIconic(ctypes.c_void_p(hwnd)):
            return False
        cls = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(ctypes.c_void_p(hwnd), cls, 128)
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                         "Windows.UI.Core.CoreWindow"):
            return False
        rect = wintypes.RECT()
        if not u.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            return False

        class _MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        u.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        u.MonitorFromWindow.restype = ctypes.c_void_p
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        u.GetMonitorInfoW.restype = wintypes.BOOL
        mon = u.MonitorFromWindow(ctypes.c_void_p(hwnd), 2)      # MONITOR_DEFAULTTONEAREST
        if not mon:
            return False
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if not u.GetMonitorInfoW(ctypes.c_void_p(mon), ctypes.byref(mi)):
            return False
        mr = mi.rcMonitor
        return (rect.left <= mr.left + 2 and rect.top <= mr.top + 2
                and rect.right >= mr.right - 2 and rect.bottom >= mr.bottom - 2
                and (rect.right - rect.left) >= (mr.right - mr.left) - 4
                and (rect.bottom - rect.top) >= (mr.bottom - mr.top) - 4)
    except Exception:
        return False


# ---- Windows 通知身份（让通知栏/弹窗显示「暗区突围无限小助手」+ 自己的头像，而不是 PowerShell）
TOAST_AUMID = "AQDailySign.LiquidGlass.Helper"
TOAST_DISPLAY_NAME = "暗区突围无限小助手"


def toast_icon_path():
    """通知头像用的 256×256 PNG（复制到 config/toast_icon.png 稳定路径，卸载/退出后通知栏也能取到图）。"""
    src = resource_path("app_icon.png")
    dst = os.path.join(CONFIG_DIR, "toast_icon.png")
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if os.path.exists(src):
            try:
                same = os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)
            except Exception:
                same = False
            if not same:
                shutil.copyfile(src, dst)
    except Exception:
        pass
    if os.path.exists(dst):
        return dst
    return src if os.path.exists(src) else ""


def ensure_toast_identity():
    """在 HKCU 注册本程序的通知身份：AppUserModelId → DisplayName + IconUri（幂等）。

    Windows 按 AUMID 在通知中心/弹窗里显示应用名和头像；不注册就只能借用 PowerShell 的身份。
    """
    try:
        import winreg
        icon = toast_icon_path()
        sub = "Software\\Classes\\AppUserModelId\\" + TOAST_AUMID
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, sub, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, TOAST_DISPLAY_NAME)
            if icon:
                winreg.SetValueEx(k, "IconUri", 0, winreg.REG_SZ, icon)
            try:
                winreg.SetValueEx(k, "ShowInSettings", 0, winreg.REG_DWORD, 1)
            except Exception:
                pass
        return True
    except Exception:
        return False


TOAST_PROTOCOL = "aqhelper"


def _proto_subkey():
    return "Software\\Classes\\" + TOAST_PROTOCOL + "\\shell\\open\\command"


def protocol_cmd():
    """读通知点击协议的当前命令（判断它会不会弹黑窗）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _proto_subkey(), 0, winreg.KEY_READ) as k:
            return str(winreg.QueryValueEx(k, "")[0] or "")
    except Exception:
        return ""


def write_protocol_cmd(cmd):
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _proto_subkey(),
                                0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
        return True
    except Exception:
        return False


def ensure_toast_protocol():
    """注册自定义 URL 协议 aqhelper://，让「通知中心里点这条通知」能拉起本程序。

    Win32 非打包应用没有 COM 激活器，用 protocol 激活是最稳的办法：
    toast 带 activationType="protocol" launch="aqhelper://open"，点击时 Windows
    调 HKCU\\Software\\Classes\\aqhelper\\shell\\open\\command 里的命令。
    """
    try:
        import winreg
        exe, args = launch_cmd("--from-toast")
        cmd = ('"%s" %s' % (exe, args)).strip()
        base = "Software\\Classes\\" + TOAST_PROTOCOL
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, base, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:AQ Helper Protocol")
            winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, base + "\\shell\\open\\command",
                                0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
        return True
    except Exception:
        return False


def _win_notify_icon_uri():
    try:
        from urllib.parse import quote
        icon = toast_icon_path()
        if not icon:
            return ""
        p = os.path.abspath(icon).replace("\\", "/")
        if not p.startswith("/"):
            p = "/" + p
        return "file://" + quote(p, safe="/:")
    except Exception:
        return ""


def send_windows_toast(title, body, timeout=25, quiet=None):
    r"""发一条 Windows 系统通知（WinRT ToastGeneric，用本程序自己的 AUMID / 名称 / 头像）。

    - 通知栏身份：HKCU\Software\Classes\AppUserModelId\<TOAST_AUMID> → DisplayName=暗区突围无限小助手、
      IconUri=config\toast_icon.png；Xml 里再用 appLogoOverride 放同一张头像；
    - 静音：XML 里带 <audio silent="true"/>，不响提示音；
    - quiet（默认自动判断：前台是全屏游戏/视频）：SuppressPopup=true → 只静默进
      通知中心，不在屏幕上弹出来，不会挡住/吃掉游戏里的点击，也不抢焦点；
    - 只做提示，不响应点击动作；消息会留在 Windows 通知中心里。
    返回是否成功交给系统。
    """
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32",
                      "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.exists(ps):
        return False
    ensure_toast_identity()
    ensure_toast_protocol()
    if quiet is None:
        quiet = foreground_is_fullscreen()
    fp = os.path.join(LOG_DIR, "_toast_%d.ps1" % os.getpid())
    xesc = lambda s: (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
                      .replace(">", "&gt;").replace('"', "&quot;")
                      .replace("'", "&apos;"))
    icon_uri = _win_notify_icon_uri()
    img = ('<image placement="appLogoOverride" hint-crop="circle" src="%s"/>' % xesc(icon_uri)
           if icon_uri else "")
    # activationType=protocol：在通知中心点这条通知 → 走 aqhelper:// 协议拉起本程序
    xml = ('<toast activationType="protocol" launch="%s://open">'
           '<visual><binding template="ToastGeneric"><text>%s</text><text>%s</text>%s</binding></visual>'
           '<audio silent="true"/></toast>' % (TOAST_PROTOCOL, xesc(title), xesc(body), img))
    script = (
        '$ErrorActionPreference = "Stop"\n'
        '[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null\n'
        '[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null\n'
        '[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null\n'
        '$doc = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime]::new()\n'
        '$doc.LoadXml(' + _toast_esc(xml) + ')\n'
        '$toast = [Windows.UI.Notifications.ToastNotification]::new($doc)\n'
        + ('$toast.SuppressPopup = $true\n' if quiet else '') +
        '$appId = ' + _toast_esc(TOAST_AUMID) + '\n'
        '[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)\n'
    )
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(fp, "w", encoding="utf-8-sig") as f:
            f.write(script)
        r = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", fp],
                           capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        return r.returncode == 0
    except Exception:
        return False
    finally:
        try:
            os.remove(fp)
        except Exception:
            pass


# ------------------------------------------------------------------ 物品图片（本地图库 + 官方 CDN 缓存）
_ITEM_IMG_INDEX_RAW = None
_ITEM_IMG_INDEX = None
_ITEM_IMG_INDEX_NORM = None
_IMG_MEM_LOCK = threading.Lock()
_IMG_RESOLVE_MEM = {}     # (name, url0) -> 本地路径 / ""（失败）
_IMG_URL_MEM = {}         # url -> 本地路径 / ""（失败）


def _norm_item_name(x):
    return "".join(str(x or "").replace('"', "").replace("'", "").split()).lower()


def _item_img_index():
    """本地图库索引：{物品名: 本地 png 路径} + 归一化名索引（去引号/空格/大小写）。"""
    global _ITEM_IMG_INDEX, _ITEM_IMG_INDEX_NORM
    if _ITEM_IMG_INDEX is None:
        idx, norm = {}, {}
        try:
            p = os.path.join(ASSETS, "item_images", "index.json")
            raw = json.load(open(p, encoding="utf-8"))
            if isinstance(raw, dict):
                for name, rec in raw.items():
                    if not isinstance(rec, dict):
                        continue
                    cat = str(rec.get("cat") or "")
                    fn = os.path.basename(str(rec.get("file") or "").replace("\\", "/"))
                    if not fn:
                        continue
                    fp = os.path.join(ASSETS, "item_images", cat, fn)
                    if os.path.exists(fp):
                        idx[str(name)] = fp
                        norm[_norm_item_name(name)] = fp
        except Exception:
            pass
        _ITEM_IMG_INDEX, _ITEM_IMG_INDEX_NORM = idx, norm
    return _ITEM_IMG_INDEX, _ITEM_IMG_INDEX_NORM


def local_item_image(name):
    """按物品名查本地图库（assets/item_images）→ png 路径 或 None。"""
    nm = str(name or "").strip()
    if not nm:
        return None
    idx, norm = _item_img_index()
    fp = idx.get(nm)
    if fp:
        return fp
    nm2 = nm.strip('"').strip()
    fp = idx.get(nm2)
    if fp:
        return fp
    return norm.get(_norm_item_name(nm))


def fetch_image_file(urls, timeout=12):
    """按候选 URL 依次下载图片，缓存到 assets/shop_cache/img/<md5>.png；返回本地路径或 None（同步，后台线程调用）。"""
    if isinstance(urls, str):
        urls = [urls]
    for u in (urls or []):
        u = str(u or "").strip()
        if not u:
            continue
        if not (u.startswith("http://") or u.startswith("https://")):
            if os.path.exists(u):
                return u
            continue
        with _IMG_MEM_LOCK:
            hit = _IMG_URL_MEM.get(u)
        if hit is not None:
            if hit:
                return hit
            continue
        try:
            import hashlib
            import urllib.request
            d = os.path.join(ASSETS, "shop_cache", "img")
            os.makedirs(d, exist_ok=True)
            fp = os.path.join(d, hashlib.md5(u.encode("utf-8")).hexdigest()[:20] + ".png")
            if os.path.exists(fp) and os.path.getsize(fp) > 64:
                with _IMG_MEM_LOCK:
                    _IMG_URL_MEM[u] = fp
                return fp
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(4 * 1024 * 1024)
            if raw and len(raw) > 64:
                tmp = fp + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(raw)
                os.replace(tmp, fp)
                with _IMG_MEM_LOCK:
                    _IMG_URL_MEM[u] = fp
                return fp
            with _IMG_MEM_LOCK:
                _IMG_URL_MEM[u] = ""
        except Exception:
            with _IMG_MEM_LOCK:
                _IMG_URL_MEM[u] = ""      # 失败也记下，别每次重试
    return None


def resolve_item_image(name=None, urls=None):
    """找物品图：先本地图库（按名），再按 URL 列表下载/缓存。返回本地路径或 None（同步，后台线程调用）。"""
    nm = str(name or "").strip()
    if isinstance(urls, str):
        urls = [urls]
    urls = [str(u).strip() for u in (urls or []) if str(u or "").strip()]
    key = (nm, urls[0] if urls else "")
    with _IMG_MEM_LOCK:
        hit = _IMG_RESOLVE_MEM.get(key)
    if hit is not None:
        return hit or None
    fp = None
    if nm:
        try:
            fp = local_item_image(nm)
        except Exception:
            fp = None
    if not fp and urls:
        try:
            fp = fetch_image_file(urls)
        except Exception:
            fp = None
    with _IMG_MEM_LOCK:
        _IMG_RESOLVE_MEM[key] = fp or ""
    return fp


def invalidate_shop_cache(openid=None):
    """让商店商品缓存失效（永远保留 key_alert_state.json —— 那是各账号钥匙已提醒状态，不是缓存）。
    openid 给定时只删该账号的缓存文件；不给就清整个 shop_cache 下的缓存。"""
    try:
        d = os.path.join(ASSETS, "shop_cache")
        if not os.path.isdir(d):
            return
        if openid:
            files = [os.path.join(d, "%s.json" % openid)]
        else:
            files = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".json")]
        for f in files:
            if os.path.basename(f) == "key_alert_state.json":
                continue
            try:
                if os.path.exists(f):
                    os.remove(f)
            except Exception:
                pass
    except Exception:
        pass


def shop_cache_write(openid, data, date_str=None):
    try:
        p = shop_cache_path(openid)
        date_str = date_str or time.strftime("%Y-%m-%d")
        write_json_atomic(p, {"date": date_str,
                              "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                              "data": data}, indent=None)
    except Exception:
        pass


def decode_unicode_escapes(t):
    try:
        if not t or "\\u" not in t:
            return t
        return t.encode("ascii", "backslashreplace").decode("unicode_escape")
    except Exception:
        return t


def _ps_exe():
    return shutil.which("pwsh") or shutil.which("powershell") or "powershell"


def get_proxy_state():
    """读取当前系统代理设置，抓包结束后原样恢复（别把用户自己的代理关掉）。"""
    st = {"enabled": None, "server": None, "override": None}
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                             0, winreg.KEY_READ)
        for k, name in (("enabled", "ProxyEnable"), ("server", "ProxyServer"), ("override", "ProxyOverride")):
            try:
                st[k] = winreg.QueryValueEx(key, name)[0]
            except FileNotFoundError:
                st[k] = None
        winreg.CloseKey(key)
    except Exception:
        pass
    return st


def restore_proxy_state(st):
    """把 get_proxy_state() 读到的系统代理设置写回去。"""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                             0, winreg.KEY_SET_VALUE | winreg.KEY_READ)
        if st.get("enabled") is not None:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, int(st["enabled"]))
        else:
            try:
                winreg.DeleteValue(key, "ProxyEnable")
            except FileNotFoundError:
                pass
        for k, name in (("server", "ProxyServer"), ("override", "ProxyOverride")):
            if st.get(k) is not None:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(st[k]))
            else:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        winreg.CloseKey(key)
        try:
            import ctypes
            wininet = ctypes.WinDLL("wininet.dll")
            wininet.InternetSetOptionW(0, 39, 0, 0)
            wininet.InternetSetOptionW(0, 37, 0, 0)
        except Exception:
            pass
        return True
    except Exception:
        return False


def _mitm_running():
    """mitmdump / mitmweb / mitmproxy 是否在运行（在跑说明可能正在抓包，别动代理）。"""
    try:
        for exe in ("mitmdump.exe", "mitmweb.exe", "mitmproxy.exe"):
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + exe,
                                "/FO", "CSV", "/NH"],
                               capture_output=True, timeout=15)
            out = (r.stdout or b"").decode("gbk", "replace")
            if exe.split(".")[0].lower() in out.lower():
                return True
    except Exception:
        pass
    return False


def heal_leftover_proxy():
    """启动自愈：上次抓包被强杀会把系统代理留在 127.0.0.1:8080（整个电脑断网）→ 关掉它。

    ★ 同旧 Tk 版：mitmproxy 还在跑就不动（可能是用户自己开着抓包工具）；
      只认「本机 8080」签名，不碰别人的代理设置。
    """
    try:
        st = get_proxy_state()
        if int(st.get("enabled") or 0) != 1:
            return False
        srv = str(st.get("server") or "")
        if not ("127.0.0.1" in srv and "8080" in srv):
            return False
        if _mitm_running():
            return False
        set_system_proxy(False)
        return True
    except Exception:
        pass
    return False


def set_system_proxy(on=True, server="127.0.0.1:8080"):
    """改注册表系统代理 + 通知刷新，返回 (ok, msg)。"""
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
        try:
            import ctypes
            wininet = ctypes.WinDLL("wininet.dll")
            wininet.InternetSetOptionW(0, 39, 0, 0)
            wininet.InternetSetOptionW(0, 37, 0, 0)
        except Exception:
            pass
        return True, ("已开启系统代理 %s" % server) if on else "已关闭系统代理"
    except Exception as e:
        return False, "改代理失败 %r" % (e,)


CAPTURE_REQUIRED = ("openid", "access_token", "acctype")


def capture_path():
    return os.path.join(TOOLS, "capture.jsonl")


def _cookie_from_record(r, since, wrap):
    """从一条抓包记录里取出合格 Cookie；不合格返回 None。

    ★ 与 tools\\aq_capture_cookie.py 保持同一套判定：host 含 ams.game.qq.com
      （comm.ams.game.qq.com 也算）、Cookie 逗号转分号、三个必需字段齐全。
    """
    host = r.get("host") or ""
    if "ams.game.qq.com" not in host:
        return None
    t = r.get("t") or ""
    if since and t and not wrap and t < since:
        return None
    raw = None
    for k, v in (r.get("req_headers") or {}).items():
        if k.lower() == "cookie":
            raw = v
            break
    if not raw:
        return None
    cookie = raw.replace(", ", "; ").replace(",", ";")
    parts = {p.split("=", 1)[0].strip() for p in cookie.split(";") if "=" in p}
    if not all(k in parts for k in CAPTURE_REQUIRED):
        return None
    return t, cookie, host


def wait_for_capture_cookie(since="", timeout=180, interval=2.0,
                            on_tick=None, should_stop=None):
    """开着代理持续等，一出现合格 Cookie 立刻返回 (best, stat)。

    ★ 为什么不再盲等固定秒数：实测 AMS 请求是「操作驱动」而非稳定心跳，
      相邻请求最大空档实测 167 秒，盲等 30/45 秒后只提取一次极易错过。
    ★ 增量读取（记住上次偏移），避免每轮重读整个 5MB 文件；
      文件被轮转变小则从头重扫。
    stat 供上层给「傻瓜引导」：new=本次新增记录数，ams=AMS 条数，
    wechat=小程序流量条数，last_t=最后一条时刻。
    """
    path = capture_path()
    t0 = time.time()
    pos = 0
    best = None
    stat = {"new": 0, "ams": 0, "wechat": 0, "last_t": ""}
    # ★ 跨零点判定：只有「等待过程中时钟真的回绕」才放宽时间过滤。
    #   不能用 since > now 判断——同一天里 since 设在未来也满足该式，会误放行旧记录。
    start_clock = time.strftime("%H:%M:%S")
    prev_wrap = False
    while True:
        wrap = time.strftime("%H:%M:%S") < start_clock
        if wrap and not prev_wrap:
            # 刚跨过零点：之前按旧 since 跳过的字节要重扫一遍，计数也归零重算
            pos = 0
            stat = {"new": 0, "ams": 0, "wechat": 0, "last_t": ""}
        prev_wrap = wrap
        try:
            if os.path.exists(path):
                size = os.path.getsize(path)
                if size < pos:          # 被轮转/清空
                    pos = 0
                if size > pos:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        f.seek(pos)
                        chunk = f.read()
                        pos = f.tell()
                    for line in chunk.splitlines():
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            r = json.loads(line)
                        except Exception:
                            continue
                        t = r.get("t") or ""
                        if since and t and not wrap and t < since:
                            continue
                        stat["new"] += 1
                        if t:
                            stat["last_t"] = t
                        host = r.get("host") or ""
                        if "servicewechat" in host:
                            stat["wechat"] += 1
                        if "ams.game.qq.com" in host:
                            stat["ams"] += 1
                        got = _cookie_from_record(r, since, wrap)
                        if got and (best is None or got[0] >= best[0]):
                            best = got
        except Exception:
            pass
        elapsed = time.time() - t0
        if best is not None:
            return best, stat
        if should_stop is not None and should_stop():
            return None, stat
        if elapsed >= timeout:
            return None, stat
        if on_tick is not None:
            try:
                on_tick(elapsed, stat)
            except Exception:
                pass
        time.sleep(max(0.2, float(interval)))


def kill_conns():
    """断开 QQ/微信 既有连接逼其重建走代理；返回 (ok, msg)。"""
    import ctypes
    tool = os.path.join(TOOLS, "aq_kill_conn.py")
    if not os.path.exists(tool):
        return False, "找不到 aq_kill_conn.py"
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        is_admin = False
    env = tool_env()
    if is_admin:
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
        subprocess.run([_ps_exe(), "-NoProfile", "-Command", ps], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
                       env=env, timeout=120)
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


def detect_mini_program():
    """检测小程序进程是否在运行，返回 (running, 说明)。"""
    try:
        for exe, name in (("WeChatAppEx.exe", "微信小程序容器 WeChatAppEx"), ("QQ.exe", "QQ")):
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


# ------------------------------------------------------------------ 修复和检查
def reseed_bundle():
    """按随包内容强制补回脚本/运行环境/物品库（被杀毒删了、手动删了都能补）。"""
    global PY
    if not getattr(sys, "frozen", False) or BUNDLE_DIR == BASE_DIR:
        return False, "源码运行模式无需释放，脚本就在仓库里"
    try:
        _seed_from_bundle(force=True)
        PY = _pick_py()
        return True, "已按随包内容补回脚本与运行环境"
    except Exception as e:
        return False, "补回失败：%r" % (e,)


def _can_reseed():
    """随包释放这条路走不走得通。源码运行时没有随包副本，reseed 必然失败，
    那就不能把项目标成「可一键修复」——否则点了只会得到一句失败，等于没用。"""
    return bool(getattr(sys, "frozen", False)) and BUNDLE_DIR != BASE_DIR


def _cmd_exe_path(cmd):
    """从 Run 键命令里取第一个路径，用来判断它指向的程序还在不在。"""
    m = re.match(r'\s*"([^"]+)"', cmd or "")
    if m:
        return m.group(1)
    return (cmd or "").strip().split(" ")[0].strip('"')


def _xml_unescape(s):
    return (str(s).replace("&lt;", "<").replace("&gt;", ">")
            .replace("&quot;", '"').replace("&amp;", "&"))


# ---------------------------------------------------------------- 第三方悬浮层
# 帧率 / 录制 / 语音软件会把自己的 DLL 注入到任何有图形活动的进程里（Qt6 自带
# D3D11/DXGI，所以本程序必然中招），它们的 OSD 就画在我们的画面上、挡住标题栏。
# 实测：关玻璃、不 import 玻璃库、禁扩展点 mitigation、进程 ACL 加固都挡不住；
# 唯一能挡的「只允许微软签名 DLL」会连 PySide6 一起挡死。所以这里只做「检测 + 说明」，
# 不置顶、不改渲染、不去动别人的软件。
#
# 名单来源：FiveM 客户端维护的注入模块黑名单
# (citizenfx/fivem → code/client/citicore/FileMapping.Win32.cpp)、公开模块清单，
# 以及本机对 GamePP 的实测。名字写死只用于「叫得出是谁」，认不出的走目录兜底。
OVERLAY_DLLS = {
    "gpp64.dll": "游戏加加 GamePP（硬件监控悬浮条）",
    "gpp32.dll": "游戏加加 GamePP（硬件监控悬浮条）",
    "rtsshooks64.dll": "RivaTuner RTSS（微星小飞机 MSI Afterburner 随附的帧率 OSD）",
    "rtsshooks.dll": "RivaTuner RTSS（微星小飞机 MSI Afterburner 随附的帧率 OSD）",
    "gameoverlayrenderer64.dll": "Steam 游戏内覆盖",
    "gameoverlayrenderer.dll": "Steam 游戏内覆盖",
    "nvspcap64.dll": "NVIDIA App / ShadowPlay 录制覆盖",
    "nvspcap.dll": "NVIDIA App / ShadowPlay 录制覆盖",
    "discordhook64.dll": "Discord 游戏内覆盖",
    "discordhook.dll": "Discord 游戏内覆盖",
    "overlay.x64.dll": "Discord 游戏内覆盖（旧版）",
    "fraps64.dll": "Fraps 帧率显示",
    "fraps.dll": "Fraps 帧率显示",
    "bdcam64.dll": "Bandicam 录制覆盖",
    "bdcam.dll": "Bandicam 录制覆盖",
    "playclawhook64.dll": "PlayClaw 帧率 / 录制覆盖",
    "graphics-hook64.dll": "OBS 游戏捕获钩子",
    "graphics-hook32.dll": "OBS 游戏捕获钩子",
    "owclient.dll": "Overwolf 覆盖",
    "ow-graphics-hook64.dll": "Overwolf 图形钩子",
    "ow-graphics-vulkan.dll": "Overwolf 图形钩子",
    "twitchnativeoverlay64.dll": "Twitch 原生覆盖",
    "mirillisactionvulkanlayer.dll": "Mirillis Action! 录制层",
    "nahimicosd.dll": "Nahimic 音效 OSD",
    "audiodevprops2.dll": "Nahimic / A-Volute 音效 OSD",
    "gtii-osd64.dll": "微星 / Nahimic OSD",
    "gtiii-osd64.dll": "微星 / Nahimic OSD",
    "gfnruntimesdk.dll": "GeForce NOW 覆盖",
    "gm_gametooldll_x64.dll": "联想 Nerve Center / Artery 游戏工具",
    "omen_camera_x64.dll": "惠普 OMEN Gaming Hub",
    "crashhandler64.dll": "Steam 崩溃处理器",
    "avghooka.dll": "AVG 杀毒钩子",
    "hmipcore64.dll": "HideMyIP",
    "ezfrd64.dll": "USB Vibration 力反馈驱动",
}
# 版本号会变、名字带变体的，用子串认
OVERLAY_SUBSTR = (
    ("nvspcap", "NVIDIA App / ShadowPlay 录制覆盖"),
    ("nvppex", "NVIDIA Freestyle 游戏滤镜"),
    ("a-volute", "A-Volute / Nahimic 音效 OSD"),
    ("rtsshooks", "RivaTuner RTSS 帧率 OSD"),
)
# 这些系统 DLL 若从「非 Windows 目录」加载，基本是 ReShade 之类的画质补丁代理
_PROXY_DLLS = ("dxgi.dll", "d3d9.dll", "d3d11.dll", "d3d12.dll", "opengl32.dll")


def _loaded_modules():
    """本进程已加载模块的完整路径。只读自己，不碰别的进程。"""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    # 句柄一律 c_void_p：用默认 int 会 OverflowError
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.EnumProcessModulesEx.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
    psapi.EnumProcessModulesEx.restype = wintypes.BOOL
    psapi.GetModuleFileNameExW.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD]
    psapi.GetModuleFileNameExW.restype = wintypes.DWORD
    h = k32.GetCurrentProcess()
    arr = (ctypes.c_void_p * 2048)()
    need = wintypes.DWORD()
    if not psapi.EnumProcessModulesEx(h, arr, ctypes.sizeof(arr),
                                      ctypes.byref(need), 0x03):
        return []
    n = min(need.value // ctypes.sizeof(ctypes.c_void_p), len(arr))
    buf = ctypes.create_unicode_buffer(1024)
    out = []
    for i in range(n):
        if psapi.GetModuleFileNameExW(h, arr[i], buf, len(buf)):
            out.append(buf.value)
    return out


def _trusted_module_dirs():
    """自己的地盘 + 系统目录。落在这之外的模块才值得看一眼。

    故意不把 Program Files 算进来：第三方工具大多装在那儿，算进来就漏了。
    认不出名字的只当「外来模块」如实列出，不报警，所以多列几个也不吓人。
    """
    dirs = [BASE_DIR, BUNDLE_DIR, ASSETS,
            sys.prefix, sys.base_prefix, os.path.dirname(sys.executable),
            os.environ.get("SystemRoot") or r"C:\Windows"]
    # Qt 插件、随包运行时都在这些目录下，别误报成外来户
    return [os.path.normcase(os.path.normpath(d)) for d in dirs if d]


def scan_overlay_injection():
    """扫本进程被塞进来的第三方模块。

    返回 (known, foreign)：
      known   = 认得出是谁的悬浮层 / 钩子 / 画质代理
      foreign = 认不出、但不在可信目录里的模块（输入法、安全软件等，未必有害）
    每项 {name, path, vendor}。全程只读，不改任何东西。
    """
    known, foreign = [], []
    trusted = _trusted_module_dirs()
    winroot = os.path.normcase(os.path.normpath(
        os.environ.get("SystemRoot") or r"C:\Windows"))
    for path in _loaded_modules():
        base = os.path.basename(path).lower()
        low = os.path.normcase(os.path.normpath(path))
        vendor = OVERLAY_DLLS.get(base)
        if not vendor:
            for frag, name in OVERLAY_SUBSTR:
                if frag in base:
                    vendor = name
                    break
        in_win = low.startswith(winroot + os.sep)
        if not vendor and base in _PROXY_DLLS and not in_win:
            vendor = "画质补丁 / ReShade 之类的图形代理 DLL"
        if vendor:
            known.append({"name": os.path.basename(path), "path": path,
                          "vendor": vendor})
            continue
        if not any(low.startswith(d + os.sep) or low == d for d in trusted):
            foreign.append({"name": os.path.basename(path), "path": path,
                            "vendor": ""})
    return known, foreign


def health_check(repair=False):
    """体检开机 / 后台 / 完整性；repair=True 时对能修的直接修。

    返回 [{group,name,state,detail}]，state ∈ ok/warn/bad/fixed/fail。
    只做注册表、计划任务、文件层面的事，不模拟任何键鼠输入。
    """
    st = load_settings()
    items = []
    # ★ 源码/开发模式下不改开机自启项和计划任务：那会把用户真实安装版的自启命令
    #   改成指向 python + 源码脚本，开机就跑不起来了。只报告，不给修复动作。
    frozen = bool(getattr(sys, "frozen", False))

    def add(group, name, state, detail, fixer=None):
        # fixable 一定要如实带出去：源码模式下的开机/后台项、配置目录不可写等，
        # 本来就没有自动修复动作。UI 若把它们算进「一键修复」，点了只会重新检查一遍，
        # 用户看到的就是「点修复没用」。
        it = {"group": group, "name": name, "state": state, "detail": detail,
              "fixable": fixer is not None}
        if repair and fixer is not None and state in ("warn", "bad"):
            try:
                ok, msg = fixer()
            except Exception as e:
                ok, msg = False, repr(e)
            it["state"] = "fixed" if ok else "fail"
            it["detail"] = detail + " → " + str(msg or "")
        items.append(it)

    # ---------------- 开机（HKCU Run 键）
    for key, value, flag, setter, getter, label in (
            ("run", BOOTRUN_VALUE, "--bootrun --src=boot",
             set_bootrun_task, has_bootrun_task, "开机后自动跑一遍"),
            ("gui", GUI_VALUE, "",
             set_autostart, is_autostart_on, "开机自启动本程序")):
        want = bool(st.get("auto_run_on_boot" if key == "run" else "autostart"))
        has = getter()
        cmd = _reg_get_value(value)
        exp = ('"%s" %s' % launch_cmd(flag)).strip()
        if want and not has:
            add("开机", label, "bad", "开关是开的，注册表自启项却没了（被清理软件删掉或换过目录）",
                (lambda s=setter: s(True)) if frozen else None)
        elif want and has and os.path.normcase(cmd.strip()) != os.path.normcase(exp):
            old = _cmd_exe_path(cmd)
            if not os.path.isfile(old):
                add("开机", label, "bad", "指向的程序已经不存在了：%s" % old,
                    (lambda s=setter: s(True)) if frozen else None)
            elif not frozen:
                # 源码运行时，自启项本来就该指向装好的那份，不是「坏了」，别报异常
                add("开机", label, "ok", "由安装版管着：%s（源码运行不改系统设置）" % old)
            else:
                add("开机", label, "bad", "命令是旧版或指向别的程序，通知会分不清开机跑/后台跑",
                    (lambda s=setter: s(True)))
        elif (not want) and has:
            add("开机", label, "warn", "开关是关的，注册表里却还留着自启项",
                (lambda s=setter: s(False)) if frozen else None)
        else:
            add("开机", label, "ok", "已开启，命令正确" if want else "未开启（符合你的设置）")

    # ---------------- 后台（Windows 计划任务）
    mode = str(st.get("schedule_mode") or "default").lower()
    xml = sched_query_xml()
    sargs = (mode, st.get("schedule_start") or "08:00",
             st.get("schedule_end") or "23:00",
             st.get("schedule_interval_min") or 60,
             bool(st.get("schedule_popup", False)))
    if mode == "off":
        if xml is None:
            add("后台", "定时后台跑", "ok", "已关闭，计划任务也不在")
        elif "<Enabled>false</Enabled>" in xml:
            add("后台", "定时后台跑", "ok", "已关闭（任务保留但已停用）")
        else:
            add("后台", "定时后台跑", "warn", "设置是关的，计划任务却还在生效",
                (lambda: sched_apply("off")) if frozen else None)
    elif xml is None:
        add("后台", "定时后台跑", "bad", "设置开着，计划任务却不存在（被删或被优化软件清掉）",
            (lambda: sched_apply(*sargs)) if frozen else None)
    elif "<Enabled>false</Enabled>" in xml:
        add("后台", "定时后台跑", "bad", "计划任务被停用了，到点不会跑",
            (lambda: sched_apply(*sargs)) if frozen else None)
    else:
        m = re.search(r"<Command>([^<]*)</Command>", xml)
        task_exe = _xml_unescape(m.group(1)).strip() if m else ""
        cur_exe = launch_cmd("")[0]
        need_tag = ("--bootrun" in xml and "--src=sched" not in xml
                    and not bool(st.get("schedule_popup", False)))
        if task_exe and os.path.normcase(task_exe) != os.path.normcase(cur_exe):
            if not frozen and os.path.isfile(task_exe):
                add("后台", "定时后台跑", "ok",
                    "由安装版管着：%s（源码运行不改计划任务）" % task_exe)
            else:
                add("后台", "定时后台跑", "bad",
                    "任务启动的不是当前这个程序：%s" % task_exe,
                    (lambda: sched_apply(*sargs)) if frozen else None)
        elif need_tag:
            add("后台", "定时后台跑", "warn", "任务是旧版，完成通知分不清后台跑/开机跑",
                (lambda: sched_apply(*sargs)) if frozen else None)
        else:
            add("后台", "定时后台跑", "ok", sched_status_text())

    # ---------------- 完整性
    missing = [n for _, n in TASKS if not os.path.isfile(os.path.join(TOOLS, n))]
    if missing:
        _tail = "缺 %d 个：%s" % (len(missing), "、".join(missing))
        if _can_reseed():
            add("完整性", "业务脚本", "bad", _tail, reseed_bundle)
        else:
            add("完整性", "业务脚本", "bad",
                _tail + "（源码运行没有随包副本可释放，得手动把仓库 tools 里的这几个脚本补回来）")
    else:
        add("完整性", "业务脚本", "ok", "签到 / 刷新商店 / 领取任务 / 活跃度 四个脚本齐全")

    if getattr(sys, "frozen", False):
        if os.path.isfile(os.path.join(BASE_DIR, "runtime", "aq-helper.exe")):
            add("完整性", "内置 Python 运行环境", "ok", "随包运行时在位")
        else:
            borrowed = shutil.which("python") or shutil.which("py")
            add("完整性", "内置 Python 运行环境", "bad",
                "随包运行时缺失" + ("，暂时借用系统 Python（换台没装 Python 的电脑就跑不了）"
                                    if borrowed else "，系统也没装 Python → 任务全都跑不了"),
                reseed_bundle if _can_reseed() else None)
        lost = [n for n in ("itemdb", "item_names.json")
                if not os.path.exists(os.path.join(ASSETS, n))]
        if lost:
            add("完整性", "物品库", "bad", "缺：" + "、".join(lost),
                reseed_bundle if _can_reseed() else None)
        else:
            add("完整性", "物品库", "ok", "物品图片索引与名称表在位")
        stamp = os.path.join(BASE_DIR, ".seed_version")
        try:
            got = open(stamp, encoding="utf-8").read().strip()
        except Exception:
            got = ""
        if got != APP_VERSION:
            add("完整性", "脚本与主程序版本一致", "bad",
                "主程序 v%s，释放出来的脚本却是 %s（升级没释放完）" % (APP_VERSION, got or "未知版本"),
                reseed_bundle if _can_reseed() else None)
        else:
            add("完整性", "脚本与主程序版本一致", "ok", "都是 v%s" % APP_VERSION)
    else:
        add("完整性", "内置 Python 运行环境", "ok", "源码运行模式，用当前解释器")

    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        probe = os.path.join(CONFIG_DIR, "_health_probe.tmp")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        add("完整性", "配置目录可写", "ok", CONFIG_DIR)
    except Exception as e:
        add("完整性", "配置目录可写", "bad",
            "写不进去，Cookie 和设置会存不住：%r（换个非系统保护目录，或别放在只读盘）" % (e,))

    try:
        p = get_proxy_state()
        srv = str(p.get("server") or "")
        if (int(p.get("enabled") or 0) == 1 and "127.0.0.1" in srv
                and "8080" in srv and not _mitm_running()):
            add("完整性", "抓包遗留的系统代理", "bad",
                "系统代理还停在 %s，会让整机断网" % srv,
                lambda: (heal_leftover_proxy(), "已关闭遗留代理"))
        else:
            add("完整性", "抓包遗留的系统代理", "ok", "没有遗留")
    except Exception:
        pass

    junk = [p for p in (os.path.join(BASE_DIR, "_apply_update.bat"),
                        os.path.join(BASE_DIR, os.path.basename(sys.executable) + ".newtmp"))
            if os.path.isfile(p)]
    junk += glob.glob(os.path.join(UPDATE_DIR, "*.part"))
    if junk:
        def _clean(paths=tuple(junk)):
            done = 0
            for p in paths:
                try:
                    os.remove(p)
                    done += 1
                except Exception:
                    pass
            return done == len(paths), "清掉 %d/%d 个残留" % (done, len(paths))
        add("完整性", "更新残留文件", "warn",
            "%d 个没清干净的临时文件" % len(junk), _clean)
    else:
        add("完整性", "更新残留文件", "ok", "没有残留")

    u = str(st.get("update_url") or "").strip()
    add("完整性", "自动更新地址", "ok",
        ("自定义：" + u) if u else "留空 → 自动使用官方默认地址")

    # ---------------- 启动命令会不会弹黑窗
    # Run 键 / 通知协议里的解释器如果是控制台子系统（python.exe，或改名成
    # aq-helper.exe 的控制台 python），Windows 直接拉起时会多一个黑窗。
    try:
        targets = []
        for val, label in ((BOOTRUN_VALUE, "开机跑"), (GUI_VALUE, "开机开窗口")):
            c = _reg_get_value(val)
            if c:
                targets.append(("run", val, label, c))
        pc = protocol_cmd()
        if pc:
            targets.append(("proto", "", "点通知拉起", pc))
        bad = [t for t in targets if pe_subsystem(_cmd_exe_path(t[3])) == 3]
        if bad:
            def _fix_console(items=tuple(bad)):
                done = 0
                for kind, name, _label, c in items:
                    new, ch = swap_console_launcher(c)
                    if not ch:
                        continue
                    ok = _reg_set(name, True, new) if kind == "run" else write_protocol_cmd(new)
                    if ok:
                        done += 1
                return done == len(items), "换掉 %d/%d 条里的控制台解释器" % (done, len(items))
            add("完整性", "启动不弹黑窗", "bad",
                "%s 用的是带控制台的解释器，启动时会多弹一个黑窗：%s"
                % ("、".join(t[2] for t in bad), _cmd_exe_path(bad[0][3])),
                _fix_console)
        elif targets:
            add("完整性", "启动不弹黑窗", "ok", "开机跑和点通知都用无控制台方式启动")
    except Exception:
        pass

    # ---------------- 运行环境：第三方悬浮层 / 注入
    # 只报告，不给修复动作：那是别人的软件，我们既没权限也不该去动。
    try:
        known, foreign = scan_overlay_injection()
        if known:
            who = "、".join(sorted({k["vendor"] for k in known}))
            add("运行环境", "第三方悬浮层注入", "warn",
                "有 %d 个第三方模块挂进了本进程：%s。它们会把帧率/温度条画在本程序画面上、"
                "挡住标题栏。这不是本程序的毛病，程序自己也去不掉——"
                "到对应软件里关掉「游戏内悬浮窗 / 硬件监控」，或把 aq-helper.exe 加进它的排除名单。"
                % (len(known), who))
        elif foreign:
            names = "、".join(sorted({f["name"] for f in foreign})[:6])
            add("运行环境", "第三方悬浮层注入", "ok",
                "没有已知悬浮层。另有 %d 个非系统目录的模块（%s%s），"
                "一般是输入法或安全软件，通常不影响界面"
                % (len(foreign), names, " 等" if len(foreign) > 6 else ""))
        else:
            add("运行环境", "第三方悬浮层注入", "ok", "没有第三方模块挂进来")
    except Exception as e:
        add("运行环境", "第三方悬浮层注入", "ok", "这项没查成（%r），不影响其它检查" % (e,))
    return items
