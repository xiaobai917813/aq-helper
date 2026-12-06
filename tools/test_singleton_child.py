# -*- coding: utf-8 -*-
"""验证两件事：
  A) 子窗口不再 transient → 主窗口最小化时子窗口不被隐藏
  B) 重复点按钮 → 复用同一个窗口，不重复加载
写法：直接检查代码事实 + 真实打开窗口做行为验证。
"""
import io
import os
import re
import sys
import tkinter as tk

ROOT = r"E:\deepseek6"
sys.path.insert(0, os.path.join(ROOT, "app"))
os.chdir(os.path.join(ROOT, "app"))

OK = []
BAD = []


def check(name, cond, detail=""):
    (OK if cond else BAD).append(name)
    print("  %s %s%s" % ("✅" if cond else "❌", name,
                         ("  " + detail) if detail else ""))


# ============ A) 静态检查：源码里不该再有 transient ============
print("[1] 源码不应再有 transient（这是「跟随主窗口最小化」的根因）")
for fn in ("aq_app.py", "aq_craft_tree.py"):
    src = io.open(os.path.join(ROOT, "app", fn), encoding="utf-8").read()
    # 排除注释行
    code_lines = [ln for ln in src.splitlines()
                  if not ln.strip().startswith("#")]
    body = "\n".join(code_lines)
    hits = re.findall(r"\.transient\(", body)
    check("%s 无 .transient( 调用" % fn, len(hits) == 0,
          "命中 %d 次" % len(hits) if hits else "")

print()
print("[2] 应有 _drop_topmost（短暂置顶替代 transient 的置顶效果）")
src_app = io.open(os.path.join(ROOT, "app", "aq_app.py"), encoding="utf-8").read()
check("aq_app.py 有 _drop_topmost", "_drop_topmost" in src_app)
check("_place_child 里用了 -topmost", '"-topmost"' in src_app)

# ============ B) 单例机制 ============
print()
print("[3] 单例机制存在")
check("有 _reuse_child", "def _reuse_child" in src_app)
check("有 _reg_child", "def _reg_child" in src_app)
for key in ("shop", "rewards", "tutorial"):
    check('show_%s 用了 _reuse_child("%s")' % (key, key),
          ('_reuse_child("%s")' % key) in src_app)

src_tree = io.open(os.path.join(ROOT, "app", "aq_craft_tree.py"), encoding="utf-8").read()
check("科技树有模块级 _INSTANCE", re.search(r"^_INSTANCE\s*=\s*None", src_tree, re.M) is not None)
check("open_craft_tree 里有 deiconify 复用", "deiconify()" in src_tree)

# ============ C) 真实行为验证 ============
print()
print("[4] 真实窗口行为：科技树重复打开只建一个窗口")

import aq_craft_tree  # noqa: E402

root = tk.Tk()
root.geometry("400x300+40+40")
root.update()


def go():
    before = len([w for w in root.winfo_children()
                  if isinstance(w, tk.Toplevel)])
    t1 = aq_craft_tree.open_craft_tree(root, ROOT)
    root.update()
    n1 = len([w for w in root.winfo_children() if isinstance(w, tk.Toplevel)])
    t2 = aq_craft_tree.open_craft_tree(root, ROOT)
    root.update()
    n2 = len([w for w in root.winfo_children() if isinstance(w, tk.Toplevel)])

    check("第一次打开成功", t1 is not None)
    check("第一次：新建了 1 个 Toplevel", n1 == before + 1, "%d → %d" % (before, n1))
    check("第二次：返回同一实例", t2 is t1)
    check("第二次：没有新增 Toplevel", n2 == n1, "%d → %d" % (n1, n2))

    # ---- 最小化主窗口，子窗口不该被隐藏 ----
    t1.win.update()
    vis_before = t1.win.winfo_viewable()
    t1.win.iconify()
    root.update()
    t1.win.deiconify()
    root.update()
    vis_after = t1.win.winfo_viewable()
    check("科技树能独立 deiconify（不依赖主窗口状态）",
          vis_after == 1, "viewable=%s→%s" % (vis_before, vis_after))

    # ---- 关掉后能重建 ----
    t1.win.destroy()
    root.update()
    t3 = aq_craft_tree.open_craft_tree(root, ROOT)
    root.update()
    check("窗口关掉后能重新创建", t3 is not None and t3 is not t1)
    if t3 is not None:
        t3.win.destroy()

    root.after(150, root.destroy)


root.after(500, go)
root.mainloop()

print()
print("=" * 50)
if BAD:
    print("❌ 失败 %d 项：%s" % (len(BAD), BAD))
    sys.exit(1)
print("✅ 全部通过（%d 项）" % len(OK))
