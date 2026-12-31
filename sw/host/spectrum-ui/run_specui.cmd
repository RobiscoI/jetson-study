@echo off
rem Opens the spectrum window and connects to the Jetson. Options are passed on, for example:
rem   run_specui.cmd --host 127.0.0.1
setlocal
cd /d "%~dp0"
python -m specui --start %*
if errorlevel 1 pause
