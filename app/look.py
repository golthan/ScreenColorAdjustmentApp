"""How the app looks and moves: light cards, a drifting colour wave, and presets drawn as small pictures."""
import ctypes
import math
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QFont, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QComboBox, QGraphicsDropShadowEffect, QLabel, QListView, QSizePolicy, QSlider, QStyle,
                               QStyleOptionSlider, QTabBar, QWidget)

from apply import IDENTITY, color_matrix, make_ramp, mul, temperature_gains
import lang
from lang import APP, AUTHOR, tr
from profiles import LIMITS

ICON = str(Path(__file__).with_name("icon.ico"))
ROOM, PANEL, CONTROL = "#eef2fb", "#ffffff", "#eaeefa"
TEXT, QUIET, FADED = "#1f2440", "#5a6180", "#9aa0b8"
ACCENT, ACCENT_DARK = "#5a4be0", "#4637c4"

SHEET = f"""
QWidget {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 10pt; }}
QLabel#heading {{ font-size: 12pt; font-weight: 600; }}
QLabel#quiet, QLabel#reason {{ color: {QUIET}; }}
QFrame#panel {{ background: {PANEL}; border-radius: 14px; }}
QPushButton {{ background: {CONTROL}; color: {TEXT}; border: 2px solid transparent; border-radius: 9px;
               padding: 6px 13px; }}
QPushButton:hover {{ background: #dbe1f8; }}
QPushButton:pressed {{ background: #c9d1f3; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ background: #f0f2f9; color: {FADED}; }}
QPushButton#primary {{ background: {ACCENT}; color: #ffffff; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_DARK}; }}
QPushButton#primary:focus {{ border-color: {TEXT}; }}
QLabel#drop {{ background: {ROOM}; color: {QUIET}; border: 2px dashed #b9c1e6; border-radius: 12px; padding: 12px; }}
QPushButton:checked {{ background: #dcd8ff; color: {ACCENT_DARK}; font-weight: 600; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ padding: 10px; margin: 3px; border-radius: 10px; background: {CONTROL}; color: {TEXT}; }}
QListWidget::item:hover {{ background: #dbe1f8; }}
QListWidget::item:selected {{ background: #dcd8ff; border: 2px solid {ACCENT}; }}
QComboBox {{ background: {CONTROL}; border: 2px solid transparent; border-radius: 9px; padding: 6px 8px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: none; }}
QComboBox QAbstractItemView {{ background: #ffffff; border: 1px solid #c9cff0; outline: none; padding: 3px; }}
QComboBox QAbstractItemView::item {{ color: {TEXT}; min-height: 30px; padding: 0 8px; border-radius: 6px; }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{
    background: #dcd8ff; color: {TEXT}; }}
QComboBox:hover {{ background: #dbe1f8; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox:disabled {{ background: #f0f2f9; color: {FADED}; }}
"""


def motion_allowed():
    """The Windows switch "Animation effects"."""
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
    return bool(on.value)


def dress(app):
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    p = QPalette()
    for role, colour in ((QPalette.Window, ROOM), (QPalette.Base, "#ffffff"), (QPalette.AlternateBase, CONTROL),
                         (QPalette.Button, CONTROL), (QPalette.ToolTipBase, TEXT),
                         (QPalette.WindowText, TEXT), (QPalette.Text, TEXT), (QPalette.ButtonText, TEXT),
                         (QPalette.ToolTipText, "#ffffff"), (QPalette.PlaceholderText, QUIET),
                         (QPalette.Highlight, ACCENT), (QPalette.HighlightedText, "#ffffff"),
                         (QPalette.Accent, ACCENT)):
        p.setColor(role, QColor(colour))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(FADED))
    app.setPalette(p)
    family = lang.FONTS.get(lang.current)
    app.setStyleSheet(SHEET.replace('font-family: "Segoe UI Variable Text"', f'font-family: "{family}"') if family else SHEET)


def slide_to(pages, index):
    """Show a page and let it slide in from the side its tab is on."""
    side = 1 if index > pages.currentIndex() else -1
    pages.setCurrentIndex(index)
    if motion_allowed():
        a = QPropertyAnimation(pages.currentWidget(), b"pos", pages, duration=260)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.setStartValue(QPoint(60 * side, 0))
        a.setEndValue(QPoint(0, 0))
        a.start(QPropertyAnimation.DeleteWhenStopped)


