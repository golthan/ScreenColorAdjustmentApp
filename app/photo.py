"""Matching by photo: draws a color chart for each display and reads the charts back from one photo of all displays."""
from dataclasses import dataclass, field

import cv2
import numpy as np

from lang import tr

MAX_FILE = 80_000_000
MARKERS = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_100)  # 4 for each display
MAX_DISPLAYS, ROUNDS = 8, 3  # the markers also tell which of the last charts a photo shows, so an old photo does no harm
COLUMNS, ROWS = 10, 6
WHITE_CELLS = (11, 18, 41, 48)  # white again in four places: they differ when light falls on the display

GREYS = [(round(255 * i / 16),) * 3 for i in range(17)]
PRIMARIES = [tuple(round(255 * i / 9) if c == k else 0 for c in range(3)) for k in range(3) for i in range(1, 10)]
MIXED = [(115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67), (214, 126, 44), (80, 91, 166),
         (70, 148, 73), (175, 54, 60), (231, 199, 31), (187, 86, 149), (8, 133, 161), (133, 128, 177)]
_colours = GREYS + PRIMARIES + MIXED


def _chart():
    """RGB of the 60 cells. Mixed up, so that one bad spot in the photo does not hit neighbouring levels."""
    mixed = iter(_colours[i * 11 % len(_colours)] for i in range(len(_colours)))
    return [(255, 255, 255) if cell in WHITE_CELLS else next(mixed) for cell in range(COLUMNS * ROWS)]


CHART = _chart()

# shortcut: limits set with simulated photos and seven of one iPhone; widen them when other phones need it.
MIN_PATCH = 12       # pixels across the part of a cell that is read
CLIPPED = 254        # of 255, for white
DARK = 100           # of 255, for white
BLURRED = .3         # share of a marker that is neither black nor white
ASIDE = .25          # darkest white against the brightest, in linear light. A tilted display below another one: .56
FLAT = .45           # middle grey against white, in linear light: .3 is normal, phones lift it in bright photos
HAZE = .06           # light seen on the darkest cells, against white
STRIPES = .025       # variation inside one light cell


@dataclass
class Reading:
    found: list = field(default_factory=list)     # per display: outline in the photo, or None
    colours: list = field(default_factory=list)   # per display: 60 rows of linear RGB as the camera saw them, or None
    displays: list = field(default_factory=list)  # what was given for the charts in this photo
    problems: list = field(default_factory=list)  # what the user should fix before taking the next photo

    @property
    def ok(self):
        return not self.problems


