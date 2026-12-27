"""Settings, ready-made presets and profile files."""
import hashlib
import json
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
        out[str(key)[:200]] = {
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
    """Read a file from anywhere. Raises ValueError with a message for the user."""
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


class Store:
    """Profiles in one folder, one file each, plus the state the app starts with."""

    def __init__(self, folder):
        self.folder, self.state_file = Path(folder) / "profiles", Path(folder) / "state.json"
        self.options_file = Path(folder) / "options.json"

    def _file(self, name):
        # Hashed, so any name works as a file name.
        return self.folder / (hashlib.sha256(name.strip().casefold().encode()).hexdigest()[:16] + ".json")

    def names(self):
        found = []
        for f in self.folder.glob("*.json"):
            try:
                name = read_profile(f)["name"]
                if self._file(name) == f:  # files copied in by hand must come through Import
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

    def export(self, name, path):
        save_json(Path(path), self.load(name))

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

    def load_language(self):
        try:
            code = json.loads(self.options_file.read_text("utf-8"))["language"]
            return code if code in LANGUAGES else "en"
        except (OSError, ValueError, KeyError, TypeError):
            return "en"

    def save_language(self, code):
        save_json(self.options_file, {"language": code})