def lift(widget):
    """A soft shadow under a card."""
    shadow = QGraphicsDropShadowEffect(widget, blurRadius=26, xOffset=0, yOffset=5)
    shadow.setColor(QColor(60, 60, 130, 38))
    widget.setGraphicsEffect(shadow)


class Glide(QVariantAnimation):
    """A number that moves to its new value; every step repaints the widget."""

    def __init__(self, widget, value=0.0, ms=220):
        super().__init__(widget)
        self.now, self.goal = float(value), float(value)
        self.setDuration(ms if motion_allowed() else 0)
        self.setEasingCurve(QEasingCurve.OutCubic)
        self.valueChanged.connect(lambda v: self._step(widget, v))

    def _step(self, widget, value):
        self.now = value
        widget.update()

    def to(self, value, jump=False):
        value = float(value)
        if value == self.goal and not jump:
            return
        self.stop()
        self.goal = value
        if jump or not self.duration():
            self._step(self.parent(), value)
        else:
            self.setStartValue(self.now)
            self.setEndValue(value)
            self.start()


def _seen(rgb, s):
    """Roughly how a colour looks under some settings. Only for the small preset pictures."""
    linear = [[(v / 255) ** 2.2] for v in rgb]
    mixed = [min(max(r[0], 0), 1) ** (1 / 2.2) for r in mul(color_matrix(s["saturation"], s["hue"]), linear)]
    ramp = make_ramp(s, IDENTITY)
    light = ((100 if s["brightness"] is None else s["brightness"]) / 100) ** (1 / 2.2)
    return QColor(*(round(ramp[c * 256 + round(v * 255)] / 257 * light) for c, v in enumerate(mixed)))


def scene(settings, size):
    """A kitten peeking over a flowery hill, in the colours the preset would give it."""
    def c(*rgb):
        return _seen(rgb, settings)

    def dot(colour, x, y, rx, ry=None):
        p.setPen(Qt.NoPen)
        p.setBrush(colour)
        p.drawEllipse(QPointF(x, y), rx, ry or rx)

    def line(colour, width, *curves):
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for x, y, cx, cy, x2, y2 in curves:
            path = QPainterPath(QPointF(x, y))
            path.quadTo(cx, cy, x2, y2)
            p.drawPath(path)

    def ear(side, colour, *points):
        path = QPainterPath(QPointF(side * points[0][0], points[0][1]))
        for (cx, cy), (x, y) in zip(points[1::2], points[2::2]):
            path.quadTo(side * cx, cy, side * x, y)
        p.setPen(Qt.NoPen)
        p.fillPath(path, colour)

    pix = QPixmap(size * 2)
    pix.setDevicePixelRatio(2)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    # Drawn 100 high with 0 in the middle. Cards crop the sides and cover the lowest quarter with the name.
    p.translate(size.width() / 2, 0)
    p.scale(size.height() / 100, size.height() / 100)
    half = 50 * size.width() / size.height()
    white, ink, pink, orange = c(255, 252, 246), c(72, 52, 66), c(255, 150, 170), c(250, 172, 96)

    sky = QLinearGradient(0, 0, 0, 78)
    sky.setColorAt(0, c(112, 190, 255))
    sky.setColorAt(1, c(255, 226, 238))
    p.fillRect(QRectF(-half, 0, 2 * half, 100), sky)
    dot(c(255, 236, 150), 50, 24, 14)
    dot(c(255, 208, 64), 50, 24, 11)
    line(ink, 1.3, (44.5, 23, 46, 21, 47.5, 23), (52.5, 23, 54, 21, 55.5, 23), (48, 26, 50, 29, 52, 26))
    for x, y, r in ((-58, 27, 6), (-49, 22, 9), (-39, 26, 7), (-49, 25, 8)):
        dot(white, x, y, r * 1.15, r)
    p.fillRect(QRectF(-58, 27, 19, 6), white)

    for side, colour in ((-1, orange), (1, c(150, 116, 112))):
        ear(side, colour, (23, 45), (25, 28), (21, 17), (17, 16), (5, 31))
        ear(side, pink, (19, 37), (20, 28), (18.5, 23), (16, 23), (10, 31))
    head = QPainterPath()
    head.addEllipse(QPointF(0, 48), 27, 21)
    p.fillPath(head, white)
    p.save()
    p.setClipPath(head)
    dot(orange, -19, 32, 15, 11)
    dot(c(150, 116, 112), 20, 31, 14, 10)
    p.restore()
    for side in (-1, 1):
        dot(ink, side * 11.5, 48, 3.9, 4.8)
        dot(white, side * 11.5 + 1.3, 46, 1.6)
        dot(white, side * 11.5 - 1.2, 50, .8)
        dot(pink, side * 18.5, 55, 4.2, 2.5)
    dot(pink, 0, 52, 1.9, 1.3)
    line(ink, 1.4, (-5, 54.5, -2.5, 58.5, 0, 54.5), (0, 54.5, 2.5, 58.5, 5, 54.5))
    heart = QPainterPath(QPointF(26, 21))
    heart.cubicTo(17, 14, 21, 8, 26, 12.5)
    heart.cubicTo(31, 8, 35, 14, 26, 21)
    p.fillPath(heart, c(240, 74, 98))

    for colour, base, bend in ((c(140, 212, 134), 66, 5), (c(86, 180, 110), 80, -5)):
        hill = QPainterPath(QPointF(-half, 100))
        hill.lineTo(-half, base + bend)
        hill.quadTo(0, base - bend, half, base + bend)
        hill.lineTo(half, 100)
        p.fillPath(hill, colour)
    for side in (-1, 1):
        dot(white, side * 13, 67, 6.2, 5)
        line(c(214, 190, 190), 1, *((side * 13 + x, 67.5, side * 13 + x, 69, side * 13 + x, 70.5) for x in (-2, 2)))
    for x, y, colour in ((-55, 70, pink), (-36, 72, c(255, 226, 90)), (36, 72, c(190, 140, 240)), (55, 70, pink),
                         (-20, 90, white), (24, 92, pink), (-52, 90, c(190, 140, 240)), (54, 91, c(255, 226, 90))):
        for turn in range(5):
            dot(colour, x + 2.7 * math.sin(turn * 1.2566), y - 2.7 * math.cos(turn * 1.2566), 2)
        dot(c(250, 172, 60) if colour != c(255, 226, 90) else white, x, y, 1.6)
    p.end()
    return pix


