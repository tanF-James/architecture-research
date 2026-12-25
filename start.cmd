@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python -X utf8 -B -m examples.architecture
set "result=%errorlevel%"
pause
exit /b %result%
