; 暗区突围无限小助手 · Qt 液态玻璃版安装包（NSIS 3.11, Unicode）
; 先跑 build_installer.bat 生成 dist\aq-helper.exe（PyInstaller 单文件），再 makensis 本脚本。
Unicode true
!include "MUI2.nsh"

!define APP_NAME "暗区突围无限小助手"
!define APP_EXE "aq-helper.exe"
!define SRC "E:\deepseek6\dist\aq-helper.exe"
!define OUT "E:\deepseek6\dist_installer\aq-helper-setup-qt.exe"
!define UNREG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AqHelperQt"

Name "${APP_NAME}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\AqHelperQt"
InstallDirRegKey HKCU "Software\AqHelperQt" "InstallDir"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show
Icon "E:\deepseek6\app\app.ico"
UninstallIcon "E:\deepseek6\app\app.ico"

!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Section "安装 ${APP_NAME}" SecMain
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File "${SRC}"
  CreateDirectory "$INSTDIR\config"
  CreateDirectory "$INSTDIR\logs"
  CreateDirectory "$INSTDIR\updates"
  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateShortcut "$DESKTOP\暗区突围无限小助手.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateDirectory "$SMPROGRAMS\暗区突围无限小助手"
  CreateShortcut "$SMPROGRAMS\暗区突围无限小助手\暗区突围无限小助手.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$SMPROGRAMS\暗区突围无限小助手\卸载.lnk" "$INSTDIR\uninstall.exe"

  WriteRegStr HKCU "Software\AqHelperQt" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNREG_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNREG_KEY}" "Publisher" "爱玩游戏的鱼干"
  WriteRegStr HKCU "${UNREG_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "${UNREG_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNREG_KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UNREG_KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNREG_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNREG_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\暗区突围无限小助手.lnk"
  Delete "$SMPROGRAMS\暗区突围无限小助手\暗区突围无限小助手.lnk"
  Delete "$SMPROGRAMS\暗区突围无限小助手\卸载.lnk"
  RMDir "$SMPROGRAMS\暗区突围无限小助手"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNREG_KEY}"
  DeleteRegKey HKCU "Software\AqHelperQt"
SectionEnd
