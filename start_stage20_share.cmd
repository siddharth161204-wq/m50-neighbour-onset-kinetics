@echo off
rem Stage 20 on the laptop with the jobs left shared by all 20 workers (30 December 2026). It sits in Downloads beside
rem share_stage20_run.py and the folder m50_stage5. It takes the stop file away and goes on from where the runs stood.
rem To pause: open pause_stage20.cmd, as before.
setlocal
set "BASE=%~dp0m50_stage5"
if exist "%BASE%\repo20\results\stage20_STOP" del "%BASE%\repo20\results\stage20_STOP"
set PYTHONUTF8=1
set STAGE20_WORKERS=20
cd /d "%BASE%\repo20\src"
"%BASE%\python\python.exe" "%~dp0share_stage20_run.py" "%BASE%\repo20"
echo.
pause
