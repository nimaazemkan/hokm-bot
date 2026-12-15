@echo off
title Hokm Club Bot
cd /d "%~dp0"

echo ==========================================================
echo    HOKM CLUB BOT  -  Miyaneh      (Hokm Bazan Miyaneh)
echo ==========================================================
echo.

python --version >nul 2>&1
if errorlevel 1 goto NOPYTHON

echo [1/3] Python found:
python --version
echo.

echo [2/3] Installing requirements (first run may take a few minutes)...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet
if errorlevel 1 goto PIPFAIL
echo       Done.
echo.

echo [3/3] Starting the bot. KEEP THIS WINDOW OPEN!
echo       To stop the bot press Ctrl+C
echo ==========================================================
echo.
python -u bot.py

echo.
echo Bot stopped. Run this file again to start it.
pause
exit /b 0

:NOPYTHON
echo [ERROR] Python is not installed or not in PATH.
echo.
echo 1. Download Python from: https://www.python.org/downloads/
echo 2. On the first setup screen, TICK "Add Python to PATH"
echo 3. Then run this file again.
echo.
pause
exit /b 1

:PIPFAIL
echo.
echo [ERROR] Could not install requirements. Check your internet and try again.
echo.
pause
exit /b 1
