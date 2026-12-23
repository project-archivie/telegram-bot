@echo off
cd /d "%~dp0"
if not exist ".venv\ready.txt" (
  echo Open start.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" telegram_bot.py --setup
pause
