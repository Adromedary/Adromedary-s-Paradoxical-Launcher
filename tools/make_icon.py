"""
Draws the app icon (assets/icon.ico and assets/icon.png): a shaded app tile with a stack of mod layers
(the load order) and a play button rising from it (the launcher).

    python tools/make_icon.py

Needs Pillow. Everything is drawn at 1024 px and scaled down; the small sizes (16-32 px) use a simpler
drawing (fewer, thicker shapes) so they stay readable in the taskbar and title bars.
"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024
SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def gradient(size, c1, c2, angle=90):
    """A linear gradient from c1 to c2; angle 90 = top to bottom, 0 = left to right."""
    w, h = size
    g = Image.new("RGBA", (w, h))
    px = g.load()
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    c1, c2 = rgb(c1) + (255,), rgb(c2) + (255,)
    for y in range(h):
        for x in range(w):
            t = ((x * dx + y * dy) - lo) / (hi - lo)
            px[x, y] = lerp(c1, c2, t)
    return g


def fast_gradient(size, c1, c2, angle=90):
    """gradient() computed on a small image and smoothly enlarged (the full-size loop is slow)."""
    w, h = size
    small = gradient((max(2, w // 16), max(2, h // 16)), c1, c2, angle)
    return small.resize((w, h), Image.BICUBIC)


def mask_poly(points, size=(S, S)):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return m


def rounded_mask(box, r, size=(S, S)):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, r, fill=255)
    return m


def paint(base, fill, mask):
    """Composite a fill (colour or image) through a mask."""
    if not isinstance(fill, Image.Image):
        fill = Image.new("RGBA", base.size, rgb(fill) + (255,) if isinstance(fill, str) else fill)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(fill, (0, 0), mask)
    return Image.alpha_composite(base, layer)


def glow(base, mask, color, radius, strength=1.0):
    m = mask.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        m = m.point(lambda v: min(255, int(v * strength)))
    return paint(base, color, m)


def slab(cx, cy, a, t):
    """The three faces of an isometric slab: top, left side, right side."""
    b = a * 0.52
    top = [(cx, cy - b), (cx + a, cy), (cx, cy + b), (cx - a, cy)]
    left = [(cx - a, cy), (cx, cy + b), (cx, cy + b + t), (cx - a, cy + t)]
    right = [(cx, cy + b), (cx + a, cy), (cx + a, cy + t), (cx, cy + b + t)]
    return top, left, right


# the three mod layers, bottom to top: (top face light, top face dark, side light, side dark)
LAYERS = [("#2ee6c9", "#0f9e8f", "#0c7f73", "#064c46"),
          ("#a78bfa", "#6d3fe0", "#5530b8", "#2e1a6e"),
          ("#ff7ad9", "#e0309f", "#b3207d", "#6a0f49")]


def tile(img, simple=False):
    """The rounded tile: deep space blue-violet, a soft light top-left, a glossy rim, a drop shadow."""
    m = int(S * 0.055)
    r = int(S * 0.225)
    box = (m, m + int(S * 0.012), S - m, S - m)
    sh = rounded_mask((box[0], box[1] + int(S * 0.02), box[2], box[3] + int(S * 0.02)), r)
    img = paint(img, (5, 3, 18, 150), sh.filter(ImageFilter.GaussianBlur(S * 0.022)))
    tm = rounded_mask(box, r)
    img = paint(img, fast_gradient((S, S), "#2a1f6b", "#0a0d2b", 70), tm)
    if not simple:
        # a soft nebula glow behind the stack, and a few stars
        neb = Image.new("L", (S, S), 0)
        ImageDraw.Draw(neb).ellipse((S * 0.18, S * 0.30, S * 0.82, S * 0.94), fill=150)
        neb = ImageChops.multiply(neb.filter(ImageFilter.GaussianBlur(S * 0.09)), tm)
        img = paint(img, (120, 70, 255, 255), neb.point(lambda v: v // 2))
        rnd = random.Random(7)
        stars = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(stars)
        for _ in range(38):
            x, y = rnd.uniform(box[0] + r * 0.4, box[2] - r * 0.4), rnd.uniform(box[1] + r * 0.35, S * 0.52)
            s = rnd.choice((2.5, 3.5, 5))
            d.ellipse((x - s, y - s, x + s, y + s), fill=rnd.randint(90, 220))
        img = paint(img, (220, 235, 255, 255), ImageChops.multiply(stars, tm))
    # the top-left light: a gloss over the upper part of the tile
    gl = Image.new("L", (S, S), 0)
    ImageDraw.Draw(gl).ellipse((-S * 0.35, -S * 0.75, S * 1.05, S * 0.42), fill=70 if not simple else 55)
    gl = ImageChops.multiply(gl.filter(ImageFilter.GaussianBlur(S * 0.03)), tm)
    img = paint(img, (255, 255, 255, 255), gl)
    # a bright rim at the top edge, darker at the bottom
    rim = ImageChops.subtract(tm, rounded_mask((box[0] + 7, box[1] + 7, box[2] - 7, box[3] - 7), r - 7))
    rim_top = ImageChops.multiply(rim, fast_gradient((S, S), "#ffffff", "#000000", 90).convert("L"))
    img = paint(img, (190, 170, 255, 255), rim_top.point(lambda v: int(v * 0.85)))
    rim_bot = ImageChops.multiply(rim, fast_gradient((S, S), "#000000", "#ffffff", 90).convert("L"))
    img = paint(img, (0, 0, 0, 255), rim_bot.point(lambda v: int(v * 0.5)))
    return img, tm


def stack(img, simple=False):
    cx = S * 0.5
    a = S * (0.29 if not simple else 0.33)
    t = S * (0.068 if not simple else 0.09)
    step = S * (0.112 if not simple else 0.14)
    base_y = S * (0.655 if not simple else 0.66)
    layers = LAYERS if not simple else LAYERS[1:]
    for i, (lt, dk, sl, sd) in enumerate(layers):
        cy = base_y - i * step
        top, left, right = slab(cx, cy, a, t)
        # a shadow of this slab on the one below
        if i:
            shm = mask_poly([(x, y + t * 0.9) for x, y in top])
            img = paint(img, (0, 0, 0, 110), shm.filter(ImageFilter.GaussianBlur(S * 0.012)))
        img = paint(img, fast_gradient((S, S), sl, sd, 0), mask_poly(left))
        img = paint(img, fast_gradient((S, S), sd, sl, 20).point(lambda v: v), mask_poly(right))
        img = paint(img, fast_gradient((S, S), lt, dk, 60), mask_poly(top))
        # the lit front edges of the top face
        d = Image.new("L", (S, S), 0)
        dd = ImageDraw.Draw(d)
        w = max(3, int(S * (0.006 if not simple else 0.012)))
        dd.line([top[3], top[2], top[1]], fill=200, width=w, joint="curve")
        dd.line([top[3], top[0], top[1]], fill=120, width=max(2, w // 2), joint="curve")
        img = paint(img, (255, 255, 255, 255), d.filter(ImageFilter.GaussianBlur(1.2)))
    return img, base_y - (len(layers) - 1) * step


def play(img, top_y, simple=False):
    """A white play triangle rising from the top layer, with a glow and a soft shade on its lower half."""
    cx = S * 0.515
    h = S * (0.33 if not simple else 0.44)
    w = h * 0.9
    cy = top_y - S * (0.115 if not simple else 0.12)
    pts = [(cx - w * 0.42, cy - h / 2), (cx + w * 0.58, cy), (cx - w * 0.42, cy + h / 2)]
    m = mask_poly(pts)
    # round its corners a little
    m = m.filter(ImageFilter.GaussianBlur(S * 0.012)).point(lambda v: 255 if v > 128 else 0)
    m = m.filter(ImageFilter.GaussianBlur(1.0))
    if not simple:
        img = glow(img, m, (90, 220, 255, 255), S * 0.06, 1.6)
        img = glow(img, m, (255, 140, 235, 255), S * 0.022, 1.1)
    sh = m.transform(m.size, Image.AFFINE, (1, 0, -S * 0.012, 0, 1, -S * 0.02))
    img = paint(img, (8, 4, 30, 150), sh.filter(ImageFilter.GaussianBlur(S * 0.012)))
    img = paint(img, fast_gradient((S, S), "#ffffff", "#c9d6ff", 90), m)
    # a highlight along the top edge
    hl = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hl).line([pts[0], pts[1]], fill=255, width=int(S * 0.012))
    img = paint(img, (255, 255, 255, 255), ImageChops.multiply(hl.filter(ImageFilter.GaussianBlur(3)), m))
    return img


def draw(simple=False):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img, tm = tile(img, simple)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer, top_y = stack(layer, simple)
    layer = play(layer, top_y, simple)
    # keep everything inside the tile
    a = ImageChops.multiply(layer.split()[3], tm)
    layer.putalpha(a)
    return Image.alpha_composite(img, layer)


def build(out_dir):
    full, simple = draw(False), draw(True)
    images = [(simple if s <= 32 else full).resize((s, s), Image.LANCZOS) for s in SIZES]
    big = images[-1]
    big.save(os.path.join(out_dir, "icon.ico"), sizes=[(s, s) for s in SIZES], append_images=images[:-1])
    full.resize((512, 512), Image.LANCZOS).save(os.path.join(out_dir, "icon.png"))
    return full, simple


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets")
    build(out)
    print("icon.ico and icon.png written to", out)
