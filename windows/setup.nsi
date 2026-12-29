Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CaseAtlas"
Name "筑迹 Case Atlas"
OutFile "..\CaseAtlas-Setup-${VERSION}-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\CaseAtlas"
BrandingText "筑迹 ${VERSION}  •  Case Atlas"
SetCompressor /SOLID lzma
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "筑迹 Case Atlas"
VIAddVersionKey "FileDescription" "筑迹 · 建筑案例研究工作台"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Case Atlas contributors"
!define MUI_ICON "atlas.ico"
!define MUI_UNICON "atlas.ico"
!define MUI_WELCOMEPAGE_TITLE "$(IntroTitle)"
!define MUI_WELCOMEPAGE_TEXT "$(IntroText)"
!define MUI_FINISHPAGE_RUN "$INSTDIR\CaseAtlas.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Japanese"
LangString IntroTitle ${LANG_SIMPCHINESE} "安装筑迹 · Case Atlas"
LangString IntroTitle ${LANG_ENGLISH} "Install Case Atlas"
LangString IntroTitle ${LANG_JAPANESE} "筑迹 Case Atlas のインストール"
LangString IntroText ${LANG_SIMPCHINESE} "在本机管理建筑案例、图纸和项目文件。安装包内含运行环境，无需联网。$\r$\n$\r$\n桌面上的「筑迹」打开工作台，开始菜单另有「筑迹 · 示例库」。升级前请在筑迹左下角停止本地服务。"
LangString IntroText ${LANG_ENGLISH} "Organize architectural studies and drawings locally. The runtime is included.$\r$\n$\r$\nOpen 筑迹 on the desktop or 筑迹 · 示例库 in the Start menu for a separate demo. Stop the local service before upgrading."
LangString IntroText ${LANG_JAPANESE} "建築の事例や図面を手元で管理します。実行環境を同梱しています。$\r$\n$\r$\nデスクトップの「筑迹」で起動します。スタートメニューの「筑迹 · 示例库」ではデモを開けます。更新前にローカルサービスを停止してください。"
LangString LinkPrompt ${LANG_SIMPCHINESE} "检测到原工作台。要沿用这个资料库吗？$\r$\n$1$\r$\n$\r$\n选择“是”可继续编辑原项目。选择“否”会在本机建立独立资料库。"
LangString LinkPrompt ${LANG_ENGLISH} "Use your existing workspace?$\r$\n$1$\r$\n$\r$\nYes keeps your projects in place. No creates a separate library."
LangString LinkPrompt ${LANG_JAPANESE} "既存のライブラリを使用しますか？$\r$\n$1$\r$\n$\r$\n「はい」で既存の案件を使い、「いいえ」で新しいライブラリを作成します。"
LangString Needs64 ${LANG_SIMPCHINESE} "此版本需要 64 位 Windows。"
LangString Needs64 ${LANG_ENGLISH} "This version requires 64-bit Windows."
LangString Needs64 ${LANG_JAPANESE} "64 ビット版 Windows が必要です。"
Var TestInstall
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "$(Needs64)" /SD IDOK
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
    MessageBox MB_YESNO|MB_ICONQUESTION "$(LinkPrompt)" /SD IDNO IDNO linked
    FileOpen $0 "$LOCALAPPDATA\CaseAtlas\workspace.txt" w
    FileWriteUTF16LE /BOM $0 "$1"
    FileClose $0
linked:
    CreateShortCut "$DESKTOP\筑迹.lnk" "$INSTDIR\CaseAtlas.exe"
    CreateShortCut "$SMPROGRAMS\筑迹.lnk" "$INSTDIR\CaseAtlas.exe"
    CreateShortCut "$SMPROGRAMS\筑迹 · 示例库.lnk" "$INSTDIR\CaseAtlas.exe" "--demo"
    WriteRegStr HKCU "${APPKEY}" "DisplayName" "筑迹 Case Atlas"
    WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "${VERSION}"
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
  Delete "$SMPROGRAMS\筑迹 · 示例库.lnk"
  DeleteRegKey HKCU "${APPKEY}"
test:
  !include "installed-files.nsh"
  Delete "$INSTDIR\portable.flag"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
