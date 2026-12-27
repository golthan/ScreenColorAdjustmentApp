@echo off
cd /d "%~dp0"
if exist .venv\ready goto start
echo First start: downloading what ScreenTune needs (about 80 MB). This happens only once.
if not exist .venv\Scripts\pythonw.exe python -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto failed
echo ok> .venv\ready
:start
start "" .venv\Scripts\pythonw.exe app\main.py
exit /b 0
:failed
echo.
echo Setup failed. Install Python 3.10 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH", check the internet connection, then run this file again.
pause
exit /b 1
