"""
Draws the GitHub banner (docs/banner.png, top of the README), the social preview
(docs/social-preview.png, 1280 x 640: repository Settings > Social preview) and the app's loading screen
(assets/splash.jpg: the banner with room at the bottom for the progress bar the app draws over it).

    python tools/make_banner.py [screenshot.png]

The screenshot shown on the right defaults to docs/screenshots/neon.png. Needs Pillow; uses Inter if it
is installed, else DejaVu Sans / Segoe UI.
"""
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_icon  # noqa: E402

FONTS = {
    "black": ["/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf", "Inter-ExtraBold.otf", "segoeuib.ttf",
              "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "bold": ["/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf", "Inter-SemiBold.otf", "seguisb.ttf",
             "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "regular": ["/usr/share/fonts/opentype/inter/InterDisplay-Regular.otf", "Inter-Regular.otf", "segoeui.ttf",
                "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
}


def font(kind, size):
    for f in FONTS[kind]:
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            pass
    return ImageFont.load_default()


def backdrop(w, h, seed=3):
    """Deep night violet, soft coloured nebulae, stars and a faint neon horizon grid."""
    img = make_icon.fast_gradient((w, h), "#1a1042", "#04050d", 20)
    rnd = random.Random(seed)
    for (cx, cy, r, col, a) in ((0.18, 0.35, 0.42, (120, 60, 255), 120), (0.78, 0.2, 0.38, (255, 47, 180), 70),
                                (0.62, 0.95, 0.45, (25, 227, 255), 70)):
        m = Image.new("L", (w, h), 0)
        R = r * w
        ImageDraw.Draw(m).ellipse((cx * w - R, cy * h - R * 0.6, cx * w + R, cy * h + R * 0.6), fill=a)
        img = make_icon.paint(img, col + (255,), m.filter(ImageFilter.GaussianBlur(R * 0.45)))
    stars = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(stars)
    for _ in range(int(w * h / 9000)):
        x, y, s = rnd.uniform(0, w), rnd.uniform(0, h * 0.75), rnd.choice((0.8, 1.1, 1.6))
        d.ellipse((x - s, y - s, x + s, y + s), fill=rnd.randint(60, 200))
    img = make_icon.paint(img, (220, 230, 255, 255), stars)
    # a perspective grid fading into the horizon
    grid = Image.new("L", (w, h), 0)
    g = ImageDraw.Draw(grid)
    hz = h * 0.72
    for i in range(-30, 31):
        g.line([(w / 2 + i * w * 0.012, hz), (w / 2 + i * w * 0.11, h)], fill=70, width=1)
    for k in range(1, 12):
        y = hz + (h - hz) * (k / 11) ** 2.2
        g.line([(0, y), (w, y)], fill=int(40 + 50 * k / 11), width=1)
    fade = make_icon.fast_gradient((w, h), "#000000", "#ffffff", 90).convert("L")
    grid = ImageChops.multiply(grid, fade)
    img = make_icon.paint(img, (255, 47, 180, 255), grid.point(lambda v: v // 2))
    return img


def tilted(shot, width, glow=True):
    """The screenshot with rounded corners, a slight perspective tilt and a cyan glow."""
    s = shot.convert("RGBA")
    k = width / s.width
    s = s.resize((width, int(s.height * k)), Image.LANCZOS)
    w, h = s.size
    r = max(10, w // 60)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    s.putalpha(m)
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=(120, 240, 255, 200), width=2)
    s = Image.alpha_composite(s, edge)
    # perspective: the left edge a little shorter (turned away to the left)
    pad = int(h * 0.08)
    out_w, out_h = w, h
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    dst = [(0, pad), (w, 0), (w, h), (0, h - pad)]
    coeffs = _persp(dst, src)
    s = s.transform((out_w, out_h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    if not glow:
        return s
    big = Image.new("RGBA", (out_w + 160, out_h + 160), (0, 0, 0, 0))
    a = s.split()[3].filter(ImageFilter.GaussianBlur(28))
    halo = Image.new("RGBA", s.size, (25, 227, 255, 255))
    halo.putalpha(a.point(lambda v: int(v * 0.55)))
    big.alpha_composite(halo, (80, 80))
    big.alpha_composite(s, (80, 80))
    return big


def _persp(pa, pb):
    import numpy as np
    m = []
    for p1, p2 in zip(pa, pb):
        m.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
        m.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
    A = np.array(m, dtype=float)
    B = np.array(pb, dtype=float).reshape(8)
    return list(np.linalg.solve(A, B))


def text_block(img, x, y, scale, games=True, right=None):
    d = ImageDraw.Draw(img)
    f1, f2, f3 = font("bold", int(30 * scale)), font("black", int(60 * scale)), font("regular", int(27 * scale))
    d.text((x, y), "ADROMEDARY'S", font=f1, fill=(140, 240, 255))
    y += int(40 * scale)
    # the title with a soft magenta glow behind it
    glow = Image.new("L", img.size, 0)
    ImageDraw.Draw(glow).text((x, y), "Paradoxical Launcher", font=f2, fill=255)
    img = make_icon.paint(img, (255, 47, 180, 255), glow.filter(ImageFilter.GaussianBlur(14 * scale)).point(
        lambda v: int(v * 0.7)))
    d = ImageDraw.Draw(img)
    d.text((x, y), "Paradoxical Launcher", font=f2, fill=(255, 255, 255))
    y += int(84 * scale)
    d.text((x, y), "Find, download, sort and play Steam Workshop mods.", font=f3, fill=(214, 220, 245))
    y += int(38 * scale)
    d.text((x, y), "Conflicts explained, load order sorted, crashes traced.", font=f3, fill=(160, 166, 205))
    if games:
        img = chips(img, x, y + int(58 * scale), right or img.width - 20, scale)
    return img


def banner(shot_path, out, w=1600, h=520):
    img = backdrop(w, h)
    icon = make_icon.draw(False).resize((300, 300), Image.LANCZOS)
    img = icon_glow(img, icon, (60, (h - 300) // 2), 26)
    img.alpha_composite(icon, (60, (h - 300) // 2))
    if shot_path and os.path.isfile(shot_path):
        t = tilted(Image.open(shot_path), 760)
        img.alpha_composite(t, (1100 - 80, (h - t.height) // 2 + 10))
        # fade the screenshot's left part into the night, so the text stays readable
        fade = Image.new("L", (w, h), 0)
        fd = ImageDraw.Draw(fade)
        for x in range(w):
            v = 255 if x < 1040 else max(0, int(255 * (1 - (x - 1040) / 120)))
            fd.line([(x, 0), (x, h)], fill=v)
        base = backdrop(w, h)
        img = Image.composite(_text_side(base, img, w, h), img, fade)
    img = text_block(img, 410, 100, 1.0, right=1080)
    img.convert("RGB").save(out, optimize=True)


def _text_side(base, img, w, h):
    """Under the text: the backdrop with the icon, without the screenshot."""
    b = base.copy()
    icon = make_icon.draw(False).resize((300, 300), Image.LANCZOS)
    b = icon_glow(b, icon, (60, (h - 300) // 2), 26)
    b.alpha_composite(icon, (60, (h - 300) // 2))
    return b


def _place(mask, size, xy):
    m = Image.new("L", size, 0)
    m.paste(mask, xy)
    return m


def icon_glow(img, icon, xy, radius, strength=0.8):
    """A soft violet light around the icon (blurred on the whole canvas, so it has no edges)."""
    m = _place(icon.split()[3], img.size, xy).filter(ImageFilter.GaussianBlur(radius))
    return make_icon.paint(img, (120, 70, 255, 255), m.point(lambda v: int(v * strength)))


def chips(img, x, y, right, scale=1.0):
    d = ImageDraw.Draw(img)
    f4 = font("bold", int(19 * scale))
    cx = x
    for name, col in GAMES:
        tw = d.textlength(name, font=f4)
        pw, ph = int(tw + 26 * scale), int(34 * scale)
        if cx + pw > right:
            cx = x
            y += ph + int(10 * scale)
        d.rounded_rectangle((cx, y, cx + pw, y + ph), ph // 2, fill=tuple(int(c * 0.16) for c in col),
                            outline=col, width=max(1, int(1.5 * scale)))
        d.text((cx + 13 * scale, y + (ph - f4.size) / 2 - 2 * scale), name, font=f4, fill=col)
        cx += pw + int(10 * scale)
    return img


GAMES = (("Crusader Kings III", (255, 178, 46)), ("Europa Universalis", (25, 227, 255)),
         ("Stellaris", (192, 140, 255)), ("Hearts of Iron IV", (45, 255, 155)), ("Imperator", (255, 61, 129)),
         ("Project Zomboid", (46, 242, 214)), ("+ any Workshop game", (234, 242, 255)))


def splash(shot_path, out, w=1600, h=640):
    """The loading screen: the banner on top, a dark band at the bottom (the app draws its progress bar,
    what it's doing and the percentage there). JPEG: small and quick to open."""
    top = 520
    img = backdrop(w, h)
    icon = make_icon.draw(False).resize((300, 300), Image.LANCZOS)
    xy = (60, (top - 300) // 2 + 10)
    img = icon_glow(img, icon, xy, 26)
    img.alpha_composite(icon, xy)
    if shot_path and os.path.isfile(shot_path):
        t = tilted(Image.open(shot_path), 760)
        img.alpha_composite(t, (1100 - 80, (top - t.height) // 2 + 20))
        fade = Image.new("L", (w, h), 0)
        fd = ImageDraw.Draw(fade)
        for x in range(w):
            v = 255 if x < 1040 else max(0, int(255 * (1 - (x - 1040) / 120)))
            fd.line([(x, 0), (x, h)], fill=v)
        base = backdrop(w, h)
        base = icon_glow(base, icon, xy, 26)
        base.alpha_composite(icon, xy)
        img = Image.composite(base, img, fade)
    img = text_block(img, 410, 110, 1.0, right=1080)
    # the band for the progress bar: the night deepens towards the bottom edge
    band = make_icon.fast_gradient((w, h - top + 60), "#000000", "#ffffff", 90).convert("L").point(
        lambda v: int(v * 0.82))
    shade = Image.new("L", (w, h), 0)
    shade.paste(band, (0, top - 60))
    img = make_icon.paint(img, (4, 4, 12, 255), shade)
    img.convert("RGB").save(out, quality=92, optimize=True)


def social(shot_path, out, w=1280, h=640):
    img = backdrop(w, h, seed=9)
    if shot_path and os.path.isfile(shot_path):
        t = tilted(Image.open(shot_path), 820)
        img.alpha_composite(t, (w - t.width + 260, h - t.height + 250))
    icon = make_icon.draw(False).resize((170, 170), Image.LANCZOS)
    img = icon_glow(img, icon, (64, 60), 20)
    img.alpha_composite(icon, (64, 60))
    d = ImageDraw.Draw(img)
    d.text((262, 82), "ADROMEDARY'S", font=font("bold", 26), fill=(140, 240, 255))
    glow = Image.new("L", img.size, 0)
    ImageDraw.Draw(glow).text((260, 116), "Paradoxical", font=font("black", 64), fill=255)
    ImageDraw.Draw(glow).text((260, 186), "Launcher", font=font("black", 64), fill=255)
    img = make_icon.paint(img, (255, 47, 180, 255), glow.filter(ImageFilter.GaussianBlur(12)).point(
        lambda v: int(v * 0.7)))
    d = ImageDraw.Draw(img)
    d.text((260, 116), "Paradoxical", font=font("black", 64), fill=(255, 255, 255))
    d.text((260, 186), "Launcher", font=font("black", 64), fill=(255, 255, 255))
    f = font("regular", 25)
    y = 290
    for line in ("A mod manager and launcher for", "Steam Workshop games: Paradox,", "Project Zomboid and more."):
        d.text((64, y), line, font=f, fill=(214, 220, 245))
        y += 36
    img = chips(img, 64, y + 26, 600, 0.9)
    img.convert("RGB").save(out, optimize=True)


if __name__ == "__main__":
    shot = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "screenshots", "neon.png")
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    banner(shot, os.path.join(ROOT, "docs", "banner.png"))
    social(shot, os.path.join(ROOT, "docs", "social-preview.png"))
    splash(shot, os.path.join(ROOT, "assets", "splash.jpg"))
    print("docs/banner.png, docs/social-preview.png and assets/splash.jpg written")
