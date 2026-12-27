"""Simulated phone photos of displays that show the charts."""
import cv2
import numpy as np

import photo

SIZES = [(1920, 1080), (1920, 1080)]
PLACES = [[(330, 900), (1880, 960), (1870, 1830), (340, 1880)], [(2110, 950), (3680, 860), (3670, 1870), (2120, 1820)]]


def shoot(sizes=SIZES, places=PLACES, tints=((1, 1, 1), (.8, .95, 1)), exposure=.75, blur=1., noise=3., haze=0.,
          glare=0., fade=1., stripes=0., show=None, tone=1., turn=0, shape=(3000, 4000), quality=92, scale=.55, seed=1):
    """tints: how strongly each display shows R, G and B. fade: how bright the top
    of the last display looks. scale: of the 12-megapixel photo that the numbers describe.
    show: per display, how it turns the picture into light. tone: contrast that the phone adds."""
    shape, blur, places = tuple(int(v * scale) for v in shape), blur * scale, np.multiply(places, scale)
    rng = np.random.default_rng(seed)
    light = np.full((*shape, 3), .002, np.float32)
    for n, ((w, h), place, tint) in enumerate(zip(sizes, places, tints)):
        picture = photo.draw(n, w, h, turn)
        chart = (show[n] if show else photo.linear)(picture).astype(np.float32) * np.float32(tint) + haze
        if glare:
            x, y = np.meshgrid(np.arange(w), np.arange(h))
            chart += glare * np.exp(-((x - w * .85) ** 2 + (y - h * .2) ** 2) / (.12 * w) ** 2)[..., None].astype(np.float32)
        if n == len(sizes) - 1:
            chart *= np.linspace(fade, 1, h, dtype=np.float32).clip(0)[:, None, None]
        if stripes:
            chart *= (1 + stripes * np.sin(np.arange(w) / 9))[None, :, None].astype(np.float32)
        m = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), np.float32(place))
        mask = cv2.warpPerspective(np.ones((h, w), np.float32), m, shape[::-1])
        light = np.where(mask[..., None] > .5, cv2.warpPerspective(chart, m, shape[::-1], flags=cv2.INTER_AREA), light)
    y, x = np.mgrid[-1:1:shape[0] * 1j, -1:1:shape[1] * 1j]
    light = light * (exposure * (1 - .12 * (x * x + y * y)))[..., None].astype(np.float32)
    light = light ** np.float32(tone)
    light = cv2.GaussianBlur(light, (0, 0), blur)
    v = np.where(light <= .0031308, light * 12.92, 1.055 * np.maximum(light, 1e-9) ** (1 / 2.4) - .055) * 255
    v = np.clip(v + rng.normal(0, noise, v.shape), 0, 255).astype(np.uint8)
    return cv2.imdecode(cv2.imencode(".jpg", v, [cv2.IMWRITE_JPEG_QUALITY, quality])[1], cv2.IMREAD_COLOR)
