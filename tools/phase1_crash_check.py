"""Run the real app with throwaway data: kill it mid-use, recover, then use the real hotkey. About 25 s."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "app"))
import displays as hw
from profiles import PRESETS, Store

MAIN = [sys.executable, str(ROOT / "app" / "main.py")]
data = tempfile.mkdtemp()
env = {**os.environ, "APPDATA": data}
print("data folder:", data)


def state():
    return {d.key: {"ramp": hw.read_ramp(d), "levels": hw.read_levels(d), "per_user": hw.per_user(d),
                    "default": hw.default_profile(d)} for d in hw.enumerate_displays()}


def wait(test, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(.2)
    return False


def reading():
    return all((v["default"] or "").startswith("SceenColor_") and v["levels"]["brightness"][0] == 40
               for v in state().values())


before, report = state(), {}
settings = {**next(p["settings"] for p in PRESETS if p["name"] == "Reading"), "brightness": 40}
store = Store(Path(data) / "SceenColorAdjustmentApp")
entry = {k: {"label": k, "settings": settings, "specs": {}} for k in before}
store.save_state(True, entry)

p = subprocess.Popen(MAIN, env=env)
report["applied_at_start"] = wait(reading)
time.sleep(2)
p.kill()
p.wait()
report["still_changed_after_kill"] = reading()
subprocess.run(MAIN + ["--restore"], env=env)
report["restore_command_ok"] = state() == before

store.save_state(True, entry)
p = subprocess.Popen(MAIN, env=env)
report["applied_again"] = wait(reading)
time.sleep(1)
second = subprocess.run(MAIN, env=env, timeout=10)
report["second_copy_exits"] = second.returncode == 0 and p.poll() is None
keys = (0x11, 0x12, 0x10, ord("R"))  # Ctrl, Alt, Shift, R
for k in keys:
    ctypes.windll.user32.keybd_event(k, 0, 0, 0)
for k in reversed(keys):
    ctypes.windll.user32.keybd_event(k, 0, 2, 0)
report["hotkey_restores"] = wait(lambda: state() == before)
report["off_is_remembered"] = store.load_state()[0] is False
p.kill()
p.wait()
subprocess.run(MAIN + ["--restore"], env=env)
report["final_state_is_original"] = state() == before
report["leftover_icm"] = [f.name for f in hw.COLOR_DIR.glob("SceenColor_*")]
(ROOT / "tools" / "phase1_report_crash.json").write_text(json.dumps(report, indent=1), "utf-8")
