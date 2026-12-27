"""Turn settings into colour on a display, and always be able to go back."""
import hashlib
import json
import math
import os
import struct
import tempfile
import time
from pathlib import Path

import displays as hw
from lang import tr

PREFIX = "SceenColor_"  # every ICC file this app installs starts with this
SETTLE = 0.7            # seconds; measured: Windows resets ramps about 0.2 s after a profile change
RAMP_LOWEST = .5  # Windows refuses a ramp that cuts a channel by more; a warm preset plus a photo match can ask for it
RAMP_TOLERANCE = 512    # drivers may round; a refused ramp is off by far more
IDENTITY = [i * 257 for i in range(256)] * 3


def save_json(path, data):
    """Atomic, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# --- colour maths -------------------------------------------------------------

RGB2XYZ = [[.4123908, .3575843, .1804808], [.2126390, .7151687, .0721923], [.0193308, .1191948, .9505322]]
XYZ2RGB = [[3.2409699, -1.5373832, -.4986108], [-.9692436, 1.8759675, .0415551], [.0556301, -.2039770, 1.0569715]]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(len(b[0]))] for i in range(3)]


def _planck_rgb(kelvin):
    """Linear sRGB of a black body (Kim et al. approximation, 1667-25000 K)."""
    t = 1000 / kelvin
    if kelvin <= 4000:
        x = -.2661239 * t ** 3 - .2343589 * t ** 2 + .8776956 * t + .179910
    else:
        x = -3.0258469 * t ** 3 + 2.1070379 * t ** 2 + .2226347 * t + .240390
    if kelvin <= 2222:
        y = -1.1063814 * x ** 3 - 1.34811020 * x ** 2 + 2.18555832 * x - .20219683
    elif kelvin <= 4000:
        y = -.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - .16748867
    else:
        y = 3.0817580 * x ** 3 - 5.87338670 * x ** 2 + 3.75112997 * x - .37001483
    return [r[0] for r in mul(XYZ2RGB, [[x / y], [1], [(1 - x - y) / y]])]


def temperature_gains(kelvin):
    """Per-channel factors on the encoded signal; 6500 K is exactly neutral, nothing exceeds 1."""
    rel = [max(a, 0) / b for a, b in zip(_planck_rgb(kelvin), _planck_rgb(6500))]
    return [(v / max(rel)) ** (1 / 2.2) for v in rel]


def make_ramp(s, base, lowest=0):
    """Apply gamma, temperature and R/G/B on top of the display's original ramp. lowest: how far a channel may drop."""
    if all(s[k] == v for k, v in (("temperature", 6500), ("gamma", 2.2), ("red", 100), ("green", 100), ("blue", 100))):
        return list(base)
    out = []
    for c, (gain, t) in enumerate(zip((s["red"], s["green"], s["blue"]), temperature_gains(s["temperature"]))):
        curve = base[c * 256:c * 256 + 256]
        for i in range(256):
            x = 255 * (i / 255) ** (s["gamma"] / 2.2)
            lo = min(int(x), 254)
            v = curve[lo] + (curve[lo + 1] - curve[lo]) * (x - lo)
            out.append(min(65535, round(v * max(t * gain / 100, lowest))))
    return out


def color_matrix(saturation, hue):
    """Linear RGB matrix that keeps greys and luminance: scale and rotate the two chroma axes."""
    wr, wg, wb = RGB2XYZ[1]
    kr, kb = 2 * (1 - wr), 2 * (1 - wb)
    to = [[wr, wg, wb], [-wr / kb, -wg / kb, (1 - wb) / kb], [(1 - wr) / kr, -wg / kr, -wb / kr]]
    back = [[1, 0, kr], [1, -wb * kb / wg, -wr * kr / wg], [1, kb, 0]]
    a, k = math.radians(hue), saturation / 100
    turn = [[1, 0, 0], [0, k * math.cos(a), -k * math.sin(a)], [0, k * math.sin(a), k * math.cos(a)]]
    return mul(back, mul(turn, to))


