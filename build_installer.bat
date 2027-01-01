@echo off
rem Build aq-helper.exe (PyInstaller single-file) then aq-helper-setup-qt.exe (NSIS).
rem NSIS is vendored at build_tools\nsis\nsis-3.11\makensis.exe (fallback if not on PATH).
setlocal
cd /d "%~dp0"

if not exist ".venv_qt\Scripts\python.exe" (
  echo [ERR] .venv_qt not found. Run app_qt\install_deps.bat first.
  exit /b 1
)

".venv_qt\Scripts\python.exe" -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
  echo [..] installing PyInstaller into .venv_qt
  ".venv_qt\Scripts\python.exe" -m pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
)

echo [1/3] Python runtime for tools ...
".venv_qt\Scripts\python.exe" app_qt\make_dist_runtime.py
if errorlevel 1 (
  echo [ERR] make_dist_runtime failed.
  exit /b 1
)

echo [2/3] PyInstaller build ...
".venv_qt\Scripts\python.exe" -m PyInstaller app_qt\aq-helper.spec --noconfirm --distpath dist --workpath build
if errorlevel 1 (
  echo [ERR] PyInstaller failed.
  exit /b 1
)

rem 产物文件名一律带版本号，免得下载下来分不清是几点几
".venv_qt\Scripts\python.exe" -c "import json;open(r'%TEMP%\aq_ver.txt','w').write(json.load(open('version.json',encoding='utf-8'))['version'])"
set /p APPVER=<"%TEMP%\aq_ver.txt"
copy /y "dist\aq-helper.exe" "dist\aq-helper-v%APPVER%.exe" >nul
echo [OK] dist\aq-helper-v%APPVER%.exe

set "MAKENSIS=makensis"
where makensis >nul 2>nul
if errorlevel 1 (
  if exist "build_tools\nsis\nsis-3.11\makensis.exe" (
    set "MAKENSIS=build_tools\nsis\nsis-3.11\makensis.exe"
  ) else (
    echo [WARN] makensis not found. exe is at dist\aq-helper.exe ; install NSIS or keep build_tools\nsis.
    exit /b 0
  )
)

echo [3/3] NSIS installer ...
if not exist "dist_installer" mkdir "dist_installer"
"%MAKENSIS%" installer\aq-helper.nsi
if errorlevel 1 (
  echo [ERR] NSIS failed.
  exit /b 1
)
echo [OK] dist_installer\aq-helper-setup-qt-v%APPVER%.exe
endlocal
