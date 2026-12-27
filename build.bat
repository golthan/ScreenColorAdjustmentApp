@echo off
rem Makes dist\ScreenTune-<version>-windows.zip, which runs without Python. Start run.bat once before this.
cd /d "%~dp0"
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check pyinstaller==6.* || exit /b 1
.venv\Scripts\python.exe tools\build.py
