# 暗区签到总控
# 用法：
#   pwsh -File aq-daily-run.ps1          完整流程（签到 + 商店 + 任务 + 活跃度）
#   pwsh -File aq-daily-run.ps1 -Lite    只跑 任务 + 活跃度（今天已经完整跑过时用）

param([switch]$Lite)

$ErrorActionPreference = 'Continue'
$BaseDir = Split-Path -Parent $PSScriptRoot
$Tools = Join-Path $BaseDir "tools"
$LogDir = Join-Path $BaseDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ("aq-run-{0}.log" -f (Get-Date -Format 'yyyyMMdd'))

function Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

$env:PYTHONIOENCODING = 'utf-8'
# ★ 关键：PowerShell 捕获外部程序输出时默认按系统代码页(GBK)解码，而 python 输出是 UTF-8。
#   不设这一段的话，子脚本输出写进本日志时中文全是乱码（aq-run-*.log）。这里显式改成 UTF-8。
try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch { }
# 安装版优先用安装包自带的 Python 运行时（runtime\python\python.exe），否则用系统 python
$python = "python"
$bundled = Join-Path $BaseDir "runtime\python\python.exe"
if (Test-Path $bundled) { $python = $bundled }
$cookieFiles = Get-ChildItem (Join-Path $BaseDir "config\aq_cookie*.json") -ErrorAction SilentlyContinue

# ==================== 轻量模式：只跑 任务 + 活跃度 ====================
if ($Lite) {
    Log "========== 轻量模式开始（任务 + 活跃度）=========="
    Log "  账号数：$($cookieFiles.Count)"

    Log "[L1/2] 领取每日任务"
    foreach ($cf in $cookieFiles) {
        Log "  -- $($cf.BaseName)"
        $o = & $python (Join-Path $Tools "aq_tasks.py") $cf.FullName 2>&1
        $o | ForEach-Object { Log ("     " + $_) }
    }

    Log "[L2/2] 领取活跃度档位奖励"
    foreach ($cf in $cookieFiles) {
        Log "  -- $($cf.BaseName)"
        $o = & $python (Join-Path $Tools "aq_week_rewards.py") $cf.FullName 2>&1
        $o | ForEach-Object { Log ("     " + $_) }
    }

    Log "========== 轻量模式完成 =========="
    exit 0
}

# ==================== 完整模式 ====================
Log "========== 每日签到开始 =========="

# ---------- 第 1 步：HTTP 签到 ----------
Log "[1/3] HTTP 签到"
$out = & $python (Join-Path $Tools "aq_sign_http.py") 2>&1
$out | ForEach-Object { Log ("  " + $_) }
$code1 = $LASTEXITCODE
Log "HTTP 签到 exit=$code1"

if ($code1 -eq 0) {
    # ---------- 第 1.5 步：刷新每日商店（每个账号刷一次） ----------
    Log "[1.5/3] 刷新每日商店"
    foreach ($cf in $cookieFiles) {
        $out2 = & $python (Join-Path $Tools "aq_refresh_shop.py") $cf.FullName 2>&1
        $out2 | ForEach-Object { Log ("  " + $_) }
    }

    # ---------- 第 1.7 步：每日任务领取（含分享上报，不需要真分享） ----------
    Log "[1.7/3] 领取每日任务"
    foreach ($cf in $cookieFiles) {
        $out3 = & $python (Join-Path $Tools "aq_tasks.py") $cf.FullName 2>&1
        $out3 | ForEach-Object { Log ("  " + $_) }
    }

    # ---------- 第 1.8 步：活跃度档位奖励（100/200/400/500，达标才领） ----------
    Log "[1.8/3] 领取活跃度档位奖励"
    foreach ($cf in $cookieFiles) {
        $out4 = & $python (Join-Path $Tools "aq_week_rewards.py") $cf.FullName 2>&1
        $out4 | ForEach-Object { Log ("  " + $_) }
    }

    Log "========== 完成（HTTP 方案成功）=========="
    exit 0
}

# ---------- 第 2 步：Cookie 失效 -> 自动抓包刷新 -> 重试 ----------
if ($code1 -eq 2) {
    Log "[2/3] Cookie 失效，自动抓包刷新"
    & (Join-Path $Tools "aq-refresh-cookie.ps1") 2>&1 | ForEach-Object { Log ("  " + $_) }
    $refreshCode = $LASTEXITCODE
    Log "刷新 exit=$refreshCode"

    if ($refreshCode -eq 0) {
        Log "[2/3] 刷新成功，重试 HTTP 签到"
        $out2 = & $python (Join-Path $Tools "aq_sign_http.py") 2>&1
        $out2 | ForEach-Object { Log ("  " + $_) }
        $code2 = $LASTEXITCODE
        Log "重试 exit=$code2"
        if ($code2 -eq 0) {
            Log "========== 完成（刷新 Cookie 后 HTTP 成功）=========="
            exit 0
        }
    } else {
        Log "Cookie 刷新失败"
    }
}

# ---------- 第 3 步：失败 ----------
Log "========== 失败：HTTP 未成功 =========="
Log "（模拟点击兜底已移除；如需重抓 Cookie 请点程序里的「登录账号」）"
exit 1
