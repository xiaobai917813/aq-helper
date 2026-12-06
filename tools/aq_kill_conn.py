# -*- coding: utf-8 -*-
"""强制断开 QQ / 微信 到外网(非本机)的 TCP 连接，逼它们下次请求时重建连接。
原理：Windows iphlpapi.dll 的 SetTcpEntry，把连接状态改成 MIB_TCP_STATE_DELETE_TCB(12)。
效果：目标进程的既有连接被踢掉，下次发请求必须新建 → 新建时才会读系统代理 → 走代理可被抓。
注意：需要管理员权限才能对别人的连接生效。失败不报错，只记录。
用法：
  python aq_kill_conn.py                       # 断开 QQ + 微信 的对外连接
  python aq_kill_conn.py --only QQ             # 只断开 QQ
  python aq_kill_conn.py --only WeChatAppEx    # 只断开微信小程序
  python aq_kill_conn.py --dry                 # 只列出，不动手
  python aq_kill_conn.py --json                # 输出 JSON 结果（给 GUI 用）
"""
import ctypes
import json
import os
import socket
import struct
import subprocess
import sys
from ctypes import wintypes

MIB_TCP_STATE_DELETE_TCB = 12

# 默认要处理的进程名
DEFAULT_TARGETS = ["QQ", "WeChatAppEx", "WeChat", "Weixin"]


class MIB_TCPROW(ctypes.Structure):
    _fields_ = [
        ("dwState", wintypes.DWORD),
        ("dwLocalAddr", wintypes.DWORD),
        ("dwLocalPort", wintypes.DWORD),
        ("dwRemoteAddr", wintypes.DWORD),
        ("dwRemotePort", wintypes.DWORD),
    ]


iphlpapi = ctypes.WinDLL("iphlpapi.dll")
iphlpapi.SetTcpEntry.argtypes = [ctypes.POINTER(MIB_TCPROW)]
iphlpapi.SetTcpEntry.restype = wintypes.DWORD

AF_INET = 2
ERROR_INSUFFICIENT_BUFFER = 122


def get_tcp_table():
    """返回 (buffer, size)，MIB_TCPTABLE_OWNER_PID 原始表"""
    size = wintypes.DWORD(0)
    # 第一次调用拿所需大小
    iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, 5, 0)  # 5 = TCP_TABLE_OWNER_PID_ALL
    buf = ctypes.create_string_buffer(size.value)
    ret = iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, 5, 0)
    if ret != 0:
        raise OSError("GetExtendedTcpTable failed: %d" % ret)
    return buf, size.value


def iter_connections(buf):
    """解析 MIB_TCPTABLE_OWNER_PID: DWORD 数量 + 每行 (state, localAddr, localPort, remoteAddr, remotePort, pid)"""
    n = struct.unpack_from("<I", buf, 0)[0]
    off = 4
    row_size = 24  # 6 个 DWORD
    for _ in range(n):
        st, la, lp, ra, rp, pid = struct.unpack_from("<6I", buf, off)
        yield st, la, lp, ra, rp, pid
        off += row_size


def ip_str(addr):
    """MIB 里存的是网络字节序的 IPv4，转成点分字符串"""
    return socket.inet_ntoa(struct.pack("<I", addr))


def port_host(port):
    """MIB 里的端口是高字节在前的 16 位（网络序存在 DWORD 低 16 位）"""
    return socket.ntohs(port & 0xFFFF)


def target_pids(names):
    """用 tasklist 拿 pid → {pid: name}"""
    out = {}
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, errors="replace", timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for line in (r.stdout or "").splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 2:
                nm = parts[0].strip('"')
                try:
                    pid = int(parts[1])
                except ValueError:
                    continue
                # ★ tasklist 给的是 "QQ.exe"，要同时比对带 .exe 和不带 .exe 的形式
                nm_low = nm.lower()
                if nm_low.endswith(".exe"):
                    nm_low = nm_low[:-4]
                for want in names:
                    if nm_low == want.lower():
                        out[pid] = nm
                        break
    except Exception:
        pass
    return out


def main():
    only = None
    dry = "--dry" in sys.argv
    as_json = "--json" in sys.argv
    if "--only" in sys.argv:
        try:
            only = sys.argv[sys.argv.index("--only") + 1]
        except Exception:
            only = None
    names = [only] if only else DEFAULT_TARGETS

    pidmap = target_pids(names)
    if not pidmap:
        res = {"ok": True, "killed": 0, "total": 0, "error": None,
               "note": "没有找到目标进程（%s）" % ",".join(names)}
        print(json.dumps(res, ensure_ascii=False) if as_json else res["note"])
        return 0

    buf, _ = get_tcp_table()
    victims = []
    skipped_local = 0
    for st, la, lp, ra, rp, pid in iter_connections(buf):
        if pid not in pidmap:
            continue
        # 跳过本机回环（127.x / 0）
        if (ra >> 24) == 127 or ra == 0:
            skipped_local += 1
            continue
        victims.append((st, la, lp, ra, rp, pid, ip_str(ra), port_host(rp)))

    if dry:
        lines = ["%s(pid=%d) -> %s:%d  state=%d" % (pidmap[v[5]], v[5], v[6], v[7], v[0]) for v in victims]
        res = {"ok": True, "dry": True, "total": len(victims), "killed": 0,
               "skipped_local": skipped_local, "list": lines}
        print(json.dumps(res, ensure_ascii=False) if as_json else "\n".join(lines))
        return 0

    killed = 0
    fails = 0
    for st, la, lp, ra, rp, pid, rip, rport in victims:
        row = MIB_TCPROW()
        row.dwState = MIB_TCP_STATE_DELETE_TCB
        row.dwLocalAddr = la
        row.dwLocalPort = lp
        row.dwRemoteAddr = ra
        row.dwRemotePort = rp
        rc = iphlpapi.SetTcpEntry(ctypes.byref(row))
        if rc == 0:
            killed += 1
        else:
            fails += 1

    res = {"ok": True, "total": len(victims), "killed": killed, "failed": fails,
           "skipped_local": skipped_local,
           "error": None if fails == 0 else "部分失败（需要管理员权限）"}
    if as_json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print("目标进程: %s" % ", ".join("%s(%d)" % (n, p) for p, n in pidmap.items()))
        print("对外连接 %d 条（跳过本机回环 %d 条）" % (len(victims), skipped_local))
        print("已断开 %d 条，失败 %d 条" % (killed, fails))
        if fails:
            print("!! 有失败，通常是权限不足：请用【管理员身份】运行，或关掉小程序重开")
    return 0


if __name__ == "__main__":
    sys.exit(main())
