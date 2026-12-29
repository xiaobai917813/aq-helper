# -*- coding: utf-8 -*-
"""启动加载画面（Splash）— 2026-12-29 新增

用户需求：「加载 UI」= 启动时先显示一个带进度的加载界面，加载完再进主窗口。

实现要点：
  · 无边框置顶小窗（overrideredirect + topmost），520×320，屏幕居中偏上
  · 背景用 aq_theme.glass_backdrop(..., variant="splash")：深空渐变 + 冷光团
    （PIL 不可用时退回纯色底 + 手绘渐变条，保证任何环境都能起）
  · 进度条 = 目标值 target 由 set() 推进，渲染值 p 每 33ms 向 target 缓动（ease），
    所以即使两次 set() 间隔很久，进度条也是一直在动，不会「卡住」
  · 进度条上有流动高光（liquid glass 质感）
  · 关闭时取消动画 job 并销毁窗口

对外只有三个方法：Splash(root, version) / set(pct, text) / close()
"""
import os
import sys
import time
import tkinter as tk

import aq_theme


def _res(name):
    """找资源文件：打包后看 _MEIPASS，开发时看本模块同目录"""
    try:
        base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(base, name)
        return p if os.path.exists(p) else None
    except Exception:
        return None


class Splash:
    W, H = 520, 320

    def __init__(self, root, version="1.2.0", tid=None):
        self.root = root
        self.tid = tid if aq_theme.is_glass(tid) else None   # ★ 2026-12-29：跟随当前玻璃变体
        self._closed = False
        self._job = None
        self._p = 0.0          # 渲染中的进度（0~100）
        self._target = 0.0     # 目标进度
        self._t0 = time.monotonic()
        self._shimmer = 0.0
        self.top = tk.Toplevel(root)
        self.top.withdraw()
        try:
            self.top.overrideredirect(True)
        except Exception:
            pass
        try:
            self.top.attributes("-topmost", True)
        except Exception:
            pass
        self.top.configure(bg="#0a0e18")
        sw = self.top.winfo_screenwidth()
        sh = self.top.winfo_screenheight()
        x = max(0, (sw - self.W) // 2)
        y = max(0, (sh - self.H) // 2 - 60)
        self.top.geometry("%dx%d+%d+%d" % (self.W, self.H, x, y))
        self.cv = tk.Canvas(self.top, width=self.W, height=self.H,
                            highlightthickness=0, bd=0, bg="#0a0e18")
        self.cv.pack(fill="both", expand=True)
        self._bg = None
        try:
            self._bg = aq_theme.glass_backdrop(self.W, self.H, master=self.cv,
                                               variant="splash", tid=self.tid)
        except Exception:
            self._bg = None
        if self._bg is not None:
            self.cv.create_image(0, 0, image=self._bg, anchor="nw")
        else:
            # 兜底：没有 PIL 时画一条竖向渐变
            try:
                g = aq_theme.gradient(self.W, self.H, "#070a14", "#0e162c", axis="y",
                                      master=self.cv)
                self._bg = g
                self.cv.create_image(0, 0, image=g, anchor="nw")
            except Exception:
                pass
        self._build(version)
        self.top.deiconify()
        self.top.update_idletasks()
        self._tick()

    # ---------------- 画面 ----------------
    def _build(self, version):
        cv = self.cv
        W = self.W
        # 顶部玻璃高光细线
        cv.create_rectangle(0, 0, W, 1, fill="#2a3a55", outline="")
        # 图标
        icon = _res("app_icon.png")
        tx = 40
        if icon:
            try:
                im = tk.PhotoImage(file=icon)
                # app_icon.png 是 380px 左右 → 缩到 ~56px
                div = max(1, int(round(im.width() / 56.0)))
                im = im.subsample(div, div)
                self._icon = im
                cv.create_image(40, 78, image=im, anchor="w")
                tx = 40 + im.width() + 14
            except Exception:
                pass
        cv.create_text(tx, 62, text="暗区突围无限小助手", anchor="w",
                       fill="#f2f7ff", font=(aq_theme.FONT_FAMILY, 19, "bold"))
        cv.create_text(tx, 96, text="自动签到 · 商店刷新 · 任务领取 · 活跃度", anchor="w",
                       fill="#9fb3d1", font=(aq_theme.FONT_FAMILY, 10))
        cv.create_text(W - 40, 62, text="v%s" % version, anchor="e",
                       fill="#7dd3fc", font=("Consolas", 10, "bold"))
        # 装饰：卡片式白色半透明面板（玻璃片）
        cv.create_rectangle(40, 150, W - 40, 232, fill="#131b2e", outline="#2a3a55")
        cv.create_line(40, 150, W - 40, 150, fill="#3a4c6e")
        cv.create_text(56, 172, text="正在启动", anchor="w", fill="#dfe8f8",
                       font=(aq_theme.FONT_FAMILY, 11, "bold"))
        # 进度条轨道
        self.bx0, self.bx1, self.by0, self.by1 = 56, W - 56, 250, 262
        cv.create_rectangle(self.bx0, self.by0, self.bx1, self.by1,
                            fill="#18213a", outline="#2e3a56")
        # 阶段文字（左下）与百分比（右下）
        self._txt = cv.create_text(56, 286, text="正在加载…", anchor="w",
                                   fill="#9fb3d1", font=(aq_theme.FONT_FAMILY, 9))
        self._pct = cv.create_text(W - 56, 286, text="0%", anchor="e",
                                   fill="#7dd3fc", font=("Consolas", 10, "bold"))
        # 底部细装饰线
        cv.create_line(56, 304, W - 56, 304, fill="#1f2b44")
        # 进度条填充
        self._fill = cv.create_rectangle(self.bx0 + 1, self.by0 + 1, self.bx0 + 1,
                                         self.by1 - 1, fill="#7dd3fc", outline="")
        # 进度条上的流动高光
        self._shine = cv.create_rectangle(self.bx0 + 1, self.by0 + 1, self.bx0 + 1,
                                          self.by1 - 1, fill="#e8f7ff", outline="",
                                          state="hidden")

    # ---------------- 对外接口 ----------------
    def set(self, pct, text=None):
        """推进进度（只登记目标值；渲染值由 _tick 缓动追上）"""
        if self._closed:
            return
        try:
            self._target = max(0.0, min(100.0, float(pct)))
            if text:
                self.cv.itemconfigure(self._txt, text=text)
        except Exception:
            pass

    def flush(self):
        """同步刷新一帧（主线程忙碌、事件循环还没转起来时用）"""
        if self._closed:
            return
        try:
            self._p = self._target
            self._draw()
            self.top.update_idletasks()
        except Exception:
            pass

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            if self._job is not None:
                self.top.after_cancel(self._job)
        except Exception:
            pass
        self._job = None
        try:
            self.top.destroy()
        except Exception:
            pass

    # ---------------- 动画 ----------------
    def _tick(self):
        if self._closed:
            return
        try:
            if not self.top.winfo_exists():
                self._closed = True
                return
        except Exception:
            self._closed = True
            return
        # 渲染值向目标缓动（ease-out）：每次追剩余差距的 18%，但至少走 0.6
        gap = self._target - self._p
        if abs(gap) > 0.05:
            step = gap * 0.18
            if abs(step) < 0.25:
                step = 0.25 if gap > 0 else -0.25
            self._p += step
            if self._p > self._target:
                self._p = self._target
        # 流动高光位置（在 0~1 间循环）
        self._shimmer = (self._shimmer + 0.0045) % 1.0
        self._draw()
        try:
            self._job = self.top.after(33, self._tick)
        except Exception:
            self._job = None

    def _draw(self):
        cv = self.cv
        try:
            p = max(0.0, min(100.0, self._p))
            x0, x1 = self.bx0 + 1, self.bx1 - 1
            w = int((x1 - x0) * p / 100.0)
            if w > 0:
                cv.coords(self._fill, x0, self.by0 + 1, x0 + w, self.by1 - 1)
                # 流动高光：一段宽 34px 的亮条，在已填充段内来回扫
                sw = min(34, w)
                pos = x0 + int((w - sw) * self._shimmer) if w > sw else x0
                cv.coords(self._shine, pos, self.by0 + 1, pos + sw, self.by1 - 1)
                cv.itemconfigure(self._shine, state="normal")
            else:
                cv.itemconfigure(self._shine, state="hidden")
            cv.itemconfigure(self._pct, text="%d%%" % int(round(p)))
        except Exception:
            pass


if __name__ == "__main__":
    # 单独预览：python aq_splash.py
    r = tk.Tk()
    r.withdraw()
    sp = Splash(r, "1.2.0")
    steps = [(15, "正在加载主题…"), (40, "正在构建界面…"), (70, "正在读取账号配置…"),
             (92, "正在检查更新…"), (100, "加载完成")]
    i = [0]

    def go():
        if sp._closed:
            r.destroy()
            return
        if i[0] < len(steps):
            sp.set(*steps[i[0]])
            i[0] += 1
            r.after(420, go)
        else:
            sp.close()
            r.after(100, r.destroy)
    r.after(200, go)
    r.mainloop()
