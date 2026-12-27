import ast
import json
import math
import random
import re
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
import apply as A
import displays as hw
import lang
import shortcuts
import profiles as P


class FakeHardware:
    """Stands in for the Windows calls; each display is a dict of what is really set."""

    def __init__(self, *keys):
        self.real = {k: {"ramp": list(A.IDENTITY), "levels": {"brightness": 100, "contrast": 70},
                         "per_user": False, "default": None, "list": []} for k in keys}
        self.refuse_ramp = self.deaf = False
        self.installed = set()
        self.reset_due = False

    def sleep(self, _seconds):
        if self.reset_due:
            self.reset_due = False
            for d in self.real.values():
                d["ramp"] = list(A.IDENTITY)

    def display(self, key, mhc2=True):
        return types.SimpleNamespace(key=key, label=key, model=key, port="p", hdr=False, ramp_ok=True, mhc2_ok=mhc2,
                                     levels={n: [v, 100] for n, v in self.real[key]["levels"].items()})

    def patch(self):
        r = self.real

        def write_ramp(d, v):
            if not self.refuse_ramp:
                r[d.key]["ramp"] = list(v)
            return True  # Windows claims success even when it refuses

        def write_level(d, n, v):
            if not self.deaf:
                r[d.key]["levels"][n] = v
            return not self.deaf

        def add(d, f):
            self.installed.add(f.name)
            self.reset_due = True
            r[d.key].update(per_user=True, default=f.name, list=r[d.key]["list"] + [f.name])
            return True

        def remove(d, n):
            self.reset_due = True
            r[d.key]["list"] = [x for x in r[d.key]["list"] if x != n]
            if r[d.key]["default"] == n:
                r[d.key]["default"] = None
            return True

        return mock.patch.multiple(
            hw, write_ramp=write_ramp, write_level=write_level, add_profile=add, remove_profile=remove,
            read_ramp=lambda d: list(r[d.key]["ramp"]),
            read_levels=lambda d: {} if self.deaf else {n: [v, 100] for n, v in r[d.key]["levels"].items()},
            per_user=lambda d: r[d.key]["per_user"],
            set_per_user=lambda d, on: r[d.key].update(per_user=on) or True,
            default_profile=lambda d: r[d.key]["default"],
            set_default_profile=lambda d, n: r[d.key].update(default=n) or True,
            associated_profiles=lambda d: list(r[d.key]["list"]),
            uninstall_profile=lambda n: self.installed.discard(n) or True)


