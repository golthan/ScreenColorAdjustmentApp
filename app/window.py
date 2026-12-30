"""The main window. Shows the controller's state and passes on what the user does."""
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QImage
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout,
                               QWidget)

import displays as hw
import feel
import lang
import shortcuts
from controller import CONFIRM_SECONDS
from lang import APP, AUTHOR, LANGUAGES, tr
from look import (Banner, Chart, Countdown, DropArea, Picker, PresetCard, Slider, Tabs, TestStrip, lift, scene, slide_to)
from profiles import LIMITS, NEUTRAL, PRESETS, SPECS, from_code, shown, to_code

# Grouped by what the eye judges: light, white, colour. None leaves a gap.
ROWS = [("brightness", "Brightness", " %"), ("contrast", "Contrast", " %"), ("gamma", "Gamma", ""), None,
        ("temperature", "Color temperature", " K"), ("red", "Red", " %"), ("green", "Green", " %"),
        ("blue", "Blue", " %"), None,
        ("saturation", "Saturation", " %"), ("hue", "Hue", "°")]


def describe(s):
    """One line about some settings, naming only what differs from the monitor's own colours."""
    parts = [f"{tr(t).lower()} {s[n]:g}{u.strip()}" for n, t, u in filter(None, ROWS) if s[n] != NEUTRAL[n]]
    return ", ".join(parts) or tr("original colors")


def to_array(picture):
    """A pasted picture as an RGB array."""
    import numpy as np
    picture = picture.convertToFormat(QImage.Format_RGB888)
    w, h = picture.width(), picture.height()
    return np.frombuffer(picture.constBits(), np.uint8).reshape(h, -1)[:, :3 * w].reshape(h, w, 3).copy()


def panel(title):
    """A card with a heading. Returns the card and its layout."""
    card, heading = QFrame(), QLabel(title)
    card.setObjectName("panel")
    heading.setObjectName("heading")
    box = QVBoxLayout(card)
    box.setContentsMargins(16, 12, 16, 14)
    box.addWidget(heading)
    lift(card)
    return card, box


class Row:
    """A slider and a number box showing one setting."""

    def __init__(self, name, title, unit, grid, line, on_change):
        lo, hi, _ = LIMITS[name]
        self.scale = 100 if name == "gamma" else 1
        self.title, self.slider = QLabel(title), Slider(name, self.scale)
        self.box = QDoubleSpinBox() if self.scale > 1 else QSpinBox()
        self.box.setRange(lo, hi)
        self.box.setSuffix(unit)
        self.box.setAlignment(Qt.AlignRight)
        self.box.setMinimumWidth(88)
        step = {"temperature": 100, "gamma": .05}.get(name, 1)
        self.box.setSingleStep(step)
        self.box.setKeyboardTracking(False)
        self.slider.setRange(round(lo * self.scale), round(hi * self.scale))
        self.slider.setSingleStep(round(step * self.scale))
        self.slider.setPageStep(round(step * self.scale) * 5)
        for w in (self.slider, self.box):
            w.setAccessibleName(title)
        self.title.setBuddy(self.box)
        self.reason = QLabel()
        self.reason.setObjectName("reason")
        grid.setRowMinimumHeight(line, 32)
        grid.addWidget(self.title, line, 0)
        grid.addWidget(self.slider, line, 1)
        grid.addWidget(self.box, line, 2)
        grid.addWidget(self.reason, line, 1, 1, 2)
        self.slider.valueChanged.connect(lambda v: self.box.setValue(v / self.scale if self.scale > 1 else v))
        self.box.valueChanged.connect(lambda v: self._typed(v, on_change))
        self.slider.sliderMoved.connect(self.slider.show_value)

    def _typed(self, value, on_change):
        self.slider.blockSignals(True)
        self.slider.setValue(round(value * self.scale))
        self.slider.blockSignals(False)
        self.slider.show_value(self.slider.value())
        on_change()

    def show(self, value, reason):
        for w in (self.slider, self.box):
            w.setVisible(not reason)
        self.reason.setVisible(bool(reason))
        self.reason.setText(reason)
        if value is not None:
            for w, v in ((self.slider, round(value * self.scale)), (self.box, value)):
                w.blockSignals(True)
                if w.value() != v:  # setting the same value would wipe what is being typed
                    w.setValue(v)
                w.blockSignals(False)
            self.slider.show_value(self.slider.value())


