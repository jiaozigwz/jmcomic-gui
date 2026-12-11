@echo off
chcp 936 >nul 2>&1
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto novenv
".venv\Scripts\python.exe" "scripts\update_check.py" %*
echo.
pause
exit /b %ERRORLEVEL%

:novenv
echo [ERROR] .venv not found. Run these first:
echo     python -m venv .venv
echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1