class PresetCard(QAbstractButton):
    """A preset as a picture. Hovering zooms it, pressing sends out a ripple, the one in use is outlined."""

    def __init__(self, name, settings):
        super().__init__()
        self.setText(name)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(136, 82)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.picture = scene(settings, QSize(200, 100))
        self.near, self.chosen, self.ripple = Glide(self), Glide(self), Glide(self, 1, 520)
        self.at = QPointF()
        self.toggled.connect(lambda on: self.chosen.to(on))

    def sizeHint(self):
        return QSize(150, 88)

    def enterEvent(self, event):
        self.near.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.near.to(0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self.at = event.position()
        self.ripple.to(0, jump=True)
        self.ripple.to(1)
        super().mousePressEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.isEnabled():
            p.setOpacity(.45)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        clip = QPainterPath()
        clip.addRoundedRect(r, 11, 11)
        p.save()
        p.setClipPath(clip)
        scale = max(r.width() / 200, r.height() / 100) * (1 + .1 * self.near.now)
        w, h = 200 * scale, 100 * scale
        p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h), self.picture,
                     QRectF(self.picture.rect()))
        label = QRectF(r.left(), r.bottom() - 25, r.width(), 25)
        p.fillRect(label, QColor(255, 255, 255, 232))
        if self.ripple.now < 1:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, round(150 * (1 - self.ripple.now))))
            p.drawEllipse(self.at, r.width() * self.ripple.now, r.width() * self.ripple.now)
        font = QFont(self.font())
        font.setWeight(QFont.DemiBold if self.isChecked() else QFont.Medium)
        p.setFont(font)
        p.setPen(QColor(ACCENT_DARK if self.isChecked() else TEXT))
        p.drawText(label, Qt.AlignCenter, self.text())
        p.restore()
        p.setBrush(Qt.NoBrush)
        if self.chosen.now:
            line = QColor(ACCENT)
            line.setAlphaF(self.chosen.now)
            p.setPen(QPen(line, 3))
            p.drawRoundedRect(r, 11, 11)
        if self.hasFocus():
            p.setPen(QPen(QColor(TEXT), 1.5, Qt.DotLine))
            p.drawRoundedRect(r.adjusted(3.5, 3.5, -3.5, -3.5), 8, 8)


