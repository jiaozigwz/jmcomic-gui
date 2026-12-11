@echo off
chcp 936 >nul 2>&1
cd /d "%~dp0"
set "PYW=%~dp0.venv\Scripts\pythonw.exe"
if exist "%PYW%" goto run
echo.
echo  [错误] 没有找到虚拟环境 .venv
echo.
echo  请在本目录执行下面两条命令后再试：
echo      python -m venv .venv
echo      .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
pause
exit /b 1

:run
start "JMComic GUI" "%PYW%" "%~dp0run.py"
exit /b 0
