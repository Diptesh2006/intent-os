"""Generates the illustrated demo photos in seed/assets. Run once: python -m app.seed.make_assets"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent / 'assets'
W, H = 800, 560


def _sky(draw: ImageDraw.ImageDraw, top: tuple, bottom: tuple, until: int) -> None:
    for y in range(until):
        t = y / until
        draw.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))


def _road(draw: ImageDraw.ImageDraw, colour: tuple, horizon: int = 330) -> None:
    draw.polygon([(0, H), (W, H), (W * 0.62, horizon), (W * 0.38, horizon)], fill=colour)
    draw.rectangle([0, horizon, W, horizon + 6], fill=tuple(max(c - 10, 0) for c in colour))


def _houses(draw: ImageDraw.ImageDraw, colour: tuple, window: tuple | None) -> None:
    rnd = random.Random(7)
    x = 0
    while x < W:
        w, h = rnd.randint(70, 130), rnd.randint(70, 160)
        if not (W * 0.36 < x + w / 2 < W * 0.64):
            draw.rectangle([x, 330 - h, x + w, 330], fill=colour)
            if window:
                for wy in range(330 - h + 14, 320, 34):
                    for wx in range(x + 12, x + w - 16, 28):
                        if rnd.random() < 0.45:
                            draw.rectangle([wx, wy, wx + 12, wy + 16], fill=window)
        x += w + rnd.randint(4, 20)


def _pole(draw: ImageDraw.ImageDraw, x: int, lit: bool) -> None:
    draw.rectangle([x - 5, 120, x + 5, 470], fill=(52, 58, 66))
    draw.line([(x, 125), (x + 70, 110)], fill=(52, 58, 66), width=8)
    draw.rounded_rectangle([x + 50, 100, x + 100, 122], radius=8, fill=(70, 76, 84))
    draw.ellipse([x + 58, 114, x + 92, 130], fill=(255, 236, 160) if lit else (38, 42, 48))


def _glow(img: Image.Image, cx: int, cy: int) -> Image.Image:
    glow = Image.new('RGBA', img.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    for r in range(220, 0, -6):
        g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 214, 120, int(70 * (1 - r / 220) ** 2)))
    g.polygon([(cx - 20, cy + 8), (cx + 20, cy + 8), (cx + 190, H), (cx - 230, H)], fill=(255, 220, 140, 46))
    return Image.alpha_composite(img.convert('RGBA'), glow.filter(ImageFilter.GaussianBlur(12))).convert('RGB')


def _noise(img: Image.Image, amount: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    px = img.load()
    for _ in range(W * H // 6):
        x, y = rnd.randrange(W), rnd.randrange(H)
        r, g, b = px[x, y]
        d = rnd.randint(-amount, amount)
        px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)))
    return img


def night_street(lit: bool) -> Image.Image:
    img = Image.new('RGB', (W, H))
    d = ImageDraw.Draw(img)
    _sky(d, (10, 16, 34), (32, 40, 66), 330)
    _houses(d, (24, 28, 40), (230, 190, 110))
    _road(d, (40, 42, 48))
    d.line([(W / 2, H), (W / 2, 334)], fill=(120, 120, 110), width=4)
    _pole(d, 520, lit)
    if lit:
        img = _glow(img, 595, 124)
    return img


def dark_resolution() -> Image.Image:
    img = night_street(False).point(lambda v: int(v * 0.22))
    img = img.rotate(7, fillcolor=(4, 4, 6)).filter(ImageFilter.GaussianBlur(5))
    return _noise(img, 18, 3)


def unclear() -> Image.Image:
    img = Image.new('RGB', (W, H), (20, 20, 22))
    d = ImageDraw.Draw(img)
    d.ellipse([200, 150, 640, 470], fill=(38, 36, 34))
    return _noise(img.filter(ImageFilter.GaussianBlur(14)), 22, 5)


def day_road(pothole: str) -> Image.Image:
    img = Image.new('RGB', (W, H))
    d = ImageDraw.Draw(img)
    _sky(d, (150, 196, 232), (214, 230, 240), 300)
    _houses(d, (196, 170, 140), (120, 150, 170))
    d.polygon([(0, H), (W, H), (W * 0.66, 300), (W * 0.34, 300)], fill=(96, 98, 102))
    d.line([(W / 2, H), (W / 2, 304)], fill=(236, 230, 200), width=5)
    if pothole == 'open':
        d.ellipse([250, 400, 520, 500], fill=(46, 40, 36))
        d.ellipse([270, 410, 500, 486], fill=(70, 60, 52))
        d.ellipse([300, 430, 450, 470], fill=(120, 140, 150))  # puddle
    elif pothole == 'patched':
        d.polygon([(236, 404), (536, 398), (546, 500), (230, 506)], fill=(58, 60, 64))
    return _noise(img, 10, 11)


def kerb_scene(bags: int, seed: int) -> Image.Image:
    img = Image.new('RGB', (W, H))
    d = ImageDraw.Draw(img)
    _sky(d, (170, 200, 220), (220, 226, 228), 220)
    d.rectangle([0, 150, W, 380], fill=(186, 170, 150))  # wall
    for x in range(0, W, 60):
        d.line([(x, 150), (x, 380)], fill=(170, 154, 136), width=2)
    d.rectangle([0, 380, W, 410], fill=(150, 150, 150))  # kerb
    d.rectangle([0, 410, W, H], fill=(104, 104, 108))  # road
    rnd = random.Random(seed)
    palette = [(40, 40, 44), (30, 90, 60), (160, 60, 50), (200, 190, 170), (60, 70, 120), (120, 90, 60)]
    for _ in range(bags):
        x, y = rnd.randint(80, 700), rnd.randint(320, 420)
        r = rnd.randint(18, 46)
        d.ellipse([x - r, y - r, x + r, y + r * 0.8], fill=rnd.choice(palette))
    return _noise(img, 10, seed)


def pipe_scene(leaking: bool) -> Image.Image:
    img = Image.new('RGB', (W, H))
    d = ImageDraw.Draw(img)
    _sky(d, (160, 196, 226), (214, 228, 236), 240)
    d.rectangle([0, 240, W, H], fill=(140, 120, 96))
    d.rectangle([0, 360, W, 400], fill=(70, 90, 110))  # pipe
    d.rectangle([380, 350, 420, 410], fill=(90, 100, 110) if leaking else (140, 150, 70))  # joint / clamp
    if leaking:
        for i in range(26):
            d.line([(400, 352), (330 + i * 6, 250 + (i % 5) * 8)], fill=(150, 200, 235), width=3)
        d.ellipse([140, 420, 660, 540], fill=(110, 150, 180))
    return _noise(img, 10, 17)


def generic_site() -> Image.Image:
    img = day_road('none')
    d = ImageDraw.Draw(img)
    for x in (300, 470):
        d.polygon([(x, 470), (x + 30, 470), (x + 15, 410)], fill=(240, 120, 30))
    return img


ASSETS = {
    'streetlight-before.png': lambda: night_street(False),
    'streetlight-resolution-dark.png': dark_resolution,
    'streetlight-repaired.png': lambda: night_street(True),
    'resolution-unclear.png': unclear,
    'pothole-before.png': lambda: day_road('open'),
    'pothole-repaired.png': lambda: day_road('patched'),
    'garbage-before.png': lambda: kerb_scene(46, 21),
    'garbage-resolution-partial.png': lambda: kerb_scene(14, 22),
    'garbage-cleared.png': lambda: kerb_scene(0, 23),
    'water-leak-before.png': lambda: pipe_scene(True),
    'water-leak-fixed.png': lambda: pipe_scene(False),
    'generic-resolved.png': generic_site,
}


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in ASSETS.items():
        make().save(OUT / name, optimize=True)
        print('wrote', name)