class Banner(QWidget):
    """The top of the window: a sky of slowly drifting colour with the app's name and its maker."""
    LIGHTS = (("#ff7ab6", .10, .9, .31), ("#ffb347", .42, 1.1, .23), ("#35c9f0", .70, .8, .27), ("#8f6bff", .95, 1., .19))

    def __init__(self):
        super().__init__()
        self.setFixedHeight(86)
        self.icon = QIcon(ICON)
        self.time = 0.0
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self._move)

    def _move(self):
        if self.window().isActiveWindow():  # stand still while the user works elsewhere
            self.time += .033
            self.update()

    def showEvent(self, event):
        if motion_allowed():
            self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#6a5cf0"))
        for colour, x, size, speed in self.LIGHTS:
            centre = QPointF(w * (x + .13 * math.sin(self.time * speed * 2 + x * 9)),
                             h * (.5 + .5 * math.cos(self.time * speed * 3 + x * 5)))
            glow = QRadialGradient(centre, w * .3 * size)
            edge = QColor(colour)
            edge.setAlpha(0)
            glow.setColorAt(0, QColor(colour))
            glow.setColorAt(1, edge)
            p.fillRect(self.rect(), glow)
        for n, alpha in enumerate((60, 90)):
            wave = QPainterPath(QPointF(0, h))
            for i in range(61):
                wave.lineTo(w * i / 60, h * (.8 + n * .08) + 6 * math.sin(i / 60 * 9 + self.time * (1.1 + n * .5) + n * 2))
            wave.lineTo(w, h)
            p.fillPath(wave, QColor(255, 255, 255, alpha))
        # A steady veil keeps the white words readable over any colour that drifts by.
        veil = QLinearGradient(0, 0, w, 0)
        for at, alpha in ((0, 150), (.45, 40), (.7, 40), (1, 150)):
            veil.setColorAt(at, QColor(38, 22, 110, alpha))
        p.fillRect(self.rect(), veil)
        self.icon.paint(p, 22, 11, 56, 56)
        p.setPen(QColor("#ffffff"))
        font = QFont("Segoe UI Variable Display", 19)
        font.setWeight(QFont.Bold)
        p.setFont(font)
        p.drawText(QRectF(90, 10, w * .6, 38), Qt.AlignLeft | Qt.AlignVCenter, APP)
        font = QFont(self.font())
        font.setPointSize(10)
        p.setFont(font)
        p.drawText(QRectF(90, 45, w * .6, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   tr("Pick a preset, or drag until it feels right"))
        p.drawText(QRectF(w - 224, 14, 200, 20), Qt.AlignRight | Qt.AlignVCenter, tr("Made by"))
        font = QFont("Segoe Script", 17)
        font.setWeight(QFont.Bold)
        p.setFont(font)
        p.drawText(QRectF(w - 284, 32, 260, 36), Qt.AlignRight | Qt.AlignVCenter, AUTHOR)


class Chart(QWidget):
    """A color chart that fills one display, pixel for pixel. A click or Esc closes it."""
    closed = Signal()

    def __init__(self, screen, rgb):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        h, w, _ = rgb.shape
        self.picture = QPixmap.fromImage(QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888))
        self.setWindowTitle(APP)
        self.setCursor(Qt.BlankCursor)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def paintEvent(self, _event):
        QPainter(self).drawPixmap(self.rect(), self.picture)

    def mousePressEvent(self, _event):
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


