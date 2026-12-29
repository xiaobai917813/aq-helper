# 刷新签到 Cookie：启动 mitmproxy + 开系统代理 + 触发小程序请求 + 抓最新 Cookie + 恢复代理
# 用法：powershell -ExecutionPolicy Bypass -File aq-refresh-cookie.ps1 [-Account 账号名]
#   -Account 为当前登录的账号名（写到 config\aq_cookie_账号名.json），不传则写默认文件

param([string]$Account = "", [string]$Since = "")

$ErrorActionPreference = 'Stop'
$BaseDir = Split-Path -Parent $PSScriptRoot
$Tools = Join-Path $BaseDir "tools"
$LogDir = Join-Path $BaseDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ("aq-refresh-{0}.log" -f (Get-Date -Format 'yyyyMMdd'))

function Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class AqNet {
    [DllImport("wininet.dll", SetLastError=true)] public static extern bool InternetSetOption(IntPtr h, int o, IntPtr b, int l);    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }
}
'@

function Set-Proxy([bool]$enable) {
    $k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
    if ($enable) {
        Set-ItemProperty $k ProxyEnable 1
        Set-ItemProperty $k ProxyServer '127.0.0.1:8080'
        Set-ItemProperty $k ProxyOverride '<-loopback>'
    } else {
        Set-ItemProperty $k ProxyEnable 0
    }
    [AqNet]::InternetSetOption([IntPtr]::Zero, 39, [IntPtr]::Zero, 0) | Out-Null
    [AqNet]::InternetSetOption([IntPtr]::Zero, 37, [IntPtr]::Zero, 0) | Out-Null
}

$MITM = "C:\Users\34067\AppData\Local\Python\pythoncore-3.14-64\Scripts\mitmdump.exe"
$ADDON = Join-Path $Tools "capture_addon.py"
$CAPTURE = Join-Path $Tools "capture.jsonl"

Log "=== 开始刷新 Cookie ==="

# 1) 确认 mitmdump 在跑
$proc = Get-Process mitmdump -ErrorAction SilentlyContinue
if (-not $proc) {
    Log "启动 mitmdump..."
    if (-not (Test-Path $MITM)) { Log "找不到 mitmdump: $MITM"; exit 2 }
    Start-Process -FilePath $MITM -ArgumentList @("-s", $ADDON, "-p", "8080", "--quiet") -WindowStyle Hidden
    Start-Sleep -Seconds 4
    $proc = Get-Process mitmdump -ErrorAction SilentlyContinue
    if (-not $proc) { Log "mitmdump 启动失败"; exit 2 }
}
Log "mitmdump 运行中 pid=$($proc.Id)"

# 2) capture 文件超过 5MB 就轮转（避免无限增长）
if ((Test-Path $CAPTURE) -and ((Get-Item $CAPTURE).Length -gt 5MB)) {
    Move-Item $CAPTURE ($CAPTURE + ".old") -Force
    Log "capture.jsonl 已轮转"
}

try {
    # 3) 开代理
    Log "开启系统代理 127.0.0.1:8080"
    Set-Proxy $true
    Start-Sleep -Seconds 2

    # 4) 不再找桌面快捷方式，只等用户在小程序里操作触发新请求
    Log "请在小程序里点一下任意页面（如底部「商店」）触发新请求，等你 25 秒..."
    Start-Sleep -Seconds 25

    # 5) 恢复代理
    Log "恢复系统代理（关闭）"
    Set-Proxy $false
} catch {
    Log ("抓包过程异常: " + $_)
    try { Set-Proxy $false } catch { }
}

# 6) 从抓包文件提取 Cookie 写配置
Log "从抓包记录提取 Cookie..."
$env:PYTHONIOENCODING = 'utf-8'
$pyArgs = @((Join-Path $Tools "aq_capture_cookie.py"), $CAPTURE)
if ($Account) { $pyArgs += @("--account", $Account) }
if ($Since)   { $pyArgs += @("--since", $Since) }
python @pyArgs 2>&1 | ForEach-Object { Log ("  " + $_) }
$code = $LASTEXITCODE
Log "刷新流程结束 exit=$code"
exit $code
