"""Drive the real controller on the real displays (about 40 s), then restore. Uses a throwaway data folder."""
import ctypes
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "app"))
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

import apply as A
import controller as K
import displays as hw
from main import WindowsEvents
from profiles import NEUTRAL, PRESETS
from window import Window

app = QApplication([])
report = {}


def spin(seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        loop = QEventLoop()
        QTimer.singleShot(30, loop.quit)
        loop.exec()
    return round(seconds - (end - time.monotonic()), 1)


def state():
    return {d.key: {"ramp": hw.read_ramp(d), "levels": {n: v[0] for n, v in hw.read_levels(d).items()},
                    "per_user": hw.per_user(d), "default": hw.default_profile(d),
                    "ours": hw.associated_profiles(d)}
            for d in hw.enumerate_displays()}


def idle(c):
    spin(0.3)
    return spin(20, lambda: not c._busy and not c._debounce.isActive())


def preset(c, name):
    s = next(p["settings"] for p in PRESETS if p["name"] == name)
    c.change({d.key: s for d in c.displays})
    return idle(c)


before = state()
refreshes = []
folder = tempfile.mkdtemp()  # kept on failure: it holds the backup of the original colours
print("data folder:", folder)
c = K.Controller(folder)
messages = []
c.message.connect(lambda t, bad: messages.append(t) if bad else None)
events = WindowsEvents(c)
app.installNativeEventFilter(events)
c._refresh.timeout.connect(lambda: refreshes.append(1))
w = Window(c)
w.show()
idle(c)


def shown(s):
    """Is exactly this colour in the profile Windows uses now?"""
    if all(s[k] == NEUTRAL[k] for k in A.COLOUR_NEUTRAL):
        return all(not v["ours"] for v in state().values())
    return all(v["default"] and (hw.COLOR_DIR / v["default"]).read_bytes() == A.mhc2_profile(s)
               for v in state().values())


seconds = {}
for p in PRESETS:
    seconds[p["name"]] = preset(c, p["name"])
    if not shown(p["settings"]):
        report.setdefault("wrong_profile", []).append(p["name"])
    spin(0.7)
report["preset_seconds"] = seconds

preset(c, "Evening")
spin(2)
warm = state()
preset(c, "Grayscale")
c.undo()
idle(c)
report["undo_ok"] = {k: v["levels"] for k, v in state().items()} == {k: v["levels"] for k, v in warm.items()}

first, second = c.displays[0], c.displays[1]
c.change({first.key: {**NEUTRAL, "temperature": 5000, "brightness": 60}})
idle(c)
c.match_others(first.key)
idle(c)
now = state()
report["match_ok"] = (now[second.key]["levels"]["brightness"] == 60
                      and now[second.key]["levels"]["contrast"] == before[second.key]["levels"]["contrast"]
                      and shown({**NEUTRAL, "temperature": 5000}))

n = len(refreshes)
ctypes.windll.user32.PostMessageW(int(w.winId()), 0x7E, 32, 0)
spin(4)
idle(c)
report["display_change_ok"] = state() == now and len(refreshes) > n
w.close()
c.close()
report["colours_stay_after_exit"] = state() == now
c = K.Controller(folder)
idle(c)
report["next_start_changes_nothing"] = state() == now and c.on
c.restore()
idle(c)
after = state()
report["restore_ok"] = after == before
if after != before:
    report["restore_differences"] = {k: [f for f in v if after.get(k, {}).get(f) != v[f]] for k, v in before.items()}
c.close()
report["final_state_is_original"] = state() == before
report["leftover_icm"] = [f.name for f in hw.COLOR_DIR.glob("SceenColor_*")]
report["problems"], report["refreshes"] = messages, len(refreshes)
(ROOT / "tools" / "phase1_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), "utf-8")
print(json.dumps(report, indent=1))