class DropArea(QLabel):
    """Takes a dropped photo, then shows it with the displays outlined."""
    dropped = Signal(object)

    def __init__(self, text):
        super().__init__(text)
        self.setObjectName("drop")
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setAcceptDrops(True)
        self.setMinimumSize(200, 200)
        self.photo = None

    def show_photo(self, rgb, outlines):
        h, w, _ = rgb.shape
        full = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)
        self.photo = QPixmap.fromImage(full.scaled(1400, 1400, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        p, scale = QPainter(self.photo), self.photo.width() / w
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#38d39f"), 8))
        for outline in outlines:
            p.drawPolygon([QPointF(x * scale, y * scale) for x, y in outline.tolist()])
        p.end()
        self.update()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasImage():
            event.acceptProposedAction()

    def dropEvent(self, event):
        event.acceptProposedAction()
        self.dropped.emit(event.mimeData())

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.photo:
            room = self.rect().adjusted(6, 6, -6, -6)
            size = self.photo.size().scaled(room.size(), Qt.KeepAspectRatio)
            p = QPainter(self)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.fillRect(room, QColor(PANEL))
            p.drawPixmap(QRect(room.center() - QPoint(size.width() // 2, size.height() // 2), size), self.photo)


class Tabs(QTabBar):
    """Tabs with a line that glides to the one in use."""

    def __init__(self):
        super().__init__()
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.left, self.wide = Glide(self, 0, 280), Glide(self, 0, 280)
        self.currentChanged.connect(lambda _i: self._aim())

    def _aim(self, jump=False):
        r = self.tabRect(self.currentIndex())
        self.left.to(r.left() + 20, jump)
        self.wide.to(r.width() - 40, jump)

    def showEvent(self, event):
        super().showEvent(event)
        self._aim(jump=True)

    def tabSizeHint(self, index):
        return QSize(self.fontMetrics().horizontalAdvance(self.tabText(index)) + 56, 46)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i in range(self.count()):
            r, here = self.tabRect(i), i == self.currentIndex()
            font = QFont(self.font())
            font.setPointSizeF(11)
            font.setWeight(QFont.DemiBold if here else QFont.Normal)
            p.setFont(font)
            p.setPen(QColor(ACCENT_DARK if here else QUIET))
            p.drawText(r, Qt.AlignCenter, self.tabText(i))
            if here and self.hasFocus():
                p.setPen(QPen(QColor(ACCENT), 1.5, Qt.DotLine))
                p.drawRoundedRect(QRectF(r).adjusted(8, 8, -8, -8), 8, 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(self.left.now, self.height() - 5, self.wide.now, 4), 2, 2)


class Countdown(QWidget):
    """A ring that empties while a colour is on trial."""

    def __init__(self, seconds):
        super().__init__()
        self.total, self.left = seconds, Glide(self, 0, 950)
        self.left.setEasingCurve(QEasingCurve.Linear)
        self.setFixedSize(38, 38)

    def show_left(self, seconds):
        self.left.to(seconds, jump=seconds > self.left.goal)
        self.setAccessibleName(tr("Goes back in {seconds} seconds").format(seconds=seconds))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ring = QRectF(4, 4, 30, 30)
        p.setPen(QPen(QColor("#d5daf0"), 4))
        p.drawEllipse(ring)
        p.setPen(QPen(QColor("#d6336c" if self.left.goal <= 5 else ACCENT), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ring, 90 * 16, round(360 * 16 * self.left.now / self.total))
        p.setPen(QColor(TEXT))
        p.drawText(self.rect(), Qt.AlignCenter, str(round(self.left.goal)))


def _track(name):
    """What moving the slider does, as colours from its low end to its high end."""
    lo, hi, _ = LIMITS[name]
    if name == "temperature":
        return [QColor.fromRgbF(*temperature_gains(lo + (hi - lo) * i / 8)) for i in range(9)]
    if name == "hue":
        return [_seen((190, 70, 70), {**_PLAIN, "hue": lo + (hi - lo) * i / 8}) for i in range(9)]
    return [QColor(c) for c in {"brightness": ("#101010", "#ffffff"), "red": ("#700000", "#ff3b3b"),
                                "green": ("#005200", "#35d04a"), "blue": ("#00006e", "#4a6bff"),
                                "saturation": ("#8c8c8c", "#e0304e")}.get(name, ("#707070", "#707070"))]


_PLAIN = {k: v[2] for k, v in LIMITS.items()}


class Picker(QComboBox):
    """A combo box that draws its own arrow; the style sheet removes the standard one."""

    def __init__(self):
        super().__init__()
        self.setView(QListView())  # the default list ignores item colours from the style sheet

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(TEXT if self.isEnabled() else FADED), 1.5))
        x, y = self.width() - 16, self.height() / 2
        p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class Slider(QSlider):
    """A slider whose track shows its effect. The handle glides to new values and swells under the mouse."""

    def __init__(self, name, scale):
        super().__init__(Qt.Horizontal)
        self.colours = _track(name)
        lo, hi, neutral = LIMITS[name]
        self.neutral = round(neutral * scale) if neutral is not None and lo < neutral < hi else None
        self.setMinimumHeight(28)
        self.setCursor(Qt.PointingHandCursor)
        self.place, self.near = Glide(self, 0, 320), Glide(self)

    def show_value(self, value):
        """Called whenever the value was set, by hand or not. A drag must stay under the mouse."""
        self.place.to(value, jump=self.isSliderDown())

    def enterEvent(self, event):
        self.near.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.near.to(0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        # Fusion's own handle size, so clicks land where the handle is drawn.
        half = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self).width() / 2
        mid, span = self.height() / 2, self.width() - 2 * half

        def x_of(value):
            return half + span * (value - self.minimum()) / max(1, self.maximum() - self.minimum())

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(.35)
        fill = QLinearGradient(half, 0, self.width() - half, 0)
        for i, c in enumerate(self.colours):
            fill.setColorAt(i / (len(self.colours) - 1), c)
        p.setPen(QPen(QColor(40, 45, 90, 45), 1))
        p.setBrush(fill)
        p.drawRoundedRect(QRectF(half, mid - 4, span, 8), 4, 4)
        if self.neutral is not None:
            p.fillRect(QRectF(x_of(self.neutral) - .75, mid + 7, 1.5, 5), QColor(QUIET))
        centre = QPointF(x_of(self.place.now), mid)
        p.setPen(Qt.NoPen)
        halo = QColor(ACCENT)
        halo.setAlpha(round(55 * max(self.near.now, float(self.hasFocus()))))
        p.setBrush(halo)
        p.drawEllipse(centre, 13, 13)
        size = 7 + 1.5 * self.near.now
        p.setPen(QPen(QColor(ACCENT), 3))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(centre, size, size)


class TestStrip(QWidget):
    """A calibration target. The screen itself is being corrected, so these are plain, untouched values."""
    # ColorChecker patches: dark skin, light skin, sky, leaf, orange, blue, green, red, yellow, magenta, cyan
    PATCHES = ((115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67), (214, 126, 44), (56, 61, 150),
               (70, 148, 73), (175, 54, 60), (231, 199, 31), (187, 86, 149), (8, 133, 161))
    SHADOWS, LIGHTS = (6, 12, 18, 26, 36), (249, 243, 237, 229, 219)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Color test strip"))
        self.setAccessibleDescription(tr("Greys, sample colors, near-black and near-white patches to"
                                         " judge by eye while adjusting"))

    def paintEvent(self, _event):
        p = QPainter(self)
        w, h, top = self.width(), self.height(), 30

        def row(x, y, width, height, colours):
            # Whole-pixel edges: a seam between patches would look like a fault of the screen.
            edges = [round(x + width * i / len(colours)) for i in range(len(colours) + 1)]
            for a, b, c in zip(edges, edges[1:], colours):
                p.fillRect(a, y, b - a, height, QColor(*c))

        row(0, 0, w, top, [(v, v, v) for v in (round(255 * i / 16) for i in range(17))])
        side = round(w * .25)
        p.fillRect(0, top, side, h - top, QColor(0, 0, 0))
        p.fillRect(w - side, top, side, h - top, QColor(255, 255, 255))
        row(side, top, w - 2 * side, h - top, self.PATCHES)
        row(16, top + 10, side - 32, 26, [(v, v, v) for v in self.SHADOWS])
        row(w - side + 16, top + 10, side - 32, 26, [(v, v, v) for v in self.LIGHTS])
        for x, colour, text in ((0, "#a0a0a0", tr("Dark: see all 5")), (w - side, "#505050", tr("Light: see all 5"))):
            p.setPen(QColor(colour))
            p.drawText(QRectF(x + 16, top + 36, side - 16, 24), Qt.AlignLeft | Qt.AlignVCenter, text)
