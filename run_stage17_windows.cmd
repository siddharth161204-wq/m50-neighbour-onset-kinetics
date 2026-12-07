@echo off
rem Stage 17 on Windows (DECISIONS.md D201, D203). This repository sits in <folder>\repo17 (or any folder beside
rem <folder>\python), with Python unpacked in <folder>\python, as for Stages 5 to 11. It asks for 24 workers, every
rem core of the laptop, as the author asked on 7 December 2026 (D203 (2)), at 0.8 GB each (a three-dimensional run
rem holds about 0.67 GB). To stop: create results\stage17_STOP (each worker stops before its next search). To go on:
rem delete that file and run this again.
setlocal
cd /d "%~dp0src"
set PYTHONUTF8=1
set STAGE17_WORKERS=24
set STAGE17_GB_PER_WORKER=0.8
"%~dp0..\python\python.exe" stage17_laptop.py
echo.
pause
