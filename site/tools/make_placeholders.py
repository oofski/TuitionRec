#!/usr/bin/env python3
"""
Generate the placeholder imagery in assets/img/.

These are stand-ins, not photographs. They exist so the layout can be reviewed,
printed and demonstrated before the club's own pictures are ready, and so the
site never depends on a third party placeholder service to render.

To use real photographs, drop them into assets/img/ under the same filenames
and delete this script. Nothing in the HTML needs to change. Target sizes and
crops are listed in CONTENT-TODO.md.

    python3 tools/make_placeholders.py
"""

import math
import pathlib
import random

from PIL import Image, ImageDraw, ImageFilter

OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "img"

# Four times of day, so neighbouring pages do not look like the same picture.
MOODS = {
    "dawn":    ((214, 222, 214), (243, 231, 210), [(46, 74, 56), (34, 58, 44), (24, 43, 33), (17, 32, 25)]),
    "midday":  ((176, 205, 219), (226, 236, 226), [(74, 116, 74), (56, 95, 60), (41, 74, 49), (28, 54, 38)]),
    "evening": ((233, 206, 168), (240, 224, 190), [(66, 92, 58), (48, 72, 47), (34, 55, 38), (23, 40, 29)]),
    "dusk":    ((92, 104, 118), (198, 158, 118), [(38, 58, 46), (29, 46, 37), (21, 35, 28), (15, 26, 21)]),
}


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def render(width: int, height: int, mood: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    top, horizon, hills = MOODS[mood]

    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    # Sky, vertical gradient down to the horizon colour.
    sky_h = int(height * 0.58)
    for y in range(sky_h):
        draw.line([(0, y), (width, y)], fill=lerp(top, horizon, (y / sky_h) ** 1.35))

    # Low sun, sitting just above the horizon and offset from centre.
    sun_x = int(width * rng.uniform(0.22, 0.78))
    sun_y = int(sky_h * rng.uniform(0.55, 0.8))
    sun_r = int(min(width, height) * 0.055)
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse(
        [sun_x - sun_r * 5, sun_y - sun_r * 5, sun_x + sun_r * 5, sun_y + sun_r * 5],
        fill=(70, 60, 40) if mood == "dusk" else (96, 88, 62),
    )
    img = Image.blend(img, Image.blend(img, glow, 0.0), 0.0)
    glow = glow.filter(ImageFilter.GaussianBlur(sun_r * 2.2))
    img = Image.composite(
        Image.blend(img, Image.new("RGB", (width, height), horizon), 0.35), img,
        glow.convert("L").point(lambda v: min(255, v * 3)),
    )
    draw = ImageDraw.Draw(img)

    # Four ridges of rolling ground, each lower and darker than the last.
    layers = len(hills)
    for i, colour in enumerate(hills):
        base = height * (0.5 + 0.115 * i)
        amp = height * (0.075 - 0.012 * i)
        freq = rng.uniform(1.1, 2.3) + i * 0.55
        phase = rng.uniform(0, math.tau)
        pts = [(0, height), (0, base)]
        for x in range(0, width + 8, 8):
            t = x / width
            y = (base
                 + math.sin(t * math.tau * freq + phase) * amp
                 + math.sin(t * math.tau * freq * 2.7 + phase * 1.9) * amp * 0.32)
            pts.append((x, y))
        pts += [(width, base), (width, height)]
        draw.polygon(pts, fill=colour)

        # A treeline sitting on the two furthest ridges.
        if i < 2:
            for _ in range(int(width / 34)):
                tx = rng.uniform(0, width)
                t = tx / width
                ty = (base
                      + math.sin(t * math.tau * freq + phase) * amp
                      + math.sin(t * math.tau * freq * 2.7 + phase * 1.9) * amp * 0.32)
                th = rng.uniform(height * 0.028, height * 0.062)
                tw = th * rng.uniform(0.42, 0.62)
                dark = tuple(max(0, c - 12) for c in colour)
                draw.polygon(
                    [(tx, ty - th), (tx - tw / 2, ty + 2), (tx + tw / 2, ty + 2)],
                    fill=dark,
                )

    img = img.filter(ImageFilter.GaussianBlur(0.6))

    # Film grain, so the flat bands do not band on a wide screen.
    noise = Image.effect_noise((width, height), 14).convert("L")
    img = Image.blend(img, Image.composite(img, img, noise), 0)
    px = img.load()
    npx = noise.load()
    step = 1 if width <= 1000 else 1
    for y in range(0, height, step):
        for x in range(0, width, step):
            n = (npx[x, y] - 128) // 12
            r, g, b = px[x, y]
            px[x, y] = (
                min(255, max(0, r + n)),
                min(255, max(0, g + n)),
                min(255, max(0, b + n)),
            )

    return img


# filename, width, height, mood, seed
PLATES = [
    ("hero-home.jpg",         1920, 1080, "dawn",    11),
    ("hero-about.jpg",        1920,  900, "midday",  22),
    ("hero-front.jpg",        1920,  900, "midday",  33),
    ("hero-back.jpg",         1920,  900, "evening", 44),
    ("hero-specials.jpg",     1920,  900, "evening", 55),
    ("hero-members.jpg",      1920,  900, "dawn",    66),
    ("hero-leagues.jpg",      1920,  900, "dusk",    77),
    ("hero-junior.jpg",       1920,  900, "midday",  88),
    ("hero-clinic.jpg",       1920,  900, "midday",  99),
    ("hero-tournaments.jpg",  1920,  900, "evening", 110),
    ("hero-outings.jpg",      1920,  900, "midday",  121),
    ("hero-packages.jpg",     1920,  900, "evening", 132),
    ("hero-parties.jpg",      1920,  900, "dusk",    143),
    ("hero-news.jpg",         1920,  900, "dawn",    154),
    ("hero-social.jpg",       1920,  900, "dusk",    165),
    ("hero-contact.jpg",      1920,  900, "midday",  176),
    ("feature-clubhouse.jpg", 1000,  750, "evening", 210),
    ("feature-pavilion.jpg",  1000,  750, "evening", 221),
    ("feature-junior.jpg",    1000,  750, "midday",  232),
    ("cell-fees.jpg",          900,  700, "evening", 240),
    ("cell-junior.jpg",        700,  700, "midday",  251),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, w, h, mood, seed in PLATES:
        render(w, h, mood, seed).save(OUT / name, "JPEG", quality=82, optimize=True)
        print(f"  {name:<24} {w}x{h}  {mood}")
    print(f"\n{len(PLATES)} placeholder images written to {OUT}")


if __name__ == "__main__":
    main()
