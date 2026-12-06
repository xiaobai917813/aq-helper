import io

p = r"E:\deepseek6\app\aq_app.py"
s = io.open(p, encoding="utf-8").read()

# ===== 1) 加「手动刷新商店」方法（放在 refresh_shop 之后） =====
ANCHOR = '''    # ---------- 奖励一览 ----------'''
METHOD = '''    # ---------- 手动刷新商店（用完剩余次数） ----------
    def manual_refresh_shop(self):
        """先查还剩几次，弹窗问用户，再循环刷完"""
        if self.busy:
            return
        files = self._account_files()
        if not files:
            messagebox.showwarning("提示", "还没有账号。请先点「登录账号」。")
            return
        path = files[0]

        self.set_busy(True, "正在查剩余刷新次数...")
        self.append("")
        self.append("=== 手动刷新商店 ===")

        def worker():
            try:
                env = dict(os.environ)
                env["PYTHONIOENCODING"] = "utf-8"
                # 先 dry-run 查次数
                out = subprocess.run(
                    [PY, os.path.join(TOOLS, "aq_refresh_all.py"), path, "--dry-run"],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=NO_WINDOW, env=env, timeout=90)
                raw = (out.stdout or "").strip().splitlines()
                info = None
                for line in reversed(raw):
                    line = line.strip()
                    if line.startswith("{"):
                        info = json.loads(line)
                        break
                if not info or not info.get("ok"):
                    msg = (info or {}).get("msg") or (out.stderr or out.stdout or "无输出")
                    self.event(lambda m=msg: messagebox.showwarning("查询失败", m[:300]))
                    self.set_busy(False, "就绪")
                    return

                n = int(info.get("remain_before") or 0)
                self.append("剩余可刷新次数：%d" % n)
                if n <= 0:
                    self.event(lambda: messagebox.showinfo(
                        "今天刷过了", "这个账号今天的商店已经刷新过了（剩余 0 次）。\\n明天再来。" ))
                    self.set_busy(False, "就绪")
                    return

                # ★ 提示用户
                ask = {"v": False}
                ev = threading.Event()

                def _ask():
                    try:
                        ask["v"] = messagebox.askyesno(
                            "手动刷新商店",
                            "今天还剩 %d 次免费刷新。\\n\\n要全部用完吗？\\n\\n"
                            "（每次会换一批商品，次数用完就没了）" % n)
                    except Exception:
                        ask["v"] = False
                    finally:
                        ev.set()

                self.event(_ask)
                ev.wait(180)
                if ask["v"] is not True:
                    self.append("⏭ 已取消")
                    self.set_busy(False, "就绪")
                    return

                # 真刷
                self.append("开始刷新（共 %d 次）..." % n)
                out2 = subprocess.run(
                    [PY, os.path.join(TOOLS, "aq_refresh_all.py"), path],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", creationflags=NO_WINDOW, env=env, timeout=300)
                raw2 = (out2.stdout or "").strip().splitlines()
                r2 = None
                for line in reversed(raw2):
                    line = line.strip()
                    if line.startswith("{"):
                        r2 = json.loads(line)
                        break
                if r2:
                    for ln in (r2.get("log") or [])[-8:]:
                        self.append("   " + ln)
                    self.append("✅ 完成：刷了 %s 次，剩余 %s" % (
                        r2.get("refreshed"), r2.get("remain_after")))
                else:
                    self.append("⚠ 没拿到结果：" + ((out2.stderr or out2.stdout or "")[:300]))
                # 清缓存（数据变了）
                try:
                    import glob as _g3
                    for f3 in _g3.glob(os.path.join(BASE_DIR, "assets", "shop_cache", "*.json")):
                        os.remove(f3)
                except Exception:
                    pass
            except Exception as e:
                self.append("❌ 异常: %r" % (e,))
            finally:
                self.root.after(0, lambda: self.set_busy(False, "就绪"))

        threading.Thread(target=worker, daemon=True).start()

'''
if ANCHOR in s and "def manual_refresh_shop" not in s:
    s = s.replace(ANCHOR, METHOD + ANCHOR, 1)
    print("[1] 加了 manual_refresh_shop 方法")
else:
    print("[1] !! 不匹配或已存在")

io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("done")
