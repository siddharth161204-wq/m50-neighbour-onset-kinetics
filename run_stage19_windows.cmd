@echo off
rem Stage 19 on Windows (DECISIONS.md D243). This repository sits in <folder>\repo19, with Python unpacked in
rem <folder>\python, as for Stages 5 to 18. It asks for 20 workers, the author having said on 21 December 2026 that
rem this computer is free; the launcher never starts more. To stop: create results\stage19_STOP (each worker stops
rem before its next job). To go on: delete that file and run this again.
setlocal
cd /d "%~dp0src"
set PYTHONUTF8=1
set STAGE19_WORKERS=20
"%~dp0..\python\python.exe" stage19_laptop.py
echo.
pause
