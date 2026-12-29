@echo off
setlocal
cd /d "%~dp0.."
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% -m venv .venv_qt
".venv_qt\Scripts\python.exe" -m pip install PySide6-Essentials==6.12.1 -i https://pypi.tuna.tsinghua.edu.cn/simple
".venv_qt\Scripts\python.exe" -m pip install --no-deps liquidglass==0.5.1 -i https://pypi.tuna.tsinghua.edu.cn/simple
rem Build renamed real python runtime (aq-helper.exe) to avoid GamePP detecting python.exe
".venv_qt\Scripts\python.exe" app_qt\make_runtime.py
endlocal
