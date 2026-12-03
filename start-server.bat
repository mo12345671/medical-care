@echo off
setlocal EnableDelayedExpansion
title Neonatal Monitor - server
cd /d "%~dp0"

rem First start on this laptop: install Python (if missing), the server packages and the tunnel programs.
if not exist "backend\.venv\Scripts\python.exe" (
  echo First start on this laptop: setting up. This takes a few minutes and happens only once.
  call :findpy
  if not defined PY (
    echo Installing Python 3.12 ...
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
    call :findpy
  )
  if not defined PY (
    echo.
    echo Could not install Python automatically. Install Python 3.12 from https://www.python.org/downloads/
    echo ^(tick "Add python.exe to PATH"^), then double-click this file again.
    pause
    exit /b 1
  )
  "!PY!" tools\setup_server.py
  if errorlevel 1 (
    echo Setup failed. Check the internet connection and double-click this file again.
    pause
    exit /b 1
  )
)
if not exist "tools\bin\ngrok.exe" if not exist "tools\bin\cloudflared.exe" "backend\.venv\Scripts\python.exe" tools\setup_server.py

echo Neonatal Monitor: starting server + internet address...
"backend\.venv\Scripts\python.exe" tools\start_server.py
echo.
pause
exit /b

:findpy
set "PY="
for %%V in (312 311 310 313) do (
  if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if not defined PY (
  where py >nul 2>nul && for /f "delims=" %%i in ('py -3 -c "import sys; print(sys.executable if sys.version_info >= (3, 10) else '')" 2^>nul') do set "PY=%%i"
)
if not defined PY (
  where python >nul 2>nul && for /f "delims=" %%i in ('python -c "import sys; print(sys.executable if sys.version_info >= (3, 10) else '')" 2^>nul') do set "PY=%%i"
)
exit /b 0
