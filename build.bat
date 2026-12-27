@echo off
rem Makes the setup program and the zip file in dist. Start run.bat once before this. Needs Inno Setup 6.
cd /d "%~dp0"
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check pyinstaller==6.* || exit /b 1
.venv\Scripts\python.exe tools\build.py
