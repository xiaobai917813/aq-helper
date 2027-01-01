@echo off
setlocal
cd /d "%~dp0"
rem 缺任一启动器就补建：老 runtime 只有控制台版 aq-helper.exe，
rem 少了 GUI 版 aq-helperw.exe 会导致开机跑/点通知弹黑窗
if not exist ".venv_qt\runtime\aq-helperw.exe" (
  if exist ".venv_qt\Scripts\python.exe" (
    ".venv_qt\Scripts\python.exe" app_qt\make_runtime.py >nul 2>nul
  )
)
if exist ".venv_qt\runtime\aq-helperw.exe" (
  set "PYTHONPATH=%~dp0.venv_qt\Lib\site-packages"
  rem GUI 子系统启动器：不弹黑窗；start 让本 bat 的窗口立刻关掉
  start "" ".venv_qt\runtime\aq-helperw.exe" -m app_qt.main %*
  goto :eof
)
if exist ".venv_qt\runtime\aq-helper.exe" (
  set "PYTHONPATH=%~dp0.venv_qt\Lib\site-packages"
  ".venv_qt\runtime\aq-helper.exe" -m app_qt.main %*
  goto :eof
)
if exist ".venv_qt\Scripts\pythonw.exe" (
  start "" ".venv_qt\Scripts\pythonw.exe" -m app_qt.main %*
) else if exist ".venv_qt\Scripts\python.exe" (
  ".venv_qt\Scripts\python.exe" -m app_qt.main %*
) else (
  python -m app_qt.main %*
)
endlocal