class Window(QWidget):
    language_chosen = Signal(str)
    photo_read = Signal(object)

    def __init__(self, controller):
        super().__init__()
        self.c, self.hotkey_ok, self.root = controller, True, None
        self.setWindowTitle(APP)
        self.resize(1040, 820)
        frame = QVBoxLayout(self)
        frame.setContentsMargins(0, 0, 0, 0)
        self.build()
        self.c.displays_changed.connect(self.show_displays)
        self.c.changed.connect(self.show_state)
        self.c.message.connect(self.show_message)
        self.charts, self.reader = [], ThreadPoolExecutor(1)
        self.photo_read.connect(self.show_photo)
        self.c.checked.connect(self.show_check)
        self.feel = feel.Feel()

    def build(self):
        """Make everything inside the window. Runs again when the language changes."""
        tab, key = (self.tabs.currentIndex(), self.key()) if self.root else (0, None)
        if self.root:
            self.layout().removeWidget(self.root)
            self.root.hide()
            self.root.deleteLater()
        self.root = QWidget()
        page = QVBoxLayout(self.root)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(Banner())
        self.tabs, self.pages = Tabs(), QStackedWidget()
        for title, build in ((tr("Color"), self.colour_page), (tr("By feel"), self.feel_page), (tr("Profiles"), self.profile_page),
                             (tr("Photo"), self.photo_page), (tr("Settings"), self.settings_page)):
            self.tabs.addTab(title)
            self.pages.addWidget(build())
        self.tabs.setCurrentIndex(tab)
        self.pages.setCurrentIndex(tab)
        self.tabs.currentChanged.connect(lambda i: slide_to(self.pages, i))
        page.addWidget(self.tabs)
        page.addWidget(self.pages, 1)
        page.addWidget(self.footer())
        self.layout().addWidget(self.root)
        self.show_hotkey(self.hotkey_ok)
        self.show_displays()
        self.picker.setCurrentIndex(max(0, self.picker.findData(key)))
        self.fill_profiles()
        if self.c.displays:
            self.status.clear()

    # --- building ---

    def colour_page(self):
        page = QWidget()
        body = QGridLayout(page)
        body.setContentsMargins(20, 14, 20, 8)
        body.setSpacing(14)
        body.setColumnStretch(1, 1)

        self.presets, box = panel(tr("Presets"))
        cards = QGridLayout()
        cards.setSpacing(6)
        box.addLayout(cards, 1)
        self.preset_buttons = []
        for i, p in enumerate(PRESETS):
            b = PresetCard(tr(p["name"]), p["settings"])
            b.setToolTip(tr(p["about"]))
            b.setAccessibleName(tr(p["name"]))
            b.setAccessibleDescription(tr(p["about"]))
            b.clicked.connect(lambda _=False, p=p: self.use_preset(p))
            cards.addWidget(b, i // 2, i % 2)
            self.preset_buttons.append(b)
        self.all_displays = QCheckBox(tr("Use presets on all displays"))
        self.all_displays.setChecked(True)
        box.addWidget(self.all_displays)
        body.addWidget(self.presets, 0, 0)

        self.manual, box = panel(tr("Adjust each display"))
        self.picker = Picker()
        self.picker.setAccessibleName(tr("Display being adjusted"))
        self.picker.currentIndexChanged.connect(self.show_state)
        self.match, reset = QPushButton(tr("Match colors")), QPushButton(tr("Reset this display"))
        self.match.setObjectName("primary")
        self.match.setToolTip(tr("Gives the other displays this one's brightness, color temperature,"
                                 " gamma, R/G/B, saturation and hue. Contrast stays, because every "
                                 "monitor has its own scale."))
        self.match.clicked.connect(lambda: self.key() and self.c.match_others(self.key()))
        reset.setToolTip(tr("Also removes what the photo found for this display."))
        reset.clicked.connect(self.reset_display)
        top = QHBoxLayout()
        top.addWidget(self.picker, 1)
        top.addWidget(self.match)
        top.addWidget(reset)
        box.addLayout(top)
        self.follow = QCheckBox(tr("Other displays follow this one"))
        self.follow.setToolTip(tr("Every change goes to all displays, except contrast. What a photo found for each "
                                  "display stays."))
        self.follow.setChecked(self.c.store.option("follow") == "on")
        self.follow.clicked.connect(lambda on: self.guard(lambda: self.set_follow(on)))
        box.addWidget(self.follow)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(0)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addStretch(1)
        self.rows = {}
        for i, row in enumerate(ROWS):
            if row:
                n, title, unit = row
                self.rows[n] = Row(n, tr(title), unit, grid, i, lambda n=n: self.slid(n))
            else:
                grid.setRowMinimumHeight(i, 10)
        self.places = self.note("")
        self.places.setObjectName("quiet")
        box.addWidget(self.places)
        strip = TestStrip()
        box.addWidget(strip)
        body.addWidget(self.manual, 0, 1)
        return page

    def feel_page(self):
        page = QWidget()
        body = QGridLayout(page)
        body.setContentsMargins(20, 14, 20, 8)
        body.setSpacing(14)
        for column, (title, wishes) in enumerate((
                (tr("What is wrong with the picture?"), (
                    ("dark", tr("Too dark")), ("glaring", tr("Too bright, glaring")),
                    ("shadows", tr("I cannot see dark areas")), ("faded", tr("Black looks gray")),
                    ("blue", tr("Has a blue tint")), ("yellow", tr("Has a yellow tint")),
                    ("green", tr("Has a green tint")), ("pink", tr("Has a pink tint")),
                    ("red", tr("Has a red tint")), ("pale", tr("Colors look pale")),
                    ("strong", tr("Colors look too strong")))),
                (tr("How would you like it?"), (
                    ("brighter", tr("A bit brighter")), ("darker", tr("A bit darker")),
                    ("warmer", tr("A bit warmer (yellow)")), ("cooler", tr("A bit cooler (blue)")),
                    ("vivid", tr("More vivid colors")), ("calm", tr("Calmer colors")),
                    ("rest", tr("Easier on the eyes")))))):
            card, box = panel(title)
            grid = QGridLayout()
            grid.setSpacing(8)
            box.addLayout(grid)
            box.addStretch(1)
            for i, (wish, text) in enumerate(wishes):
                b = QPushButton(text)
                b.clicked.connect(lambda _=False, wish=wish: self.wish(wish))
                grid.addWidget(b, i // 2, i % 2)
            body.addWidget(card, 0, column)
            body.setColumnStretch(column, 1)
        card, box = panel(tr("What the app did"))
        line = QHBoxLayout()
        line.addWidget(QLabel(tr("Change")))
        self.feel_target = Picker()
        self.feel_target.setAccessibleName(tr("Change"))
        line.addWidget(self.feel_target, 1)
        box.addLayout(line)
        self.feel_result = self.note(tr("Click what you see or what you want. Each click is a small step. If you went too "
                                        "far, click the opposite: the steps get smaller until it fits."))
        self.feel_result.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        box.addWidget(self.feel_result, 1)
        box.addWidget(TestStrip())
        body.addWidget(card, 1, 0, 1, 2)
        body.setRowStretch(1, 1)
        return page

    def profile_page(self):
        page = QWidget()
        body = QHBoxLayout(page)
        body.setContentsMargins(20, 14, 20, 8)
        body.setSpacing(14)
        card, box = panel(tr("Saved profiles"))
        hint = QLabel(tr("A profile remembers the colors of every display. Double-click to use one."))
        hint.setObjectName("quiet")
        hint.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(hint, 1)
        views = QButtonGroup(card)  # one of them is always on
        for view, text in (("icons", tr("Icons")), ("list", tr("List"))):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setChecked(view == self.c.store.option("profile_view"))
            b.clicked.connect(lambda _=False, view=view: self.guard(lambda: self.set_profile_view(view)))
            views.addButton(b)
            top.addWidget(b)
        box.addLayout(top)
        self.profiles = QListWidget()
        self.profiles.setAccessibleName(tr("Profile list"))
        self.profiles.itemDoubleClicked.connect(lambda _item: self.guard(self.use_profile))
        self.profiles.currentRowChanged.connect(self.show_profile_buttons)
        box.addWidget(self.profiles, 1)
        body.addWidget(card, 1)
        card, buttons = panel(tr("Actions"))
        self.need_profile = []
        for text, action, needs in ((tr("Save current colors…"), self.save_new, False), (tr("Use"), self.use_profile, True),
                                    (tr("Update with current colors"), self.overwrite, True),
                                    (tr("Rename…"), self.rename, True), (tr("Delete"), self.delete, True),
                                    (tr("Copy code"), self.copy_code, True), (tr("Paste code…"), self.paste_code, False)):
            b = QPushButton(text)
            if not needs and action == self.save_new:
                b.setObjectName("primary")
            b.clicked.connect(lambda _=False, a=action: self.guard(a))
            buttons.addWidget(b)
            if needs:
                self.need_profile.append(b)
        buttons.addStretch(1)
        body.addWidget(card)
        return page

    def photo_page(self):
        page = QWidget()
        body = QHBoxLayout(page)
        body.setContentsMargins(20, 14, 20, 8)
        body.setSpacing(14)
        card, box = panel(tr("Take the photo"))
        for i, text in enumerate((
                tr("Turn off HDR and Night Light. The displays should have been on for 30 minutes."),
                tr("Darken the room and wipe the lens. No flash and no filter."),
                tr("Click the button below. Every display then shows a color chart."),
                tr("From your usual seat, take one photo of all displays, with every corner in it."),
                tr("Tap and hold on a white square, then lower the exposure a little, so that white looks light gray."),
                tr("Click or press Esc to close the charts. Send the original photo to this computer by cable or "
                   "as a file. Chat apps shrink pictures.")), 1):
            box.addWidget(self.note(f"{i}. {text}"))
        self.show_charts_button = QPushButton(tr("Show the color charts"))
        self.show_charts_button.setObjectName("primary")
        self.show_charts_button.clicked.connect(lambda: self.guard(self.show_charts))
        box.addSpacing(6)
        box.addWidget(self.show_charts_button)
        box.addStretch(1)
        body.addWidget(card, 2)
        card, box = panel(tr("Check the photo"))
        self.photo = DropArea(tr("Drop the photo here"))
        self.photo.dropped.connect(lambda mime: self.guard(lambda: self.take_photo(mime)))
        box.addWidget(self.photo, 1)
        self.photo_result = self.note("")
        self.photo_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.addWidget(self.photo_result)
        line = QHBoxLayout()
        choose, paste = QPushButton(tr("Choose a photo…")), QPushButton(tr("Paste"))
        self.measured = None  # the last good photo
        choose.clicked.connect(self.choose_photo)
        paste.clicked.connect(lambda: self.guard(lambda: self.take_photo(QGuiApplication.clipboard().mimeData())))
        line.addWidget(choose)
        line.addWidget(paste)
        line.addStretch(1)
        box.addLayout(line)
        line = QHBoxLayout()
        self.goal, self.use_photo = Picker(), QPushButton(tr("Match colors"))
        self.goal.setAccessibleName(tr("Make the others look like"))
        self.goal.currentIndexChanged.connect(lambda _i: self.show_differences())
        self.use_photo.setObjectName("primary")
        self.use_photo.clicked.connect(self.match_by_photo)
        line.addWidget(QLabel(tr("Make the others look like")))
        line.addWidget(self.goal, 1)
        line.addWidget(self.use_photo)
        self.photo_match = QWidget()
        self.photo_match.setLayout(line)
        line.setContentsMargins(0, 0, 0, 0)
        self.photo_match.setEnabled(False)
        box.addWidget(self.photo_match)
        body.addWidget(card, 3)
        return page

    def settings_page(self):
        page = QWidget()
        body = QVBoxLayout(page)
        body.setContentsMargins(20, 14, 20, 8)
        body.setSpacing(14)
        card, box = panel(tr("Language"))
        self.language = Picker()
        self.language.setAccessibleName(tr("Language"))
        self.language.setMaximumWidth(280)
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(self.language.findData(lang.current))
        # Queued: the choice rebuilds the window, this list included.
        self.language.activated.connect(lambda _i: self.language_chosen.emit(self.language.currentData()),
                                        Qt.QueuedConnection)
        box.addWidget(self.language)
        body.addWidget(card)
        card, box = panel(tr("Shortcuts"))
        line = QHBoxLayout()
        for place in shortcuts.PLACES:
            b = QCheckBox(tr(place))
            b.setChecked(shortcuts.exists(place))
            b.clicked.connect(lambda on, b=b, place=place: self.set_shortcut(b, place, on))
            line.addWidget(b)
        line.addStretch(1)
        box.addLayout(line)
        body.addWidget(card)
        card, self.display_list = panel(tr("Displays"))
        self.display_rows = QVBoxLayout()
        self.display_list.addLayout(self.display_rows)
        line = QHBoxLayout()
        self.monitor_box = QCheckBox(tr("Change colors inside the monitor when it allows that"))
        self.monitor_box.setToolTip(tr("Otherwise, colors change through Windows. Turn this off if your monitor reacts "
                                       "strangely."))
        self.monitor_box.setChecked(self.c.store.option("control") == "monitor")
        self.monitor_box.clicked.connect(lambda on: self.guard(lambda: self.c.use_monitor(on)))
        self.check_button = QPushButton(tr("Check the monitors"))
        self.check_button.clicked.connect(self.check_monitors)
        line.addWidget(self.monitor_box, 1)
        line.addWidget(self.check_button)
        self.display_list.addLayout(line)
        body.addWidget(card)
        card, box = panel(tr("Saving and restoring"))
        for text in (tr("Every change is saved at once. The colors stay after you close the app or "
                        "restart the computer."),
                     tr("Brightness or contrast below 10% must be confirmed within 15 seconds, so a "
                        "dark screen cannot trap you.")):
            box.addWidget(self.note(text))
        self.hotkey = self.note("")
        box.addWidget(self.hotkey)
        body.addWidget(card)
        card, box = panel(tr("About"))
        box.addWidget(self.note(tr("{app}, version 1. Made by {author}.").format(app=APP, author=AUTHOR)))
        body.addWidget(card)
        body.addStretch(1)
        return page

    @staticmethod
    def note(text):
        label = QLabel(text)
        label.setWordWrap(True)
        return label

    def footer(self):
        bar = QWidget()
        line = QHBoxLayout(bar)
        line.setContentsMargins(24, 4, 20, 14)
        self.status = QLabel(tr("Looking for displays…"))
        self.status.setWordWrap(True)
        self.trial = QWidget()
        trial = QHBoxLayout(self.trial)
        trial.setContentsMargins(0, 0, 0, 0)
        self.countdown = Countdown(CONFIRM_SECONDS)
        keep = QPushButton(tr("Keep this level"))
        keep.setObjectName("primary")
        keep.clicked.connect(self.c.keep)
        trial.addWidget(self.countdown)
        trial.addWidget(keep)
        # Keeps its place when hidden, so nothing moves under the mouse while a slider is dragged.
        policy = self.trial.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.trial.setSizePolicy(policy)
        self.back, restore = QPushButton(tr("Undo")), QPushButton(tr("Restore original colors"))
        self.back.clicked.connect(self.c.undo)
        restore.clicked.connect(self.c.restore)
        line.addWidget(self.status, 1)
        for w in (self.trial, self.back, restore):
            line.addWidget(w)
        return bar

    # --- showing ---

    def display(self):
        return next((d for d in self.c.displays if d.key == self.key()), None)

    def key(self):
        return self.picker.currentData()

    def name_of(self, d):
        return self.c.live.get(d.key, {}).get("specs", {}).get("name") or d.label

    def show_displays(self):
        chosen = self.key()
        self.picker.blockSignals(True)
        self.picker.clear()
        while item := self.display_rows.takeAt(0):
            item.widget().deleteLater()
        for d in self.c.displays:
            title = f"{self.name_of(d)}: {tr(d.connector)}, {d.mode}"
            self.picker.addItem(title, d.key)
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(QLabel(title), 1)
            edit = QPushButton(tr("Edit details…"))
            edit.clicked.connect(lambda _=False, d=d: self.edit_specs(d))
            line.addWidget(edit)
            self.display_rows.addWidget(row)
        self.picker.setCurrentIndex(max(0, self.picker.findData(chosen)))
        self.picker.blockSignals(False)
        chosen = self.feel_target.currentData()
        self.feel_target.clear()
        if len(self.c.displays) > 1:
            self.feel_target.addItem(tr("All displays"), None)
        for d in self.c.displays:
            self.feel_target.addItem(self.name_of(d), d.key)
        self.feel_target.setCurrentIndex(max(0, self.feel_target.findData(chosen)))
        self.pages.widget(1).setEnabled(bool(self.c.displays))
        self.check_button.setEnabled(bool(self.c.displays))
        for w in (self.presets, self.manual):
            w.setEnabled(bool(self.c.displays))
        several = len(self.c.displays) > 1
        self.match.setEnabled(several)
        self.follow.setVisible(several)
        self.show_charts_button.setEnabled(bool(self.c.displays))
        self.show_state()

    def show_settings(self):
        d = self.display()
        if not d:
            return
        s = self.c.settings(d.key)
        hdr = tr("HDR is on. Turn HDR off to adjust this")
        for name, row in self.rows.items():
            value, reason = s[name], ""
            if name in ("brightness", "contrast"):
                value = self.c.percent(d, name)
                if name not in d.levels:
                    reason = tr("This monitor cannot be adjusted from the computer")
            elif not self.c.where(d, name):
                reason = hdr if d.hdr else tr("The graphics card does not support this here") if name in (
                    "saturation", "hue") else tr("This display does not support color curves")
            row.show(value, reason)
        names = {place: ", ".join(tr(title) for n, title, _ in filter(None, ROWS) if self.c.where(d, n) == place)
                 for place in ("monitor", "windows")}
        self.places.setText("\n".join(
            text.format(names=names[place]) for place, text in (
                ("monitor", tr("Changed inside the monitor: {names}.")),
                ("windows", tr("Changed through Windows: {names}."))) if names[place]))

    def show_state(self):
        self.show_settings()
        now = self.c.settings(self.key()) if self.c.on and self.key() else None
        for b, p in zip(self.preset_buttons, PRESETS):
            b.setChecked(p["settings"] == now)
        self.trial.setVisible(self.c.seconds_left > 0)
        if self.c.seconds_left:
            self.countdown.show_left(self.c.seconds_left)
        self.back.setEnabled(bool(self.c.before or self.c.seconds_left))

    def show_hotkey(self, ok):
        self.hotkey_ok = ok
        self.hotkey.setText(tr("While the app is open, Ctrl+Alt+Shift+R brings back the original "
                               "colors if you cannot see clearly. When it is closed, run restore.bat"
                               " in the app's folder.") if ok else
                            tr("Another app is using Ctrl+Alt+Shift+R. Use the Restore button or run"
                               " restore.bat instead."))

    def show_message(self, text, problem):
        self.status.setText(tr("Note: {text}").format(text=text) if problem else text)

    # --- colour ---

    def slid(self, name):
        self.adjust({name: self.rows[name].box.value()})

    def adjust(self, changes, matches={}):
        """Change the chosen display, and with it the others when they follow."""
        if not self.key():
            return
        keys = [d.key for d in self.c.displays] if self.follow.isChecked() else [self.key()]
        self.c.change({k: {**self.c.settings(k), **{n: v for n, v in changes.items() if n != "contrast" or k == self.key()}}
                       for k in keys}, matches)

    def reset_display(self):
        self.adjust(NEUTRAL, {self.key(): None})

    def set_follow(self, on):
        self.c.store.set_option("follow", "on" if on else "off")
        if on and self.key():
            self.c.match_others(self.key())

    def wish(self, wish):
        target = self.feel_target.currentData()
        size, updates, lines = self.feel.step(wish, target), {}, []
        titles = {n: (tr(t), u) for n, t, u in filter(None, ROWS)}
        for d in self.c.displays:
            if target not in (None, d.key):
                continue
            s = {**self.c.settings(d.key), "brightness": self.c.percent(d, "brightness")}
            changes, why = feel.change(wish, s, size, {n for n in titles if self.c.where(d, n)})
            if changes:
                updates[d.key] = {**self.c.settings(d.key), **changes}
            did = ", ".join(f"{titles[n][0]} {s[n]:g} → {v:g}{titles[n][1]}" for n, v in changes.items())
            lines.append(f"{self.name_of(d)}: {did + '. ' if did else ''}{why}")
        if updates:
            self.c.change(updates, new_step=True)
        self.feel_result.setText("\n".join(lines))

    def use_preset(self, preset):
        keys = [d.key for d in self.c.displays] if self.all_displays.isChecked() or self.follow.isChecked() else [self.key()]
        self.c.change({k: preset["settings"] for k in keys if k})
        self.show_state()  # a second click on the preset in use must not clear its outline

    # --- profiles ---

    def guard(self, action):
        """Profile actions raise ValueError or OSError with something the user should read."""
        try:
            action()
        except ValueError as e:
            self.ask(tr("That did not work: {reason}.").format(reason=e), tr("OK"))
        except OSError as e:
            self.ask(tr("The file could not be written: {reason}.").format(reason=e.strerror or e), tr("OK"))

    def ask(self, text, yes, no=None):
        """Our own button texts, because Qt only knows some of the languages."""
        box = QMessageBox(QMessageBox.Question if no else QMessageBox.Warning, APP, text, parent=self)
        agree = box.addButton(yes, QMessageBox.AcceptRole)
        if no:
            box.setDefaultButton(box.addButton(no, QMessageBox.RejectRole))
        box.exec()
        return box.clickedButton() is agree

    def chosen(self):
        item = self.profiles.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def fill_profiles(self, choose=None):
        choose = choose or self.chosen()
        self.profiles.clear()
        icons = self.c.store.option("profile_view") == "icons"
        size = QSize(124, 88) if icons else QSize(112, 56)
        self.profiles.setViewMode(QListWidget.IconMode if icons else QListWidget.ListMode)
        self.profiles.setMovement(QListWidget.Static)
        self.profiles.setResizeMode(QListWidget.Adjust)
        self.profiles.setIconSize(size)
        for name in self.c.store.names():
            entries = self.c.store.load(name)["displays"].values()
            about = "\n".join(f"{e['specs'].get('name') or e['label']}: {describe(e['settings'])}" for e in entries)
            first = next(iter(entries), {"settings": NEUTRAL})["settings"]
            picture, icon = scene(first, size), QIcon()
            for mode in (QIcon.Normal, QIcon.Selected):  # otherwise Qt tints the selected one
                icon.addPixmap(picture, mode)
            item = QListWidgetItem(icon, name if icons else f"{name}\n{about}")
            if icons:
                item.setSizeHint(QSize(156, 144))
                item.setToolTip(f"{name}\n{about}")
                item.setData(Qt.AccessibleDescriptionRole, about)
            item.setData(Qt.UserRole, name)
            self.profiles.addItem(item)
            if name == choose:
                self.profiles.setCurrentItem(item)
        if self.profiles.count() and not self.profiles.currentItem():
            self.profiles.setCurrentRow(0)
        self.show_profile_buttons()

    def set_profile_view(self, view):
        self.c.store.set_option("profile_view", view)
        self.fill_profiles()

    def show_profile_buttons(self):
        for b in self.need_profile:
            b.setEnabled(bool(self.chosen()))

    def current_displays(self):
        """Displays as they are now, keeping stored ones that are unplugged."""
        out = dict(self.c.live)
        for d in self.c.displays:
            out.setdefault(d.key, self.c._entry(d.key))
        return out

    def ask_text(self, title, label, text, agree):
        box = QInputDialog(self)
        box.setWindowTitle(title)
        box.setLabelText(label)
        box.setTextValue(text)
        box.setOkButtonText(agree)
        box.setCancelButtonText(tr("Cancel"))
        box.resize(460, box.sizeHint().height())  # wide enough for the code of two displays
        return box.textValue().strip() if box.exec() else ""

    def ask_name(self, title, text=""):
        name = self.ask_text(title, tr("Profile name:"), text, tr("Save"))
        if not name:
            return None
        if self.c.store.exists(name) and name.casefold() != text.casefold() and not self.confirm(
                tr("A profile named “{name}” exists. Replace it?").format(name=name)):
            return None
        return name

    def confirm(self, text):
        return self.ask(text, tr("Yes"), tr("No"))

    def use_profile(self):
        p = self.c.store.load(self.chosen())
        hw.adopt(p["displays"], self.c.displays)
        here = {d.key for d in self.c.displays}
        updates = {k: v["settings"] for k, v in p["displays"].items() if k in here}
        if not updates:
            raise ValueError(tr("this profile has nothing for the connected displays"))
        self.c.change(updates, {k: v["match"] for k, v in p["displays"].items() if "match" in v})

    def save_new(self):
        if name := self.ask_name(tr("Save new profile")):
            self.c.store.save(name, self.current_displays())
            self.fill_profiles(name)

    def overwrite(self):
        name = self.chosen()
        if self.confirm(tr("Replace “{name}” with the current colors?").format(name=name)):
            self.c.store.save(name, self.current_displays())
            self.fill_profiles(name)

    def rename(self):
        old = self.chosen()
        if name := self.ask_name(tr("Rename profile"), old):
            self.c.store.rename(old, name)
            self.fill_profiles(name)

    def delete(self):
        name = self.chosen()
        if self.confirm(tr("Delete the profile “{name}” for good?").format(name=name)):
            self.c.store.delete(name)
            self.fill_profiles()

    def copy_code(self):
        stored = self.c.store.load(self.chosen())["displays"]
        hw.adopt(stored, self.c.displays)
        here = [stored[d.key] for d in self.c.displays if d.key in stored]
        code = to_code([e["settings"] for e in here or stored.values()])
        QGuiApplication.clipboard().setText(code)
        self.show_message(tr("Code copied: {code}").format(code=code), False)

    def paste_code(self):
        copied = QGuiApplication.clipboard().text().strip()
        text = self.ask_text(tr("Paste code"), tr("The colors are saved as a new profile. Code:"),
                             copied if copied.upper().startswith("ST1") and len(copied) < 300 else "", tr("Continue"))
        if not text:
            return
        shared = from_code(text)
        if not self.c.displays:
            raise ValueError(tr("this profile has nothing for the connected displays"))
        if name := self.ask_name(tr("Save new profile")):
            # Display 1 of the code goes to display 1 here, and so on; displays beyond the code get its last colours.
            self.c.store.save(name, {d.key: {**self.c._entry(d.key), "settings": shared[min(i, len(shared) - 1)]}
                                     for i, d in enumerate(self.c.displays)})
            self.fill_profiles(name)

    # --- photo ---

    def charted(self):
        """The displays in the order in which their charts are numbered: from left to right."""
        return sorted(self.c.displays, key=lambda d: d.rect[:2])[:8]

    def chart_of(self, d):
        return {"key": d.key, "size": d.rect[2:], "settings": self.c.settings(d.key),
                "match": self.c.live.get(d.key, {}).get("match")}

    def show_charts(self):
        import photo  # here, because OpenCV would slow down every start of the app
        screens = {s.geometry().topLeft().toTuple(): s for s in QGuiApplication.screens()}
        displays = self.charted()
        if not displays or any(d.rect[:2] not in screens for d in displays):
            raise ValueError(tr("the displays have changed, try again in a few seconds"))
        self.c.flush()  # the photo must show the colors that are written down here
        turn = self.c.store.add_chart([self.chart_of(d) for d in displays], photo.ROUNDS)
        self.charts = [Chart(screens[d.rect[:2]], photo.draw(i, *d.rect[2:], turn)) for i, d in enumerate(displays)]
        for chart in self.charts:
            chart.closed.connect(self.close_charts)
            chart.showFullScreen()
        self.charts[0].activateWindow()

    def close_charts(self):
        charts, self.charts = self.charts, []
        for chart in charts:
            chart.close()

    def closeEvent(self, event):
        self.close_charts()  # an open chart would keep the app running without its window
        super().closeEvent(event)

    def choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Choose a photo…"), "",
                                              "JPG, PNG, HEIC (*.jpg *.jpeg *.png *.heic *.heif)")
        if path:
            self.check_photo(path)

    def take_photo(self, mime):
        files = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
        picture = QImage(mime.imageData()) if mime.hasImage() and not files else QImage()
        if not files and picture.isNull():
            raise ValueError(tr("there is no photo to paste"))
        self.check_photo(files[0] if files else picture)

    def check_photo(self, source):
        here = {d.key: d for d in self.c.displays}
        now = [self.chart_of(d) for d in self.charted()]
        displays = []
        for turn in range(3):
            chart = self.c.store.chart(turn) or now
            names = [self.name_of(here[e["key"]]) if e["key"] in here else e["key"] for e in chart]
            names = [f"{n} ({i})" if names.count(n) > 1 else n for i, n in enumerate(names, 1)]  # from left to right
            displays.append([(n, *e["size"], here.get(e["key"]), e) for n, e in zip(names, chart)])
        self.measured = None
        self.photo_match.setEnabled(False)
        self.photo_result.setText(tr("Checking the photo…"))

        def work():
            try:
                import photo
                image = photo.load(source) if isinstance(source, str) else to_array(source)
                self.photo_read.emit((image, photo.read(image, displays)))
            except ValueError as e:
                self.photo_read.emit(tr("That did not work: {reason}.").format(reason=e))
            except OSError as e:
                self.photo_read.emit(tr("The photo could not be opened: {reason}.").format(reason=e.strerror or e))
            except Exception as e:  # OpenCV has its own errors; without an answer the page would wait forever
                self.photo_read.emit(tr("The photo could not be opened: {reason}.").format(reason=type(e).__name__))
        self.reader.submit(work)

    def show_photo(self, result):
        if isinstance(result, str):
            self.photo_result.setText(result)
            return
        image, reading = result
        self.photo.show_photo(image, [o for o in reading.found if o is not None])
        if reading.problems or len(reading.found) < 2:
            self.photo_result.setText("\n".join(reading.problems) or tr(
                "The photo is good, but matching needs at least two displays."))
            return
        if any(d is None for _, _, _, d, _ in reading.displays):
            self.photo_result.setText(tr("The displays have changed since this photo. Show the charts again and take "
                                         "a new one."))
            return
        self.measured, chosen = reading, self.goal.currentText()
        self.goal.blockSignals(True)
        self.goal.clear()
        self.goal.addItems([name for name, *_ in reading.displays])
        self.goal.setCurrentIndex(max(0, self.goal.findText(chosen)))
        self.goal.blockSignals(False)
        self.photo_match.setEnabled(True)
        self.show_differences()

    def solve_photo(self):
        import solve
        _, _, _, displays, entries = zip(*self.measured.displays)
        return displays, solve.match(self.measured.colours, [shown(e) for e in entries], self.goal.currentIndex(),
                                     [bool(self.c.where(d, "saturation")) for d in displays])

    def show_differences(self):
        if not self.measured:
            return
        _, (_, differences, brightness) = self.solve_photo()
        goal = self.goal.currentIndex()
        self.photo_result.setText("\n".join([tr("The photo is good.")] + [
            tr("{name}: color difference {d}, {b}% as bright as {goal}.").format(
                name=self.measured.displays[i][0], d=round(d), b=round(100 * b), goal=self.goal.currentText())
            for i, (d, b) in enumerate(zip(differences, brightness)) if i != goal]))

    def match_by_photo(self):
        displays, (settings, _, _) = self.solve_photo()
        import solve
        goal, entries = self.goal.currentIndex(), [e for *_, e in self.measured.displays]
        # The photo only sets the match of each display. The colors chosen since then stay, those of the goal for all.
        chosen, base = self.c.settings(displays[goal].key), entries[goal]["settings"]
        if not self.c.where(displays[goal], "saturation"):  # it shows 100%, whatever is stored
            chosen, base = {**chosen, "saturation": 100}, {**base, "saturation": 100}
        self.c.change({d.key: {**chosen, **{k: self.c.settings(d.key)[k] for k in ("brightness", "contrast")}}
                       for d in displays},
                      {d.key: e["match"] if i == goal else solve.as_match(s, base, e["match"], bool(self.c.where(d, "saturation")))
                       for i, (d, s, e) in enumerate(zip(displays, settings, entries))})
        self.photo_match.setEnabled(False)  # the photo no longer shows how the displays look
        self.measured = None
        self.photo_result.setText(tr("Colors matched. Presets and sliders keep the match. If it looks wrong, click Undo. "
                                     "For a finer match, show the charts again and take a new photo."))

    # --- settings ---

    def check_monitors(self):
        self.check_button.setEnabled(False)
        self.show_message(tr("Asking the monitors…"), False)
        self.c.check_monitors()

    def show_check(self, answers):
        """What each monitor lets this PC change, in words and with the raw numbers for whoever helps."""
        self.check_button.setEnabled(True)
        self.show_message("", False)
        parts = []
        for d, answer in answers:
            lines = [f"{self.name_of(d)} ({tr(d.connector)})"]
            found, said = answer or ({}, "")
            if not any(found.values()):
                lines.append(tr("This display cannot be controlled from the PC. If its own menu has an option called "
                                "DDC/CI, turn it on and check again."))
            else:
                rows = [(n, tr(t)) for n, t, _ in filter(None, ROWS) if n in hw.VCP]
                yes, no = (", ".join(t for n, t in rows if bool(found[n]) == want) for want in (True, False))
                lines.append(tr("Can be changed inside the monitor: {names}.").format(names=yes))
                if no:
                    lines.append(tr("Not offered to the PC: {names}.").format(names=no))
                lines.append("; ".join(f"{n} {v[0]}/{v[1]}" for n, v in found.items() if v))
                lines.append(said)
            parts.append("\n".join(filter(None, lines)))
        text = "\n\n".join(parts)
        box = QDialog(self)
        box.setWindowTitle(tr("Check the monitors"))
        box.resize(640, 420)
        page, view, buttons = QVBoxLayout(box), QPlainTextEdit(text), QDialogButtonBox()
        view.setReadOnly(True)
        copy = buttons.addButton(tr("Copy the result"), QDialogButtonBox.ActionRole)
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
        buttons.addButton(tr("OK"), QDialogButtonBox.AcceptRole)
        buttons.accepted.connect(box.accept)
        page.addWidget(self.note(tr("This only reads; nothing was changed. To get help, copy the result and send it.")))
        page.addWidget(view, 1)
        page.addWidget(buttons)
        box.exec()

    def set_shortcut(self, box, place, on):
        self.guard(lambda: shortcuts.switch(place, on))
        box.setChecked(shortcuts.exists(place))

    # --- displays ---

    def edit_specs(self, d):
        saved = self.c.live.get(d.key, {}).get("specs", {})
        found = {"name": d.label, "size": d.edid.get("size_in"), "gamma": d.edid.get("gamma")}
        box = QDialog(self)
        box.setWindowTitle(tr("Display details (optional)"))
        form = QFormLayout(box)
        form.addRow(tr("Identifier"), QLabel(d.key))
        form.addRow(tr("Maker, year"), QLabel(f"{d.edid.get('maker', '?')}, {d.edid.get('year', '?')}"))
        edits = {k: QLineEdit(saved.get(k) or str(found.get(k) or "")) for k in SPECS}
        for k, e in edits.items():
            e.setMaxLength(100)
            form.addRow(tr(SPECS[k]), e)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("Save"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Cancel"))
        buttons.accepted.connect(box.accept)
        buttons.rejected.connect(box.reject)
        form.addRow(buttons)
        if box.exec():
            self.c.set_specs(d.key, {k: e.text().strip() for k, e in edits.items() if e.text().strip()})
