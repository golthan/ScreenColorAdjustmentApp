import ast
import hashlib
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

import cv2
import numpy as np

sys.path[:0] = [str(Path(__file__).parents[1] / "app"), str(Path(__file__).parent)]
import apply as A
import displays as hw
import feel
import lang
import photo
import phone
import shortcuts
import solve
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
        return types.SimpleNamespace(key=key, label=key, model=key, port="p", connector="HDMI", mode="", rect=(0, 0, 640, 360),
                                     hdr=False, ramp_ok=True, mhc2_ok=mhc2,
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

    INSIDE = {"red": 50, "green": 50, "blue": 48, "saturation": 50, "hue": 50, "preset": 5}

    def test_colours_go_into_the_monitor(self):
        self.hw.real["a"]["levels"].update(self.INSIDE)
        before, a, x = json.loads(json.dumps(self.hw.real)), self.hw.display("a"), self.app()
        s = {**P.NEUTRAL, "red": 80, "blue": 50, "saturation": 120, "hue": 45}
        self.assertEqual(x.apply([a], {"a": s}), [])
        got = self.hw.real["a"]
        self.assertEqual({n: got["levels"][n] for n in self.INSIDE},
                         {"red": 40, "green": 50, "blue": 24, "saturation": 60, "hue": 100, "preset": 5})
        self.assertIsNone(got["default"])  # nothing is left for Windows
        x.apply([a], {"a": {**s, "gamma": 2.0, "saturation": 0}})
        self.assertEqual((got["levels"]["red"], got["levels"]["saturation"]), (40, 50))
        self.assertTrue(got["default"])  # gamma and a true gray need Windows
        x.apply([a], {"a": {**P.NEUTRAL, "temperature": 3400}})
        self.assertEqual((got["levels"]["red"], got["levels"]["blue"], got["default"]), (50, 25, None))
        x.use_monitor = False
        x.apply([a], {"a": s})
        self.assertEqual((got["levels"], bool(got["default"])), (before["a"]["levels"], True))
        self.assertEqual(x.restore([a]), [])
        self.assertEqual(self.hw.real, before)

    def test_backup_of_an_older_version_is_completed_first(self):
        x = self.app()
        x.apply([self.a], {"a": STRONG})
        self.hw.real["a"]["levels"].update(self.INSIDE)  # the new version also reads these
        x, a = self.app(), self.hw.display("a")
        x.apply([a], {"a": STRONG}, force=True)
        self.assertLess(self.hw.real["a"]["levels"]["blue"], 48)
        self.assertEqual(self.app().restore([a]), [])
        self.assertEqual(self.hw.real["a"]["levels"], {**self.before["a"]["levels"], **self.INSIDE})

    def locked(self, opens=True, jumps=False):
        """A monitor that takes gains only in its user preset, where it has other values. jumps: it goes there by itself."""
        levels, plain = self.hw.real["a"]["levels"], hw.write_level
        levels.update(self.INSIDE)
        user = {"red": 45, "green": 47, "blue": 49}

        def write(d, n, v):
            if self.hw.deaf:
                return False
            if jumps and n in user and levels["preset"] != A.USER_PRESET:
                levels.update(user, preset=A.USER_PRESET)
            if n == "preset":
                if not opens:
                    return False
                if v == A.USER_PRESET != levels["preset"]:
                    levels.update(user)
                elif v != A.USER_PRESET:
                    user.update({c: levels[c] for c in user})
                    levels.update({c: self.INSIDE[c] for c in user})
            elif n in user and levels["preset"] != A.USER_PRESET:
                return False
            return plain(d, n, v)
        return user, mock.patch.object(hw, "write_level", write)

    def test_gains_locked_in_a_factory_preset(self):
        user, patch = self.locked()
        before, own = json.loads(json.dumps(self.hw.real)), dict(user)
        with patch:
            x, a = self.app(), self.hw.display("a")
            for s in ({**P.NEUTRAL, "blue": 80}, {**P.NEUTRAL, "blue": 90}):
                self.assertEqual(x.apply([a], {"a": s}), [])
            got = self.hw.real["a"]["levels"]
            self.assertEqual((got["preset"], got["red"], got["blue"]), (A.USER_PRESET, 45, 44))
            x.apply([a], {"a": P.NEUTRAL})  # nothing to correct: the preset the user had
            self.assertEqual((got, user), (before["a"]["levels"], own))
            x.apply([a], {"a": {**P.NEUTRAL, "blue": 80}})
            self.assertEqual(self.app().restore([a]), [])  # also by another start of the app
            self.assertEqual((self.hw.real, user), (before, own))

    def test_a_monitor_that_changes_its_preset_by_itself(self):
        user, patch = self.locked(jumps=True)
        before, own = json.loads(json.dumps(self.hw.real)), dict(user)
        with patch:
            x, a = self.app(), self.hw.display("a")
            self.assertEqual(x.apply([a], {"a": {**P.NEUTRAL, "blue": 80}}), [])
            got = self.hw.real["a"]["levels"]
            self.assertEqual([got[n] for n in ("preset", "red", "green", "blue")], [A.USER_PRESET, 45, 47, 39])
            self.assertEqual(self.app().restore([a]), [])
            self.assertEqual((self.hw.real, user), (before, own))

    def test_stopped_or_silent_at_any_moment(self):
        """Whatever write the app dies at, or the monitor stops answering at, the next start puts all back."""
        for jumps in (False, True):
            for silent in (False, True):
                for at in range(1, 14):
                    self.hw = FakeHardware("a", "b")
                    self.tmp = tempfile.TemporaryDirectory()
                    self.addCleanup(self.tmp.cleanup)
                    with self.hw.patch():
                        user, patch = self.locked(jumps=jumps)
                    before, own, calls = json.loads(json.dumps(self.hw.real)), dict(user), [0]
                    with self.hw.patch(), patch:
                        a, plain = self.hw.display("a"), hw.write_level

                        def write(d, n, v):
                            calls[0] += 1
                            result = plain(d, n, v)
                            if calls[0] == at:
                                if not silent:
                                    raise KeyboardInterrupt
                                self.hw.deaf = True
                            return result
                        with mock.patch.object(hw, "write_level", write):
                            try:
                                x = self.app()
                                x.apply([a], {"a": {**P.NEUTRAL, "blue": 80, "brightness": 60}})
                                x.apply([a], {"a": {**P.NEUTRAL, "blue": 70}})
                                x.apply([a], {"a": P.NEUTRAL})
                            except KeyboardInterrupt:
                                pass
                        self.hw.deaf = False
                        with self.subTest(jumps=jumps, silent=silent, at=at):
                            self.assertEqual(self.app().restore([a]), [])
                            self.assertEqual((self.hw.real, user), (before, own))

    def test_a_reading_that_failed_is_tried_again(self):
        self.hw.real["a"]["levels"].update(self.INSIDE)
        x, a, s = self.app(), self.hw.display("a"), {**P.NEUTRAL, "blue": 80}
        x.apply([a], {"a": s})
        self.hw.deaf = True
        x, late = self.app(), self.hw.display("a")
        late.levels = {}
        self.assertTrue(x.apply([late], {"a": {**s, "red": 80}}, force=True))
        self.hw.deaf = False
        self.assertEqual(x.apply([late], {"a": {**s, "red": 80}}), [])
        self.assertEqual([self.hw.real["a"]["levels"][c] for c in ("red", "blue")], [40, 38])

    def test_a_damaged_backup_keeps_the_monitor_out_of_it(self):
        self.hw.real["a"]["levels"].update(self.INSIDE)
        self.app().apply([self.hw.display("a")], {"a": {**P.NEUTRAL, "red": 80}})
        self.app().file.write_text("{broken", "utf-8")
        x, a = self.app(), self.hw.display("a")
        x.apply([a], {"a": {**P.NEUTRAL, "red": 80}})
        self.assertEqual((self.hw.real["a"]["levels"]["red"], x.in_monitor(a, "red")), (40, False))

    def test_a_monitor_that_refuses_goes_through_windows(self):
        _, patch = self.locked(opens=False)
        with patch:
            x, a = self.app(), self.hw.display("a")
            self.assertTrue(x.in_monitor(a, "blue"))
            self.assertEqual(x.apply([a], {"a": {**P.NEUTRAL, "blue": 80, "saturation": 120}}), [])
            self.assertFalse(x.in_monitor(a, "blue"))
            self.assertEqual(self.hw.real["a"]["levels"]["saturation"], 50)
            self.assertTrue(self.hw.real["a"]["default"])

    def test_a_sleeping_monitor_is_not_corrected_twice(self):
        self.hw.real["a"]["levels"].update(self.INSIDE)
        x, a, s = self.app(), self.hw.display("a"), {**P.NEUTRAL, "blue": 80}
        x.apply([a], {"a": s})
        self.hw.deaf = True
        self.assertTrue(x.apply([a], {"a": {**s, "blue": 70}}))
        self.assertIsNone(self.hw.real["a"]["default"])
        self.hw.deaf = False
        self.assertEqual(x.apply([a], {"a": {**s, "blue": 70}}, force=True), [])
        self.assertEqual(self.hw.real["a"]["levels"]["blue"], 34)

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
        from PySide6.QtWidgets import QApplication
        cls.qt = QApplication.instance() or QApplication(["test", "-platform", "offscreen"])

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

    def photo_window(self, *keys):
        """A window whose displays stand side by side, and the photo it gets."""
        import window
        w = window.Window(self.c)
        self.addCleanup(w.reader.shutdown)
        self.c.displays = [self.hw.display(k) for k in keys]
        for d in self.c.displays:
            d.rect = ("ab".index(d.key) * 640, 0, 640, 360)
        return w

    def read_photo(self, w, shot):
        done = []
        w.photo_read.connect(done.append)
        with mock.patch.object(photo, "load", lambda _path: shot):
            w.check_photo("x.jpg")
            for _ in range(2000):
                self.qt.processEvents()
                if done:
                    return w.photo_result.text()
                threading.Event().wait(.01)
        self.fail("no answer about the photo")

    def test_photo_match_changes_colours_only(self):
        w, shown = self.photo_window("a", "b"), {**P.NEUTRAL, "brightness": 90}
        self.c.store.add_chart([{"key": k, "size": (640, 360), "settings": shown} for k in "ab"], 3)
        self.c.change({"b": {**P.NEUTRAL, "brightness": 70}})  # after the chart
        self.settle(self.c)
        self.c.displays[1].label = "a"  # two displays of the same model
        shot = phone.shoot([(640, 360)] * 2)
        self.read_photo(w, shot)
        self.assertEqual([w.goal.itemText(i) for i in range(2)], ["a (1)", "a (2)"])
        w.match_by_photo()
        self.assertEqual(self.c.settings("b"), {**P.NEUTRAL, "brightness": 70})
        match = self.c.live["b"]["match"]
        self.assertEqual(match["red"], 100)
        self.assertLess(match["blue"], 95)
        self.assertNotIn("match", self.c.live["a"])
        self.settle(self.c)
        matched = self.hw.real["b"]["default"]

        w.use_preset(P.PRESETS[7])  # a preset keeps the match, and both displays show the preset as chosen
        self.settle(self.c)
        self.assertEqual((self.c.settings("b"), self.c.live["b"]["match"]), (P.PRESETS[7]["settings"], match))
        self.assertNotEqual(self.hw.real["a"]["default"].rsplit("_", 1)[0], self.hw.real["b"]["default"].rsplit("_", 1)[0])
        self.c.store.save("matched", w.current_displays())

        w.picker.setCurrentIndex(w.picker.findData("b"))
        w.reset_display()
        self.settle(self.c)
        self.assertNotIn("match", self.c.live["b"])
        self.assertIsNone(self.hw.real["b"]["default"])
        self.c.undo()
        self.assertEqual(self.c.live["b"]["match"], match)
        self.c.restore()
        self.assertNotIn("match", self.c.live["b"])
        w.fill_profiles("matched")
        w.use_profile()
        self.settle(self.c)
        self.c.close()
        c = self.start()  # and after a restart
        self.assertEqual((c.settings("b"), c.live["b"]["match"]), (P.PRESETS[7]["settings"], match))
        self.assertNotEqual(matched, self.hw.real["b"]["default"])
        self.assertIn(hashlib.sha256(A.mhc2_profile(P.shown(c.live["b"]))).hexdigest()[:12], self.hw.real["b"]["default"])
        c.close()

    def test_a_goal_without_saturation_control(self):
        w, gaming = self.photo_window("a", "b"), {**P.NEUTRAL, "saturation": 120}
        self.c.displays[0].mhc2_ok = False
        self.c.change({"a": gaming, "b": gaming})
        self.read_photo(w, phone.shoot([(640, 360)] * 2, tints=((1, 1, 1),) * 2))
        _, (seen, _, _) = w.solve_photo()
        w.match_by_photo()
        self.assertAlmostEqual(P.shown(self.c.live["b"])["saturation"], seen[1]["saturation"], delta=.1)
        self.assertEqual(self.c.settings("b")["saturation"], 100)
        self.settle(self.c)
        self.c.close()

    def test_the_sign_in_step_applies_the_match(self):
        import main
        match = {"red": 100.0, "green": 90.0, "blue": 80.0, "saturation": 150.0}
        self.c.change({"b": P.PRESETS[7]["settings"]}, {"b": match})
        self.c.close()
        want = self.hw.real["b"]["default"].rsplit("_", 1)[0]
        self.hw.real["b"]["default"] = None
        with mock.patch.object(main, "FOLDER", self.tmp.name):
            self.assertEqual(main.run_once(False), 0)
        self.assertEqual(self.hw.real["b"]["default"].rsplit("_", 1)[0], want)

    def test_other_displays_follow(self):
        w = self.photo_window("a", "b")
        w.show_displays()
        self.c.change({"a": {**P.NEUTRAL, "gamma": 2.0}, "b": {**P.NEUTRAL, "contrast": 40}})
        w.adjust({"hue": 5})
        self.assertEqual(self.c.settings("b")["hue"], 0)
        w.follow.click()
        self.assertEqual((self.c.settings("b")["gamma"], self.c.settings("b")["hue"]), (2.0, 5))
        w.adjust({"hue": 9, "contrast": 60})
        self.assertEqual([(self.c.settings(k)["hue"], self.c.settings(k)["contrast"]) for k in "ab"], [(9, 60), (9, 40)])
        self.assertEqual(self.c.store.option("follow"), "on")
        self.c.close()

    def test_photo_of_displays_that_are_gone_or_unreadable(self):
        w = self.photo_window("b")
        self.c.store.add_chart([{"key": k, "size": (640, 360), "settings": dict(P.NEUTRAL)} for k in "ab"], 3)
        self.assertIn("have changed", self.read_photo(w, phone.shoot([(640, 360)] * 2)))
        self.assertIsNone(w.measured)
        self.assertIn("could not be opened", self.read_photo(w, "not a picture"))

    def test_wishes(self):
        w = self.photo_window("a", "b")
        w.show_displays()
        w.wish("dark")  # the light is at 100% already
        self.assertEqual([self.c.settings(k)["gamma"] for k in "ab"], [2.1, 2.1])
        self.assertIn("2.2 → 2.1", w.feel_result.text())
        w.wish("glaring")
        self.assertEqual(self.c.settings("a")["brightness"], 95)  # turned back: half a step
        w.feel_target.setCurrentIndex(w.feel_target.findData("b"))
        w.wish("blue")
        self.assertEqual([self.c.settings(k)["blue"] for k in "ab"], [100, 96])
        self.c.undo()  # one click is one step, however fast
        self.assertEqual(self.c.settings("b")["blue"], 100)
        self.assertEqual(self.c.settings("b")["brightness"], 95)
        self.settle(self.c)
        self.c.close()

    def test_where_colours_change(self):
        self.hw.real["a"]["levels"].update(red=50, green=50, blue=50, preset=5)
        c = self.start()
        a, b = c.displays
        b.mhc2_ok = False
        self.assertEqual([c.where(a, n) for n in ("brightness", "blue", "temperature", "saturation", "gamma")],
                         ["monitor", "monitor", "monitor", "windows", "windows"])
        self.assertEqual([c.where(b, n) for n in ("blue", "hue")], ["windows", None])
        c.change({"a": {**P.NEUTRAL, "blue": 80}})
        self.settle(c)
        self.assertEqual(self.level("a", "blue"), 40)
        c.use_monitor(False)
        self.settle(c)
        self.assertEqual((self.level("a", "blue"), c.where(a, "blue")), (50, "windows"))
        c.close()
        self.c.close()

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


class FeelTest(unittest.TestCase):
    ALL = {n for n in P.LIMITS}

    def test_every_wish_moves_the_right_way_and_ends(self):
        for wish, (axis, sign) in feel.WISHES.items():
            s = {**P.NEUTRAL, "brightness": 70, "red": 95, "blue": 95}
            first, why = feel.change(wish, s, feel.STEPS[axis][0], self.ALL)
            self.assertTrue(first and why, wish)
            for _ in range(40):
                changes, why = feel.change(wish, s, feel.STEPS[axis][0], self.ALL)
                self.assertTrue(why)
                s.update(changes)
                self.assertEqual(P.check_settings(s), s, wish)
            self.assertEqual(changes, {}, wish)  # it stops at a limit that still looks good
            self.assertTrue(feel.change(wish, P.NEUTRAL, 10, set())[1])

    def test_tints(self):
        def after(wish, **s):
            s = {**P.NEUTRAL, **s}
            return {**s, **feel.change(wish, s, 4, self.ALL)[0]}
        self.assertEqual([after("yellow")[c] for c in ("red", "green", "blue")], [96, 96, 100])
        self.assertEqual([after("yellow", blue=90)[c] for c in ("red", "green", "blue")], [100, 100, 94])
        warm = after("yellow", temperature=4200)  # the preset is yellow on purpose; the panel is not to blame
        self.assertEqual((warm["blue"], warm["temperature"] > 4200), (100, True))

    def test_steps_close_in(self):
        f = feel.Feel()
        self.assertEqual([f.step(w, None) for w in ("blue", "blue", "yellow", "yellow", "blue", "yellow", "blue")],
                         [4, 4, 2, 2, 1, 1, 1])
        self.assertEqual(f.step("blue", "b"), 4)

    def test_never_the_wrong_way_from_beyond_a_limit(self):
        for wish, s in (("cooler", {"temperature": 10000}), ("faded", {"gamma": 2.8})):
            self.assertEqual(feel.change(wish, {**P.NEUTRAL, **s}, feel.STEPS[feel.WISHES[wish][0]][0], self.ALL)[0], {})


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
            chart = {"key": "a", "size": (1920, 1080), "settings": dict(P.NEUTRAL), "match": None}
            self.assertEqual([s.add_chart([chart], 3) for _ in range(4)], [0, 1, 2, 0])
            self.assertEqual((s.chart(1), s.chart(5)), ([chart], None))
            s.charts_file.write_text('{"last": "x", "1": [{"key": "a", "size": [1]}]}', "utf-8")
            self.assertEqual((s.chart(1), s.add_chart([chart], 3)), (None, 0))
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


class PhotoTest(unittest.TestCase):
    DISPLAYS = [("A", 1920, 1080), ("B", 1920, 1080)]

    def problems(self, **how):
        return photo.read(phone.shoot(**how), [self.DISPLAYS] * 3).problems

    def test_reads_how_the_displays_differ(self):
        r = photo.read(phone.shoot(tints=((1, 1, 1), (.8, .95, 1))), [self.DISPLAYS] * 3)
        self.assertEqual(r.problems, [])
        light = [i for i, c in enumerate(photo.CHART) if min(c) > 100]
        ratio = np.median(r.colours[1][light] / r.colours[0][light], 0)
        np.testing.assert_allclose(ratio, (.8, .95, 1), atol=.02)

    def test_levels_match_the_chart(self):
        got = photo.read(phone.shoot(exposure=.75), [self.DISPLAYS] * 3).colours[0]
        np.testing.assert_allclose(got, .74 * photo.linear(photo.CHART), atol=.05)

    def test_tall_and_large_displays(self):
        sizes = [(1080, 1920), (2560, 1440)]
        shot = phone.shoot(sizes, [[(300, 300), (1300, 330), (1290, 2100), (310, 2080)],
                                   [(1700, 900), (3800, 820), (3790, 2080), (1710, 2000)]])
        self.assertEqual(photo.read(shot, [[("A", *sizes[0]), ("B", *sizes[1])]] * 3).problems, [])

    def test_a_display_seen_from_above_is_fine(self):
        self.assertEqual(self.problems(fade=.4), [])
        with mock.patch.object(photo, "ASIDE", .8):
            self.assertIn("B: one side", self.problems(fade=.4)[0])

    def test_bad_photos_name_the_right_reason(self):
        far = [[(100, 100), (680, 100), (680, 426), (100, 426)], [(800, 100), (1380, 100), (1380, 426), (800, 426)]]
        cut = [[(-90, 900), (1880, 960), (1870, 1830), (-80, 1880)], phone.PLACES[1]]
        for word, how in (("too bright", {"exposure": 1.3}), ("too dark", {"exposure": .08}), ("blurred", {"blur": 4}),
                          ("light falls", {"haze": .1}), ("light falls", {"glare": 1, "exposure": .4}),
                          ("stripes", {"stripes": .15})):
            with self.subTest(word):
                found = self.problems(**how)
                self.assertEqual([p[:len(f"A: {word}")] for p in found], [f"A: {word}", f"B: {word}"])
        self.assertIn("too small", self.problems(places=far)[0])
        self.assertEqual([p[:9] for p in self.problems(places=cut)], ["A: only 2"])
        screenshot = np.hstack([photo.draw(n, 1920, 1080) for n in (0, 1)])
        self.assertEqual(["screenshot" in p for p in photo.read(screenshot, [self.DISPLAYS] * 3).problems], [True, True])

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "ảnh 写真.png"
            picture = photo.draw(0, 320, 180)
            f.write_bytes(cv2.imencode(".png", picture[..., ::-1])[1].tobytes())
            np.testing.assert_array_equal(photo.load(str(f)), picture)
            for broken in (b"", b"not a photo", f.read_bytes()[:200]):
                f.write_bytes(broken)
                with self.assertRaises(ValueError):
                    photo.load(str(f))

    def test_an_old_photo_is_matched_with_its_own_chart(self):
        old = [("old A", 1920, 1080), ("old B", 1920, 1080)]
        r = photo.read(phone.shoot(turn=2), [self.DISPLAYS, self.DISPLAYS, old])
        self.assertEqual((r.problems, r.displays), ([], old))

    def test_match_layer(self):
        match = {"red": 100.0, "green": 90.0, "blue": 87.0, "saturation": 150.0}
        s = P.shown({"settings": {**P.NEUTRAL, "temperature": 3400, "blue": 60, "saturation": 160}, "match": match})
        self.assertEqual([s[k] for k in ("green", "blue", "saturation")], [90, 52.2, 200])
        warm = P.shown({"settings": {**P.NEUTRAL, "temperature": 3400}, "match": match})
        self.assertGreaterEqual(min(A.make_ramp(warm, A.IDENTITY, A.RAMP_LOWEST)[c * 256 + 255] for c in range(3)), 32767)
        for bad in ({}, {**match, "red": 5}, {**match, "blue": float("nan")}, {**match, "green": "x"}, {**match, "red": 10 ** 400}, 7):
            self.assertIsNone(P.check_match(bad))

    def test_a_goal_that_cannot_show_grayscale_does_not_ask_for_it(self):
        r = photo.read(phone.shoot(), [self.DISPLAYS] * 3)
        grey = {**P.NEUTRAL, "saturation": 0}
        self.assertEqual(solve.match(r.colours, [grey, grey], 0, [False, True])[0][1]["saturation"], 100)
        self.assertEqual(solve.match(r.colours, [grey, grey], 0, [True, True])[0][1]["saturation"], 0)

    SMALL = [(640, 360)] * 2

    def look(self, settings, turn=0):
        """Read a photo of two displays that differ in tint, saturation and brightness."""
        def panel(s, tint, saturation):
            def show(picture):
                levels = np.arange(256)
                ramp = np.array(A.make_ramp(s, A.IDENTITY)).reshape(3, 256) / 65535
                v = np.clip(photo.linear(picture) @ np.array(A.color_matrix(s["saturation"], 0)).T, 0, 1) ** (1 / 2.2)
                v = np.stack([np.interp(v[..., c] * 255, levels, ramp[c]) for c in range(3)], -1) ** 2.2
                return np.clip(v @ np.array(A.color_matrix(saturation, 0)).T, 0, None) * tint
            return show

        shot = phone.shoot(self.SMALL, tints=((1, 1, 1),) * 2, tone=1.15, exposure=.8, fade=.6, turn=turn, show=[
            panel(settings[0], (1, 1, 1), 100), panel(settings[1], (.5, .6, .72), 82)])
        r = photo.read(shot, [[("A", *self.SMALL[0]), ("B", *self.SMALL[1])]] * 3)
        self.assertEqual(r.problems, [])
        return solve.match(r.colours, settings, 0, [True, True])

    def test_the_match_holds_for_other_presets(self):
        chosen, match = dict(P.NEUTRAL), None
        for turn in range(2):
            seen = [P.shown({"settings": chosen, "match": m}) for m in (None, match)]
            match = solve.as_match(self.look(seen, turn)[0][1], chosen, match, True)
        self.assertEqual(P.check_match(match), match)
        for i, left in ((7, .5), (3, .6)):  # gaming; evening, where a panel with paler primaries needs its own photo
            s = P.PRESETS[i]["settings"]
            without, with_match = (self.look([s, P.shown({"settings": s, "match": m})])[1][1] for m in (None, match))
            self.assertLess(with_match, without * left, P.PRESETS[i]["name"])

    def test_matching_converges(self):
        for goal in ({"gamma": 1.9, "saturation": 120}, {"temperature": 5000}, {}):
            with self.subTest(goal):
                settings, seen = [{**P.NEUTRAL, **goal}, dict(P.NEUTRAL)], []
                for turn in range(3):
                    new, differences, _ = self.look(settings, turn)
                    seen.append(differences[1])
                    self.assertEqual(new[0], settings[0])  # the reference stays as it is
                    self.assertEqual(P.check_settings(new[1]), new[1])
                    settings = new
                self.assertLess(seen[2], seen[0] / 2, seen)
                self.assertLess(seen[2], 5, seen)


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
