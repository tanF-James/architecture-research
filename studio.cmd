@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python -X utf8 -B -m studio
if errorlevel 1 pause