def layout(w, h):
    """Boxes (x, y, width, height) of the four markers and the 60 cells on a display of this size."""
    m = .17 * min(w, h)
    markers = [(0, 0, m, m), (w - m, 0, m, m), (w - m, h - m, m, m), (0, h - m, m, m)]
    # The cells lie between the markers: beside them on a wide display, above and below on a tall one.
    x, y = (m * 1.1, h * .02) if w >= h else (w * .02, m * 1.1)
    columns, rows = (COLUMNS, ROWS) if w >= h else (ROWS, COLUMNS)
    cw, ch = (w - 2 * x) / columns, (h - 2 * y) / rows
    cells = [(x + (i % columns + .08) * cw, y + (i // columns + .08) * ch, .84 * cw, .84 * ch) for i in range(60)]
    return markers, cells


def draw(number, w, h, turn=0):
    """The chart of one display as an RGB image. turn: which of the last three charts this is."""
    image = np.zeros((h, w, 3), np.uint8)
    markers, cells = layout(w, h)
    for corner, (x, y, side, _) in enumerate(markers):
        cell = int(side // 8)  # 6 cells of marker and a light rim; grey, because full white spills over in photos
        code = cv2.aruco.generateImageMarker(MARKERS, (turn * MAX_DISPLAYS + number) * 4 + corner, cell * 6)
        box = np.full((cell * 8, cell * 8), 190, np.uint8)
        box[cell:-cell, cell:-cell] = np.minimum(code, 190)
        x, y = min(round(x), w - cell * 8), min(round(y), h - cell * 8)
        image[y:y + cell * 8, x:x + cell * 8] = box[..., None]
    for (x, y, cw, ch), colour in zip(cells, CHART):
        image[round(y):round(y + ch), round(x):round(x + cw)] = colour
    return image


def _marker_corners(corner, w, h):
    x, y, side, _ = layout(w, h)[0][corner]
    cell = int(side // 8)
    x, y = min(round(x), w - cell * 8) + cell, min(round(y), h - cell * 8) + cell
    return [(x, y), (x + cell * 6, y), (x + cell * 6, y + cell * 6), (x, y + cell * 6)]


def load(path):
    """The photo as an RGB array. Raises ValueError with something the user can read."""
    data = np.fromfile(path, np.uint8, MAX_FILE + 1)  # not cv2.imread, which cannot open names like ảnh.jpg
    if len(data) > MAX_FILE:
        raise ValueError(tr("the photo is larger than 80 MB"))
    image = None
    if len(data):
        try:
            image = cv2.imdecode(data, cv2.IMREAD_COLOR_RGB)
        except cv2.error:
            pass
    if image is None:
        try:
            import pi_heif
            heif = pi_heif.open_heif(data.tobytes(), convert_hdr_to_8bit=True)
            image = np.array(heif)[..., :3]
        except Exception as e:  # damaged files fail in many ways inside the decoder
            raise ValueError(tr("this file is not a photo the app can read. Use JPG, PNG or HEIC")) from e
    return np.ascontiguousarray(image)


def linear(v):
    v = np.asarray(v, float) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def _cell(image, to_photo, box):
    """The pixels in the middle of a chart cell, as rows of RGB, and how wide that part is."""
    x, y, w, h = box
    middle = np.float32([[(x + w * a, y + h * b) for a, b in ((.25, .25), (.75, .25), (.75, .75), (.25, .75))]])
    quad = cv2.perspectiveTransform(middle, to_photo)[0]
    (left, top), (right, bottom) = np.floor(quad.min(0)).astype(int), np.ceil(quad.max(0)).astype(int)
    part = image[max(top, 0):bottom, max(left, 0):right]
    mask = np.zeros(part.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, np.round(quad - (max(left, 0), max(top, 0))).astype(np.int32), 1)
    return part, mask.astype(bool), min(np.linalg.norm(quad - np.roll(quad, 1, 0), axis=1))


def _marker_blur(grey, corners):
    side = 60
    to_square = cv2.getPerspectiveTransform(np.float32(corners), np.float32([(0, 0), (side, 0), (side, side), (0, side)]))
    v = cv2.warpPerspective(grey, to_square, (side, side), flags=cv2.INTER_LINEAR).astype(float)
    low, high = np.percentile(v, (5, 95))
    return np.mean((v > low + .2 * (high - low)) & (v < high - .2 * (high - low)))


def _striped(part, mask):
    """Broad variation in a cell that should be even. Single-pixel camera noise is averaged out first."""
    size = max(3, min(part.shape[:2]) // 8)
    even = cv2.blur(part.astype(np.float32).mean(2), (size, size))
    inside = cv2.erode(mask.astype(np.uint8), np.ones((size, size), np.uint8), borderValue=0).astype(bool)
    y, x = np.nonzero(inside)
    v = even[y, x]
    if len(v) <= 20 or v.mean() < 70:  # in dim cells camera noise looks like stripes
        return False
    slope = np.column_stack((x, y, np.ones(len(v))))  # a display seen at an angle fades evenly, stripes do not
    return (v - slope @ np.linalg.lstsq(slope, v)[0]).std() / v.mean() > STRIPES


def _find_markers(grey):
    """Marker number -> its corners. Smaller copies also show blurred markers, so the user hears "blurred", not "missing"."""
    options = cv2.aruco.DetectorParameters()
    options.minMarkerPerimeterRate = .01
    options.minMarkerDistanceRate = .02           # the rim and the marker inside it are close together
    options.perspectiveRemoveIgnoredMarginPerCell = .3  # read the middle of each marker cell, which stays clean when blurred
    options.maxErroneousBitsInBorderRate = .5
    options.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector, seen = cv2.aruco.ArucoDetector(MARKERS, options), {}
    for scale in (1, 2, 4, 8):
        small = cv2.resize(grey, None, fx=1 / scale, fy=1 / scale, interpolation=cv2.INTER_AREA) if scale > 1 else grey
        corners, ids, _ = detector.detectMarkers(small)
        for n, c in zip(ids.ravel() if ids is not None else (), corners):
            seen.setdefault(int(n), (c[0] + .5) * scale - .5)
    return seen


def read(image, displays):
    """Find and check the charts.

    displays: one list for each turn, with (name, width, height, ...) in the order in which draw() numbered them.
    """
    grey = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    seen, block = _find_markers(grey), MAX_DISPLAYS * 4
    turn = max(range(ROUNDS), key=lambda t: sum(n // block == t for n in seen))
    out = Reading(displays=displays[turn])

    for number, (name, w, h, *_) in enumerate(out.displays):
        first = turn * block + number * 4
        mine = {c: seen[first + c] for c in range(4) if first + c in seen}
        if len(mine) < 4:
            out.found.append(None)
            out.colours.append(None)
            out.problems.append(tr("{name}: only {n} of the 4 corner marks are visible. Keep the whole display in the "
                                   "photo and in focus, with no corner behind another display.").format(name=name, n=len(mine)))
            continue
        to_photo, _ = cv2.findHomography(np.float32([p for c in mine for p in _marker_corners(c, w, h)]),
                                         np.concatenate(list(mine.values())))
        outline = cv2.perspectiveTransform(np.float32([[(0, 0), (w, 0), (w, h), (0, h)]]), to_photo)[0]
        cells = [_cell(image, to_photo, box) for box in layout(w, h)[1]]
        out.found.append(outline)
        if min(size for *_, size in cells) < MIN_PATCH:
            out.colours.append(None)
            out.problems.append(tr("{name}: too small in the photo. Move closer or use the full photo size.")
                                .format(name=name))
            continue
        seen_as = np.array([np.median(part[mask], 0) for part, mask, _ in cells])
        light = linear(seen_as)
        out.colours.append(light)
        out.problems += [t.format(name=name) for t in _check(cells, seen_as, light, grey, mine.values())]
    return out


def _check(cells, seen_as, light, grey, markers):
    chart = np.array(CHART)
    if np.abs(seen_as - chart).max() <= 2:
        return [tr("{name}: this is a screenshot. Take a photo with a phone or camera.")]
    white, dark = (chart == 255).all(1), chart.max(1) <= 32
    problems = []
    middle = (chart == 128).all(1) | (chart == 143).all(1)
    if seen_as[white].max() >= CLIPPED or light[middle].mean() > FLAT * light[white].mean():
        problems.append(tr("{name}: too bright. Lower the exposure until white is no longer blown out."))
    elif seen_as[white].mean() < DARK:
        problems.append(tr("{name}: too dark. Raise the exposure a little."))
    if min(_marker_blur(grey, m) for m in markers) > BLURRED:  # glare spoils one marker, blur all of them
        problems.append(tr("{name}: blurred. Hold the phone still or rest it on something."))
    whites = light[white].mean(1)
    # Light from the room adds to black as well. A display seen at an angle only loses light, which is fine within limits.
    if light[dark].mean(1).max() > HAZE * whites.max():
        problems.append(tr("{name}: light falls on the display. Darken the room, and turn lamps and windows away from it."))
    if whites.min() < ASIDE * whites.max():
        problems.append(tr("{name}: one side is much darker than the other. Stand more in front, or tilt the display "
                           "towards you."))
    even = (chart.min(1) >= 127) & (np.ptp(chart, 1) == 0)
    if np.mean([_striped(part, mask) for (part, mask, _), use in zip(cells, even) if use]) > .3:
        problems.append(tr("{name}: stripes in the photo. Change the distance or the angle a little."))
    return problems
