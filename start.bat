@echo off
setlocal
cd /d "%~dp0"
title Telegram Bot

if exist ".venv\ready.txt" goto run

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if defined PY goto install
python --version >nul 2>&1 && set "PY=python"
if defined PY goto install
echo Python 3 is not installed.
echo Download it from https://www.python.org/downloads/ and then open this file again.
pause
exit /b 1

:install
echo First start: installing what the bot needs. This can take a few minutes...
%PY% -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
echo ok> ".venv\ready.txt"

:run
".venv\Scripts\python.exe" telegram_bot.py --setup-if-needed
if errorlevel 1 goto stopped
start "" ".venv\Scripts\pythonw.exe" telegram_bot.py
echo.
echo The bot is starting in the background. You can close this window.
pause
exit /b 0

:failed
echo.
echo Installation failed. Check the internet connection and try again.
:stopped
pause
exit /b 1