STRONG = {**P.NEUTRAL, "temperature": 4200, "saturation": 60, "brightness": 30}


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hw = FakeHardware("a", "b")
        for p in (self.hw.patch(), mock.patch.object(A.time, "sleep", self.hw.sleep)):
            p.start()
            self.addCleanup(p.stop)
        self.a, self.b = self.hw.display("a"), self.hw.display("b")
        self.before = json.loads(json.dumps(self.hw.real))

    def app(self):
        return A.Applier(self.tmp.name)

    def test_apply_then_restore_is_exact(self):
        x = self.app()
        self.assertEqual(x.apply([self.a, self.b], {"a": STRONG, "b": STRONG}), [])
        self.assertEqual(self.hw.real["a"]["levels"]["brightness"], 30)
        self.assertEqual(self.hw.real["a"]["ramp"], self.before["a"]["ramp"])  # all colour is in the profile
        self.assertTrue(self.hw.real["a"]["default"].startswith(A.PREFIX))
        self.assertEqual(x.restore([self.a, self.b]), [])
        self.assertEqual(self.hw.real, self.before)
        self.assertEqual(self.hw.installed, set())
        self.assertFalse(x.file.exists())

    def test_profile_change_on_one_display_does_not_lose_another_ramp(self):
        x = self.app()
        b = self.hw.display("b", mhc2=False)
        for s in (STRONG, {**STRONG, "gamma": 2.0}, P.NEUTRAL, STRONG):
            x.apply([self.a, b], {"a": s, "b": s})
            self.assertFalse(self.hw.reset_due)
            self.assertTrue(x.ramp_matches(b, s))

    def test_crash_keeps_first_backup(self):
        self.app().apply([self.a], {"a": STRONG})
        again = self.app()  # a new process, colours still changed
        again.apply([self.hw.display("a")], {"a": {**STRONG, "saturation": 0}})
        self.assertEqual(len(self.hw.installed), 1)
        self.assertEqual(again.restore([self.a]), [])
        self.assertEqual(self.hw.real, self.before)

    def test_unplugged_display_is_restored_later(self):
        x = self.app()
        x.apply([self.a], {"a": STRONG})
        x.apply([self.b], {"b": STRONG})
        x.restore([self.a])
        self.assertEqual(self.app().restore([self.a, self.b]), [])
        self.assertEqual(self.hw.real, self.before)

    def test_apply_after_restore_does_not_trust_old_levels(self):
        x = self.app()
        x.apply([self.a], {"a": STRONG})
        late = self.hw.display("a")  # detected while dimmed to 30
        x.restore([late])
        x.apply([late], {"a": STRONG})
        self.assertEqual(self.hw.real["a"]["levels"]["brightness"], 30)
        x.restore([late])
        self.assertEqual(self.hw.real, self.before)

    def test_users_own_profile_comes_back(self):
        self.hw.real["a"].update(per_user=True, default="mine.icm", list=["mine.icm"])
        before = json.loads(json.dumps(self.hw.real))
        x = self.app()
        x.apply([self.a], {"a": STRONG})
        x.restore([self.a])
        self.assertEqual(self.hw.real, before)

    def test_refusals_are_reported_and_backup_kept(self):
        x = self.app()
        self.hw.refuse_ramp = True
        old = self.hw.display("a", mhc2=False)
        self.assertTrue(any("refused" in p for p in x.apply([old], {"a": STRONG})))
        self.hw.refuse_ramp = False
        x.apply([self.a], {"a": STRONG})
        self.hw.deaf = True
        self.assertEqual(len(x.restore([self.a])), 1)
        self.assertTrue(x.file.exists())
        self.hw.deaf = False
        self.assertEqual(x.restore([self.a]), [])
        self.assertEqual(self.hw.real, self.before)

    def test_next_start_leaves_a_loaded_profile_alone(self):
        self.app().apply([self.a], {"a": STRONG})
        name = self.hw.real["a"]["default"]
        with mock.patch.object(hw, "COLOR_DIR", Path(self.tmp.name)):
            (Path(self.tmp.name) / name).touch()
            self.app().apply([self.a], {"a": STRONG}, force=True)
            self.assertEqual(self.hw.real["a"]["default"], name)
            self.app().apply([self.a], {"a": {**STRONG, "gamma": 2.4}})
        self.assertNotEqual(self.hw.real["a"]["default"], name)

    def test_untouched_display_keeps_its_own_ramp(self):
        own = [round(v * .9) for v in A.IDENTITY]
        self.hw.real["b"]["ramp"] = list(own)
        x = self.app()
        x.apply([self.a, self.b], {"a": STRONG})
        self.assertEqual(self.hw.real["b"]["ramp"], own)
        x.restore([self.a, self.b])
        self.assertEqual(self.hw.real["b"]["ramp"], own)

    def test_display_moved_to_another_port_keeps_its_backup(self):
        self.app().apply([self.a], {"a": STRONG})
        x = self.app()
        x.original["M@1"] = x.original.pop("a")
        self.hw.real["M@2"] = self.hw.real.pop("a")
        d = self.hw.display("M@2")
        d.model, d.port = "M", "2"
        self.assertEqual(x.restore([d]), [])
        self.assertEqual(self.hw.real["M@2"], self.before["a"])

    def test_restore_works_with_a_damaged_backup(self):
        self.app().apply([self.a], {"a": STRONG})
        self.app().file.write_text("{broken", "utf-8")
        self.app()  # a start that does nothing must not lose track of the damage
        self.app().restore([self.a])
        got = {**self.hw.real["a"], "levels": None}
        self.assertEqual(got, {**self.before["a"], "levels": None})
        self.assertFalse(self.app().damaged)

    def test_unreadable_backup_is_never_replaced(self):
        self.app().apply([self.a], {"a": STRONG})
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError), self.assertRaises(OSError):
            self.app()
        self.assertEqual(self.app().restore([self.a]), [])
        self.assertEqual(self.hw.real, self.before)

    def test_damaged_backup_falls_back_to_identity(self):
        self.app().apply([self.a], {"a": STRONG})
        x = self.app()
        x.file.write_text("{broken", "utf-8")
        x = self.app()
        self.assertTrue(x.damaged)
        x.apply([self.a], {"a": STRONG})
        x.restore([self.a])
        self.assertEqual(self.hw.real["a"]["ramp"], A.IDENTITY)
        self.assertEqual(self.hw.installed, set())


