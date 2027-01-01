; 暗区突围无限小助手 · Qt 液态玻璃版安装包（NSIS 3.11, Unicode）
; 先跑 build_installer.bat 生成 dist\aq-helper.exe（PyInstaller 单文件），再 makensis 本脚本。
Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!define APP_NAME "暗区突围无限小助手"
!define APP_VERSION "1.1.5"
!define APP_AUTHOR "爱玩游戏的鱼干"
!define APP_UID "3494374512004011"
!define APP_EXE "aq-helper.exe"
!define SRC "E:\deepseek6\dist\aq-helper.exe"
!define OUT "E:\deepseek6\dist_installer\aq-helper-setup-qt-v${APP_VERSION}.exe"
!define UNREG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AqHelperQt"

Name "${APP_NAME}"
OutFile "${OUT}"
; 默认目录在 .onInit 里按盘符挑（优先 D，没别的盘才回落 C）。
; 这里只给一个兜底值；已装过的机器由 InstallDirRegKey 接管，升级不搬家。
InstallDir "C:\AqHelperQt"
InstallDirRegKey HKCU "Software\AqHelperQt" "InstallDir"
RequestExecutionLevel user
ShowInstDetails show
ShowUninstDetails show
; 安装包和卸载器统一用「暗区突围无限」的应用图标
Icon "E:\deepseek6\app\app.ico"
UninstallIcon "E:\deepseek6\app\app.ico"
BrandingText "${APP_NAME} v${APP_VERSION}"

!define MUI_ABORTWARNING
!define MUI_ICON "E:\deepseek6\app\app.ico"
!define MUI_UNICON "E:\deepseek6\app\app.ico"
!define MUI_WELCOMEPAGE_TITLE "安装 ${APP_NAME}"
!define MUI_WELCOMEPAGE_TEXT "本向导会把 ${APP_NAME} v${APP_VERSION} 装到你的电脑上。$\r$\n$\r$\n\
默认装到 D 盘；没有 D 盘就找其它非系统盘；只有 C 盘时才装 C 盘。$\r$\n\
装过的机器会沿用原来的目录，升级不搬家，配置和账号绑定都保留。$\r$\n$\r$\n\
点「下一步」继续。"
!define MUI_FINISHPAGE_TITLE "安装完成"
!define MUI_FINISHPAGE_TEXT "${APP_NAME} v${APP_VERSION} 已装好。$\r$\n$\r$\n\
桌面已放好启动快捷方式和卸载快捷方式。$\r$\n\
卸载只删程序文件，你的配置和账号绑定会保留。$\r$\n$\r$\n\
点「完成」退出向导。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

; 安装包 exe 的属性页也署作者名，而不是空白或 NSIS 默认
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=2052 "ProductName" "${APP_NAME}"
VIAddVersionKey /LANG=2052 "CompanyName" "${APP_AUTHOR}"
VIAddVersionKey /LANG=2052 "FileDescription" "${APP_NAME} 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "LegalCopyright" "${APP_AUTHOR}"
VIAddVersionKey /LANG=2052 "OriginalFilename" "aq-helper-setup-qt.exe"

; ---------------------------------------------------------------- 默认安装盘
; $0 = 盘符字母（不带冒号）。返回 $1：1 = 这块盘能用，0 = 不能用。
; 只认固定硬盘（GetDriveType==3），并要求至少 1GB 可用：
; 光驱、U 盘、网络盘、以及几百 MB 的系统保留分区（比如本机 0.2GB 的 Z:）全部跳过。
Function _DriveOK
  StrCpy $1 0
  System::Call 'kernel32::GetDriveType(w "$0:\") i .r2'
  ${If} $2 != 3
    Return
  ${EndIf}
  ${DriveSpace} "$0:\" "/D=F /S=G" $3
  ${If} $3 >= 1
    StrCpy $1 1
  ${EndIf}
FunctionEnd

