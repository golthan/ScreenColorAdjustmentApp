"""Package the app as a setup program and as a zip file. Run through build.bat."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

import PyInstaller.__main__

VERSION = "1.2.0"
ROOT = Path(__file__).parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "app"))

places = [Path(os.environ[v], *sub, "Inno Setup 6", "ISCC.exe") for v, sub in
          (("LOCALAPPDATA", ["Programs"]), ("ProgramFiles(x86)", []), ("ProgramFiles", []))]
inno = next((p for p in places if p.exists()), None)
if not inno:
    sys.exit("Inno Setup 6 is needed: winget install JRSoftware.InnoSetup")

# Parts that come along but that this app never uses, or that every Windows 10 already has.
MODULES = ("ssl", "_ssl", "_hashlib", "bz2", "_bz2", "lzma", "_lzma", "_decimal", "multiprocessing", "pyexpat")
UNUSED = ("api-ms-win-*.dll", "ucrtbase.dll", "libcrypto*", "libssl*", "PySide6/opengl32sw.dll", "PySide6/Qt6Svg.dll",
          "PySide6/translations", "PySide6/plugins/generic", "PySide6/plugins/iconengines", "PySide6/plugins/tls",
          "PySide6/plugins/networkinformation", "PySide6/plugins/platforms/q[!w]*.dll",
          "PySide6/plugins/imageformats/q[!i]*.dll", "cv2/opencv_videoio_ffmpeg*.dll", "PIL/_avif*", "PIL/_imagingft*", "PIL/_webp*",
          "PIL/_imagingcms*", "PIL/_imagingtk*", "PySide6/plugins/imageformats/qicns.dll")

numbers = tuple(map(int, VERSION.split("."))) + (0,)
fields = {"CompanyName": "Golthan", "FileDescription": "ScreenTune", "FileVersion": VERSION, "InternalName": "ScreenTune",
          "LegalCopyright": "Copyright (c) 2026 Golthan. MIT License.", "OriginalFilename": "ScreenTune.exe",
          "ProductName": "ScreenTune", "ProductVersion": VERSION}
strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())

with tempfile.TemporaryDirectory() as work:
    out = Path(work) / "out"  # not in dist, where a copy may be running
    app = out / "ScreenTune"
    info = Path(work) / "version.txt"
    info.write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=[StringFileInfo("
                    f"[StringTable('040904B0', [{strings}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])",
                    "utf-8")
    PyInstaller.__main__.run([
        str(ROOT / "app" / "main.py"), "--name=ScreenTune", "--windowed", "--noconfirm", "--clean", "--noupx",
        f"--icon={ROOT / 'app' / 'icon.ico'}", f"--add-data={ROOT / 'app' / 'icon.ico'};.", f"--version-file={info}",
        f"--distpath={out}", f"--workpath={work}", f"--specpath={work}", "--log-level=WARN",
        *(f"--exclude-module={m}" for m in MODULES)])
    for pattern in UNUSED:
        for part in list((app / "_internal").glob(pattern)):
            shutil.rmtree(part) if part.is_dir() else part.unlink()

    (app / "restore.bat").write_text('@echo off\nstart "" /wait "%~dp0ScreenTune.exe" --restore\n'
                                     "if errorlevel 1 (echo Some colors could not be restored.) else (echo Done.)\npause\n")
    notices = app / "licenses"
    notices.mkdir()
    shutil.copy(ROOT / "LICENSE", notices / "ScreenTune.txt")
    (notices / "README.txt").write_text(
        "ScreenTune itself is under the MIT License, see ScreenTune.txt.\n\n"
        f"It includes Qt and PySide6 {metadata.version('PySide6_Essentials')} under the GNU LGPL version 3. They are the separate\n"
        "DLL files in _internal\\PySide6 and _internal\\shiboken6, which you may replace with your own build.\n"
        "Source: https://download.qt.io/official_releases/QtForPython/ and https://download.qt.io/official_releases/qt/\n\n"
        f"It includes Python {sys.version.split()[0]} under the PSF License, https://docs.python.org/3/license.html\n"
        "OpenCV (Apache 2.0), NumPy (BSD), Pillow (MIT-CMU) and pi-heif (BSD, with libheif and libde265 under the GNU LGPL\n"
        "version 3, as the separate file libheif*.dll). Their full texts are in the folders next to this file.\n"
        "and the PyInstaller start program under the GPL with an exception that allows any use,\n"
        "https://pyinstaller.org/en/stable/license.html\n", "utf-8")
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python.txt")
    for name in ("opencv-python-headless", "numpy", "pillow", "pi-heif"):
        for f in metadata.files(name):
            if ".dist-info" in f.parts[0] and "LICENSE" in f.name.upper():
                (notices / name).mkdir(exist_ok=True)
                shutil.copy(f.locate(), notices / name / f"{len(list((notices / name).iterdir())) + 1}-{f.name}.txt")
    for name in ("LGPL-3.0.txt", "GPL-3.0.txt"):
        shutil.copy(ROOT / "licenses" / name, notices / name)

    archive = Path(shutil.make_archive(str(DIST / f"ScreenTune-{VERSION}-windows"), "zip", out, "ScreenTune"))
    subprocess.run([inno, "/Qp", f"/DVersion={VERSION}", f"/DSource={app}", f"/O{DIST}", ROOT / "tools" / "setup.iss"], check=True)
ready = DIST / "ScreenTune"  # the same app, unzipped, to open from here
try:
    if ready.exists():
        ready.rename(DIST / "old")  # fails as a whole while the app is open, so a running copy is never half deleted
        shutil.rmtree(DIST / "old")
    shutil.unpack_archive(archive, DIST)
except PermissionError:
    sys.exit("dist\\ScreenTune is still the old version: close ScreenTune and run build.bat again.")
for f in (DIST / f"ScreenTune-{VERSION}-setup.exe", archive):
    print(f.name, f"{f.stat().st_size / 1e6:.1f} MB, SHA-256", hashlib.sha256(f.read_bytes()).hexdigest())
