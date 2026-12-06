# 暗区签到 · 计划任务入口（不启动 GUI、不弹窗）
#
# 用途：给「只想定时跑、不想开机自启」的场景用。
#   Windows 计划任务 → 本脚本 → aq_boot_auto.py → 读 run_history 判断
#     · 今天还没跑过  → 全套（签到 + 商店 + 任务 + 活跃度）
#     · 今天已跑过    → 轻量（任务 + 活跃度）
#   这样一天多次触发也不会重复签到/重复刷新商店。
#
# 手动试跑：pwsh -NoProfile -File "E:\deepseek6\tools\aq-timed-run.ps1"
# 只看判定：python "E:\deepseek6\tools\aq_boot_auto.py" --dry

$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'
# ★ 关键：PowerShell 捕获外部程序输出时默认按系统代码页(GBK)解码，
#   而 python 输出是 UTF-8 → 中文会变乱码。这里显式改成 UTF-8。
try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch { }
$Base = 'E:\deepseek6'
$Log  = Join-Path $Base ("logs\aq-timed-{0}.log" -f (Get-Date -Format 'yyyyMMdd'))

function Write-Log([string]$m) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
    Add-Content -Path $Log -Value $line -Encoding UTF8
}

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) {
    Write-Log '找不到 python，跳过'
    exit 1
}

$tool = Join-Path $Base 'tools\aq_boot_auto.py'
if (-not (Test-Path $tool)) {
    Write-Log "找不到 $tool，跳过"
    exit 1
}

Write-Log '--- 计划任务触发 ---'
$out = & $py $tool 2>&1
$code = $LASTEXITCODE
foreach ($ln in $out) { Write-Log ("  " + $ln) }
Write-Log ("退出码 = {0}" -f $code)
exit $code
