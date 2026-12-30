"""Decides what the displays should look like now, and makes a worker thread get them there."""
import copy
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QTimer, Signal

import displays as hw
from apply import Applier, uses_ramp
from lang import tr
from profiles import NEUTRAL, Store, shown

CONFIRM_SECONDS = 15
WATCH_MS = 5000
DARK = 10  # percent; below this the user may not see enough to change it back


class Controller(QObject):
    displays_changed = Signal()
    changed = Signal()             # settings, on/off or countdown changed
    needs_login = Signal(bool)     # must the app run briefly at each sign-in to keep these colours?
    message = Signal(str, bool)    # text, is a problem
    checked = Signal(object)       # what the monitors said about their own controls
    _finished = Signal(object)

    def __init__(self, folder):
        super().__init__()
        self.store = Store(folder)
        self.applier = Applier(folder, self.store.option("control") == "monitor")
        # kept: what is saved. live: what is on screen; differs only while a very dark level is on trial.
        self.kept_on, self.kept = self.store.load_state()
        self.before = None
        if not self.kept_on and any(e["settings"] != NEUTRAL or "match" in e for e in self.kept.values()):
            self.before = (True, self._snapshot()[1])  # restore.bat was used: Undo can still bring these back
            self._clear()
        self.on, self.live = self.kept_on, copy.deepcopy(self.kept)
        self.displays = []
        self.seconds_left = 0
        self._last_change = 0
        self._busy = False
        self._again = None
        self._fights = []
        self._watching = True
        self._note = None
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._finished.connect(self._on_finished)
        self._debounce = QTimer(self, singleShot=True, interval=150)
        self._debounce.timeout.connect(self._commit)
        self._refresh = QTimer(self, singleShot=True, interval=2000)
        self._refresh.timeout.connect(lambda: self._sync(refresh=True, force=True))
        self._tick = QTimer(self, interval=1000)
        self._tick.timeout.connect(self._on_tick)
        self._watch = QTimer(self, interval=WATCH_MS)
        self._watch.timeout.connect(self._check)
        self._watch.start()
        if self.applier.damaged:
            QTimer.singleShot(0, lambda: self.message.emit(
                tr("The backup of the original colors is damaged. Restoring will use the Windows "
                   "standard curve; brightness and contrast may need the monitor's own buttons."), True))
        self._sync(refresh=True, force=True)

    # --- what the user asks for ---

    def settings(self, key):
        return self.live.get(key, {}).get("settings", NEUTRAL)

    def percent(self, d, name):
        """Brightness or contrast as shown to the user, also when it is still the monitor's own."""
        value = self.settings(d.key)[name]
        if value is not None or name not in d.levels:
            return value
        raw, top = d.levels[name]
        return round(self.applier.original.get(d.key, {}).get("levels", {}).get(name, raw) * 100 / top)

    def where(self, d, name):
        """"monitor", "windows" or None: where a setting is changed for this display."""
        if name in ("brightness", "contrast"):
            return "monitor" if name in d.levels else None
        if self.applier.in_monitor(d, name):
            return "monitor"
        return "windows" if d.mhc2_ok or d.ramp_ok and name not in ("saturation", "hue") else None

    def use_monitor(self, on):
        self.store.set_option("control", "monitor" if on else "windows")
        self.applier.use_monitor = on
        self.applier.refused.clear()
        self._sync()
        self.changed.emit()

    def check_monitors(self):
        """Ask every monitor what it can do; the answer comes with `checked`."""
        def job():
            out = []
            for d in displays:
                try:
                    out.append((d, hw.check(d)))
                except OSError:
                    out.append((d, None))
            self.checked.emit(out)
        displays = list(self.displays)
        self._pool.submit(job)

    def change(self, updates, matches={}, new_step=False):
        """updates: {display key: settings}. matches: {display key: photo match, or None to remove it}. Applied and saved at once, except levels that could hide the screen."""
        now = time.monotonic()
        if new_step:
            self.flush()  # a click just before is a step of its own
        if (new_step or matches or now - self._last_change > 1.5) and not self.seconds_left:  # one drag is one step to undo
            self.before = self._snapshot()
        self._last_change = now
        for key, s in updates.items():
            for state in (self.kept, self.live):  # kept too, so that a trial has something to go back to
                state.setdefault(key, self._entry(key))
            self.live[key]["settings"] = dict(s)
            if key in matches:
                self.live[key].pop("match", None)
                self.live[key].update({"match": matches[key]} if matches[key] else {})
        self.on = True
        self._watching, self._fights = True, []
        if self._too_dark():
            self.seconds_left = CONFIRM_SECONDS
            self._tick.start()
        else:
            self._end_trial()
        self._debounce.start()
        self.changed.emit()

    def _entry(self, key):
        d = next((d for d in self.displays if d.key == key), None)
        return {"label": d.label if d else key, "settings": dict(NEUTRAL), "specs": {},
                **({"ramp": True} if d and uses_ramp(d) else {})}

    def _snapshot(self):
        return self.kept_on, {k: {n: dict(v[n]) for n in ("settings", "match") if n in v} for k, v in self.kept.items()}

    def _too_dark(self):
        def low(state, on, key, name):
            v = state.get(key, {}).get("settings", NEUTRAL)[name] if on else None
            return v is not None and v < DARK
        return any(low(self.live, True, k, n) and not low(self.kept, self.kept_on, k, n)
                   for k in self.live for n in ("brightness", "contrast"))

    def _commit(self):
        if not self.seconds_left:
            self._store()
        self._sync()
        self.changed.emit()

    def _store(self):
        self.kept_on, self.kept = self.on, copy.deepcopy(self.live)
        self._save()

    def keep(self):
        self._end_trial()
        self._commit()

    def undo(self):
        """Back to before the last change; pressing it again returns. A trial just goes back."""
        if self.seconds_left:
            self.on, self.live = self.kept_on, copy.deepcopy(self.kept)
        elif self.before:
            self.flush()
            (self.on, saved), self.before = self.before, self._snapshot()
            for key, entry in self.live.items():
                entry.pop("match", None)
                entry.update(copy.deepcopy(saved.get(key, {"settings": dict(NEUTRAL)})))
        self._end_trial()
        self._last_change = 0
        self._commit()

    def match_others(self, key):
        """Give every other display this one's colour and brightness. Contrast scales differ, so it stays."""
        source = next(d for d in self.displays if d.key == key)
        s = {**self.settings(key), "brightness": self.percent(source, "brightness")}
        self._last_change = 0
        keep = ("contrast",) if s["brightness"] is not None else ("contrast", "brightness")
        self.change({d.key: {**s, **{n: self.settings(d.key)[n] for n in keep}}
                     for d in self.displays if d.key != key})

    def flush(self):
        """Store a change that is still waiting for the slider to stop."""
        if self._debounce.isActive() and not self.seconds_left:
            self._debounce.stop()
            self._store()

    def restore(self):
        """Original colours now, and that is all it does; Undo is the way back."""
        self.flush()
        self._end_trial()
        if self.kept_on:
            self.before, self._last_change = self._snapshot(), 0
        self.on = self.kept_on = False
        self._clear()
        self.live = copy.deepcopy(self.kept)
        self._save()
        self._sync()
        self.changed.emit()

    def _clear(self):
        for entry in self.kept.values():
            entry["settings"] = dict(NEUTRAL)
            entry.pop("match", None)

    def set_specs(self, key, specs):
        for state in (self.kept, self.live):
            state.setdefault(key, self._entry(key))["specs"] = specs
        self._save()
        self.displays_changed.emit()

    def _save(self):
        try:
            self.store.save_state(self.kept_on, self.kept)
        except OSError as e:
            self.message.emit(tr("The settings could not be saved: {reason}").format(reason=e.strerror), True)
        self._tell_login()

    def _tell_login(self):
        self.needs_login.emit(self.kept_on and any(e.get("ramp") for e in self.kept.values()))

    def _end_trial(self):
        self._tick.stop()
        self.seconds_left = 0

    def _on_tick(self):
        self.seconds_left -= 1
        if self.seconds_left <= 0:
            self._note = tr("Not confirmed, so the earlier colors are back.")
            self.undo()
        else:
            self.changed.emit()

    # --- worker ---

    def hardware_changed(self):
        """A display was plugged in, the mode changed or the PC woke up; wait for it to settle."""
        self._watching, self._fights = True, []
        self._refresh.start()

    def _sync(self, refresh=False, force=False):
        """Bring the hardware to the current target. Requests made while busy collapse into one."""
        if self._busy:
            r, f = self._again or (False, False)
            self._again = (r or refresh, f or force)
            return
        self._busy = True
        for state in (self.kept, self.live):
            hw.adopt(state, self.displays)
        targets = {k: shown(v) for k, v in self.live.items()} if self.on else None
        current = self.displays
        self._start(lambda: self._work(None if refresh else current, targets, force))

    def _start(self, job):
        def run():
            try:
                result = job()
            except Exception as e:  # a driver error must reach the user, not kill the worker silently
                result = {"problems": [tr("Error while changing colors: {reason}").format(reason=e)]}
            self._finished.emit(result)
        self._pool.submit(run)

    def _work(self, displays, targets, force):
        found = displays if displays is not None else hw.enumerate_displays()
        if targets is None:
            problems = self.applier.restore(found)
        else:
            problems = self.applier.apply(found, targets, force)
        return {"displays": found if displays is None else None, "problems": problems, "applied": True}

    def _check(self):
        """Something else (a game, a driver, a mode change) may have replaced our ramp."""
        if self._busy or not self.on or not self._watching or self._debounce.isActive():
            return
        self._busy = True
        jobs = [(d, shown(self.live[d.key])) for d in self.displays
                if uses_ramp(d) and d.key in self.live]
        self._start(lambda: {"lost": any(d.key in self.applier.original and not self.applier.ramp_matches(d, s, unreadable=True)
                                         for d, s in jobs)})

    def _on_finished(self, result):
        self._busy = False
        if result.get("displays") is not None:
            self.displays = result["displays"]
            known = set(self.live)
            for state in (self.kept, self.live):
                hw.adopt(state, self.displays)
            for d in self.displays:
                for state in (self.kept, self.live):
                    if d.key in state and not d.hdr:  # HDR hides what the display can do, only for now
                        state[d.key].pop("ramp", None)
                        state[d.key].update({"ramp": True} if uses_ramp(d) else {})
            if set(self.live) != known:  # settings found their display under its new identity
                self._again = ((self._again or (False,))[0], True)
            self.displays_changed.emit()
            self._tell_login()
        if self._again:
            again, self._again = self._again, None
            self._sync(*again)
            return
        if result.get("lost"):
            now = time.monotonic()
            self._fights = [t for t in self._fights if now - t < 60] + [now]
            if len(self._fights) >= 3:
                self._watching = False
                self.message.emit(tr("Another program (Night Light, f.lux, a game…) keeps changing "
                                     "the colors. Turn it off and adjust again; this app has stopped"
                                     " reapplying for now."), True)
            else:
                self._sync()
        elif result.get("problems"):
            self.message.emit("\n".join(result["problems"]), True)
        elif result.get("applied"):
            self.message.emit(self._note or (tr("This is very dark. Can you still see well?") if self.seconds_left else
                                             tr("Saved. The colors stay after you close the app or restart the computer.") if self.on else tr("The displays show their original colors.")), False)
            self._note = None

    def finish(self):
        """Leave the saved colours on the displays; a very dark level still on trial is undone."""
        self.flush()
        self._debounce.stop()
        self._end_trial()
        self.on, self.live = self.kept_on, copy.deepcopy(self.kept)
        self.changed.emit()
        targets = {k: shown(v) for k, v in self.kept.items()} if self.kept_on else None
        return self._pool.submit(lambda: self._work(None, targets, False))

    def close(self):
        self._refresh.stop()
        self._watch.stop()
        self.finish()
        self._pool.shutdown(wait=True)
