@echo off
rem Puts ScreenTune on the desktop and in the Start menu.
set "ROOT=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w = New-Object -ComObject WScript.Shell; foreach ($d in 'Desktop','Programs') { $s = $w.CreateShortcut((Join-Path ([Environment]::GetFolderPath($d)) 'ScreenTune.lnk')); $s.TargetPath = $env:ROOT + 'run.bat'; $s.WorkingDirectory = $env:ROOT; $s.WindowStyle = 7; $s.IconLocation = $env:ROOT + 'app\icon.ico'; $s.Save(); $s.FullName }"
if errorlevel 1 pause
