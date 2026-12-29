# -*- coding: utf-8 -*-
"""制造台 · tkinter 内嵌窗口（不依赖浏览器）

数据：
    assets/craft/recipes.json     25 配方 + 247 条研究成果（aq_craft_data.py --update 生成）
    assets/craft/icons/*.png      88 张 48px 物品小图（icon_map.json 提供 名字→文件名）
    assets/craft/img/*.png        25 张 162px 配方图

界面：
    Tab「制造台配方」  按 装备/弹药/药品/战术道具 分四棵树的卡片墙
    Tab「研究成果」    选配方 → 成果类型 → 各档位（每行行首带「涉及物品」的小图标）
"""
import json
import os
import re
import time

import tkinter as tk
from tkinter import ttk

# ---- 配色（与主界面一致）----
C_BG = "#0d1117"
C_PANEL = "#131a24"
C_CARD = "#111823"
C_BORDER = "#232b36"
C_TEXT = "#c9d1d9"
C_DIM = "#6b7787"
C_ACCENT = "#e8722a"
C_BLUE = "#9fc3ff"

FONT = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 9, "bold")
FONT_S = ("Microsoft YaHei UI", 8)

# ★ 单例：重复点「🔬 科技树」时不重复建窗口、不重复加载（一次约 500ms）
_INSTANCE = None

# 品质 / 等级配色（★ 由高到低：红 > 金 > 紫 > 蓝 > 绿 > 灰）
QCOLOR = {6: "#ff3b30",   # 红 —— 最高
          5: "#ffb400",   # 金
          4: "#b06bff",   # 紫
          3: "#4a9eff",   # 蓝
          2: "#4cd964",   # 绿
          1: "#9aa4b2"}   # 灰 —— 最低

# 「减少消耗 XX ×1」「额外获得 XX ×2」「额外消耗 XX ×3」
# ★ 数量必须落在条目末尾（后面是顿号/句号/行尾），否则「5.7×28毫米 L191子弹 ×120」
#   会把第一个 × 当成数量分隔符，名字被截成「5.7」、数量变成「28」。
#   弹药口径普遍带 ×（5.7×28 / 7.62×39 / 9×19 / 12×70），必须靠这个前瞻回溯到真名。
RE_ITEM = re.compile(r"(?:减少消耗|额外获得|额外消耗|额外产出)\s*([^，,。]+?)\s*[×x]\s*(\d+)\s*(?=[，,。；;\n]|$)")


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _find_craft_dir(base_dir):
    """按优先级找数据目录：frozen 的 _MEIPASS → 程序目录/craft_data → 工作区/assets/craft"""
    import sys
    cands = []
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        cands += [os.path.join(mp, "craft_data"), os.path.join(mp, "assets", "craft")]
    if base_dir:
        cands += [os.path.join(base_dir, "craft_data"),
                  os.path.join(base_dir, "assets", "craft")]
    try:
        exedir = os.path.dirname(os.path.abspath(sys.executable))
        cands += [os.path.join(exedir, "craft_data"),
                  os.path.join(exedir, "assets", "craft")]
    except Exception:
        pass
    for c in cands:
        if os.path.isfile(os.path.join(c, "recipes.json")):
            return c
    return cands[-1] if cands else "."


class _DarkSB(tk.Canvas):
    """自绘深色滚动条。

    ★ 实测（2026-12-03 截图验证）：Windows 上 ttk.Scrollbar 走 vista 原生绘制，
      经典 tk.Scrollbar 也一样被系统主题接管 —— 两者的 bg/troughcolor 设了等于没设，
      深色界面里依旧是一条刺眼的白带。而全局 theme_use('clam') 会连带改掉主程序
      54 处 ttk 控件的外观。所以这里用 Canvas 自己画，颜色 100% 可控。

    对外只暴露 set(lo, hi)，可直接挂 canvas 的 yscrollcommand / xscrollcommand。
    """
    W = 10
    C_TROUGH = "#0d131c"
    C_THUMB = "#2b3542"
    C_THUMB_HI = "#3d4d61"

    def __init__(self, parent, orient, command):
        self.orient = orient
        self.command = command
        kw = dict(bg=self.C_TROUGH, highlightthickness=0, bd=0)
        if orient == "vertical":
            super().__init__(parent, width=self.W, height=1, **kw)
        else:
            super().__init__(parent, width=1, height=self.W, **kw)
        self.lo, self.hi = 0.0, 1.0
        self._grab = None
        self._thumb = self.create_rectangle(0, 0, 0, 0,
                                            fill=self.C_THUMB, outline="")
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<Enter>",
                  lambda e: self.itemconfigure(self._thumb, fill=self.C_THUMB_HI))
        self.bind("<Leave>",
                  lambda e: self.itemconfigure(self._thumb, fill=self.C_THUMB))

    def set(self, lo, hi):
        try:
            self.lo, self.hi = float(lo), float(hi)
        except Exception:
            return
        self._redraw()

    def _len(self):
        return (self.winfo_height() if self.orient == "vertical"
                else self.winfo_width())

    def _redraw(self):
        L = self._len()
        if L <= 1:
            return
        lo, hi = max(0.0, self.lo), min(1.0, self.hi)
        if hi - lo >= 0.999:
            self.coords(self._thumb, 0, 0, 0, 0)   # 内容没超出 → 不显示滑块
            return
        a, b = lo * L, hi * L
        if b - a < 24:                             # 最小滑块长度，保证抓得住
            mid = (a + b) / 2.0
            a = max(0.0, min(mid - 12, L - 24))
            b = a + 24
        if self.orient == "vertical":
            self.coords(self._thumb, 2, a, self.W - 2, b)
        else:
            self.coords(self._thumb, a, 2, b, self.W - 2)

    def _pos(self, e):
        return e.y if self.orient == "vertical" else e.x

    def _on_click(self, e):
        L = self._len()
        if L <= 1:
            return
        p = self._pos(e)
        a, b = self.lo * L, self.hi * L
        if a <= p <= b:
            self._grab = p - a                     # 点在滑块上：记抓取偏移
        else:
            self._grab = (b - a) / 2.0             # 点在槽上：跳过去居中
            self._move(p - self._grab, L)

    def _on_drag(self, e):
        if self._grab is None:
            return
        self._move(self._pos(e) - self._grab, self._len())

    def _move(self, a, L):
        span = max(0.0, min(1.0, self.hi - self.lo))
        denom = max(1e-6, L * (1.0 - span))
        lo = max(0.0, min(1.0 - span, a / denom))
        try:
            self.command("moveto", lo)
        except Exception:
            pass


