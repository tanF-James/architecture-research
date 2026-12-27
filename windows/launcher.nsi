Unicode true
RequestExecutionLevel user
SilentInstall silent
Name "筑迹"
OutFile "CaseAtlas.exe"
Icon "atlas.ico"
!include "FileFunc.nsh"
Section
  SetOutPath "$EXEDIR"
  ${GetParameters} $0
  StrCmp $0 "--no-browser" +2
  StrCpy $0 ""
  Exec '"$EXEDIR\runtime\pythonw.exe" -X utf8 -B -m studio.desktop $0'
  IfErrors 0 +2
  MessageBox MB_ICONSTOP "无法启动筑迹，请重新安装。"
SectionEnd
