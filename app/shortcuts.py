"""The app's shortcuts on the desktop and in the Start menu."""
import sys
from pathlib import Path

from PySide6.QtCore import QFile, QFileInfo, QStandardPaths

from lang import APP

PLACES = {"Desktop": QStandardPaths.DesktopLocation, "Start menu": QStandardPaths.ApplicationsLocation}


def target():
    return Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__).parents[1] / "run.bat"


def _file(place):
    return Path(QStandardPaths.writableLocation(PLACES[place])) / f"{APP}.lnk"


def exists(place):
    """False also for a shortcut to another copy, such as the one left behind after the folder was moved."""
    link = QFileInfo(str(_file(place))).symLinkTarget()
    return bool(link) and Path(link).exists() and target().exists() and Path(link).samefile(target())


def switch(place, on):
    f = _file(place)
    f.unlink(missing_ok=True)
    if on and not QFile.link(str(target()), str(f)):
        raise OSError(str(f))