class CraftTree:
    def __init__(self, parent, base_dir, theme=None, on_log=None):
        self.base = base_dir
        self.on_log = on_log
        self.craft = _find_craft_dir(base_dir)
        d = _load_json(os.path.join(self.craft, "recipes.json"), {})
        self.recipes = d.get("recipes") or []
        self.iconmap = _load_json(os.path.join(self.craft, "icons", "icon_map.json"), {})
        self.imgs = {}          # (名字, 尺寸) -> PhotoImage（必须保引用）
        self._srcimgs = {}      # 路径 -> 原始 PhotoImage（避免每次缩放都读盘解码）
        self._cw = {}           # 字体 -> (Font, {词: 像素宽})，自己折行用
        self._bgimgs = {}       # (kx, ky) -> 渐变底图（单独存，不污染 imgs 计数）
        self._cards = []        # 档位卡命中矩形 [(x1,y1,x2,y2,tag,body,kcol,sh)]
        self._hover = None      # 当前悬停的卡片下标
        self._zoom = 1.0        # 科技树缩放的目标值（滚轮同步登记，外部/测试直接读它）
        self._zoom_shown = 1.0  # 渲染值：由过渡动画逐帧逼近 _zoom（见 _zoom_anim_tick）
        self._zoom_job = None   # 过渡动画的下一帧任务（after id）
        self._zoom_anchor = None
        self._dx_shown = 0      # 上一帧实际应用的水平居中偏移
        self._zoom_t = 0.0      # 上一帧落地时刻
        self._z_hist = []       # [(时刻, 格数)] 滑动窗口（缩放速度自适应用）
        self._anim_from = 1.0   # 动画起点（渲染值）
        self._anim_start = 0.0  # 动画起始时刻
        self._anim_dur = 0.17   # 本次动画总时长（秒）
        self._z_last = 0.0
        self._z_raw_ms = 0          # e.time 基准（毫秒），与 monotonic 各记各的      # 上一格滚轮时刻（按间隔判速度）
        self._z_gaps = []       # 最近几格的间隔（取平均判速度）
        self._z_boost = 1.0     # 平滑后的加速倍数
        self._z_step = 0        # 上一格的缩放方向（+1 放大 / -1 缩小），变向就清零加速
        self._z_fresh = False   # True = 这一格是新一段滑动的起点，不吃加速
        self._rendering = False  # 正在重绘（挡滚动回调重入）
        self._rr_job = None      # 待补画的裁剪重绘
        self._vis = None         # 上次重绘时的视口原点
        self._wacc = {}          # 分区滚轮 delta 累积（触控板小 delta 用）
        self._recipe_built = False   # 配方墙懒构建标志
        self.cur_recipe = self.recipes[0] if self.recipes else None
        self.cur_type = "全部"

        # ★ 滚轮灵敏度从 config\settings.json 读（设置窗口里能调慢/标准/快）
        try:
            import json as _json
            _p = os.path.join(base_dir, "config", "settings.json")
            with open(_p, encoding="utf-8") as _f:
                _zs = float((_json.load(_f) or {}).get("zoom_sensitivity", 0.01) or 0.01)
            if 0.002 <= _zs <= 0.05:
                self.Z_PER_NOTCH = _zs
        except Exception:
            pass

        self.win = tk.Toplevel(parent)
        self.win.title("🔬 制造台")
        self.win.configure(bg=C_BG)
        try:
            ico = os.path.join(base_dir, "app.ico")
            if os.path.exists(ico):
                self.win.iconbitmap(default=ico)
        except Exception:
            pass

        self._place(parent)
        self._build()

    def _on_destroy(self, e):
        if e.widget is self.win:
            try:
                if self._zoom_job is not None:
                    self.win.after_cancel(self._zoom_job)
                    self._zoom_job = None
            except Exception:
                pass
            try:
                self.win.unbind_all("<MouseWheel>")
            except Exception:
                pass

    # ---------- 定位（与主界面 _place_child 同规则）----------
    def _place(self, parent):
        W, H = 1120, 780
        try:
            parent.update_idletasks()
            rx, ry = parent.winfo_rootx(), parent.winfo_rooty()
            rw, rh = parent.winfo_width(), parent.winfo_height()
            if rw < 200:
                rw, rh = 1000, 700
            x = rx + (rw - W) // 2
            y = ry + (rh - H) // 2
            sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
            x = max(8, min(x, sw - W - 16))
            y = max(8, min(y, sh - H - 56))
            self.win.geometry("%dx%d+%d+%d" % (W, H, x, y))
        except Exception:
            self.win.geometry("%dx%d" % (W, H))
        # ★ 不要 transient(parent)：transient 的副作用是「父窗口最小化时
        #   子窗口一起被隐藏 / 跟着收起」，用户明确反馈过这个问题。
        #   改为独立窗口 + 关窗时只销毁自己，主窗口收起时不理会。
        self.win.minsize(900, 620)

    # ---------- 图片 ----------
    @staticmethod
    def _fit_img(img, size):
        """把 img 缩到约 size 像素。

        ★ tk 只有整数 zoom / subsample。原来单用 subsample(f) 只能整倍**缩小**：
          配方图原图 104px，要 68 只能得到 52，要 170（放大 2.5×）反而退回 104，
          图标 48px 同理 —— 缩放时图片尺寸台阶式跳变，跟字号对不上。
          改成 zoom(zn) + subsample(sd) 的有理数逼近，误差可控在几像素内。
        """
        w = img.width()
        if w <= 0 or size <= 0:
            return img
        best = None
        for sd in range(1, 9):
            zn = max(1, int(round(size * sd / float(w))))
            if zn > 8:                      # 封顶，避免放大出巨图吃内存
                continue
            err = abs(w * zn / float(sd) - size)
            key = (round(err, 3), zn * sd)  # 误差优先，其次取小倍数
            if best is None or key < best[0]:
                best = (key, zn, sd)
        if best is None:
            return img
        _k, zn, sd = best
        out = img
        if zn > 1:
            out = out.zoom(zn, zn)
        if sd > 1:
            out = out.subsample(sd, sd)
        return out

    def _src_img(self, path):
        """原始图只读盘解码一次。★ 以前每个新尺寸都 tk.PhotoImage(file=...)
        重新解码 PNG，缩放时逐档缓存未命中 → 每档多花 100ms 以上。
        """
        im = self._srcimgs.get(path)
        if im is None:
            im = tk.PhotoImage(file=path)
            self._srcimgs[path] = im
        return im

    def pic(self, name, size):
        """取物品小图（已按 size 缩放），失败返回 None"""
        key = (name, size)
        if key in self.imgs:
            return self.imgs[key]
        fn = self.iconmap.get(name)
        if not fn:
            return None
        p = os.path.join(self.craft, "icons", fn)
        if not os.path.exists(p):
            return None
        try:
            img = self._fit_img(self._src_img(p), size)
            self.imgs[key] = img
            return img
        except Exception:
            return None

    def recipe_pic(self, fid, size=44):
        key = ("@recipe%d" % fid, size)
        if key in self.imgs:
            return self.imgs[key]
        p = os.path.join(self.craft, "img", "img_%s.png" % fid)
        if not os.path.exists(p):
            return None
        try:
            img = self._fit_img(self._src_img(p), size)
            self.imgs[key] = img
            return img
        except Exception:
            return None

    # ---------- 主体 ----------
    def _build(self):
        # 顶栏
        top = tk.Frame(self.win, bg="#10161f", height=48)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="🔬 制造台", bg="#10161f", fg="#fff",
                 font=("Microsoft YaHei UI", 12, "bold")).pack(side="left", padx=16)
        tk.Label(top, text="%d 个配方 · %d 条研究成果"
                 % (len(self.recipes),
                    sum(len(r.get("affixList") or []) for r in self.recipes)),
                 bg="#10161f", fg="#8fb4e8", font=FONT_S).pack(side="left")

        # 两个 tab 按钮
        tabbar = tk.Frame(self.win, bg=C_BG)
        tabbar.pack(fill="x", padx=12, pady=(8, 0))
        self.tab_btns = {}
        for key, text in (("recipe", "🌳 制造台配方"), ("research", "🔬 研究成果")):
            box = tk.Frame(tabbar, bg=C_PANEL, cursor="hand2")
            box.pack(side="left", padx=(0, 4))
            topbar = tk.Frame(box, bg=C_PANEL, height=2)   # 选中时变橙的顶线
            topbar.pack(fill="x")
            lb = tk.Label(box, text=text, font=FONT_B, bg=C_PANEL, fg=C_DIM,
                          padx=18, pady=6, cursor="hand2")
            lb.pack()
            for w in (box, lb):
                w.bind("<Button-1>", lambda e, k=key: self._switch(k))
            self.tab_btns[key] = (box, topbar, lb)

        self.body = tk.Frame(self.win, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=12, pady=8)

        self.page_recipe = tk.Frame(self.body, bg=C_BG)
        self.page_research = tk.Frame(self.body, bg=C_BG)

        self._cur_tab = "recipe"
        self.recipe_canvas = None
        self.tree_canvas = None
        self._build_recipe_page()
        self._build_research_page()
        self._switch("recipe")
        # ★ 这里原来还有一句 self._set_type("全部")，会**再渲染一遍配方墙**
        #   （_switch → 懒构建已经画过了），实测白花 234ms。
        #   cur_type 在 __init__ 里已经是「全部」，类型按钮配色由 _set_type(render=False)
        #   在 _build_recipe_page 里设好，所以只需重刷一次配色、不重画卡片。
        self._set_type("全部", render=False)
        # ★ 滚轮：bind_all 才收得到（子控件不冒泡），按鼠标位置判断窗口归属
        self.win.bind_all("<MouseWheel>", self._wheel, add="+")
        self.win.bind("<Destroy>", self._on_destroy)

    def _switch(self, key):
        self._cur_tab = key
        for k, tb in self.tab_btns.items():
            box, topbar, lb = tb
            if k == key:
                box.configure(bg=C_BG)
                topbar.configure(bg=C_ACCENT)
                lb.configure(bg=C_BG, fg=C_ACCENT)
            else:
                box.configure(bg=C_PANEL)
                topbar.configure(bg=C_PANEL)
                lb.configure(bg=C_PANEL, fg=C_DIM)
        if key == "recipe":
            # 切走时把缩放动画停掉：树已经看不见，继续每 30ms 重画一遍纯属白烧 CPU
            # （收尾帧不做也没关系，切回来时 _render_tree 会按目标值整画一次）。
            self._zoom_cancel()
            self.page_research.pack_forget()
            self.page_recipe.pack(fill="both", expand=True)
            # ★ 配方墙懒构建：25 张卡 + 图片要 245ms，开窗时用户看的是研究成果，
            #   没必要在开窗路径上先付这笔钱，第一次切过来再画。
            if not self._recipe_built:
                self._recipe_built = True
                self._render_recipe()
        else:
            self.page_recipe.pack_forget()
            self.page_research.pack(fill="both", expand=True)
            # ★ 切到研究成果时立即绘制科技树（否则第一次进来是空白，必须点卡片才画）
            if self.tree_canvas is not None:
                # ★ 首次切过来时页面刚 pack，画布尺寸还是 1x1（几何要等 idle 才算）。
                #   此时 _render_tree 看到的视口是 1x1，裁剪判断会认为「整屏都看不见」，
                #   反而退回全量绘制：实测 392 个 item / 230ms，且 scrollregion 按全量算。
                #   先把布局跑完拿到真实尺寸，再画 → 走视口裁剪（约 100 item）。
                if self.tree_canvas.winfo_width() <= 1:
                    self.win.update_idletasks()
                self._render_detail()
                self._render_tree()

    # ---------- 可滚动容器 ----------
    def _scroll_area(self, parent):
        outer = tk.Frame(parent, bg=C_BG)
        canvas = tk.Canvas(outer, bg=C_BG, highlightthickness=0, bd=0)
        vsb = _DarkSB(outer, "vertical", canvas.yview)
        canvas._sb = vsb
        inner = tk.Frame(canvas, bg=C_BG)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _fit(e):
            # 研究成果 tab 会 delete("all") 把 window item 也删掉，这里要容错
            try:
                canvas.itemconfigure(win_id, width=e.width)
            except Exception:
                pass
        canvas.bind("<Configure>", _fit)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        return outer, inner, canvas

    def _wheel(self, e):
        """滚轮分区派发。★ tkinter 的 <MouseWheel> 不冒泡，绑在子控件上收不到
        （鼠标停在芯片文字上时事件给了 Label，pick_canvas 根本收不到，
        所以上方那排以前只能拖进度条）→ 统一 bind_all + 按屏幕坐标判归属。

        · 上方配方芯片行 → 横向滚动芯片
        · 下方科技树     → 滚轮缩放；按住 Shift 才是上下滚
        · 配方墙 tab     → 上下滚（不变）
        命中哪个区域就只动哪个，三区互不干扰。
        """
        try:
            if not self.win.winfo_exists():
                return
            x, y = e.x_root, e.y_root
            if not self._inside(self.win, x, y):
                return              # 鼠标不在本窗口，交给别人处理
            shift = bool(e.state & 0x0001)

            if self._cur_tab == "research":
                pc = getattr(self, "pick_canvas", None)
                if pc is not None and pc.winfo_exists() and self._inside(pc, x, y):
                    n = self._notches_int("chip", e.delta)
                    if n:
                        pc.xview_scroll(-n, "units")
                    return "break"
                tc = self.tree_canvas
                if tc is not None and tc.winfo_exists() and self._inside(tc, x, y):
                    if shift:                        # Shift = 上下滚（整数格）
                        # ★★ Shift 是「滚动」语义，与缩放动画互斥：
                        #   若上一格的缩放动画还在跑，它的每帧 _zoom_compensate()
                        #   会按锚点重设滚动位置，把这次 Shift 滚过去的位移又拉回来
                        #   —— 实测表现为「Shift 下移偶发无效果」（test_wheel 3 次里挂 1 次）。
                        #   所以这里先结束动画（贴齐目标再画一帧），再滚动。
                        if self._zoom_job is not None:
                            self._zoom_cancel()
                            self._zoom_shown = self._zoom
                            self._render_tree()
                            self._zoom_compensate()
                        n = self._notches_int("treewheel", e.delta)
                        if n:
                            tc.yview_scroll(-n, "units")
                    else:                            # 普通 = 浮点缩放，跟随力度
                        fz = self._notches("treewheel", e.delta)
                        if fz:
                            self._zoom_at(e, -1 if fz > 0 else 1, abs(fz))
                    return "break"
                return
            c = self.recipe_canvas
            if c is not None and c.winfo_exists() and self._inside(c, x, y):
                n = self._notches_int("wall", e.delta)
                if n:
                    c.yview_scroll(-n, "units")
                return "break"
        except Exception:
            pass

    def _notches(self, key, delta):
        """★ 累积 delta，返回**浮点格数**（不再取整）。

        触控板 / 高分辨率滚轮（罗技自由滚轮、Windows 精密触控板）一次滑动会发
        几十个**小 delta**（8、10、40…），而不是标准的 ±120。
        原来每个事件都当一整格：实测连发 20 个 delta=8（合计 160，约 1.3 格）
        直接跳了 8.1 格顶到 250% 上限 —— 观感就是「乱跳 + 卡顿」。

        ★ 2026-12-03 改：返回值从 int 改成 float，而且**每次立刻消费清零**。
        滚动要攒够 120 才动一格（所以另留 _notches_int 按整数累积），
        但缩放不需要攒 —— delta=8 就是 0.067 格 = 0.067%，立刻生效，真正跟手。
        （若这里也累积不清零，返回的是「累计值」，调用方再按增量叠加，
          就把同一段路程算了两遍 —— 实测 160 单位变成 14.95 格。）
        换方向时先清零余量，保证反向立刻响应。
        """
        acc = self._wacc.get(key, 0)
        if acc and (acc > 0) != (delta > 0):
            acc = 0
        acc += delta
        self._wacc[key] = 0          # ★ 全部消费掉，下次从 0 开始
        return acc / 120.0

    def _notches_int(self, key, delta):
        """滚动用：累积 delta 后只返回整数格（不足一格留在余量里）"""
        acc = self._wacc.get(key, 0)
        if acc and (acc > 0) != (delta > 0):
            acc = 0
        acc += delta
        n = int(acc / 120)          # 向零取整，正负都对
        self._wacc[key] = acc - n * 120
        return n

    @staticmethod
    def _inside(w, x, y):
        """屏幕坐标 (x,y) 是否落在控件 w 内"""
        try:
            wx, wy = w.winfo_rootx(), w.winfo_rooty()
            return (wx <= x < wx + w.winfo_width()
                    and wy <= y < wy + w.winfo_height())
        except Exception:
            return False

    # ---------- 缩放 ----------
    # ★ 缩放步进（2026-12-04 用户口径，第六版）：
    #   基准 1% 不变 —— 慢滚就是 1%（小 delta 按比例，更小）。
    #   加速判据：只看最近一格的间隔（gap），用 EWMA 平滑、上爬快回落极慢。
    #   ★ 用户实测落点：大部分停在 135%/155%，180% 极少 —— 说明一次自然滑动
    #     只有 4~6 格，而旧参数要爬到第 5~6 格才吃满，一次滑动结束时还在半坡。
    #     所以把爬坡压到 2~3 格：第 2 格就 ~12%，第 3 格起稳定 18%。
    #     4 格滑动 → 约 160%，6 格 → 约 230%，8 格 → 约 320%。
    #   停手 0.5s 以上，下一格立刻回到 1%（慢滚精度不牺牲）。
    ZMIN, ZMAX = 0.25, 4.00
    Z_PER_NOTCH = 0.01          # 一格滚轮 = ±1%（基准，慢滚就是它）
    Z_BOOST_WINDOW = 0.22       # 超过这个间隔就认为「松手了」：加速清零，下一格回到 1%
                                # （实测快滚时被渲染阻塞顶出的假 gap 上限 149ms，留 47% 余量）
    Z_BOOST_START = 0.080       # 最近几格里最快一格 < 80ms 就算在快滚
    Z_BOOST_FAST = 0.030        # 最快一格 30ms（普通快滚）就吃满加速
    Z_BOOST_SAMPLES = 6         # 历史样本留存条数（判据已改为单格 gap，仅诊断用）
    Z_BOOST_MAX = 20.0          # 加速上限（最快 1% × 20 = 20%/格）
    Z_BOOST_RISE = 0.85         # 上爬速度：2~3 格吃满（一次滑动只有 4~6 格）
    Z_BOOST_FALL = 0.02         # 回落极慢：一次 150ms 卡顿只把倍数拉低 2%
    # ---- 过渡动画（2026-12-05，用户："50%→40% 突跳很僵硬"）----
    #   旧实现：节流 40ms 合并重绘，加速吃满时两帧之间缩放差可达 10~20%，
    #   画面就是「突然跳到某个缩放」。现在滚轮只登记目标值（_zoom），
    #   渲染值（_zoom_shown）由 _zoom_anim_tick 逐帧 ease-out 逼近，
    #   到齐后补一次 full 收尾帧（连左卡一起）。
    #   ★ 帧距实测定 16ms 而不是 30ms：单帧重绘实测 3ms（100%档 149 item）~
    #     11ms（25%档 392 item 全可见），30ms 帧距下快滚（30ms/格）每帧只能
    #     追半格，8 格只画 4 帧、每步 8 个点，看起来仍是「分四段跳」。
    #     16ms 才能跑到 ~60fps，把一步摊成十几帧。★ Windows after 精度 ~15.6ms，
    #     再往下设不会更快。
    #   慢滚精度不受影响：一格 1% 约 7 帧收敛（~110ms），下一格 400ms 后才来。
    Z_ANIM_MS = 16              # 动画帧距（实测单帧 3~11ms，留余量给事件循环）
    Z_ANIM_EASE = 0.45          # 每帧走掉剩余差距的比例（ease-out：先快后慢）
    # ★★ 过渡动画（2026-12-10 定稿：时间轴插值，替代「每帧走固定比例」）：
    #   前几版都失败，根因是「帧速」和「跨度」耦合错了：
    #     · ease 走 gap 的固定比例 → 快滚时目标一直外移，单帧位移忽大忽小（蹦）
    #     · 固定帧速 1.2% → 单格只有 1%，一帧就贴到目标（动画直接消失）
    #   正解 = 经典补间动画：每次动画开始时锁一个「起点→终点 + 总时长」，
    #   之后每帧按 (now-start)/总时长 的进度插值，用 ease-out 曲线。
    #     · 时长随跨度亚线性增长：小跨度给足时间（细腻），大跨度也封顶（不拖）
    #     · 进度是单调的，单帧位移天然连续，不会忽大忽小
    #     · 动画途中目标再变 → 重新锚定起点和时长（无感接续）
    Z_ANIM_MS = 16              # 动画帧距（实测单帧 3~11ms，留余量给事件循环）
    Z_ANIM_BASE_MS = 170        # 基础时长：小幅调整（1 格 1%）走这么久
    Z_ANIM_PER_PCT = 7.0        # 跨度每多 1 个百分点，时长 +7ms
    Z_ANIM_MAX_MS = 620         # 时长上限（甩动半个屏幕也别超过这个）
    Z_ANIM_EASE = 0.45          # 兼容旧代码留的常量（现由 ease-out 曲线替代）
    Z_ANIM_MAX_STEP = 0.013    # ★ 单帧位移硬上限（渲染值的 1.3%）：
    #   无论插值曲线怎么算，一帧最多走这么多。这是「消除跳跃」的机械保险，
    #   也是唯一在「目标被连续推远」时仍然稳的做法（前面所有曲线方案都失败过）。
    Z_ANIM_EPS = 0.0015         # 剩余差距 < 目标×EPS 就贴上去收尾
    # 兼容旧代码里写 ZSTEP 的地方（按 1% 折算的等效指数步长）
    ZSTEP = 1.01

    def _f(self, size, bold=False, z=None):
        """按当前缩放取字体（tk 字号必须整数，下限 6 保证还看得清）。

        ★ 默认读 _zoom_shown（本帧实际渲染值）：动画中间帧的字号跟渲染值走，
          跟目标值走的话帧与帧之间会跳档。
        ★ z 显式传入：左卡（_render_detail）只在收尾帧画、按目标值排尺寸，
          字号必须跟它自己的尺寸基准一致，不能读渲染值。
        """
        n = max(6, int(round(size * (self._zoom_shown if z is None else z))))
        return (("Microsoft YaHei UI", n, "bold") if bold
                else ("Microsoft YaHei UI", n))

    def _update_zoom_label(self):
        lb = getattr(self, "zlabel", None)
        if lb is not None and lb.winfo_exists():
            lb.configure(text="🔍 %d%%" % int(round(self._zoom * 100)))

    # ★ 这里原来有一套「字体预热」：开窗后把整条缩放梯的字号在画布上各画一次，
    #   并把 500 多个词按字号量好。实测对缩放耗时**没有改善**，
    #   却让开窗从 0.6s 变成 6.5s（36 档 × 每档量 500 词）。已整套删除。
    #   教训：预热必须先看收益，别把成本挪到用户最先感知的开窗路径上。

    def _zoom_cancel(self):
        if self._zoom_job is not None:
            try:
                self.win.after_cancel(self._zoom_job)
            except Exception:
                pass
            self._zoom_job = None

    def _zoom_reset(self, e=None):
        self._zoom_cancel()
        if abs(self._zoom - 1.0) < 1e-6 and abs(self._zoom_shown - 1.0) < 1e-6:
            return
        self._zoom = 1.0
        self._zoom_anchor = None
        self._z_hist = []           # 复位时把速度窗口也清空
        self._z_gaps = []
        self._z_last = 0.0
        self._z_raw_ms = 0          # e.time 基准（毫秒），与 monotonic 各记各的
        self._z_boost = 1.0
        self._z_step = 0
        self._z_fresh = False
        self._wacc.clear()          # 滚轮余量也清掉，别把上一段的方向带过来
        # ★ 复位也走过渡动画：从当前渲染值滑回 100%，不再瞬跳。
        #   已停在 100%（渲染值==目标）才直接画；动画已在跑就不重排 after。
        if abs(self._zoom_shown - 1.0) < 1e-6:
            self._render_detail()
            self._render_tree()
            self._zoom_t = time.monotonic()
        else:
            # 复位也走时间轴插值（起点=当前渲染值，终点=1.0）
            span = abs(1.0 - self._zoom_shown) * 100.0
            dur = self.Z_ANIM_BASE_MS + span * self.Z_ANIM_PER_PCT
            self._anim_dur = min(self.Z_ANIM_MAX_MS, dur) / 1000.0
            self._anim_from = self._zoom_shown
            self._anim_start = time.monotonic()
            if self._zoom_job is None:
                self._zoom_job = self.win.after(self.Z_ANIM_MS,
                                                self._zoom_anim_tick)
        self._update_zoom_label()

    def _event_gap(self, e):
        """返回「这一格与上一格的真实间隔」（秒）——判滚速的唯一依据。

        ★★ 2026-12-04 第七修：根因终于找到了。
          前六版全部用 time.monotonic() 在处理滚轮事件时取时间，可它测到的
          不是「用户滚得多快」，而是「上一格重绘完到现在多久」：
          一次重绘 110~150ms 会**同步阻塞事件循环**，于是 30ms/格 的真实滚速
          被记成 140ms/格 的「慢滚」，加速只能靠漏帧那格偶然命中 —— 落点方差
          （143%~291%）就是这么来的。

          正解：用 tkinter 事件自带的 e.time。Windows 下它来自 MSG.time
          （GetMessageTime），是**事件进消息队列的时刻**，不受后续渲染阻塞影响。
          · e.time 有效 → 两格差值即真实滚速（32 位 ms，49.7 天回绕，做取模）；
          · e.time 不可用/不合理（程序生成的事件 time=0）→ 退回 monotonic。
          两套时钟各自记基准（_z_raw_ms / _z_last），绝不混算。
        """
        raw = 0
        try:
            raw = int(getattr(e, "time", 0) or 0)
        except Exception:
            raw = 0
        mono_now = time.monotonic()
        if raw:
            last = getattr(self, "_z_raw_ms", 0)
            self._z_raw_ms = raw
            if last:
                d = raw - last
                if d < 0:                       # 32 位回绕
                    d += 4294967296
                gap = d / 1000.0
                # 合理性校验：1ms~2s 之外说明这个时间戳不是 ms 语义，别信
                if 0.001 <= gap <= 2.0:
                    self._z_last = mono_now      # 同步给回退路径，避免跳变
                    return gap
        last = getattr(self, "_z_last", 0.0)
        gap = mono_now - last if last else 9.9
        # ★ 不要从这里扣「渲染耗时」：试过，会把用户的思考时间一起扣掉
        #   （慢滚 120ms/格 撞上一帧 120ms 就变成 0ms → 被误判成极速，
        #    test_zoom_perf 第 6 组当场抓到 1.33 格滚成 8.75 格）。
        #   回退路径宁可「偏保守不加速」，也不能破坏慢滚 1% 的精度。
        self._z_last = mono_now
        return gap

    def _zoom_at(self, e, step, notches=1.0):
        """滚轮缩放科技树 —— ★ 只登记目标值，重绘交给过渡动画（_zoom_anim_tick）。

        ★ 2026-12-05 改过渡动画（用户："50% 突然跳到 40% 很僵硬"）：
          旧实现是「40ms 节流、合并重绘」，加速吃满时两帧之间缩放差可达 10~20%，
          画面就是硬跳。现在滚轮只登记目标值并启动动画（已在跑就不重排 after），
          渲染值逐帧 ease-out 逼近目标，每帧都做锚点补偿。
          - notches 现在是 **float**（_notches 直接返回 acc/120），
            不再取整 → delta=8 就是 0.067 格，缩放变化 0.067%，真正的连续。
          - 步长改成**线性百分比**：正负 notches × Z_PER_NOTCH（1%）。
            滚得多就变化多（力度直映），滚得少就细微调，不再「必须凑满一格」。
          - 缩放范围放宽到 25%~400%，慢慢滚能滚很久，不会几格就顶到头。

        为什么必须合并重绘：一个 1% 的变化也要重建全部 canvas item + 左卡控件，
        实测 ~117ms。事件来得比重绘快就会积压 → Windows 合成出混合帧（拖影）。
        所以滚轮里只做便宜事（算目标值 + 更新百分比文字），重绘按时间节流。

        ★ 不能用 canvas.scale() 抄近路：它只缩放 item 坐标，**字号和图片尺寸
          不跟着变**，放大后文字还是原来那么大、位置却散开，必然错位。
        """
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        old = self._zoom
        n = float(notches)
        if n <= 0:
            return
        # ★ 基准 1% + 速度自适应加速（2026-12-04 第五版，按「最近几格的最短间隔」判速度）：
        #   慢滚（≥120ms/格）→ 1%；快滚（30ms/格）→ 约 12%；极速 → 12%。
        #   ★ 前四版失败原因（都实测过）：
        #     ① 窗口内攒格数：0.25s 窗口 + 3 格门槛，真实滚速攒不满（快滚只 2.5%）；
        #     ② 瞬时 gap：重绘一帧 15~27ms，gap 忽大忽小，boost 冲到 9 又掉回 1；
        #     ③ 平均 gap：偶发一帧 150ms+ 把均值拉高，加速被打回；
        #     ④ 中位 gap：5 个里坏 2 个（重绘节流本来就会隔一格卡一次）中位数就废了。
        #   最短间隔对卡顿完全免疫：只要最近几格里有一格是快的，就认定在快滚。
        #   停手超过 Z_BOOST_WINDOW 才清历史，下一格回到 1%。
        # ★ 判速度只看「最近一格」的间隔，但用 EWMA 平滑 + 极慢回落：
        #   之前试过最短/平均/中位间隔，都被重绘节流造成的「假快/假慢」骗到
        #   （同一滚速 8 格落点在 143%~291% 之间乱跳）。
        #   现在：gap 小 → 目标倍数高，上爬 0.85（2~3 格吃满）；
        #        gap 大（含重绘卡顿）→ 目标 1，但回落只有 0.02，
        #        一次 150ms 的卡顿只把倍数拉低 2%，下一格立刻拉回。
        #   这样既不依赖多样本统计，也不会被单帧卡顿打回。
        gap = self._event_gap(e)
        # ★ 方向一反转就清零：往上滚到 200% 想往回缩时，第一格绝不能还在吃 20 倍
        #   （否则「往回精调」会一拨就飞回 100%，用户报的「跳档」就是这类）。
        if getattr(self, "_z_step", 0) != step:
            self._z_boost = 1.0
            self._z_step = step
            self._z_fresh = True       # 新一段滑动的起点：这一格就是干净的 1%
        if gap > self.Z_BOOST_WINDOW:      # 真的停过手：清零
            self._z_boost = 1.0
            target = 1.0
        elif gap >= self.Z_BOOST_START:
            target = 1.0
        else:
            k = (self.Z_BOOST_START - gap) / max(1e-6, self.Z_BOOST_START - self.Z_BOOST_FAST)
            target = 1.0 + (self.Z_BOOST_MAX - 1.0) * max(0.0, min(1.0, k))
        cur = getattr(self, "_z_boost", 1.0)
        if getattr(self, "_z_fresh", False):
            # 新一段滑动的第一格不吃加速：否则「刚反向」「刚停手」的那一格会被
            # 0.85 的上爬一步顶到 17 倍，表现为「一拨就飞」（变向尤其刺眼）。
            self._z_fresh = False
            self._z_boost = 1.0
            boost = 1.0
        else:
            rate = self.Z_BOOST_RISE if target > cur else self.Z_BOOST_FALL
            self._z_boost = cur + rate * (target - cur)
            boost = self._z_boost

        delta = n * self.Z_PER_NOTCH * boost
        new = old * (1.0 - delta) if step > 0 else old * (1.0 + delta)
        new = max(self.ZMIN, min(self.ZMAX, new))
        if abs(new - old) < 1e-6:
            return
        # 锚点按【已经画出来的那一帧】取，并把这帧的缩放值一起存进去。
        # ★ 必须存基准值：缩放会落两帧（中间帧 + 尾帧），若每次都拿「当前 _zoom_shown」
        #   当基准，尾帧算出的比例是 1.0，就会把中间帧已经调好的滚动位置又拉回 0
        #   —— 表现为「缩放后鼠标下的内容点没锚住」（test_wheel.py 第 3 组）。
        try:
            self._zoom_anchor = (c.canvasx(e.x), c.canvasy(e.y), e.x, e.y,
                                 self._zoom_shown, getattr(self, "_dx_shown", 0))
        except Exception:
            self._zoom_anchor = None
        self._zoom = new
        self._update_zoom_label()
        # ★★ 过渡动画（2026-12-10 时间轴插值，见 _zoom_anim_tick）：
        #
        #   ★★ 血泪教训：动画期间【绝对不能延长 _anim_dur 而不动 _anim_start】。
        #      进度 p=(now-start)/dur 会因此**倒退**，而 showed = zf+(zt-zf)*e，
        #      p 倒退 → showed 往回缩 → 实测出现 92.97%→85.51% 的剧烈回跳。
        #      第一次踩：把 dur 改成 elapsed+need（想着「给足时间」），
        #      结果每滚一格 p 就重算成更小的值，画面像抽风。
        #
        #   现在的规则：
        #   · 动画进行中且进度还早（p<0.75）→ **只更新终点**，其余一律不动
        #     （p 单调递增，位移连续，视觉上是「目标在变、镜头匀速追」）
        #   · 进度已晚（p≥0.75）或动画没在跑 → **重新锚定**整段
        #     （zf=当前渲染值、t0=now、dur=按新跨度算），避免贴到旧终点再冲
        now = time.monotonic()
        running = self._zoom_job is not None
        late = False
        if running:
            dur = max(1e-3, getattr(self, "_anim_dur", 0.17))
            t0 = getattr(self, "_anim_start", now)
            late = (now - t0) / dur >= 0.75
        if (not running) or late:
            span = abs(new - self._zoom_shown) * 100.0     # 跨度（百分点）
            dur = self.Z_ANIM_BASE_MS + span * self.Z_ANIM_PER_PCT
            self._anim_dur = min(self.Z_ANIM_MAX_MS, dur) / 1000.0
            self._anim_from = self._zoom_shown
            self._anim_start = now
            if not running:
                self._zoom_job = self.win.after(self.Z_ANIM_MS,
                                                self._zoom_anim_tick)

    def _zoom_apply(self, full=True):
        """落一帧。full=True = 收尾帧：渲染值贴齐目标、连左卡一起画（会重排窗口）；
        full=False = 中间帧（兼容旧调用）：只画树。
        """
        if full:
            self._zoom_job = None
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        self._zoom_t = time.monotonic()
        if full:
            self._zoom_shown = self._zoom      # 收尾：渲染值贴齐目标
            self._render_detail()
        self._render_tree()
        self._zoom_compensate()
        # ★ 只在尾帧强制刷一次。中间帧不要 update_idletasks：连发滚轮时它会让
        #   每个事件都真的画一帧（实测 104 格从 78ms 涨到 710ms），而事件循环
        #   空闲时本来就会画。真正要保证的是「补偿在画之前」，不是「立刻画」。
        if full:
            self.win.update_idletasks()
        self._update_zoom_label()

    def _zoom_compensate(self):
        """锚点补偿（抖动修复关键，2026-12-04）：render → 补偿 → 画布重绘，
        一帧就是最终位置，不存在「先甩出去再拉回来」的抖动。

        ★ 过渡动画之后【每一帧】都要补，且补完要把锚点基准推进到本帧
          （ax/ny 用本帧坐标系重新登记，abase 换成本帧渲染值）——
          下一帧的 ratio 才是「相对上一帧」继续算（复利）；
          否则一直拿最老的基准算，中间帧会越画越偏。
        """
        c = self.tree_canvas
        a = self._zoom_anchor
        if a is None or len(a) < 5:
            return
        ax, ay, ex, ey, abase = a[0], a[1], a[2], a[3], a[4]
        dx_base = a[5] if len(a) > 5 else 0
        if abase <= 0:
            return
        try:
            # ★ ratio 必须用「本帧实际画出来的缩放」_zoom_shown：
            #   动画中间帧 shown != 目标 _zoom，按目标算会过冲。
            ratio = self._zoom_shown / abase
            sr = c.cget("scrollregion")
            sr = [float(v) for v in (sr.split() if isinstance(sr, str) else sr)]
            tw, th = sr[2] - sr[0], sr[3] - sr[1]
            # ★ 以视觉原点为准：内容整体是「缩放后再按 dx 居中」的，
            #   直接用 ax*ratio 会漏掉 dx 的变化（缩小到比视口窄时 dx>0，会持续漂）。
            dx_now = getattr(self, "_dx_shown", 0)
            nx = (ax - dx_base) * ratio + dx_now
            ny = ay * ratio
            if tw > 0:
                c.xview_moveto(max(0.0, (nx - ex) / tw))
            if th > 0:
                c.yview_moveto(max(0.0, (ny - ey) / th))
            # 本帧画完 → 锚点基准推进到本帧（nx/ny 就是同一内容点在本帧坐标系的位置）
            self._zoom_anchor = (nx, ny, ex, ey, self._zoom_shown, dx_now)
        except Exception:
            pass

    def _zoom_anim_tick(self):
        """过渡动画的一帧：渲染值向目标 ease-out 逼近，到齐后做一次 full 收尾帧。

        ★ 为什么要把跳变摊成动画：旧节流是「跳过中间帧」，加速吃满时两帧之间
          缩放差可达 10~20%（一格 50%→40%），画面就是硬跳。动画用和旧节流
          相当的帧预算（30ms 一帧、单帧 15~27ms），把同样的变化摊到几帧上，
          每帧都做锚点补偿 —— 同样的 CPU，画面从跳变变成滑动。
        ★ _zoom_job 只在收尾帧（_zoom_apply(True)）才清空，见下面的说明。
        """
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        gap = self._zoom - self._zoom_shown
        if abs(gap) <= self.Z_ANIM_EPS * max(1.0, abs(self._zoom)):
            self._zoom_apply(True)          # 收尾帧：贴齐目标 + 左卡 + 补偿
            return
        self._zoom_t = time.monotonic()
        # ★ 先续帧、再画：_zoom_job 在整个动画期间保持非空 ——
        #   ① 补偿引发的滚动回调看到它非空就不插队补画（_maybe_rerender）。
        #      否则大幅补偿会被当成「滚出余量」，25ms 后 _rr_fire 直接按目标值
        #      整画一帧，快滚时动画被截断成跳变（正是要去掉的那种硬跳）。
        #   ② _zoom_at 看到它非空就不重排 after。
        #   帧距从「上一帧开始」起算，画完剩下的时间留给事件循环收输入。
        try:
            self._zoom_job = self.win.after(self.Z_ANIM_MS, self._zoom_anim_tick)
        except Exception:
            self._zoom_job = None
            return
        prev = self._zoom_shown
        # ★★ 时间轴插值 + 单帧位移硬上限（2026-12-10 最终版）：
        #
        #   前几版全在「怎么算进度」上打转，但真正的病根是：
        #   **任何**插值方案在「目标被滚轮连续推远」时，都会出现一次大位移
        #   （要么重新锚定把跨度从 1% 放大到 50%，要么进度倒退往回缩）。
        #
        #   所以最后加一道机械保险：**单帧位移硬上限**。
        #   无论曲线怎么算，一帧最多走 Z_ANIM_MAX_STEP（渲染值的 1.3%）。
        #   · 单格 1% → 一帧 1% 也没超限，动画照常平滑走完（实测 9 帧）
        #   · 甩滚 50% → 被切成约 38 帧，每帧 1.3%，看起来是连续滑动
        #   代价：甩滚会多花约 0.6s 到位 —— 这是「丝滑」的必然代价，可接受。
        now = time.monotonic()
        dur = max(1e-3, getattr(self, "_anim_dur", self.Z_ANIM_BASE_MS / 1000.0))
        t0 = getattr(self, "_anim_start", now)
        zf = getattr(self, "_anim_from", prev)
        zt = self._zoom
        p = (now - t0) / dur
        if p >= 1.0:
            want = zt
        else:
            want = zf + (zt - zf) * max(0.0, p)
        # 单帧位移硬上限（相对渲染值）
        cap = prev * self.Z_ANIM_MAX_STEP
        step = want - prev
        if step > cap:
            step = cap
        elif step < -cap:
            step = -cap
        self._zoom_shown = prev + step
        # 别越过目标
        if (zt > prev and self._zoom_shown > zt) or \
           (zt < prev and self._zoom_shown < zt):
            self._zoom_shown = zt
        # 中间帧：只画树。prev_zoom 告诉渲染「坐标系相对上一帧缩放了多少」，
        # 裁剪才能按这一帧画完后的视口位置来算（见 _zoom_render_frame）。
        self._zoom_render_frame(prev_zoom=prev)
        self._zoom_compensate()

    # ================= Tab1 配方墙 =================
    def _build_recipe_page(self):
        p = self.page_recipe
        bar = tk.Frame(p, bg=C_BG)
        bar.pack(fill="x", pady=(0, 8))
        self.type_btns = {}
        self.search_var = tk.StringVar()

        tk.Label(bar, text="搜索：", bg=C_BG, fg=C_DIM, font=FONT).pack(side="left")
        ent = tk.Entry(bar, textvariable=self.search_var, font=FONT, width=22,
                       bg=C_PANEL, fg=C_TEXT, insertbackground=C_TEXT,
                       relief="flat", bd=6)
        ent.pack(side="left", padx=(0, 12))
        self.search_var.trace_add("write", lambda *a: self._render_recipe())

        types = ["全部"] + sorted({r.get("type") or "?" for r in self.recipes})
        for t in types:
            b = tk.Button(bar, text=t, font=FONT_S, bd=0, relief="flat",
                          padx=12, pady=4, cursor="hand2",
                          command=lambda x=t: self._set_type(x))
            b.pack(side="left", padx=(0, 4))
            self.type_btns[t] = b
        self._set_type("全部", render=False)

        self.recipe_outer, self.recipe_inner, self.recipe_canvas = self._scroll_area(p)
        self.recipe_outer.pack(fill="both", expand=True)
        # 不在这里画，交给 _switch("recipe") 首次切入时懒构建

    def _set_type(self, t, render=True):
        self.cur_type = t
        for k, b in self.type_btns.items():
            if k == t:
                b.configure(bg=C_ACCENT, fg="#fff", activebackground=C_ACCENT,
                            activeforeground="#fff")
            else:
                b.configure(bg=C_PANEL, fg=C_DIM, activebackground="#1b2430",
                            activeforeground=C_TEXT)
        if render:
            self._render_recipe()

    def _level_label(self, t, lv):
        """等级标题：6 级护甲 / 6 级弹 / 背包；None = 不显示"""
        if lv is None:
            return None
        if lv == 0:
            return "背包"
        if t == "弹药":
            return "%d 级弹" % lv
        if t == "装备":
            return "%d 级护甲" % lv
        return "%d 级" % lv

    def _render_recipe(self):
        for w in self.recipe_inner.winfo_children():
            w.destroy()
        kw = (self.search_var.get() or "").strip().lower()

        # ★ 展示顺序固定，但类型集合不能写死 —— 数据新增类型时也要显示，
        #   否则又会静默丢一批配方（和未分级组被跳过是同一类问题）
        PREF = ["装备", "弹药", "药品", "战术道具"]
        have = {(r.get("type") or "?") for r in self.recipes}
        all_types = [t for t in PREF if t in have] + sorted(have - set(PREF))
        types = [self.cur_type] if self.cur_type != "全部" else all_types
        shown = 0
        for t in types:
            grp = [r for r in self.recipes if (r.get("type") or "") == t]
            if kw:
                grp = [r for r in grp
                       if kw in json.dumps(r, ensure_ascii=False).lower()]
            if not grp:
                continue
            shown += len(grp)

            head = tk.Frame(self.recipe_inner, bg=C_BG)
            head.pack(fill="x", pady=(14, 6))
            tk.Frame(head, bg=C_ACCENT, width=3, height=17).pack(side="left", padx=(2, 6))
            tk.Label(head, text=t, bg=C_BG, fg="#e6edf3",
                     font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
            tk.Label(head, text="%d 个" % len(grp), bg=C_BG, fg=C_DIM,
                     font=FONT_S).pack(side="left", padx=6)

            # ★ 弹药 / 装备 按等级分子组（红>金>紫>蓝… 从高到低）
            #   背包(0) 单独一组叫「背包」；查不到等级(None)的并进最后一组，不写"未分类"
            if t in ("弹药", "装备"):
                subs = {}
                for r in grp:
                    lv = r.get("level")
                    key = lv if isinstance(lv, int) and lv > 0 else (
                        0 if lv == 0 else None)
                    subs.setdefault(key, []).append(r)
                order = sorted([k for k in subs if k and k > 0], reverse=True)
                if 0 in subs:
                    order.append(0)
                if None in subs:
                    order.append(None)
            else:
                subs, order = {None: grp}, [None]

            COLS = 7
            for lv in order:
                items = subs[lv]
                sub = tk.Frame(self.recipe_inner, bg=C_BG)
                sub.pack(fill="x", pady=(6, 0))
                if lv is None:
                    # ★ 未分级配方（药品/战术道具全部 + 部分弹药）以前被
                    #   `if lv is None: continue` 整组跳过 → 整类不显示。
                    #   类型下只有这一组时不加小标题，避免冗余。
                    lbl = "其他" if len(order) > 1 else None
                    col = "#4a5868"
                else:
                    lbl = self._level_label(t, lv)
                    col = QCOLOR.get(min(lv, 6), "#8fb4e8") if lv else "#4a5868"
                if lbl:
                    tk.Label(sub, text="▸", bg=C_BG, fg=col,
                             font=FONT_S).pack(side="left", padx=(16, 4))
                    tk.Label(sub, text=lbl, bg=C_BG, fg=col,
                             font=FONT_B).pack(side="left")
                    tk.Label(sub, text="%d 个" % len(items), bg=C_BG, fg=C_DIM,
                             font=FONT_S).pack(side="left", padx=5)

                grid = tk.Frame(self.recipe_inner, bg=C_BG)
                grid.pack(fill="x")
                for i, r in enumerate(items):
                    self._recipe_card(grid, r, i // COLS, i % COLS)

        if not shown:
            tk.Label(self.recipe_inner, text="没有匹配的配方", bg=C_BG, fg=C_DIM,
                     font=FONT).pack(pady=40)

    def _recipe_card(self, parent, r, row, col):
        card = tk.Frame(parent, bg=C_CARD, bd=0, highlightthickness=1,
                        highlightbackground=C_BORDER, cursor="hand2")
        card._fid = r.get("formula_id")      # 供回归测试清点「哪些配方真的画出来了」
        card.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        parent.grid_columnconfigure(col, weight=1, uniform="c")

        # ★ 右上角等级徽章（弹药=穿甲等级 / 装备=防护等级；红>金>紫>蓝）
        lv = r.get("level")
        if isinstance(lv, int) and lv > 0:
            tk.Label(card, text="L%d" % lv, bg=QCOLOR.get(min(lv, 6), "#8fb4e8"),
                     fg="#0d1117", font=("Microsoft YaHei UI", 7, "bold"),
                     padx=3).place(relx=1.0, rely=0.0, x=-3, y=3, anchor="ne")

        box = tk.Frame(card, bg=C_CARD, height=52, width=52)
        box.pack(pady=(9, 3))
        box.pack_propagate(False)
        img = self.recipe_pic(r.get("formula_id"), 46)
        if img:
            lb = tk.Label(box, image=img, bg=C_CARD, bd=0)
            lb.image = img
            lb.pack()
        else:
            tk.Label(box, text="?", bg=C_CARD, fg=C_DIM, font=FONT).pack()

        tk.Label(card, text=r.get("ShortName") or r.get("Name"),
                 bg=C_CARD, fg="#dfe7ef", font=FONT_B,
                 wraplength=110, justify="center").pack(padx=4)
        tk.Label(card, text="%d 种研究成果" % len(r.get("affixList") or []),
                 bg=C_CARD, fg=C_DIM, font=FONT_S).pack(pady=(1, 7))

        def hover(e, on):
            card.configure(highlightbackground=C_ACCENT if on else C_BORDER,
                           bg="#16202c" if on else C_CARD)
        def pick(e=None):
            self.cur_recipe = r
            self._switch("research")
            self._select_chip(r)
            self._render_tree()
        for w in [card] + list(card.winfo_children()):
            w.bind("<Enter>", lambda e: hover(e, True))
            w.bind("<Leave>", lambda e: hover(e, False))
            w.bind("<Button-1>", pick)

    # ================= Tab2 研究成果树 =================
    def _build_research_page(self):
        p = self.page_research

        # 配方选择（横向可滚动）
        pick_outer = tk.Frame(p, bg=C_BG)
        pick_outer.pack(fill="x", pady=(0, 6))
        self.pick_canvas = tk.Canvas(pick_outer, bg=C_BG, height=52,
                                     highlightthickness=0, bd=0)
        hsb = _DarkSB(pick_outer, "horizontal", self.pick_canvas.xview)
        self.pick_inner = tk.Frame(self.pick_canvas, bg=C_BG)
        self.pick_inner.bind(
            "<Configure>",
            lambda e: self.pick_canvas.configure(scrollregion=self.pick_canvas.bbox("all")))
        self.pick_canvas.create_window((0, 0), window=self.pick_inner, anchor="nw")
        self.pick_canvas.configure(xscrollcommand=hsb.set)
        self.pick_canvas.pack(fill="x")
        hsb.pack(fill="x")
        self.pick_canvas.bind("<Shift-MouseWheel>",
                              lambda e: self.pick_canvas.xview_scroll(
                                  int(-e.delta / 120), "units"))

        # 搜索
        bar = tk.Frame(p, bg=C_BG)
        bar.pack(fill="x", pady=(6, 6))
        tk.Label(bar, text="搜索：", bg=C_BG, fg=C_DIM, font=FONT).pack(side="left")
        self.rsearch = tk.StringVar()
        tk.Entry(bar, textvariable=self.rsearch, font=FONT,
                 bg=C_PANEL, fg=C_TEXT, insertbackground=C_TEXT,
                 relief="flat", bd=6).pack(side="left", fill="x", expand=True,
                                              padx=(0, 10))
        self.rsearch.trace_add("write", lambda *a: self._render_tree())
        self.rcount = tk.Label(bar, text="", bg=C_BG, fg=C_DIM, font=FONT_S)
        self.rcount.pack(side="right")
        # 缩放指示（点一下复位 100%）
        self.zlabel = tk.Label(bar, text="🔍 100%", bg=C_BG, fg=C_ACCENT,
                               font=FONT_S, cursor="hand2")
        self.zlabel.pack(side="right", padx=(0, 10))
        self.zlabel.bind("<Button-1>", self._zoom_reset)
        tk.Label(bar, text="滚轮缩放 · 按住拖动平移 · Shift+滚轮上下滚",
                 bg=C_BG, fg="#4d5866", font=("Microsoft YaHei UI", 8)
                 ).pack(side="right", padx=(0, 10))

        # ★ 左右分栏：左 = 配方详情（固定，不跟着滚），右 = 科技树（可滚）
        body = tk.Frame(p, bg=C_BG)
        body.pack(fill="both", expand=True)

        # ★ 左侧配方卡：贴合内容的紧凑方块 + 垂直居中，右侧连线接进科技树主干
        #   （原来 fill="y" 拉成整根长条，下面一大片空白）
        self.detail = tk.Frame(body, bg=C_PANEL, width=184, height=200,
                               highlightthickness=1,
                               highlightbackground="#2d3a4a")
        self.detail.pack(side="left", anchor="center")
        self.detail.pack_propagate(False)
        self.detail.bind("<Configure>", lambda e: self._draw_link())
        # 顶部 3px 橙条（对齐网页版 .rroot 的 border-top）
        self.detail_bar = tk.Frame(self.detail, bg=C_ACCENT, height=3)
        self.detail_bar.pack(side="top", fill="x")

        # 左卡与树之间的连接段（对齐网页版 .rroot::after 的 30px 横线）
        self.link_gap = tk.Canvas(body, width=26, bg=C_BG,
                                  highlightthickness=0, bd=0)
        self.link_gap.pack(side="left", fill="y")
        self.link_gap.bind("<Configure>", lambda e: self._draw_link())

        # 树外面套一个圆角容器（对齐网页版 .treebox）
        tb = tk.Frame(body, bg="#0d131c", highlightthickness=1,
                      highlightbackground="#1d2632")
        tb.pack(side="left", fill="both", expand=True)
        self.tree_outer, self.tree_inner, self.tree_canvas = self._scroll_area(tb)
        self.tree_outer.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        # 横向进度条：能拖着左右走之后，得看得见自己横到哪了
        self.tree_hsb = _DarkSB(tb, "horizontal", self.tree_canvas.xview)
        self.tree_hsb.pack(side="bottom", fill="x", padx=10, pady=(0, 8))
        # v7 悬停：整块 Canvas 收 Motion / Leave，自己做矩形命中
        self.tree_canvas.bind("<Motion>", self._tree_motion)
        self.tree_canvas.bind("<Leave>", self._tree_leave)
        # ★ 滚轮改成缩放后，上下浏览只剩 Shift+滚轮和滚动条两条路，太别扭。
        #   补「按住左键拖着走」：卡片本身没有点击动作，左键空出来正好做平移。
        self._pan = None
        self.tree_canvas.configure(cursor="fleur")
        self.tree_canvas.bind("<ButtonPress-1>", self._pan_start)
        self.tree_canvas.bind("<B1-Motion>", self._pan_move)
        self.tree_canvas.bind("<ButtonRelease-1>", self._pan_end)
        # v7 背景钉视口：滚动 / 拉伸时重铺重钉
        self.tree_vsb = getattr(self.tree_canvas, "_sb", None)
        self.tree_canvas.configure(yscrollcommand=self._tree_yscroll)
        self.tree_canvas.configure(xscrollcommand=self._tree_xscroll)
        self.tree_canvas.bind("<Configure>", self._tree_resize, add="+")

        self.chips = {}
        for r in self.recipes:
            f = tk.Frame(self.pick_inner, bg=C_PANEL, cursor="hand2",
                         highlightthickness=1, highlightbackground=C_BORDER)
            f.pack(side="left", padx=(0, 6), pady=4)
            kids = [f]
            img = self.recipe_pic(r.get("formula_id"), 26)
            if img:
                il = tk.Label(f, image=img, bg=C_PANEL, bd=0, cursor="hand2")
                il.image = img
                il.pack(side="left", padx=(6, 4), pady=5)
                kids.append(il)
            tl = tk.Label(f, text=r.get("ShortName") or r.get("Name"),
                          bg=C_PANEL, fg=C_DIM, font=FONT_S, cursor="hand2")
            tl.pack(side="left", padx=(0, 10), pady=6)
            kids.append(tl)
            for w in kids:
                w.bind("<Button-1>", lambda e, rr=r: self._select_chip(rr, True))
            f._txt = tl
            self.chips[r.get("formula_id")] = f
        if self.cur_recipe:
            self._select_chip(self.cur_recipe, render=False)

    def _select_chip(self, r, render=False):
        self.cur_recipe = r
        for fid, f in self.chips.items():
            on = (fid == r.get("formula_id"))
            bg = "#1a1207" if on else C_PANEL
            f.configure(bg=bg,
                        highlightbackground=C_ACCENT if on else C_BORDER)
            for w in f.winfo_children():
                try:
                    w.configure(bg=bg)
                except Exception:
                    pass
            try:
                f._txt.configure(fg="#ffb877" if on else C_DIM)
            except Exception:
                pass
        if render:
            self._render_detail()
            self._render_tree()

    # ================= 科技树（Canvas 图形化） =================
    def _render_detail(self):
        """左侧配方卡（网页版 .rroot 的样式）：顶部橙条 / 大图 / 名称 / 一行副标题

        ★ 控件只建一次，之后只 configure —— 销毁重建实测 ~16ms/帧，
          还会连带整个窗口重新 pack，是快速缩放卡顿的主要来源之一。
        """
        if not hasattr(self, "detail") or not self.detail.winfo_exists():
            return
        r = self.cur_recipe
        if not r:
            return
        bar = getattr(self, "detail_bar", None)

        # ★ 左卡跟着科技树一起缩放：宽度/内边距/字号/图片/橙条全部同比，
        #   否则右边放大到 160% 左边还是原尺寸，看着像两套东西。
        z = self._zoom

        def S(v):
            return max(1, int(round(v * z)))

        # ★★ 左卡宽度【固定 184】不跟缩放（抖动修复，2026-12-04）：
        #   原来写成 S(184)=184*zoom，每放大一格左卡就宽 2px，
        #   右树被挤窄 2px → canvas 视口宽每格变一次 → dx 居中量跟着跳
        #   + 缩放锚点补偿分母也变 → 用户看到「小幅抖动 / 快速滚像闪烁」。
        #   左卡内部字号和图片仍然跟随缩放（视觉上还是「一起放大」），
        #   只有外框宽度锁死，保证右树宽度恒定。
        self.detail.configure(width=184)
        if bar is not None and bar.winfo_exists():
            bar.configure(height=max(2, S(3)))
        ui = getattr(self, "_dui", None)
        if ui is None or not ui["pad"].winfo_exists():
            pad = tk.Frame(self.detail, bg=C_PANEL)
            pad.pack(fill="both", expand=True)
            ui = self._dui = {
                "pad": pad,
                "img": tk.Label(pad, bg=C_PANEL, bd=0),
                "name": tk.Label(pad, bg=C_PANEL, fg="#ffffff",
                                 justify="center"),
                "sub": tk.Label(pad, bg=C_PANEL),
                "cnt": tk.Label(pad, bg=C_PANEL, fg=C_DIM),
            }
        pad = ui["pad"]
        pad.pack_configure(padx=S(10), pady=S(14))

        img = self.recipe_pic(r.get("formula_id"), S(68))
        if img:
            ui["img"].configure(image=img)
            ui["img"].image = img
            ui["img"].pack(pady=(S(2), S(8)))
        else:
            ui["img"].pack_forget()

        ui["name"].configure(text=r.get("Name"), font=self._f(11, True, z=z),
                             wraplength=S(158))
        ui["name"].pack()

        lvtxt = self._level_label(r.get("type"), r.get("level")) or ""
        sub = r.get("type") or ""
        if lvtxt:
            sub = "%s · %s" % (sub, lvtxt)
        q = r.get("quality")
        ui["sub"].configure(
            text=sub, font=self._f(8, z=z),
            fg=QCOLOR.get(min(q, 6) if isinstance(q, int) else 0, C_ACCENT))
        ui["sub"].pack(pady=(S(5), 0))

        nb = len(r.get("affixList") or [])
        nk = sum(len(a.get("childrens") or []) for a in r.get("affixList") or [])
        ui["cnt"].configure(text="%d 类 · %d 条" % (nb, nk), font=self._f(8, z=z))
        ui["cnt"].pack(pady=(S(3), 0))

        # ★ 按内容收紧高度。两个坑叠在一起：
        #   ① detail 是 pack_propagate(False)，它的 winfo_reqheight() 只回读
        #      -height 配置值，量它等于没量；
        #   ② 内层 pad 是 Frame，Frame 的请求尺寸要等 idle 的几何遍历才更新，
        #      而帧内 update_idletasks 会强制整窗口重排+重绘（单帧 50→200ms），
        #      不能调。所以**按子控件加总**：Label 的 reqheight 是即时算的。
        try:
            bh = (bar.winfo_reqheight()
                  if bar is not None and bar.winfo_exists() else 0)
            h = bh + 2 * S(14)
            if img:
                h += S(2) + ui["img"].winfo_reqheight() + S(8)
            h += ui["name"].winfo_reqheight()
            h += S(5) + ui["sub"].winfo_reqheight()
            h += S(3) + ui["cnt"].winfo_reqheight()
            self.detail.configure(height=max(S(120), h))
        except Exception:
            pass
        self._draw_link()

    def _elide(self, s, n):
        s = (s or "").strip()
        return s if len(s) <= n else s[:n - 1] + "…"

    # ---------- 自己折行（替代 canvas 的 width= 自动换行）----------
    RE_TOK = re.compile(r"[A-Za-z0-9_.%+\-/]+|\s|.")

    def _wrap(self, text, fnt, width):
        """按像素宽度自己折行，返回带 \\n 的字符串，交给 create_text 时**不传 width**。

        ★ 这是快速缩放卡顿的主因：Tk 对中文长串做 width= 自动换行实测
          0.47~0.87 ms/条，而同样的串不带 width 只要 0.03 ms/条 —— 差 20 倍。
          31 条说明文字 × 每档缩放都要重排 = 每档白等上百毫秒。
          字符/词宽度按字号缓存，折行本身就只是加法。
        英文数字连写当作一个词，不从中间断开；中文逐字断行。
        """
        if not text:
            return ""
        ent = self._cw.get(fnt)
        if ent is None:
            from tkinter import font as tkfont
            ent = (tkfont.Font(font=fnt), {})
            self._cw[fnt] = ent
        f, tbl = ent
        lines, cur, w = [], [], 0
        for tok in self.RE_TOK.findall(text):
            if tok == "\n":
                lines.append("".join(cur))
                cur, w = [], 0
                continue
            tw = tbl.get(tok)
            if tw is None:
                tw = f.measure(tok)
                tbl[tok] = tw
            if cur and w + tw > width:
                lines.append("".join(cur))
                cur, w = [], 0
                if tok.isspace():
                    continue        # 换行处的空格吃掉
            cur.append(tok)
            w += tw
        lines.append("".join(cur))
        return "\n".join(lines)

    # ---------- 说明文字富文本：物资名后嵌小图标（「隔音棉 [图] ×2」）----------
    # ★ 为什么不走 create_text 的字符串：Tk 的文本 item 只能单色、不能嵌图。
    #   要把小图插进「名字」和「×数量」之间，只能自己按像素排版，
    #   每行拆成若干 text + image item。为了不让 item 数暴涨，
    #   同一行里颜色相同的连续文字仍合成一段。
    C_DESC = "#93a3b5"          # 普通说明文字（沿用旧色）
    C_DESC_NAME = "#dbe7f3"     # 物资名（提亮，让眼睛先落在物上）
    C_DESC_QTY = "#79a8e0"      # ×数量（偏蓝，弱于名字强于正文）

    def _rich_tokens(self, text):
        """把一条说明拆成排版单元 [(kind, value, gid)]

        kind: t 普通文本 / n 物资名 / i 物资小图标 / q 数量「×N」
        gid:  同一物资的 n/i/q 共用一个组号，排版时整组不跨行
        """
        raw = []
        last = 0
        gid = 0
        for m in RE_ITEM.finditer(text):
            if m.start() > last:
                raw.append(("t", text[last:m.start()], None))
            if m.start(1) > m.start():
                raw.append(("t", text[m.start():m.start(1)], None))   # 动作词「减少消耗」等
            gid += 1
            raw.append(("n", m.group(1), gid))
            raw.append(("i", m.group(1), gid))
            raw.append(("q", "×" + m.group(2), gid))
            last = m.end()
        if last < len(text):
            raw.append(("t", text[last:], None))
        toks = []
        for kind, val, g in raw:
            if kind == "t":
                for piece in self.RE_TOK.findall(val):
                    toks.append(("t", piece, None))
            else:
                toks.append((kind, val, g))
        return toks

    def _rich_layout(self, text, fnt, width, imsz):
        """按像素宽度排富文本，返回 (rows, rowh)

        rows: 每行 [("t"|"n"|"q", 文本, x) 或 ("i", 名字, x, PhotoImage)]
        rowh: 行高（像素）

        ★ 没图的物资不留空位：图标单元宽度记 0 并直接跳过，
          所以「缺图」只表现为少一枚小图，不会在文字里挖洞。
        """
        ent = self._cw.get(fnt)
        if ent is None:
            from tkinter import font as tkfont
            ent = (tkfont.Font(font=fnt), {})
            self._cw[fnt] = ent
        f, tbl = ent

        def mw(s):
            tw = tbl.get(s)
            if tw is None:
                tw = f.measure(s)
                tbl[s] = tw
            return tw

        toks = self._rich_tokens(text)
        # ① 打包成不可分单元（一个物资的名字+图+数量整组搬行）
        units = []
        i, n = 0, len(toks)
        while i < n:
            kind, val, g = toks[i]
            if g is None:
                units.append(("t", [(kind, val, None)], mw(val)))
                i += 1
                continue
            grp = []
            while i < n and toks[i][2] == g:
                grp.append(toks[i])
                i += 1
            items, gw = [], 0
            for k2, v2, _ in grp:
                if k2 == "i":
                    im = self.pic(v2, imsz)
                    if im:
                        gap = max(2, int(imsz * 0.4))
                        items.append(("i", v2, im, imsz, gap))
                        gw += imsz + gap * 2
                elif k2 == "q":
                    w = mw(v2)
                    items.append(("q", v2, w))
                    gw += w
                else:
                    w = mw(v2)
                    items.append(("n", v2, w))
                    gw += w
            if items:
                units.append(("g", items, gw))

        # ② 逐单元落行
        rowh = max(imsz + 2, f.metrics("linespace"))
        rows, cur, x = [], [], 0
        for u in units:
            if u[0] == "t":
                kind, val, _ = u[1][0]
                w = u[2]
                if cur and x + w > width:
                    rows.append(cur)
                    cur, x = [], 0
                    if val.isspace():
                        continue
                cur.append(("t", val, x))
                x += w
            else:
                items, gw = u[1], u[2]
                if cur and x + gw > width:
                    rows.append(cur)
                    cur, x = [], 0
                for it in items:
                    if it[0] == "i":
                        x += it[4]                  # 图标左侧留白
                        cur.append(("i", it[1], x, it[2]))
                        x += it[3] + it[4]          # 图标本体 + 右侧留白
                    else:
                        cur.append((it[0], it[1], x))
                        x += it[2]
        if cur:
            rows.append(cur)
        return rows, rowh

    def _draw_desc(self, c, x0, y0, fnt, rows, rowh, imsz):
        """把 _rich_layout 排好的行画出来，返回 item id 列表

        ★ 同一行里颜色相同的连续字符必须合成一个 create_text：
          排版单元是按单字切的，一个一个字画会让 31 条说明变成上千个 item，
          缩放重绘直接卡死（实测单帧从 6ms 涨到 20ms+）。
        """
        out = []
        for ri, row in enumerate(rows):
            y = y0 + ri * rowh
            buf, bufx, bufk = [], 0, None

            def flush():
                nonlocal buf, bufx, bufk
                if not buf:
                    return
                col = {"t": self.C_DESC, "n": self.C_DESC_NAME,
                       "q": self.C_DESC_QTY}.get(bufk, self.C_DESC)
                out.append(c.create_text(x0 + bufx, y, text="".join(buf),
                                         fill=col, font=fnt, anchor="nw"))
                buf, bufx, bufk = [], 0, None

            for seg in row:
                if seg[0] == "i":
                    flush()
                    bufk = None
                    _, nm, x, im = seg
                    # ★ 图标先垫一层浅色小方格：物品图大多是暗色军工件，
                    #   直接贴在深色卡面上几乎看不见（实测第一版就是一团黑）。
                    pad = max(1, imsz // 6)
                    bx = x0 + x - pad
                    by = y + rowh // 2 - imsz // 2 - pad
                    bs = imsz + pad * 2
                    out.append(c.create_rectangle(
                        bx, by, bx + bs, by + bs, fill="#8794a4",
                        outline="#c9d3de",
                        width=max(1, int(round(self._zoom_shown // 2)))))
                    out.append(c.create_image(x0 + x, y + rowh // 2, image=im,
                                              anchor="w",
                                              tags=("i%d" % id(im),)))
                    setattr(self, "_k_%d" % id(im), im)
                else:
                    kind, val, x = seg
                    if kind != bufk:
                        flush()
                        buf, bufx, bufk = [val], x, kind
                    else:
                        buf.append(val)
            flush()
        return out

    def _rrect(self, c, x1, y1, x2, y2, r, fill, outline, width=1):
        """圆角矩形"""
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return c.create_polygon(pts, smooth=True, splinesteps=12,
                                fill=fill, outline=outline, width=width)

    def _diamond(self, c, x, y, r, color):
        """实心菱形（品质标记）"""
        c.create_polygon(x, y - r, x + r * 0.72, y, x, y + r,
                         x - r * 0.72, y, fill=color, outline="")

    def _quality_gems(self, c, x, y, qualitys, r=5, gap=13):
        """★ 品质菱形：按 红>金>紫>蓝 降序逐颗上色，返回结束 x"""
        if not qualitys:
            return x
        vals = sorted([v for v in qualitys if isinstance(v, int)], reverse=True)
        for v in vals:
            self._diamond(c, x, y, r, QCOLOR.get(min(v, 6), "#8fb4e8"))
            x += gap
        return x

    def _curve(self, c, x1, y1, x2, y2, color, width=2):
        """平滑连线（两段折线 + smooth）"""
        mx = (x1 + x2) // 2
        return c.create_line(x1, y1, mx, y1, mx, y2, x2, y2,
                             fill=color, width=width, smooth=True,
                             splinesteps=16)

    # ================= v7 视觉增强：渐变 / 投影 / 悬停 =================
    @staticmethod
    def _mix(c1, c2, t):
        """颜色线性插值：t=0 → c1，t=1 → c2"""
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(
            int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

    def _bg_photo(self, kx, ky):
        """渐变底图。Canvas 没有渐变填充，这里用 PhotoImage 逐像素算 radial
        再整数 zoom 放大 —— 整块背景只占 1 个 canvas item，
        比画几百条横条快得多，而且是真正的二维径向渐变（横条只能做出一维）。
        对应网页版 radial-gradient(circle at 20% 0%, #161d29 0%, #0a0e14 55%)
        """
        key = (kx, ky)
        if key in self._bgimgs:
            return self._bgimgs[key]
        # ★ 240×160 底图只算一次。以前每换一个 (kx,ky) 就重算 38400 次 _mix，
        #   纯 Python 逐像素要 100~150ms —— 缩放时左卡变宽→视口变→kx 变，
        #   于是每隔几格就卡一下，这是「快速缩放卡顿」最大的那根尖峰。
        base = getattr(self, "_bgbase", None)
        if base is None:
            BW, BH = 240, 160
            base = tk.PhotoImage(width=BW, height=BH)
            cx, cy = BW * 0.20, 0.0
            rmax = max(BW, BH) * 0.55
            rows = []
            for yy in range(BH):
                dy2 = (yy - cy) ** 2
                rows.append([self._mix("#161d29", "#0a0e14",
                                       (((xx - cx) ** 2 + dy2) ** 0.5) / rmax)
                             for xx in range(BW)])
            base.put(rows)
            self._bgbase = base
        img = base.zoom(kx, ky) if (kx > 1 or ky > 1) else base
        self._bgimgs[key] = img
        return img

    def _paint_bg(self, c, w, h):
        """铺渐变背景。★ 按【视口】尺寸铺，不是按整个 scrollregion ——
        内容高达 2000px 时若按内容铺，视口里只看得到渐变最亮的一小段，
        观感就是一片死黑。配合 _pin_bg 把背景钉在视口，等同
        CSS background-attachment: fixed。
        ★ 背景只打 bg 标签、不打 fg —— 居中平移时不能跟着搬走。
        """
        c.delete("bg")
        w, h = int(w) + 60, int(h) + 60
        kx = max(1, (w + 239) // 240)
        ky = max(1, (h + 159) // 160)
        self._bg_item = c.create_image(0, 0, image=self._bg_photo(kx, ky),
                                       anchor="nw", tags=("bg",))
        c.tag_lower("bg")
        self._pin_bg()

    def _pin_bg(self):
        """把渐变钉回视口左上角，滚动时背景不跟着走"""
        c = self.tree_canvas
        it = getattr(self, "_bg_item", None)
        if c is None or not it or not c.winfo_exists():
            return
        try:
            c.coords(it, c.canvasx(0), c.canvasy(0))
        except Exception:
            pass

    def _draw_link(self):
        """左卡 → 科技树主干的连接线（对齐网页版 .rroot::after）。

        分两段画：左卡与树之间的空隙用 link_gap 这块窄 Canvas，
        树内那段画在 tree_canvas 上并**钉在视口**（左卡不滚动，线也不能滚）。
        y 一律用屏幕坐标相减换算，避免两套容器各自的 padding 算错。
        """
        try:
            d = self.detail
            if not d.winfo_exists():
                return
            mid = d.winfo_rooty() + d.winfo_height() / 2.0
            lw = max(1, int(round(2 * self._zoom_shown)))

            g = getattr(self, "link_gap", None)
            if g is not None and g.winfo_exists():
                g.delete("all")
                gy = mid - g.winfo_rooty()
                if g.winfo_width() > 1 and 0 <= gy <= g.winfo_height():
                    g.create_line(0, gy, g.winfo_width(), gy,
                                  fill="#2d3a4a", width=lw)

            c = self.tree_canvas
            if c is None or not c.winfo_exists():
                return
            c.delete("link")
            cy = mid - c.winfo_rooty()
            if not (0 <= cy <= c.winfo_height()):
                return
            y = c.canvasy(0) + cy
            tx = getattr(self, "_trunk_x", 14)
            c.create_line(c.canvasx(0), y, tx, y,
                          fill="#2d3a4a", width=lw, tags=("link",))
            try:
                c.tag_lower("link", "fg")     # 压在背景之上、卡片之下
            except Exception:
                c.tag_lower("link")
        except Exception:
            pass

    def _tree_yscroll(self, lo, hi):
        sb = getattr(self, "tree_vsb", None)
        if sb is not None:
            sb.set(lo, hi)
        self._pin_bg()
        self._draw_link()
        self._maybe_rerender()

    def _tree_xscroll(self, lo, hi):
        """★ 横向也要挂回调：背景是按视口铺的，横向平移不重钉的话
        渐变会跟着内容一起走，左边露出黑边。连接线的左端点同理。
        """
        sb = getattr(self, "tree_hsb", None)
        if sb is not None:
            sb.set(lo, hi)
        self._pin_bg()
        self._draw_link()
        self._maybe_rerender()

    def _tree_resize(self, e):
        """窗口拉伸时按新视口重铺背景（底图有缓存，代价很小）"""
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        if e.width > 1 and e.height > 1:
            self._paint_bg(c, e.width, e.height)
            self._draw_link()

    def _card_shadow(self, c, x1, y1, x2, y2, r, tag, z=1.0):
        """卡片投影。Canvas 没有 blur，用 3 层偏移圆角矩形叠假羽化：
        越贴卡片越深、越往外越接近背景色，观感等同 box-shadow 0 8px 22px。
        偏移量随缩放同比，放大后投影才不会显得太薄。
        """
        for dx, dy, col in ((4, 8, "#080c12"),
                            (2, 5, "#06090e"),
                            (1, 2, "#04070b")):
            dx, dy = max(1, int(round(dx * z))), max(1, int(round(dy * z)))
            it = self._rrect(c, x1 + dx, y1 + dy, x2 + dx, y2 + dy,
                             r, col, "", 0)
            c.addtag_withtag(tag, it)

    def _set_hover(self, idx, on):
        """高亮/还原第 idx 张卡。★ 卡片本身不位移，只把投影推远 ——
        既有「上浮」观感，又不会因为鼠标落在卡片边缘而 Enter/Leave 抖动。
        """
        if idx is None or not (0 <= idx < len(self._cards)):
            return
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        _x1, _y1, _x2, _y2, tag, body, kcol, sh = self._cards[idx]
        z = self._zoom_shown
        hdx, hdy = max(1, int(round(1 * z))), max(1, int(round(3 * z)))
        try:
            if on:
                c.itemconfigure(body, outline=C_ACCENT,
                                width=max(2, int(round(2 * z))), fill="#16202c")
                c.move(sh, hdx, hdy)
                c.tag_raise(tag)
            else:
                c.itemconfigure(body, outline=kcol,
                                width=max(1, int(round(1 * z))), fill=C_CARD)
                c.move(sh, -hdx, -hdy)
        except Exception:
            pass

    def _tree_motion(self, e):
        """★ 不用 tag_bind("<Enter>")：一张卡由 6 类 item 拼成，鼠标在 item
        之间移动会反复触发 Leave/Enter 导致闪烁。改成整块 Canvas 收 <Motion>
        做矩形命中，只有「换了一张卡」时才重绘高亮。
        """
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        x, y = c.canvasx(e.x), c.canvasy(e.y)
        idx = None
        for i, (x1, y1, x2, y2, _t, _b, _k, _s) in enumerate(self._cards):
            if x1 <= x <= x2 and y1 <= y <= y2:
                idx = i
                break
        if idx != self._hover:
            self._set_hover(self._hover, False)
            self._set_hover(idx, True)
            self._hover = idx

    def _tree_leave(self, e):
        self._set_hover(self._hover, False)
        self._hover = None

    # ---------- 按住左键拖动平移 ----------
    def _pan_start(self, e):
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        try:
            self._pan = (e.x_root, e.y_root, c.xview()[0], c.yview()[0])
        except Exception:
            self._pan = None
        return "break"

    def _pan_move(self, e):
        """拖动平移。用**屏幕坐标**差值算位移，再用 scrollregion 换算成
        xview/yview 的分数 —— 不能用 e.x/e.y，滚动过程中控件坐标系自己也在动，
        会自激抖动。手往右拖 = 内容往右走 = 视口分数减小。
        """
        if not self._pan:
            return
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        x0, y0, fx, fy = self._pan
        try:
            sr = c.cget("scrollregion")
            sr = [float(v) for v in (sr.split() if isinstance(sr, str) else sr)]
            tw, th = sr[2] - sr[0], sr[3] - sr[1]
        except Exception:
            return
        if tw > 0:
            c.xview_moveto(min(1.0, max(0.0, fx - (e.x_root - x0) / tw)))
        if th > 0:
            c.yview_moveto(min(1.0, max(0.0, fy - (e.y_root - y0) / th)))
        return "break"

    def _pan_end(self, e=None):
        self._pan = None

    def _render_tree(self):
        """科技树：类型一行（彩色菱形+名称+效果），档位横向并排成卡片。

        直调入口（切页签 / 选芯片 / 测试直调）：按目标值 _zoom 渲染并登记
        _zoom_shown。过渡动画的中间帧走 _zoom_render_frame()，按逼近中的
        渲染值画 —— 不经过这里，否则渲染值会被强行拉回目标，动画失效。
        """
        self._zoom_shown = self._zoom
        self._zoom_render_frame()

    def _zoom_render_frame(self, prev_zoom=None):
        """按当前渲染值 _zoom_shown 画一帧树（过渡动画的中间帧走这里）。

        prev_zoom：上一帧的渲染值。只有动画帧会传 —— 坐标系相对上一帧缩放了，
        裁剪基准要换算（见下面「动画帧的裁剪基准」）。
        """
        c = self.tree_canvas
        if c is None or not c.winfo_exists():
            return
        self._dx_shown = 0          # 本帧的实际居中偏移（锚点补偿用；居中块里会改写）
        self._rendering = True
        c.delete("all")
        r = self.cur_recipe
        if not r:
            self._rendering = False
            return
        kw = (self.rsearch.get() or "").strip().lower()

        # ---- 收集分支 ----
        branches = []
        for a in r.get("affixList") or []:
            kids = a.get("childrens") or []
            if kw:
                hit = [x for x in kids
                       if kw in ((x.get("note") or "") + " "
                                 + (x.get("effect_text") or "")).lower()]
                a_ok = kw in ((a.get("note") or "") + " "
                              + (a.get("effect_name") or "")).lower()
                if not hit and not a_ok:
                    continue
                kids = hit
            if kids:
                branches.append((a, kids))
        total = sum(len(k) for _, k in branches)
        self.rcount.configure(text="显示 %d 条" % total)
        if not branches:
            self._cards = []
            self._hover = None
            c.create_text(200, 60, text="没有匹配的成果", fill=C_DIM,
                          font=self._f(9))
            self._paint_bg(c, c.winfo_width(), c.winfo_height())
            self._rendering = False
            return

        # ---- 尺寸（全部按缩放系数同比，滚轮缩放靠重绘而不是 canvas.scale）----
        # ★ 用渲染值 _zoom_shown：动画中间帧按「这一帧实际画出来的缩放」算尺寸
        z = self._zoom_shown

        def S(v):
            return int(round(v * z))

        X0 = S(30)                   # 类型行文字起点
        TYPE_H = S(24)               # 类型行高
        CARD_W, CARD_H = S(200), S(104)
        CARD_GAP = S(9)
        BLOCK_GAP = S(20)            # 类型块之间
        PAD = S(20)
        G8 = S(8)                    # 类型行与卡片行间距
        TRUNK = S(14)                # 主干竖线 x
        LW = max(1, S(1))            # 细线宽

        maxn = max(len(k) for _, k in branches)
        W = X0 + maxn * (CARD_W + CARD_GAP) + S(30)

        # ---- ★ 卡片高度改成按说明行数动态算 ----
        #   说明里嵌了小图标之后，同样的文字要多占 1~2 行，
        #   固定 104 会把最后一两行顶出卡片外（第一版就是这个毛病）。
        #   这里先给每张卡排一次版、拿到行数，再按「最高的那张」定这一行的高度。
        #   排版结果顺手缓存，下面画的时候不再重排。
        imsz_desc = max(9, S(16))
        fnt_desc = self._f(8)
        inner_w = CARD_W - S(18)
        lays, hs = {}, []
        for bi, (a, kids) in enumerate(branches):
            h = 0
            for i, kid in enumerate(kids):
                rows, rowh = self._rich_layout(kid.get("effect_text") or "",
                                               fnt_desc, inner_w, imsz_desc)
                lays[(bi, i)] = (rows, rowh)
                h = max(h, S(30) + len(rows) * rowh + S(10))
            hs.append(max(h, S(84)))

        H = PAD * 2 + sum(TYPE_H + G8 + hs[bi] + BLOCK_GAP
                          for bi in range(len(branches))) - BLOCK_GAP
        H = max(H, S(400))

        # ---- v7：重置悬停状态；量一次视口尺寸，供背景铺满 ----
        self._cards = []
        self._hover = None
        try:
            vw0, vh0 = c.winfo_width(), c.winfo_height()
        except Exception:
            vw0, vh0 = 0, 0

        # ---- ★ 视口裁剪：只画看得见的卡 ----
        #   以前不管缩放到多大都把 31 张卡全画一遍（392 个 item），
        #   而 250% 时视口里其实只看得到 2~3 张。实测单帧 120~180ms，
        #   绝大部分花在看不见的卡上 —— 这是「缩放不丝滑」的根本原因。
        #   留 240px 余量，小幅滚动不必重画；滚出余量再补画（_maybe_rerender）。
        dx = (vw0 - W) // 2 if vw0 > W + 8 else 0
        MARGIN = 240
        try:
            ox, oy = c.canvasx(0), c.canvasy(0)
        except Exception:
            ox, oy = 0, 0
        # ---- ★ 动画帧的裁剪基准：这一帧画完后视口会在哪 ----
        #   普通重绘（不传 prev_zoom）视口原点不变，直接用当前原点。
        #   动画帧的坐标系整体缩放了，同一个视口分数在新坐标系里对应另一个原点：
        #     · 有锚点（滚轮缩放）→ 画完还要做锚点补偿，原点 = 锚点新位置 − 鼠标偏移
        #     · 无锚点（点 🔍 复位）→ 视口分数不变，原点 ≈ 原点 × 缩放比
        #   不换算的话裁剪窗口整体错位 (ratio−1)×鼠标处的内容坐标：鼠标离内容
        #   左上越远、单帧缩放比越大，视口里没画的空白带越宽（且每帧都错）。
        if prev_zoom and prev_zoom > 0 and abs(z - prev_zoom) > 1e-9:
            ratio = z / prev_zoom
            a = self._zoom_anchor
            vw = self._base_vw(c)
            dx = (vw - W) // 2 if vw > W + 8 else 0
            if (a is not None and len(a) >= 5 and a[4]
                    and abs(a[4] - prev_zoom) < 1e-6):
                ox = ((a[0] - (a[5] if len(a) > 5 else 0)) * ratio + dx - a[2])
                oy = a[1] * ratio - a[3]
            else:
                ox, oy = ox * ratio, oy * ratio
            # 和 _zoom_compensate 的夹取规则一致：原点不小于 0
            ox, oy = max(0.0, ox), max(0.0, oy)
        # ★ 缩小后内容变短，Tk 会把视图夹回去，但那要等 idle 才生效。
        #   这里先按新尺寸自己夹一次，否则会拿旧原点去裁，整屏裁成空白。
        ox = min(ox, max(0, W - max(vw0, 1)))
        oy = min(oy, max(0, H - max(vh0, 1)))
        vx0, vx1 = ox - dx - MARGIN, ox + max(vw0, 1) - dx + MARGIN
        vy0, vy1 = oy - MARGIN, oy + max(vh0, 1) + MARGIN
        if vw0 <= 1 or vh0 <= 1:      # 窗口还没映射，先全画，别裁成空
            vx0 = vy0 = -10 ** 9
            vx1 = vy1 = 10 ** 9

        # 主干竖线
        first_y = PAD + TYPE_H // 2
        last_block_top = PAD + sum(TYPE_H + G8 + hs[bi] + BLOCK_GAP
                                   for bi in range(len(branches) - 1))
        last_y = last_block_top + TYPE_H // 2
        c.create_line(TRUNK, first_y, TRUNK, last_y,
                      fill=C_ACCENT, width=max(1, S(3)), capstyle="round")

        y = PAD
        for bi, (a, kids) in enumerate(branches):
            hb = hs[bi]
            if y + TYPE_H + G8 + hb < vy0 or y > vy1:
                y += TYPE_H + G8 + hb + BLOCK_GAP
                continue        # 整块在视口外，跳过
            ty = y + TYPE_H // 2
            q = a.get("quality")
            col = QCOLOR.get(min(q, 6) if isinstance(q, int) else 0, "#4a9eff")

            # 主干 → 类型行
            self._curve(c, TRUNK, ty, X0 - S(12), ty, col, max(1, S(2)))

            # ---- 类型行：彩色菱形 + 名称 + 效果说明 ----
            gx = self._quality_gems(c, X0 - S(6), ty, a.get("qualitys"),
                                    max(2, S(5)), max(4, S(13)))
            tx = max(gx + S(4), X0 + S(8))
            name = self._elide(a.get("note") or a.get("effect_name") or "成果",
                               max(6, S(12)))
            c.create_text(tx, ty, text=name, fill="#e6edf3",
                          font=self._f(9, True), anchor="w")
            desc = a.get("effect_text") or a.get("effect_name") or ""
            if desc:
                c.create_text(tx + S(118), ty + S(1),
                              text=self._elide(desc, max(8, S(22))), fill=C_DIM,
                              font=self._f(8), anchor="w")

            # ---- 档位卡片（横向并排）----
            cy = y + TYPE_H + G8
            fx0 = X0 - S(6)
            # 类型 → 卡片的分叉母线
            c.create_line(fx0, ty + G8, fx0, cy + hb // 2,
                          fill=col, width=LW)

            geo = []
            for i, kid in enumerate(kids):
                cx = X0 - S(6) + i * (CARD_W + CARD_GAP)
                if cx + CARD_W < vx0 or cx > vx1:
                    continue        # 这张卡在视口左右之外
                kq = kid.get("quality")
                kcol = QCOLOR.get(min(kq, 6) if isinstance(kq, int) else 0,
                                  "#8fb4e8")
                geo.append((i, cx, kcol))
                # ① 投影先铺在最底层
                self._card_shadow(c, cx, cy, cx + CARD_W, cy + hb,
                                  max(2, S(8)), "sh%d_%d" % (bi, i), z)

            # ② ★ 连线必须在【所有】卡片之前一次画完。
            #    旧写法逐卡「画线→画卡」，第 i 张的连线会压在已经画好的
            #    第 i-1 张卡面上，看起来像给说明文字划了一道删除线。
            for _i, cx, _kc in geo:
                self._curve(c, fx0, cy + hb // 2, cx + S(10),
                            cy + hb // 2, "#33414f", LW)

            # ③ 卡片本体 + 内容，整卡打同一个 tag 供悬停高亮
            for i, cx, kcol in geo:
                kid = kids[i]
                ctag = "cd%d_%d" % (bi, i)
                ids = []

                # 卡片
                body = self._rrect(c, cx, cy, cx + CARD_W, cy + hb,
                                   max(2, S(8)), C_CARD, kcol, LW)
                ids.append(body)
                ids.append(c.create_rectangle(cx, cy + S(6), cx + S(3),
                                              cy + hb - S(6),
                                              fill=kcol, outline=""))

                # 标题：名称 + 分数徽章
                # ★ 原来这里还画了一枚 18px 的物品小图（取说明里第一个物资），
                #   现在说明行已经统一「名字[图]×N」，标题再放一个既重复、
                #   又容易被读成「这张卡就是那个物资」。按用户要求删掉。
                text = kid.get("effect_text") or ""
                kn = self._elide(kid.get("note") or "", max(5, S(10)))
                ids.append(c.create_text(cx + S(10), cy + S(12), text=kn, fill="#e6edf3",
                                         font=self._f(9, True), anchor="w"))
                sc = kid.get("score")
                if sc is not None:
                    bw = S(26) + S(4) * len(str(sc))
                    ids.append(c.create_rectangle(cx + CARD_W - bw - S(8),
                                                  cy + S(6),
                                                  cx + CARD_W - S(8),
                                                  cy + S(22),
                                                  fill="#1c1408",
                                                  outline="#3a2a1c"))
                    ids.append(c.create_text(cx + CARD_W - bw // 2 - S(8),
                                             cy + S(14),
                                             text="分 %s" % sc, fill=C_ACCENT,
                                             font=self._f(8)))

                # 说明文字（物资名后嵌小图标，自己按像素折行）
                # 排版结果上面已经算过，这里直接用，避免重复排
                rows, rowh = lays.get((bi, i), ([], 0))
                ids.extend(self._draw_desc(c, cx + S(10), cy + S(29),
                                           fnt_desc, rows, rowh, imsz_desc))

                for it in ids:
                    if it:
                        c.addtag_withtag(ctag, it)
                self._cards.append((cx, cy, cx + CARD_W, cy + hb,
                                    ctag, body, kcol, "sh%d_%d" % (bi, i)))

            y += TYPE_H + G8 + hb + BLOCK_GAP

        # ★ 先给前景整体打 fg 标签，再铺背景 —— 背景不参与居中平移，
        #   否则旧写法 c.move("all", ...) 会把背景一起搬走、左边露黑边。
        c.addtag_withtag("fg", "all")
        self._paint_bg(c, vw0 if vw0 > 1 else W, vh0 if vh0 > 1 else H)

        # ★★ 居中平移（抖动修复，2026-12-04）：
        #   旧写法每帧用 c.winfo_width() 现算 dx=(vw-W)//2，但 **vw 自己是变的**
        #   （缩放时竖向滚动条的出现/消失会让画布宽度差 15px 左右），于是：
        #     zoom=1.000 vw=854 dx=2  →  zoom=1.041 vw=847 dx=3  →  zoom=1.116 vw=833 dx=4
        #   W 每格只变 16px，而 vw 反着变 7~14px，两者一起把 dx 推过整数边界，
        #   内容整体左右横跳 1px；同时 scrollregion 在 W↔vw 之间来回切，
        #   _zoom_at 的锚点补偿用 tw 做分母也跟着跳 → 快速滚就是「闪烁」。
        #
        #   修法：
        #   ① 基准视口宽用**窗口内容区**（去掉滚动条）里「最宽的一次」缓存住，
        #      不用每帧的瞬时 vw —— 这样 dx 不再随滚动条抖动；
        #   ② scrollregion 恒定用 max(W, 基准视口)，不再在 W / vw 之间切换，
        #      分母稳定，锚点补偿就不会跳。
        c.configure(scrollregion=(0, 0, W, H))
        self._trunk_x = TRUNK
        try:
            vw = self._base_vw(c)
            self._dx_shown = 0          # 本帧实际应用的水平居中偏移（锚点补偿要用）
            if vw > W + 8:
                dx = (vw - W) // 2
                c.move("fg", dx, 0)
                self._dx_shown = dx
                self._trunk_x = TRUNK + dx
                # 命中矩形必须跟着平移，否则悬停判定会整体偏 dx 像素
                self._cards = [(x1 + dx, y1, x2 + dx, y2, t, b, k, s)
                               for (x1, y1, x2, y2, t, b, k, s) in self._cards]
                c.configure(scrollregion=(0, 0, vw, H))
        except Exception:
            pass
        self._pin_bg()
        self._draw_link()
        try:
            self._vis = (c.canvasx(0), c.canvasy(0))
        except Exception:
            self._vis = None
        self._rendering = False

    def _base_vw(self, c):
        """基准视口宽（记「最宽的一次」，窗口拉伸时同步变大）。

        ★ 必须取【父容器 outer】的宽度，不能取 canvas.winfo_width()：
          canvas 宽度 = outer - 滚动条宽，而滚动条会随内容高度出现/消失，
          缩放时 h 跨过窗口高度 → 滚动条闪进闪出 → canvas 宽来回跳十几像素，
          dx=(vw-W)//2 跟着跳，内容整体左右横跳 1px（用户看到的「抖动/闪烁」）。
          outer 宽只跟窗口大小有关，缩放过程中恒定不变。
        """
        outer = getattr(c, "master", None)
        vw = outer.winfo_width() if outer is not None else 0
        if vw <= 1:
            vw = c.winfo_width()
        vw = max(getattr(self, "_vw_base", 0), vw)
        self._vw_base = vw
        return vw

    def _maybe_rerender(self):
        """裁剪之后：滚出余量了要补画视口外的卡。
        ★ 必须挡重入 —— 重绘自己会改 scrollregion 触发滚动回调，
          不挡就是无限递归。
        """
        if self._rendering or self._rr_job is not None:
            return
        if self._zoom_job is not None:
            return          # 缩放进行中，尾帧会整画一次，别插队
        if self._cur_tab != "research":
            return
        c = self.tree_canvas
        if c is None or not c.winfo_exists() or not self._vis:
            return
        try:
            nx, ny = c.canvasx(0), c.canvasy(0)
        except Exception:
            return
        if abs(nx - self._vis[0]) < 120 and abs(ny - self._vis[1]) < 120:
            return
        self._rr_job = self.win.after(25, self._rr_fire)

    def _rr_fire(self):
        self._rr_job = None
        # ★ 缩放动画进行中不补画：动画每一帧都按当前视口裁剪重画，收尾帧之后
        #   还会再走一次 _maybe_rerender。这里若插队，_render_tree 会把渲染值
        #   直接拉到目标，动画被截断成跳变。
        if self._zoom_job is not None:
            return
        try:
            if self.win.winfo_exists() and self._cur_tab == "research":
                self._render_tree()
        except Exception:
            pass








def open_craft_tree(parent, base_dir, on_log=None, accent=None, accent_hi=None):
    """对外入口：打开科技树窗口。

    ★ 单例复用：重复点「🔬 科技树」不再每次新建窗口、重复加载 25 个配方 + 图片
      （实测一次冷启动 ~500ms）。已有窗口就 deiconify + lift 抬到前面。
      窗口关掉后（_INSTANCE.win 不存在）自动重建。

    ★ 2026-12-05：accent 传主程序当前主题的强调色，制造台顶部选中条/按钮
      跟着主界面变；画布本身保持深色（配色是给配方墙专门调的）。
    """
    global _INSTANCE, C_ACCENT
    if accent:
        C_ACCENT = accent
    try:
        w = _INSTANCE
        if w is not None:
            try:
                if w.win is not None and w.win.winfo_exists():
                    w.win.deiconify()    # 之前被最小化成图标的话还原
                    w.win.lift()
                    try:
                        w.win.focus_force()
                    except Exception:
                        pass
                    return w
            except Exception:
                pass
            _INSTANCE = None
        _INSTANCE = CraftTree(parent, base_dir, on_log=on_log)
        return _INSTANCE
    except Exception as e:
        from tkinter import messagebox
        messagebox.showerror("打开制造台失败", repr(e))
        return None
