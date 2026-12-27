"""The main window. Shows the controller's state and passes on what the user does."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout,
                               QWidget)

import displays as hw
import lang
import shortcuts
from controller import CONFIRM_SECONDS
from lang import APP, AUTHOR, LANGUAGES, tr
from look import (Banner, Countdown, Picker, PresetCard, Slider, Tabs, TestStrip, lift, scene, slide_to)
from profiles import LIMITS, NEUTRAL, PRESETS, SPECS, from_code, to_code

# Grouped by what the eye judges: light, white, colour. None leaves a gap.
ROWS = [("brightness", "Brightness", " %"), ("contrast", "Contrast", " %"), ("gamma", "Gamma", ""), None,
        ("temperature", "Color temperature", " K"), ("red", "Red", " %"), ("green", "Green", " %"),
        ("blue", "Blue", " %"), None,
        ("saturation", "Saturation", " %"), ("hue", "Hue", "°")]


def describe(s):
    """One line about some settings, naming only what differs from the monitor's own colours."""
    parts = [f"{tr(t).lower()} {s[n]:g}{u.strip()}" for n, t, u in filter(None, ROWS) if s[n] != NEUTRAL[n]]
    return ", ".join(parts) or tr("original colors")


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
        for title, build in ((tr("Color"), self.colour_page), (tr("Profiles"), self.profile_page),
                             (tr("Settings"), self.settings_page)):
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
        reset.clicked.connect(lambda: self.key() and self.c.change({self.key(): NEUTRAL}))
        top = QHBoxLayout()
        top.addWidget(self.picker, 1)
        top.addWidget(self.match)
        top.addWidget(reset)
        box.addLayout(top)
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
        strip = TestStrip()
        box.addWidget(strip)
        body.addWidget(self.manual, 0, 1)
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
        for w in (self.presets, self.manual):
            w.setEnabled(bool(self.c.displays))
        self.match.setEnabled(len(self.c.displays) > 1)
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
            elif name in ("saturation", "hue"):
                reason = "" if d.mhc2_ok else hdr if d.hdr else tr("The graphics card does not support this here")
            elif not (d.ramp_ok or d.mhc2_ok):
                reason = hdr if d.hdr else tr("This display does not support color curves")
            row.show(value, reason)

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
        if d := self.display():
            self.c.change({d.key: {**self.c.settings(d.key), name: self.rows[name].box.value()}})

    def use_preset(self, preset):
        keys = [d.key for d in self.c.displays] if self.all_displays.isChecked() else [self.key()]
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
        self.c.change(updates)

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

    # --- settings ---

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