class ControllerTest(unittest.TestCase):
    """The real controller and its worker thread on fake displays."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QCoreApplication
        cls.qt = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hw = FakeHardware("a", "b")
        for p in (self.hw.patch(), mock.patch.object(A.time, "sleep"), mock.patch.object(
                hw, "enumerate_displays", lambda: [self.hw.display("a"), self.hw.display("b")])):
            p.start()
            self.addCleanup(p.stop)
        self.c = self.start()

    def start(self):
        import controller
        c = controller.Controller(self.tmp.name)
        self.settle(c)
        return c

    def settle(self, c):
        for _ in range(200):
            self.qt.processEvents()
            if c.displays and not c._busy and not c._debounce.isActive():
                return
            threading.Event().wait(.01)
        self.fail("the controller did not settle")

    def level(self, key, name="brightness"):
        return self.hw.real[key]["levels"][name]

    def test_every_change_is_saved_and_survives_closing(self):
        self.c.change({"a": STRONG})
        self.c.close()  # at once, before the slider delay has passed
        self.assertEqual(self.level("a"), 30)
        self.assertTrue(self.hw.real["a"]["default"])
        c = self.start()
        self.assertEqual((c.on, c.settings("a")), (True, STRONG))
        c.close()

    def test_very_dark_needs_confirmation(self):
        dark = {**P.NEUTRAL, "brightness": 2}
        self.c.change({"a": dark})
        self.settle(self.c)
        self.assertEqual(self.level("a"), 2)
        self.c.seconds_left = 1
        self.c._on_tick()
        self.settle(self.c)
        self.assertEqual(self.level("a"), 100)
        self.c.change({"a": dark})
        self.c.close()
        self.assertEqual(self.level("a"), 100)
        c = self.start()
        c.change({"a": dark})
        c.keep()
        c.close()
        self.assertEqual(self.level("a"), 2)

    def test_undo_goes_back_and_forth(self):
        self.c.change({"a": STRONG})
        self.settle(self.c)
        self.c.undo()
        self.settle(self.c)
        self.assertEqual(self.level("a"), 100)
        self.c.undo()
        self.settle(self.c)
        self.assertEqual(self.level("a"), 30)
        self.c.close()

    def test_dark_trial_on_a_display_never_saved_before(self):
        self.c.change({"a": STRONG})
        self.settle(self.c)
        self.c._last_change = 0
        self.c.change({"b": {**P.NEUTRAL, "brightness": 2}})
        self.settle(self.c)
        self.c.seconds_left = 1
        self.c._on_tick()
        self.settle(self.c)
        self.assertEqual(self.level("b"), 100)
        self.c.change({"b": {**P.NEUTRAL, "brightness": 50}})
        self.settle(self.c)
        self.c.undo()
        self.settle(self.c)
        self.assertEqual((self.level("a"), self.level("b")), (30, 100))
        self.c.close()

    def test_undo_keeps_display_details_and_reverses_restore(self):
        self.c.change({"a": STRONG})
        self.c.set_specs("a", {"name": "Desk"})
        self.settle(self.c)
        self.c.undo()
        self.assertEqual(self.c.live["a"]["specs"], {"name": "Desk"})
        self.c.undo()
        self.c.restore()
        self.settle(self.c)
        self.assertEqual(self.level("a"), 100)
        self.c.undo()
        self.settle(self.c)
        self.assertEqual(self.level("a"), 30)
        self.c.close()

    def test_sign_in_step_is_remembered_for_unplugged_displays(self):
        asked = []
        plain = [self.hw.display("a", mhc2=False)]
        with mock.patch.object(hw, "enumerate_displays", lambda: list(plain)):
            c = self.start()
            c.needs_login.connect(asked.append)
            c.change({"a": STRONG})
            self.settle(c)
            self.assertTrue(asked[-1])
            plain[:] = [self.hw.display("b")]
            c._sync(refresh=True)
            self.settle(c)
            self.assertTrue(asked[-1])
            c.restore()
            self.assertFalse(asked[-1])
            c.close()
        self.c.close()

    def test_match_others_without_brightness_control(self):
        self.c.change({"b": {**P.NEUTRAL, "brightness": 50}})
        self.settle(self.c)
        self.c.displays[0].levels = {}
        self.c.match_others("a")
        self.settle(self.c)
        self.assertEqual(self.level("b"), 50)
        self.c.close()

    def test_match_others(self):
        self.hw.real["b"]["levels"]["contrast"] = 50
        self.c.change({"a": {**STRONG, "brightness": None, "contrast": 80}})
        self.settle(self.c)
        self.c.match_others("a")
        self.settle(self.c)
        self.assertEqual(self.c.settings("b"), {**STRONG, "brightness": 100, "contrast": None})
        self.assertEqual(self.level("b", "contrast"), 50)
        self.c.close()

    def test_restore_only_restores_and_undo_goes_back(self):
        before = json.loads(json.dumps(self.hw.real))
        self.c.change({"a": STRONG, "b": STRONG})
        for _ in range(2):  # pressing it again changes nothing
            self.c.restore()
            self.settle(self.c)
            self.assertEqual(self.hw.real, before)
            self.assertEqual(self.c.settings("a"), P.NEUTRAL)
        self.c.undo()
        self.settle(self.c)
        self.assertEqual((self.level("a"), self.level("b")), (30, 30))
        self.c.restore()
        self.c.change({"b": {**P.NEUTRAL, "brightness": 50}})
        self.settle(self.c)
        self.assertEqual((self.level("a"), self.level("b")), (100, 50))  # "a" does not get its old colours back
        self.c.close()

    def test_undo_after_the_restore_command(self):
        self.c.change({"a": STRONG})
        self.c.close()
        store = P.Store(self.tmp.name)
        store.save_state(False, store.load_state()[1])  # what restore.bat leaves behind
        c = self.start()
        self.settle(c)
        self.assertEqual((c.on, c.settings("a"), self.level("a")), (False, P.NEUTRAL, 100))
        c.undo()
        self.settle(c)
        self.assertEqual((c.on, self.level("a")), (True, 30))
        c.close()


class ColourTest(unittest.TestCase):
    def test_neutral_changes_nothing(self):
        self.assertEqual(A.make_ramp(P.NEUTRAL, A.IDENTITY), A.IDENTITY)
        self.assertEqual(A.temperature_gains(6500), [1, 1, 1])

    def test_matrix_keeps_grey_and_luminance(self):
        for sat, hue in ((0, 0), (130, 0), (100, 30), (200, -45)):
            m = A.color_matrix(sat, hue)
            for row in m:
                self.assertAlmostEqual(sum(row), 1)
            for j, w in enumerate(A.RGB2XYZ[1]):
                self.assertAlmostEqual(sum(A.RGB2XYZ[1][i] * m[i][j] for i in range(3)), w)

    def test_preset_pictures_show_the_real_colours(self):
        import look
        skin = (194, 150, 130)
        self.assertEqual(look._seen(skin, P.NEUTRAL).getRgb()[:3], skin)
        r, g, b, _ = look._seen(skin, {**P.NEUTRAL, "saturation": 0}).getRgb()
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 1)
        for p in P.PRESETS:
            self.assertTrue(look._seen((255, 255, 255), p["settings"]).isValid(), p["name"])

    def test_presets_are_valid_rising_and_within_the_windows_limit(self):
        self.assertTrue(5 <= len(P.PRESETS) <= 10)
        self.assertEqual({p["settings"]["brightness"] for p in P.PRESETS}, {100})
        self.assertEqual(len({str(p["settings"]) for p in P.PRESETS}), len(P.PRESETS))  # no two alike
        for p in P.PRESETS:
            P.check_settings(p["settings"])
            r = A.make_ramp(p["settings"], A.IDENTITY)
            for c in range(3):
                ch = r[c * 256:c * 256 + 256]
                self.assertEqual(ch, sorted(ch))
                self.assertGreaterEqual(ch[255], 32768, p["name"])  # measured: below half is refused


class LanguageTest(unittest.TestCase):
    def test_every_text_has_a_translation(self):
        used = {p[k] for p in P.PRESETS for k in ("name", "about")} | set(P.SPECS.values()) | {
            v for v in hw.CONNECTORS.values() if " " in v} | {"Other port"} | set(shortcuts.PLACES)
        for f in Path(A.__file__).parent.glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text("utf-8"))):
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and isinstance(n.args[0], ast.Constant):
                    used.add(n.args[0].value)
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ROWS":
                    used |= {r.elts[1].value for r in n.value.elts if isinstance(r, ast.Tuple)}
        self.assertEqual(used - set(lang.TEXTS), set())
        self.assertEqual(set(lang.TEXTS) - used, set())  # nothing left over
        for text, row in lang.TEXTS.items():
            self.assertEqual(len(row), len(lang.COLUMNS), text)
            for t in row:
                self.assertTrue(t.strip(), text)
                self.assertEqual(set(re.findall(r"{\w+}", t)), set(re.findall(r"{\w+}", text)), text)

    def test_choice_is_remembered_and_english_is_the_default(self):
        with tempfile.TemporaryDirectory() as t:
            s = P.Store(t)
            self.assertEqual((s.option("language"), s.option("profile_view")), ("en", "icons"))
            s.set_option("language", "ja")
            s.set_option("profile_view", "list")  # one choice does not wipe the other
            self.assertEqual((s.option("language"), s.option("profile_view")), ("ja", "list"))
            s.set_option("language", ["xx"])
            self.assertEqual(s.option("language"), "en")
            s.options_file.write_text("[]", "utf-8")
            self.assertEqual(s.option("language"), "en")


class ShortcutTest(unittest.TestCase):
    def test_on_off_and_a_moved_app(self):
        with tempfile.TemporaryDirectory() as t:
            f, exe = Path(t) / "ScreenTune.lnk", Path(t) / "My apps" / "ScreenTune.exe"
            exe.parent.mkdir()
            exe.touch()
            with mock.patch.object(shortcuts, "_file", lambda place: f), mock.patch.object(shortcuts, "target", lambda: exe):
                shortcuts.switch("Desktop", False)  # nothing there yet
                shortcuts.switch("Desktop", True)
                shortcuts.switch("Desktop", True)
                self.assertTrue(f.exists() and shortcuts.exists("Desktop"))
                with mock.patch.object(shortcuts, "target", lambda: Path(t) / "moved.exe"):
                    self.assertFalse(shortcuts.exists("Desktop"))
                shortcuts.switch("Desktop", False)
                self.assertFalse(f.exists() or shortcuts.exists("Desktop"))
            with mock.patch.object(shortcuts, "_file", lambda place: Path(t) / "no folder" / "x.lnk"):
                with self.assertRaises(OSError):
                    shortcuts.switch("Desktop", True)


class ProfileTest(unittest.TestCase):
    def test_rejects_bad_settings(self):
        for bad in ({"gamma": 0}, {"red": math.nan}, {"red": math.inf}, {"red": 10 ** 400}, {"hue": "5"}, {"green": True}, {"temperature": None}, None, []):
            with self.assertRaises(ValueError):
                P.check_settings(bad)

    def test_store(self):
        with tempfile.TemporaryDirectory() as t:
            s, d = P.Store(t), {"a": {"label": "A", "settings": STRONG, "specs": {"nits": "300"}}}
            s.save("Tối: phòng/ngủ?", d)
            s.save("CON", d)
            (s.folder / "bad.json").write_text("[" * 100000, "utf-8")
            (s.folder / "copied by hand.json").write_bytes(s._file("CON").read_bytes())
            self.assertEqual(s.names(), ["CON", "Tối: phòng/ngủ?"])
            s.rename("CON", "con")
            s.rename("con", "Khác")
            self.assertEqual(s.load("Khác")["displays"], d)
            s.delete("Khác")
            self.assertEqual(s.names(), ["Tối: phòng/ngủ?"])
            self.assertEqual(s.load_state(), (False, {}))
            s.save_state(True, d)
            self.assertEqual(s.load_state(), (True, d))

    def test_code_round_trip(self):
        rng = random.Random(1)
        every = [{**P.NEUTRAL, **{n: lo + rng.randint(0, round((hi - lo) * k)) / k if k > 1 else rng.randint(lo, hi)
                                  for n, lo, hi, k in P.CODE_FIELDS}} for _ in range(300)]
        for s in every:
            s["gamma"] = round(s["gamma"], 2)
            s["brightness"] = None if s["brightness"] < 0 else s["brightness"]
        for i in range(0, 300, 6):
            for n in (1, 2, 6):
                self.assertEqual(P.from_code(P.to_code(every[i:i + n])), every[i:i + n])
        ends = [{**P.NEUTRAL, **{n: v[i] for n, *v, _ in P.CODE_FIELDS}, "brightness": (0, 100)[i]} for i in (0, 1)]
        self.assertEqual(P.from_code(P.to_code(ends)), ends)
        self.assertEqual(P.to_code([STRONG, dict(STRONG)]), P.to_code([STRONG]))  # same colours are stored once
        self.assertIsNone(P.from_code(P.to_code([{**STRONG, "contrast": 80}]))[0]["contrast"])

    def test_code_format_stays_readable_in_later_versions(self):
        self.assertEqual(P.from_code("ST1-DHQ5-ZZAP-CQ40-BYHK"), [STRONG])

    def test_code_mistakes(self):
        code = P.to_code([STRONG])
        self.assertEqual(P.from_code(f"  {code.lower().replace('-', ' ')}\n"), [STRONG])
        for i, c in enumerate(code):  # every single wrong letter is noticed
            if c != "-":
                with self.assertRaises(ValueError):
                    P.from_code(code[:i] + ("2" if c != "2" else "3") + code[i + 1:])
        for bad in ("", "ST1", "ST1-", code[:-1], code + "0", "ST2" + code[3:], "ST1-é", "ST1-" + "Z" * 500, "hello"):
            with self.assertRaises(ValueError):
                P.from_code(bad)
        with self.assertRaises(ValueError):
            P.to_code([{**STRONG, "hue": i} for i in range(9)])

    def test_adopt(self):
        def d(key, port):
            return types.SimpleNamespace(key=key, model="M", port=port)
        for table, shown, want in (
                ({"M@1": {}, "M@2": {}}, [d("M-7", "1")], {"M-7", "M@2"}),             # twin unplugged
                ({"M-7": {"port": "2"}}, [d("M@1", "1"), d("M@2", "2")], {"M@2"}),     # twin plugged in
                ({"M-7": {}}, [d("M-8", "1")], {"M-7"}),                               # another monitor
                ({"M@1": {}, "M@2": {}}, [d("M@3", "3")], {"M@1", "M@2"})):            # cannot tell
            hw.adopt(table, shown)
            self.assertEqual(set(table), want)

    def test_display_identity(self):
        self.assertEqual(hw.display_keys([("LG", 5, "p1"), ("DEL", 0, "p2"), ("AOC", 7, "p3"), ("AOC", 7, "p4")]),
                         ["LG-5", "DEL@p2", "AOC@p3", "AOC@p4"])


if __name__ == "__main__":
    unittest.main()
