@echo off
title Neonatal Monitor - server
cd /d "%~dp0"
echo Neonatal Monitor: starting backend + public tunnel...
"backend\.venv\Scripts\python.exe" tools\start_server.py
echo.
pause
