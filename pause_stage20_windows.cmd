@echo off
rem Pauses Stage 20 on Windows (DECISIONS.md D259): it makes results\stage20_STOP, waits, and says when every worker has
rem ended. Each worker writes the state of the run it is in, so nothing is lost; run_stage20_windows.cmd goes on from there.
setlocal
cd /d "%~dp0src"
set PYTHONUTF8=1
"%~dp0..\python\python.exe" stage20_laptop.py pause
echo.
pause
