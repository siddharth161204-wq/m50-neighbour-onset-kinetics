@echo off
rem Stage 20 on Windows (DECISIONS.md D259). This repository sits in <folder>\repo20, with Python unpacked in
rem <folder>\python, as for Stages 5 to 19. It asks for 20 workers, the author's word of 29 December 2026; the launcher
rem never starts more. To pause: pause_stage20_windows.cmd, or create results\stage20_STOP. To go on: open this again;
rem it takes the stop file away and every run goes on from where it stood.
setlocal
cd /d "%~dp0src"
if exist "..\results\stage20_STOP" del "..\results\stage20_STOP"
set PYTHONUTF8=1
set STAGE20_WORKERS=20
"%~dp0..\python\python.exe" stage20_laptop.py
echo.
pause
