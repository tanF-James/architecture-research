Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CaseAtlas"
Name "筑迹 Case Atlas"
OutFile "..\CaseAtlas-Setup-1.1.0-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\CaseAtlas"
BrandingText "筑迹 1.1.0  •  Case Atlas"
SetCompressor /SOLID lzma
VIProductVersion "1.1.0.0"
VIAddVersionKey "ProductName" "筑迹 Case Atlas"
VIAddVersionKey "FileDescription" "筑迹 · 建筑案例研究工作台"
VIAddVersionKey "FileVersion" "1.1.0"
VIAddVersionKey "LegalCopyright" "Case Atlas contributors"
!define MUI_ICON "atlas.ico"
!define MUI_UNICON "atlas.ico"
!define MUI_WELCOMEPAGE_TITLE "安装筑迹 · Case Atlas"
!define MUI_WELCOMEPAGE_TEXT "在本机管理建筑案例、图纸和项目文件。安装包内含运行环境和六组离线示例，无需联网。$\r$\n$\r$\n将为当前用户创建桌面及开始菜单快捷方式。更新前请在筑迹左下角停止本地服务。"
!define MUI_FINISHPAGE_RUN "$INSTDIR\CaseAtlas.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
Var TestInstall
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "此版本需要 64 位 Windows。" /SD IDOK
    Abort
  ${EndIf}
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/TEST" $1
  IfErrors +2
  StrCpy $TestInstall "1"
FunctionEnd
Section
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File "CaseAtlas.exe"
  File /r "runtime" "app"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ${If} $TestInstall == "1"
    FileOpen $0 "$INSTDIR\portable.flag" w
    FileClose $0
  ${Else}
    CreateDirectory "$LOCALAPPDATA\CaseAtlas"
    IfFileExists "$LOCALAPPDATA\CaseAtlas\workspace.txt" linked
    IfFileExists "$LOCALAPPDATA\CaseAtlas\Data\*.*" linked
    GetFullPathName $1 "$EXEDIR\..\.state\showcase"
    IfFileExists "$1\designs.json" 0 linked
    MessageBox MB_YESNO|MB_ICONQUESTION "检测到原工作台。要沿用这个资料库吗？$\r$\n$1$\r$\n$\r$\n选择“是”可继续编辑原项目。选择“否”会在本机建立独立资料库。" /SD IDNO IDNO linked
    FileOpen $0 "$LOCALAPPDATA\CaseAtlas\workspace.txt" w
    FileWriteUTF16LE /BOM $0 "$1"
    FileClose $0
linked:
    CreateShortCut "$DESKTOP\筑迹.lnk" "$INSTDIR\CaseAtlas.exe"
    CreateShortCut "$SMPROGRAMS\筑迹.lnk" "$INSTDIR\CaseAtlas.exe"
    WriteRegStr HKCU "${APPKEY}" "DisplayName" "筑迹 Case Atlas"
    WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "1.1.0"
    WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\CaseAtlas.exe"
    WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
    WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
  ${EndIf}
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\portable.flag" test
  Delete "$DESKTOP\筑迹.lnk"
  Delete "$SMPROGRAMS\筑迹.lnk"
  DeleteRegKey HKCU "${APPKEY}"
test:
  !include "installed-files.nsh"
  Delete "$INSTDIR\portable.flag"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