def mhc2_profile(s):
    """Bytes of an sRGB display profile whose MHC2 tag holds all colour settings: a matrix and three curves."""
    def s15(*xs):
        return b"".join(struct.pack(">i", round(x * 65536)) for x in xs)

    def text(t):
        b = t.encode("utf-16-be")
        return b"mluc" + struct.pack(">IIIHHII", 0, 1, 12, 0x656E, 0x5553, len(b), 28) + b

    def xyz(*v):
        return b"XYZ \0\0\0\0" + s15(*v)

    size, ramp = 256, make_ramp(s, IDENTITY)
    m = mul(mul(RGB2XYZ, color_matrix(s["saturation"], s["hue"])), XYZ2RGB)
    matrix = s15(*[v for row in m for v in (*row, 0)])
    curves = [b"sf32\0\0\0\0" + s15(*[v / 65535 for v in ramp[c * size:(c + 1) * size]]) for c in range(3)]
    offsets = [36 + len(matrix) + c * len(curves[0]) for c in range(3)]
    mhc2 = (b"MHC2\0\0\0\0" + struct.pack(">I", size) + s15(0, 200)
            + struct.pack(">4I", 36, *offsets) + matrix + b"".join(curves))
    trc = b"para\0\0\0\0" + struct.pack(">HH", 3, 0) + s15(2.4, 1 / 1.055, .055 / 1.055, 1 / 12.92, .04045)
    tags = {b"desc": text("SceenColorAdjustmentApp"), b"cprt": text("Public domain"),
            b"wtpt": xyz(.9642, 1, .8249), b"rXYZ": xyz(.43607, .22249, .01392),
            b"gXYZ": xyz(.38515, .71687, .09708), b"bXYZ": xyz(.14307, .06061, .71410),
            b"rTRC": trc, b"gTRC": trc, b"bTRC": trc,
            b"chad": b"sf32\0\0\0\0" + s15(1.04788, .02292, -.05022, .02959, .99048, -.01707,
                                          -.00925, .01508, .75168),
            b"lumi": xyz(0, 200, 0), b"MHC2": mhc2}
    table, body, pos = struct.pack(">I", len(tags)), b"", 128 + 4 + 12 * len(tags)
    for sig, data in tags.items():
        table += sig + struct.pack(">II", pos + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    head = (struct.pack(">I4sI", pos + len(body), b"\0" * 4, 0x04400000) + b"mntrRGB XYZ "
            + struct.pack(">6H", 2026, 1, 1, 0, 0, 0) + b"acspMSFT" + b"\0" * 24
            + s15(.9642, 1, .8249)).ljust(128, b"\0")
    return head + table + body


COLOUR_NEUTRAL = {"temperature": 6500, "gamma": 2.2, "red": 100, "green": 100, "blue": 100,
                  "saturation": 100, "hue": 0}


def about(d, problem):
    return tr(tr("{display}: {problem}")).format(display=d.label, problem=problem)


def uses_ramp(d):
    """Displays without MHC2 only have the ramp, which Windows forgets at sign-out."""
    return d.ramp_ok and not d.mhc2_ok


# --- applying and restoring ---------------------------------------------------

class Applier:
    """Not thread safe: the app calls it from one worker thread only."""

    def __init__(self, folder):
        self.file = Path(folder) / "original.json"
        self.bad = self.file.with_suffix(".bad")
        self.written = {}   # display key -> {level name: raw value we last wrote}
        self.original = {}
        if self.file.exists():
            text = self.file.read_bytes()  # an OSError must stop the app: never replace a backup we could not read
            try:
                self.original = json.loads(text)
                for o in self.original.values():
                    if len(o["ramp"]) != 768 or not {"levels", "per_user", "default"} <= set(o):
                        raise ValueError
            except (ValueError, TypeError, KeyError, AttributeError):
                self.original = {}
                os.replace(self.file, self.bad)
        self.damaged = self.bad.exists()

    def capture(self, displays):
        """Save each display's untouched state before the first change; never overwrite it."""
        new = {}
        hw.adopt(self.original, displays)
        for d in displays:
            if d.key in self.original:
                continue
            ramp = None if self.damaged else hw.read_ramp(d)
            default = hw.default_profile(d)
            ours = bool(default) and default.startswith(PREFIX)
            new[d.key] = {"ramp": ramp or IDENTITY, "levels": self._levels(d), "port": d.port,
                          "per_user": hw.per_user(d) and not ours, "default": None if ours else default}
        if new:
            save_json(self.file, {**self.original, **new})
            self.original.update(new)

    @staticmethod
    def _levels(d):
        """What the monitor says now; what it said when it was detected if it does not answer."""
        return {n: v[0] for n, v in {**d.levels, **hw.read_levels(d)}.items()}

    def target_level(self, d, s, name):
        if s[name] is None:
            return self.original[d.key]["levels"].get(name)
        return round(s[name] * d.levels[name][1] / 100)

    def apply(self, displays, targets, force=False):
        """Make displays match {key: settings}; others stay as they are. Returns what did not work."""
        self.capture(displays)  # all of them, because of the reset described below
        pairs = [(d, targets[d.key]) for d in displays if d.key in targets]
        # Changing one display's profile makes Windows reset the ramps of all of them shortly after,
        # so every profile goes first and every ramp last.
        problems, before = [], {d.key: hw.default_profile(d) for d, _ in pairs}
        for d, s in pairs:
            if d.mhc2_ok and not self._apply_profile(d, s):
                problems.append(about(d, tr("Windows did not accept the color profile")))
        if any(hw.default_profile(d) != before[d.key] for d, _ in pairs):
            base = {d.key: self.original[d.key]["ramp"] for d in displays}
            if any(not d.mhc2_ok or not hw.read_ramp(d) == base[d.key] == IDENTITY for d in displays):
                time.sleep(SETTLE)
                for d in displays:
                    if d.ramp_ok and (d.mhc2_ok or d.key not in targets):
                        hw.write_ramp(d, base[d.key])
        for d, s in pairs:
            problems += [about(d, p) for p in self._apply_rest(d, s, force)]
        return problems

    def _apply_rest(self, d, s, force):
        problems = []
        if uses_ramp(d):
            want = make_ramp(s, self.original[d.key]["ramp"], RAMP_LOWEST)
            if not hw.write_ramp(d, want) or not self.ramp_matches(d, s):
                problems.append(tr("Windows refused this color, choose a milder one"))
        if force or d.key not in self.written:
            self.written[d.key] = self._levels(d)
        done, saved = self.written[d.key], self.original[d.key]["levels"]
        for name in d.levels:
            if name not in saved and name in done:  # did not answer when the backup was made
                saved[name] = done[name]
                save_json(self.file, self.original)
            raw = self.target_level(d, s, name)
            if raw is None or done.get(name) == raw:
                continue
            if hw.write_level(d, name, raw):
                done[name] = raw
            else:
                done.pop(name, None)
                problems.append({"brightness": tr("the monitor ignored the brightness command"),
                                 "contrast": tr("the monitor ignored the contrast command")}[name])
        return problems

    def ramp_matches(self, d, s, unreadable=False):
        got, want = hw.read_ramp(d), make_ramp(s, self.original[d.key]["ramp"], RAMP_LOWEST)
        if got is None:
            return unreadable
        return max(abs(a - b) for a, b in zip(got, want)) <= RAMP_TOLERANCE

    def _apply_profile(self, d, s):
        """All colour in one ICC profile. Windows loads it at every sign-in, without this app."""
        ours = self._ours(d)
        if all(s[k] == v for k, v in COLOUR_NEUTRAL.items()):
            return self._remove_profiles(d) if ours else True
        data = mhc2_profile(s)
        tag = PREFIX + hashlib.sha256(data).hexdigest()[:12]
        now = hw.default_profile(d) or ""
        if now.startswith(tag) and hw.per_user(d) and (hw.COLOR_DIR / now).exists():
            return True
        # A fresh name each time: Windows may keep using what it cached for an old one.
        name = f"{tag}_{time.time_ns():x}.icm"
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / name
            file.write_bytes(data)
            if not hw.add_profile(d, file):
                self._remove_profiles(d)
                return False
        for n in ours:
            hw.remove_profile(d, n)
            hw.uninstall_profile(n)
        return True

    @staticmethod
    def _ours(d):
        names = set(hw.associated_profiles(d)) | {hw.default_profile(d) or ""}
        return [n for n in names if n.startswith(PREFIX)]

    def _remove_profiles(self, d):
        o = self.original[d.key]
        for n in self._ours(d):
            hw.remove_profile(d, n)
            hw.uninstall_profile(n)
        if o["default"]:
            hw.set_default_profile(d, o["default"])
        hw.set_per_user(d, o["per_user"])
        return not self._ours(d) and hw.per_user(d) == o["per_user"]

    def restore(self, displays):
        """Put connected displays back. Displays that are unplugged keep their backup for later."""
        if self.damaged:
            self.capture(displays)
        hw.adopt(self.original, displays)
        problems, left = [], dict(self.original)
        displays = [d for d in displays if d.key in left]
        stuck = {}
        for d in displays:
            if self._ours(d) or hw.per_user(d) != left[d.key]["per_user"]:
                stuck[d.key] = not self._remove_profiles(d)
        if stuck:
            time.sleep(SETTLE)
        for d in displays:
            o = left[d.key]
            bad = [tr("the color profile is still installed")] if stuck.get(d.key) else []
            if d.ramp_ok:
                hw.write_ramp(d, o["ramp"])
                got = hw.read_ramp(d)
                if got is None or max(abs(a - b) for a, b in zip(got, o["ramp"])) > RAMP_TOLERANCE:
                    bad.append(tr("the color curve is not back yet"))
            now = hw.read_levels(d)
            for name, raw in o["levels"].items():
                if now.get(name, [None])[0] != raw and not hw.write_level(d, name, raw):
                    bad.append(tr("brightness or contrast is not back yet"))
            if bad:
                problems.append(about(d, ", ".join(bad)))
            else:
                del left[d.key]
                self.written.pop(d.key, None)
        if left != self.original:
            if left:
                save_json(self.file, left)
            else:
                self.file.unlink(missing_ok=True)
                self.bad.unlink(missing_ok=True)
                self.damaged = False
            self.original = left
        return problems