Function .onInit
  ; 装过就留在原地，别把老用户的配置甩在另一个盘
  ReadRegStr $0 HKCU "Software\AqHelperQt" "InstallDir"
  ${If} $0 != ""
    StrCpy $INSTDIR $0
    Return
  ${EndIf}
  ; 1) D 盘优先
  StrCpy $0 "D"
  Call _DriveOK
  ${If} $1 == 1
    StrCpy $INSTDIR "D:\AqHelperQt"
    Return
  ${EndIf}
  ; 2) 没 D 就按顺序找别的非系统盘
  StrCpy $4 "EFGHIJKLMNOPQRSTUVWXYZ"
  StrCpy $5 0
  ${While} $5 < 22
    StrCpy $0 $4 1 $5
    Call _DriveOK
    ${If} $1 == 1
      StrCpy $INSTDIR "$0:\AqHelperQt"
      Return
    ${EndIf}
    IntOp $5 $5 + 1
  ${EndWhile}
  ; 3) 一块别的盘都没有 → 装 C
  StrCpy $INSTDIR "C:\AqHelperQt"
FunctionEnd

Section "安装 ${APP_NAME}" SecMain
  SetShellVarContext current
  ; ★ 覆盖前先结束正在运行的实例：exe 被占用时 File 会写不进去，
  ;   表现为「装完还是旧版本」。运行时解释器同名，一起结束（都是短命进程）。
  nsExec::Exec 'taskkill /F /IM "${APP_EXE}"'
  Sleep 900
  SetOutPath "$INSTDIR"
  File "${SRC}"
  CreateDirectory "$INSTDIR\config"
  CreateDirectory "$INSTDIR\logs"
  CreateDirectory "$INSTDIR\updates"
  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateShortcut "$DESKTOP\暗区突围无限小助手.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$DESKTOP\卸载 暗区突围无限小助手.lnk" "$INSTDIR\uninstall.exe"
  CreateDirectory "$SMPROGRAMS\暗区突围无限小助手"
  CreateShortcut "$SMPROGRAMS\暗区突围无限小助手\暗区突围无限小助手.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$SMPROGRAMS\暗区突围无限小助手\卸载.lnk" "$INSTDIR\uninstall.exe"

  WriteRegStr HKCU "Software\AqHelperQt" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNREG_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNREG_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegDWORD HKCU "${UNREG_KEY}" "EstimatedSize" 108000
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
  ; 先关掉还在跑的实例，否则 exe / runtime 删不掉
  nsExec::Exec 'taskkill /F /IM "${APP_EXE}"'
  Sleep 700
  Delete "$DESKTOP\暗区突围无限小助手.lnk"
  Delete "$DESKTOP\卸载 暗区突围无限小助手.lnk"
  Delete "$SMPROGRAMS\暗区突围无限小助手\暗区突围无限小助手.lnk"
  Delete "$SMPROGRAMS\暗区突围无限小助手\卸载.lnk"
  RMDir "$SMPROGRAMS\暗区突围无限小助手"
  ; ★ 只删程序自己的东西。config 里是账号绑定/Cookie/设置/桌面存档，
  ;   一律保留：卸载不该顺手清掉用户数据，重装后还能接着用。
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\${APP_EXE}.newtmp"
  Delete "$INSTDIR\_apply_update.bat"
  Delete "$INSTDIR\.seed_version"
  RMDir /r "$INSTDIR\tools"
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\assets"
  RMDir /r "$INSTDIR\updates"
  RMDir /r "$INSTDIR\logs"
  Delete "$INSTDIR\uninstall.exe"
  ; 非递归：目录里还剩 config 等用户数据时不会删掉，正是想要的
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNREG_KEY}"
  DeleteRegKey HKCU "Software\AqHelperQt"
  ; ★ 系统集成必须一起清，否则卸载完开机还会去启动一个已经不存在的 exe，
  ;   计划任务也照点跑。这五处都是程序自己写进去的：
  ;   开机跑 / 开机开窗口 / 定时后台任务 / 通知身份 / aqhelper:// 协议
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AQ_DailySign_BootRun"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AQ_DailySign_GUI"
  nsExec::Exec 'schtasks /delete /tn "AQ_DailySign" /f'
  DeleteRegKey HKCU "Software\Classes\AppUserModelId\AQDailySign.LiquidGlass.Helper"
  DeleteRegKey HKCU "Software\Classes\aqhelper"
SectionEnd
