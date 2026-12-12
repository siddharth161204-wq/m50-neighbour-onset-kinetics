@echo off
rem Stage 18 on Windows (DECISIONS.md D218). This repository sits in <folder>\repo18, with Python unpacked in
rem <folder>\python, as for Stages 5 to 17. It asks for 20 workers, the most the brief allows while another study
rem runs on this computer; the launcher never starts more. To stop: create results\stage18_STOP (each worker stops
rem before its next search). To go on: delete that file and run this again.
setlocal
cd /d "%~dp0src"
set PYTHONUTF8=1
set STAGE18_WORKERS=20
"%~dp0..\python\python.exe" stage18_laptop.py
echo.
pause
