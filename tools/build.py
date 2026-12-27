"""Package the app as a folder with ScreenTune.exe, and zip it. Run through build.bat."""
import hashlib
import shutil
import sys
import tempfile
from importlib import metadata
from pathlib import Path

import PyInstaller.__main__

VERSION = "1.0.0"
ROOT = Path(__file__).parents[1]
DIST = ROOT / "dist"
APP = DIST / "ScreenTune"
sys.path.insert(0, str(ROOT / "app"))

numbers = tuple(map(int, VERSION.split("."))) + (0,)
fields = {"CompanyName": "Golthan", "FileDescription": "ScreenTune", "FileVersion": VERSION, "InternalName": "ScreenTune",
          "LegalCopyright": "Copyright (c) 2026 Golthan. MIT License.", "OriginalFilename": "ScreenTune.exe",
          "ProductName": "ScreenTune", "ProductVersion": VERSION}
strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())

with tempfile.TemporaryDirectory() as work:
    info = Path(work) / "version.txt"
    info.write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=[StringFileInfo("
                    f"[StringTable('040904B0', [{strings}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])",
                    "utf-8")
    PyInstaller.__main__.run([
        str(ROOT / "app" / "main.py"), "--name=ScreenTune", "--windowed", "--noconfirm", "--clean", "--noupx",
        f"--icon={ROOT / 'app' / 'icon.ico'}", f"--add-data={ROOT / 'app' / 'icon.ico'};.", f"--version-file={info}",
        f"--distpath={DIST}", f"--workpath={work}", f"--specpath={work}", "--log-level=WARN"])

(APP / "restore.bat").write_text('@echo off\nstart "" /wait "%~dp0ScreenTune.exe" --restore\n'
                                 "if errorlevel 1 (echo Some colors could not be restored.) else (echo Done.)\npause\n")
shutil.copy(ROOT / "LICENSE", APP / "LICENSE.txt")
notices = APP / "licenses"
notices.mkdir()
(notices / "README.txt").write_text(
    "ScreenTune itself is under the MIT License, see LICENSE.txt.\n\n"
    f"It includes Qt and PySide6 {metadata.version('PySide6_Essentials')} under the GNU LGPL version 3. They are the separate\n"
    "DLL files in _internal\\PySide6 and _internal\\shiboken6, which you may replace with your own build.\n"
    "Source: https://download.qt.io/official_releases/QtForPython/ and https://download.qt.io/official_releases/qt/\n\n"
    f"It includes Python {sys.version.split()[0]} under the PSF License, https://docs.python.org/3/license.html\n"
    "and the PyInstaller start program under the GPL with an exception that allows any use,\n"
    "https://pyinstaller.org/en/stable/license.html\n", "utf-8")
shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python.txt")
for name in ("LGPL-3.0.txt", "GPL-3.0.txt"):
    shutil.copy(ROOT / "licenses" / name, notices / name)

archive = Path(shutil.make_archive(str(DIST / f"ScreenTune-{VERSION}-windows"), "zip", DIST, "ScreenTune"))
print(archive.name, f"{archive.stat().st_size / 1e6:.1f} MB")
print("SHA-256", hashlib.sha256(archive.read_bytes()).hexdigest())
