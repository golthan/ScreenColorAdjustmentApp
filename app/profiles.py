"""Settings, ready-made presets and profile files."""
import hashlib
import json
import zlib
from pathlib import Path

from apply import save_json
from lang import LANGUAGES, tr

# name: (lowest, highest, neutral). None means "as the monitor was" and is allowed for the last two.
LIMITS = {"temperature": (3400, 10000, 6500), "gamma": (1.6, 2.8, 2.2),
          "red": (50, 100, 100), "green": (50, 100, 100), "blue": (50, 100, 100),
          "saturation": (0, 200, 100), "hue": (-45, 45, 0),
          "brightness": (0, 100, None), "contrast": (0, 100, None)}
NEUTRAL = {k: v[2] for k, v in LIMITS.items()}
SPECS = {"name": "Display name", "panel": "Panel (IPS, VA, OLED…)", "size": "Size (inches)",
         "nits": "Peak brightness (nits)", "gamut": "Color gamut (such as 99% sRGB)",
         "gamma": "Gamma", "white": "Color temperature (K)"}
OPTIONS = {"language": list(LANGUAGES), "profile_view": ["icons", "list"], "follow": ["off", "on"],
           "control": ["monitor", "windows"]}
MATCH = {"red": (50, 100), "green": (50, 100), "blue": (50, 100), "saturation": (10, 400)}  # percent of the setting
MAX_FILE = 1_000_000


def _preset(name, about, **s):
    return {"name": name, "about": about, "settings": {**NEUTRAL, "brightness": 100, **s}}


# Sources and what is our own estimate: README.md, section "Presets".
PRESETS = [
    _preset("Neutral", "The monitor's own colors: 6500K, gamma 2.2. For web, photos and design."),
    _preset("Daytime", "Bright room: 6500K, gamma 2.0 so dark areas stay visible.", gamma=2.0),
    _preset("Easy eyes", "Long hours of work: 5500K, slightly warm.", temperature=5500),
    _preset("Evening", "After sunset: 4200K, warm.", temperature=4200),
    _preset("Late night", "Dark room: 3400K like a halogen lamp, very warm.", temperature=3400),
    _preset("Reading", "Like paper: 5000K, paler colors.", temperature=5000, saturation=60),
    _preset("Movies", "Dark room: 6500K, gamma 2.4 for deeper shadows.", gamma=2.4),
    _preset("Gaming", "Richer colors and lifted shadows, so opponents are easier to see.", gamma=1.9, saturation=120),
    _preset("Print", "Compare with prints: D50 white (5000K), gamma 2.2.", temperature=5000),
    _preset("Grayscale", "No color, for focus and less pull from social media.", saturation=0),
]


def check_settings(raw):
    """Return clean settings or raise ValueError with a message for the user."""
    if not isinstance(raw, dict):
        raise ValueError(tr("the color settings are missing"))
    out = {}
    for k, (lo, hi, neutral) in LIMITS.items():
        v = raw.get(k, neutral)
        if v is None and neutral is None:
            out[k] = None
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(tr("the value for “{name}” is not valid").format(name=k))
        else:
            out[k] = v
    return out


def check_match(raw):
    """What a photo found for one display, or None. It is only a finer touch, so a damaged one is left out."""
    try:
        out = {k: float(raw[k]) for k in MATCH}
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return out if all(lo <= out[k] <= hi for k, (lo, hi) in MATCH.items()) else None


def shown(entry):
    """The colors for the display itself: what the user chose, with the photo match of this display on top."""
    s, match = dict(entry["settings"]), entry.get("match")
    if match:
        for k in MATCH:
            lo, hi, _ = LIMITS[k]
            s[k] = min(hi, max(lo, s[k] * match[k] / 100))
    return s


def check_displays(raw):
    if not isinstance(raw, dict) or len(raw) > 64:
        raise ValueError(tr("the list of displays is missing"))
    out = {}
    for key, d in raw.items():
        if not isinstance(d, dict):
            raise ValueError(tr("the display information is not valid"))
        specs = d.get("specs", {})
        if not isinstance(specs, dict):
            raise ValueError(tr("the display information is not valid"))
        match = check_match(d.get("match"))
        out[str(key)[:200]] = {
            **({"match": match} if match else {}),
            **({"ramp": True} if d.get("ramp") is True else {}),
            "label": str(d.get("label", key))[:100], "settings": check_settings(d.get("settings")),
            "specs": {k: str(specs[k])[:100] for k in SPECS if specs.get(k)}}
    return out


def check_profile(raw):
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise ValueError(tr("this is not a profile of this app"))
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 60:
        raise ValueError(tr("the profile name is not valid"))
    return {"version": 1, "name": name.strip(), "displays": check_displays(raw.get("displays"))}


def read_profile(path):
    """Read a file, which someone may have edited. Raises ValueError with a message for the user."""
    try:
        if Path(path).stat().st_size > MAX_FILE:
            raise ValueError(tr("the file is too large"))
        text = Path(path).read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(tr("the file could not be read")) from e
    try:
        raw = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise ValueError(tr("the file content is not valid")) from e
    return check_profile(raw)


# --- profile codes: the colours of up to 8 displays as text that is easy to send ---

# Fixed for codes that start with ST1, whatever LIMITS becomes later: name, lowest, highest, steps per unit.
CODE_FIELDS = (("temperature", 3400, 10000, 1), ("gamma", 1.6, 2.8, 100), ("red", 50, 100, 1), ("green", 50, 100, 1),
               ("blue", 50, 100, 1), ("saturation", 0, 200, 1), ("hue", -45, 45, 1), ("brightness", -1, 100, 1))
