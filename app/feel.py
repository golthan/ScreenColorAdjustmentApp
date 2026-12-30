"""Turns what someone sees or wants ("too blue", "warmer") into settings, and says what was done and why."""
from lang import tr
from profiles import LIMITS

# wish: (what it moves, direction)
WISHES = {"dark": ("light", 1), "glaring": ("light", -1), "shadows": ("shadow", 1), "faded": ("shadow", -1),
          "blue": ("blue", -1), "yellow": ("blue", 1), "red": ("red", -1), "green": ("green", -1), "pink": ("green", 1),
          "pale": ("colour", 1), "strong": ("colour", -1),
          "brighter": ("light", 1), "darker": ("light", -1), "warmer": ("warmth", 1), "cooler": ("warmth", -1),
          "vivid": ("colour", 1), "calm": ("colour", -1), "rest": ("rest", 1)}
# First step, smallest step. Warmth is in mired (1000000 / kelvin), because equal steps of it look equal.
STEPS = {"light": (10, 2), "shadow": (.1, .05), "blue": (4, 1), "red": (4, 1), "green": (4, 1), "colour": (10, 2),
         "warmth": (16, 4), "rest": (16, 16)}


class Feel:
    def __init__(self):
        self.last = {}

    def step(self, wish, target):
        """How far to go. Someone who turns back went too far, so the step halves and closes in on what fits."""
        axis, sign = WISHES[wish]
        first, least = STEPS[axis]
        before, size = self.last.get((target, axis), (sign, first))
        if before != sign:
            size = max(least, size / 2)
        self.last[target, axis] = sign, size
        return size


def change(wish, s, size, can):
    """(settings to change, why) for one display. can: names of the settings that work on it."""
    axis, sign = WISHES[wish]
    if wish == "yellow" and s["temperature"] < 6300 or wish == "blue" and s["temperature"] > 6700:
        axis, sign, size = "warmth", -sign, 16 * size / STEPS["blue"][0]  # the cause is the chosen temperature, not the panel

    if axis == "light":
        level = s["brightness"]
        if "brightness" in can and level is not None and (level < 100 if sign > 0 else level > 20):
            return {"brightness": round(min(100, level + size) if sign > 0 else max(20, level - size))}, tr(
                "The light behind the picture changes, so the colors stay the same.")
        if "gamma" in can and (s["gamma"] > 1.8 if sign > 0 else s["gamma"] < 2.4):
            gamma = s["gamma"] - sign * size / 100
            return {"gamma": round(min(2.4, max(1.8, gamma)), 2)}, tr(
                "The brightness cannot go further, so the middle tones move instead. Black and white stay.")
        return {}, tr("Going further would spoil the picture. Change the light in the room instead.")

    if axis == "shadow":
        gamma = round(min(2.6, max(1.6, s["gamma"] - sign * size)), 2)
        if "gamma" in can and (s["gamma"] - gamma) * sign > 0:
            return {"gamma": gamma}, tr("Dark areas get lighter, so details show.") if sign > 0 else tr(
                "Dark areas get deeper, so the picture looks less washed out.")
    elif axis in ("red", "green", "blue") and axis in can:
        gains = {c: s[c] for c in ("red", "green", "blue")}
        gains[axis] += sign * size
        top = max(gains.values())  # the strongest color stays at 100%, or the display would lose light for nothing
        gains = {c: round(100 * v / top) for c, v in gains.items()}
        if min(gains.values()) < 70:
            return {}, tr("A tint this strong needs a photo. Use the Photo tab.")
        return {c: v for c, v in gains.items() if v != s[c]}, tr("White and gray move toward neutral.")
    elif axis == "colour" and "saturation" in can:
        now = s["saturation"]
        want = min(140, now + size) if sign > 0 else max(60, now - size)
        if (want - now) * sign > 0:
            return {"saturation": round(want)}, tr("Gray stays gray; only the colors change.")
        return {}, tr("Going further would make skin look unnatural.")
    elif axis in ("warmth", "rest") and "temperature" in can:
        lo, hi = (4500, 6500) if axis == "rest" else (LIMITS["temperature"][0], 9300)
        kelvin = 1e6 / (1e6 / s["temperature"] + sign * size)
        out = {"temperature": round(min(hi, max(lo, kelvin)) / 50) * 50}
        if axis == "warmth" and (s["temperature"] - out["temperature"]) * sign <= 0:
            out = {}  # already past the limit
        if axis == "rest":
            if s["temperature"] <= lo:
                out = {}
            if "brightness" in can and (s["brightness"] or 0) > 40:
                out["brightness"] = max(40, s["brightness"] - 10)
        out = {k: v for k, v in out.items() if v != s[k]}
        if out:
            return out, tr("Less blue light and a softer screen.") if axis == "rest" else tr(
                "White moves along the natural line from candle light to blue sky.")
        return {}, tr("This is as far as it still looks good.")
    return {}, tr("This display cannot change that.")
