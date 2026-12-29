@echo off
setlocal
cd /d "%~dp0"
rem Auto-build renamed runtime if only pip deps exist (GamePP treats python.exe as a game)
if not exist ".venv_qt\runtime\aq-helper.exe" (
  if exist ".venv_qt\Scripts\python.exe" (
    ".venv_qt\Scripts\python.exe" app_qt\make_runtime.py >nul 2>nul
  )
)
if exist ".venv_qt\runtime\aq-helper.exe" (
  set "PYTHONPATH=%~dp0.venv_qt\Lib\site-packages"
  ".venv_qt\runtime\aq-helper.exe" -m app_qt.main %*
  goto :eof
)
if exist ".venv_qt\Scripts\python.exe" (
  ".venv_qt\Scripts\python.exe" -m app_qt.main %*
) else (
  python -m app_qt.main %*
)
endlocal