CODE_LETTERS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # without I, L, O and U, which are easy to misread


def _checksum(number):
    return zlib.crc32(str(number).encode()) % 32 ** 4


def to_code(settings):
    """settings: one dict per display. Contrast is left out, because every monitor has its own scale."""
    if all(s == settings[0] for s in settings):
        settings = settings[:1]
    if len(settings) > 8:
        raise ValueError(tr("a code can hold 8 displays at most"))
    number = 0
    for s in reversed(settings):
        for name, lo, hi, steps in reversed(CODE_FIELDS):
            value = -1 if s[name] is None else s[name]  # only brightness can be None
            number = number * (round((hi - lo) * steps) + 1) + round((value - lo) * steps)
    number = number * 8 + len(settings) - 1
    number = number * 32 ** 4 + _checksum(number)
    text = ""
    while number:
        number, digit = divmod(number, 32)
        text = CODE_LETTERS[digit] + text
    return "-".join(["ST1"] + [text[i:i + 4] for i in range(0, len(text), 4)])


def from_code(text):
    """The settings in a code. Forgives spaces, dashes, small letters and O, I, L typed for 0 and 1."""
    text = "".join(c for c in text.upper() if c not in "-" and not c.isspace())
    body = text[3:].translate(str.maketrans("OIL", "011"))
    if not text.startswith("ST1") or not body or len(body) > 200 or set(body) - set(CODE_LETTERS):
        raise ValueError(tr("this is not a ScreenTune code"))
    number = 0
    for c in body:
        number = number * 32 + CODE_LETTERS.index(c)
    number, check = divmod(number, 32 ** 4)
    if check != _checksum(number):
        raise ValueError(tr("the code has a typing mistake or a part is missing"))
    number, count = divmod(number, 8)
    out = []
    for _ in range(count + 1):
        s = dict(NEUTRAL)
        for name, lo, hi, steps in CODE_FIELDS:
            number, step = divmod(number, round((hi - lo) * steps) + 1)
            s[name] = round(lo + step / steps, 2) if steps > 1 else lo + step
        if s["brightness"] < 0:
            s["brightness"] = None
        out.append(check_settings(s))
    if number:
        raise ValueError(tr("this is not a ScreenTune code"))
    return out


class Store:
    """Profiles in one folder, one file each, plus the state the app starts with."""

    def __init__(self, folder):
        self.folder, self.state_file = Path(folder) / "profiles", Path(folder) / "state.json"
        self.options_file = Path(folder) / "options.json"
        self.charts_file = Path(folder) / "charts.json"

    def _file(self, name):
        # Hashed, so any name works as a file name.
        return self.folder / (hashlib.sha256(name.strip().casefold().encode()).hexdigest()[:16] + ".json")

    def names(self):
        found = []
        for f in self.folder.glob("*.json"):
            try:
                name = read_profile(f)["name"]
                if self._file(name) == f:  # a file copied or renamed by hand could not be opened by its name
                    found.append(name)
            except ValueError:
                continue  # a damaged file must not hide the others
        return sorted(found, key=str.casefold)

    def exists(self, name):
        return self._file(name).exists()

    def load(self, name):
        return read_profile(self._file(name))

    def save(self, name, displays):
        p = check_profile({"version": 1, "name": name, "displays": displays})
        save_json(self._file(p["name"]), p)

    def rename(self, old, new):
        p = self.load(old)
        self.save(new, p["displays"])
        if self._file(old) != self._file(new):
            self._file(old).unlink()

    def delete(self, name):
        self._file(name).unlink(missing_ok=True)

    def load_state(self):
        """(colour on?, displays). Damaged or missing state means "do not touch the colours"."""
        try:
            raw = json.loads(self.state_file.read_text("utf-8"))
            return raw["enabled"] is True, check_displays(raw["displays"])
        except (OSError, ValueError, KeyError, TypeError):
            return False, {}

    def save_state(self, enabled, displays):
        save_json(self.state_file, {"enabled": enabled, "displays": displays})

    def _charts(self):
        try:
            found = json.loads(self.charts_file.read_text("utf-8"))
            return found if isinstance(found, dict) else {}
        except (OSError, ValueError):
            return {}

    def chart(self, turn):
        """The displays of an earlier chart: {"key", "size", "settings", "match"} each. None when unknown."""
        try:
            return [{"key": str(d["key"]), "size": (int(d["size"][0]), int(d["size"][1])),
                     "settings": check_settings(d["settings"]), "match": check_match(d.get("match"))}
                    for d in self._charts()[str(turn)]]
        except (KeyError, ValueError, TypeError, IndexError):
            return None

    def add_chart(self, displays, turns):
        """Remember what the displays show while a chart is up. Returns its number, which starts again after `turns`."""
        charts = self._charts()
        last = charts.get("last")
        turn = (last + 1) % turns if isinstance(last, int) else 0
        save_json(self.charts_file, {**charts, "last": turn, str(turn): displays})
        return turn

    def _options(self):
        try:
            found = json.loads(self.options_file.read_text("utf-8"))
            return found if isinstance(found, dict) else {}
        except (OSError, ValueError):
            return {}

    def option(self, name):
        """What the user chose, or the default, which is the first choice."""
        chosen = self._options().get(name)
        return chosen if chosen in OPTIONS[name] else OPTIONS[name][0]

    def set_option(self, name, value):
        save_json(self.options_file, {**self._options(), name: value})
