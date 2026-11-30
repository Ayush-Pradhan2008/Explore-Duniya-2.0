"""Generate the PWA icons for Explore Duniya (run once)."""

import os

from PIL import Image, ImageDraw

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "icons")
os.makedirs(BASE, exist_ok=True)

ACCENT = (79, 70, 229)      # indigo
INK = (255, 255, 255)


def rounded_mask(size, radius):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return m


def draw_mark(img, scale=1.0, offset=(0, 0)):
    """A quiet compass: ring + needle, nothing decorative."""
    d = ImageDraw.Draw(img)
    s = img.size[0]
    cx, cy = s / 2 + offset[0], s / 2 + offset[1]
    r = s * 0.215 * scale
    w = max(2, int(s * 0.035 * scale))

    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=w)

    # needle: a slim diamond pointing up-right
    L = r * 0.72
    pts = [
        (cx + L * 0.62, cy - L * 0.62),
        (cx + L * 0.17, cy + L * 0.17),
        (cx - L * 0.62, cy + L * 0.62),
        (cx - L * 0.17, cy - L * 0.17),
    ]
    d.polygon(pts, fill=INK)
    d.ellipse([cx - w * 0.7, cy - w * 0.7, cx + w * 0.7, cy + w * 0.7], fill=ACCENT)


def make(size, path, maskable=False, radius_frac=0.22):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    radius = int(size * radius_frac)
    shape = Image.new("RGBA", (size, size), ACCENT + (255,))

    if maskable:
        # flat background across the whole canvas, mark inside the 80% safe zone
        img.paste(shape, (0, 0))
        draw_mark(img, scale=0.62)
    else:
        bg = Image.new("RGBA", (size, size), ACCENT + (255,))
        mask = rounded_mask(size, radius)
        img.paste(bg, (0, 0), mask)
        draw_mark(img, scale=1.0)

    img.save(path, "PNG")
    print("wrote", path, img.size)


make(192, os.path.join(BASE, "icon-192.png"))
make(512, os.path.join(BASE, "icon-512.png"))
make(512, os.path.join(BASE, "icon-maskable-512.png"), maskable=True)
make(180, os.path.join(BASE, "apple-touch-icon.png"))
