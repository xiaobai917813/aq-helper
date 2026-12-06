import ctypes
import time
import tkinter as tk
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
user32.SetParent.restype = wintypes.HWND
user32.MoveWindow.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_int,
                              ctypes.c_int, ctypes.c_int, wintypes.BOOL]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]


def find_qq():
    found = []

    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if buf.value.strip() == "QQ":
                    found.append(hwnd)
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found[0] if found else None


qq = find_qq()
print("QQ hwnd:", qq)
if not qq:
    print("没找到 QQ 窗口")
    raise SystemExit(1)

# 记录原始位置和父窗口，便于还原
r = wintypes.RECT()
user32.GetWindowRect(qq, ctypes.byref(r))
orig = (r.left, r.top, r.right - r.left, r.bottom - r.top)
orig_parent = user32.GetParent(qq)
print("原始位置:", orig, "原父窗口:", orig_parent)

root = tk.Tk()
root.title("QQ 嵌入测试")
root.geometry("1100x760")
holder = tk.Frame(root, bg="black")
holder.pack(fill="both", expand=True)
root.update()          # 确保 holder 拿到真实 HWND
time.sleep(0.3)
root.update()

hwnd_parent = holder.winfo_id()
print("容器 HWND:", hwnd_parent)

# 关键一步：把 QQ 窗口塞进我们的容器
old = user32.SetParent(qq, hwnd_parent)
print("SetParent 返回:", old)
user32.ShowWindow(qq, 9)   # SW_RESTORE
user32.MoveWindow(qq, 0, 0, holder.winfo_width(), holder.winfo_height(), True)
root.update()

status = tk.StringVar(value="测试中：QQ 窗口已嵌入，5 秒后自动还原并退出")
tk.Label(root, textvariable=status, bg="#222", fg="#0f0").pack(side="bottom", fill="x")


def restore():
    # 还原父窗口和位置
    user32.SetParent(qq, orig_parent or 0)
    user32.MoveWindow(qq, orig[0], orig[1], orig[2], orig[3], True)
    user32.ShowWindow(qq, 9)
    print("已还原 QQ 窗口")
    root.destroy()


root.after(5000, restore)
root.mainloop()
