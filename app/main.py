"""Start the app.  --restore: put the original colours back.  --apply: put the saved colours on.
--uninstall: --restore, and remove the shortcuts to this copy.  All three then exit."""
import ctypes
import os
import sys
import winreg
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

import lang
import look
import displays as hw
import shortcuts
from apply import Applier
from controller import Controller
from lang import APP, tr
from profiles import Store, shown
from window import Window

NAME = "SceenColorAdjustmentApp"  # folder and registry name; stays, or saved settings would be lost
FOLDER = Path(os.environ["APPDATA"]) / NAME
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WM_DISPLAYCHANGE, WM_POWERBROADCAST, WM_HOTKEY = 0x7E, 0x218, 0x312
RESUMED = (0x7, 0x12)
MOD_ALT_CTRL_SHIFT_NOREPEAT = 0x1 | 0x2 | 0x4 | 0x4000

user32 = ctypes.WinDLL("user32")
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]


class WindowsEvents(QAbstractNativeEventFilter):
    def __init__(self, controller):
        super().__init__()
        self.c = controller

    def nativeEventFilter(self, _kind, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == WM_HOTKEY:
            self.c.restore()
        elif msg.message == WM_DISPLAYCHANGE or (msg.message == WM_POWERBROADCAST and msg.wParam in RESUMED):
            self.c.hardware_changed()
        return False, 0


def login_command():
    if getattr(sys, "frozen", False):  # the packaged app is one program, without a separate Python
        return f'"{sys.executable}" --apply'
    python = Path(sys.executable).with_name("pythonw.exe")
    return f'"{python}" "{Path(__file__).resolve()}" --apply'


def set_login_apply(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, login_command())
        else:
            try:
                winreg.DeleteValue(k, NAME)
            except FileNotFoundError:
                pass


def tell_running_app(text):
    """True when another copy is running and took the request."""
    s = QLocalSocket()
    s.connectToServer(NAME)
    if not s.waitForConnected(500):
        return False
    s.write(text)
    s.waitForBytesWritten(1000)
    s.disconnectFromServer()
    return True


def run_once(restoring):
    store = Store(FOLDER)
    on, kept = store.load_state()
    if restoring:
        store.save_state(False, kept)
        set_login_apply(False)
        problems = Applier(FOLDER).restore(hw.enumerate_displays())
    else:
        targets = {k: shown(v) for k, v in kept.items()}
        found = hw.enumerate_displays()
        hw.adopt(targets, found)
        problems = Applier(FOLDER, store.option("control") == "monitor").apply(found, targets, True) if on else []
    if sys.stdout:  # there is none under pythonw
        sys.stdout.reconfigure(encoding="utf-8")
        print("\n".join(problems) or tr("Done."))
    return 1 if problems else 0


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    store = Store(FOLDER)
    lang.use(store.option("language"))
    restoring = "--restore" in sys.argv or "--uninstall" in sys.argv
    if "--uninstall" in sys.argv:
        for place in shortcuts.PLACES:
            if shortcuts.exists(place):
                shortcuts.switch(place, False)
    if tell_running_app(b"restore" if restoring else b"show"):
        return 0
    if restoring or "--apply" in sys.argv:
        return run_once(restoring)

    ctypes.windll.kernel32.CreateMutexW(None, False, "Golthan.ScreenTune")  # setup asks to close the app while this exists
    if not getattr(sys, "frozen", False):
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Golthan.ScreenTune")  # taskbar: our icon, not Python's
    app.setWindowIcon(QIcon(look.ICON))
    look.dress(app)
    try:
        controller = Controller(FOLDER)
    except OSError as e:
        QMessageBox.critical(None, APP, tr(
            "The backup of the original colors could not be read: {reason}. "
            "Try again later; nothing was changed.").format(reason=e.strerror))
        return 1
    QLocalServer.removeServer(NAME)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    server.listen(NAME)

    events = WindowsEvents(controller)
    app.installNativeEventFilter(events)

    window = Window(controller)
    hotkey_ok = bool(user32.RegisterHotKey(int(window.winId()), 1, MOD_ALT_CTRL_SHIFT_NOREPEAT, ord("R")))
    window.show_hotkey(hotkey_ok)
    controller.needs_login.connect(set_login_apply)

    def choose_language(code):
        lang.use(code)
        store.set_option("language", code)
        look.dress(app)
        window.build()

    window.language_chosen.connect(choose_language)

    def show():
        window.showNormal()
        window.raise_()
        window.activateWindow()

    def on_connection():
        s = server.nextPendingConnection()
        s.waitForReadyRead(500)
        if bytes(s.readAll()) == b"restore":
            controller.restore()
        else:
            show()
        s.deleteLater()

    server.newConnection.connect(on_connection)
    # Windows is closing: undo anything the user has not confirmed, within the few seconds it allows.
    app.commitDataRequest.connect(lambda _manager: controller.finish().result(4))
    show()
    code = app.exec()
    controller.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
