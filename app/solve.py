"""Turns the colors read from a photo into settings that make the other displays look like one of them.

Changes white (R/G/B) and saturation, which phones record reliably. Not gamma: phones brighten and darken parts of a
photo on their own, and three real photos of the same two displays gave three different answers for it.
"""
import numpy as np

import photo
from apply import RGB2XYZ, temperature_gains
from profiles import LIMITS, MATCH

CHART = np.array(photo.CHART)
NEUTRAL = np.ptp(CHART, 1) == 0
GREYS = NEUTRAL & (CHART[:, 0] >= 60)
MIXED = np.array([c in photo.MIXED for c in photo.CHART])
SATURATION_STEP = .6  # part of the measured difference to correct at once; the next photo shows the rest


def _fit(light):
    """(log white of R, G, B; contrast of the photo; the cells as if the display were lit evenly).

    A display seen at an angle fades and changes its tint across the panel. The greys lie all over the chart, so their
    level and that fading can be told apart: log light = white + contrast * log level + smooth fading.
    """
    _, cells = photo.layout(1920, 1080)
    x, y = np.array([((x + w / 2) / 960 - 1, (y + h / 2) / 540 - 1) for x, y, w, h in cells]).T
    fading = np.column_stack((x, y, x * x, y * y, x * y))
    level, n = np.log(CHART[GREYS, 0] / 255), GREYS.sum()
    rows = np.zeros((3 * n, 15))  # 3 whites, contrast, 5 for the common fading, 2 for the tint of each channel
    for c in range(3):
        part = slice(c * n, (c + 1) * n)
        rows[part, c], rows[part, 3], rows[part, 4:9] = 1, level, fading[GREYS]
        rows[part, 9 + 2 * c:11 + 2 * c] = fading[GREYS, :2]
    prefer_even = np.diag([0] * 4 + [.05] * 2 + [.15] * 3 + [.3] * 6)
    seen = np.log(np.maximum(light[GREYS], 1e-5)).T.ravel()
    s = np.linalg.lstsq(np.vstack((rows, prefer_even)), np.concatenate((seen, np.zeros(15))))[0]
    shade = np.column_stack([fading @ s[4:9] + fading[:, :2] @ s[9 + 2 * c:11 + 2 * c] for c in range(3)])
    return s[:3], s[3], light / np.exp(shade)


def _lab(rgb):
    m = np.array(RGB2XYZ)
    v = np.maximum(rgb, 0) @ m.T / m.sum(1)
    f = np.where(v > .008856, np.cbrt(v), 7.787 * v + 16 / 116)
    return np.column_stack((116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])))


def match(colours, settings, reference, can_saturate):
    """New settings per display, how different each looks from the reference (Lab units), and how bright against it.

    colours: from photo.read. settings: those in use when the photo was taken.
    """
    goal, wanted = settings[reference], _fit(colours[reference])
    goal_saturation = goal["saturation"] if can_saturate[reference] else 100  # stored, but not on screen
    # The phone's contrast setting exaggerates differences; the reference, whose gamma is known, shows by how much.
    contrast = np.clip(wanted[1] / goal["gamma"], .7, 1.6)
    luminance = np.array(RGB2XYZ[1])
    out, differences, brightness = [], [], []
    for i, (light, now) in enumerate(zip(colours, settings)):
        white, _, even = _fit(light)
        off = (white - wanted[0]) / contrast
        brighter = np.log(np.exp(white) @ luminance / (np.exp(wanted[0]) @ luminance))
        differences.append(float(np.linalg.norm(
            _lab(wanted[2] / np.exp(wanted[0])) - _lab(even / np.exp(wanted[0] + brighter)), axis=1)[GREYS | MIXED].mean()))
        brightness.append(float(np.exp(brighter / contrast)))
        if i == reference:
            out.append(dict(now))
            continue
        # Start from the reference's own temperature and gamma, then correct what the photo shows on top of that.
        own = np.array([now[c] for c in ("red", "green", "blue")]) * temperature_gains(now["temperature"])
        gains = own * np.exp(-off / 2.2) / temperature_gains(goal["temperature"])
        red, green, blue = (int(v) for v in np.clip(np.round(100 * gains / gains.max()), *LIMITS["red"][:2]))
        new = {**now, "temperature": goal["temperature"], "gamma": goal["gamma"], "red": red, "green": green, "blue": blue}
        if can_saturate[i]:
            mine = _lab(even / np.exp(white))[MIXED, 1:]
            theirs = _lab(wanted[2] / np.exp(wanted[0]))[MIXED, 1:]
            if now["saturation"] < 5 or goal_saturation < 5:
                new["saturation"] = goal_saturation
            else:
                factor = max((mine * theirs).sum(), 0) / (mine ** 2).sum()
                new["saturation"] = int(np.clip(round(now["saturation"] * factor ** SATURATION_STEP), 5, 200))
        out.append(new)
    return out, differences, brightness


def as_match(new, chosen, old, can_saturate):
    """`new` as a photo match on top of the `chosen` settings, so that those can change without losing the match."""
    ratio = {c: new[c] / chosen[c] for c in ("red", "green", "blue")}
    out = {c: 100 * r / max(ratio.values()) for c, r in ratio.items()}
    out["saturation"] = (100 * new["saturation"] / chosen["saturation"] if can_saturate and chosen["saturation"] >= 5
                         else (old or {}).get("saturation", 100))  # a photo in gray says nothing about it
    return {k: round(float(np.clip(out[k], *MATCH[k])), 1) for k in MATCH}
