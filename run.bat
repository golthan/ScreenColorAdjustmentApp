@echo off
cd /d "%~dp0"
fc /b requirements.txt .venv\ready >nul 2>&1 && goto start
echo First start: downloading what ScreenTune needs (about 150 MB). This happens only once per version.
if not exist .venv\Scripts\pythonw.exe python -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto failed
copy /y requirements.txt .venv\ready >nul
:start
start "" .venv\Scripts\pythonw.exe app\main.py
exit /b 0
:failed
echo.
echo Setup failed. Install Python 3.12 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH", check the internet connection, then run this file again.
pause
exit /b 1
