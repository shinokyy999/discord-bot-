"""Отрисовка анимированной графики для сервера XIII (красный / белый / чёрный).

Используется и генератором ассетов (generate_assets.py), и ботом
(приветственная GIF-карточка с аватаром участника собирается на лету).
"""
from __future__ import annotations

import io
import math
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "source"
OUT = ROOT / "assets" / "generated"

RED = (200, 16, 32)
DEEP_RED = (120, 6, 16)
WHITE = (245, 240, 236)
BLACK = (8, 6, 7)
PAPER = (250, 247, 243)  # тёплый белый, как рисовая бумага
INK_SOFT = (90, 78, 78)  # мягкий тёмно-серый для второстепенного текста

# Шрифты. Кисть Yuji Syuku — японский; Marck Script — ники и русский текст;
# Gabriola — «XIII» и английские подписи. Скачанные лежат в assets/fonts (лицензия OFL).
FONTS = ROOT / "assets" / "fonts"
FONT_DISPLAY = ["C:/Windows/Fonts/Gabriola.ttf", "C:/Windows/Fonts/constan.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"]
FONT_LATIN = [str(FONTS / "MarckScript-Regular.ttf"), "C:/Windows/Fonts/Gabriola.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"]
FONT_LATIN_I = FONT_LATIN
FONT_JP = [str(FONTS / "YujiSyuku-Regular.ttf"), "C:/Windows/Fonts/YuGothL.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Light.ttc"]


def font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


# ---------------------------------------------------------------- исходники

def _unmatte_white(img: Image.Image, tint: tuple[int, int, int] | None = None) -> Image.Image:
    """Убирает белый фон: тёмные/цветные пиксели становятся непрозрачными."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    alpha = 255.0 - a.min(axis=2)
    alpha = np.clip((alpha - 12) * 1.15, 0, 255)
    safe = np.maximum(alpha, 1)[..., None] / 255.0
    rgb = (a - 255.0 * (1 - safe)) / safe
    rgb = np.clip(rgb, 0, 255)
    if tint is not None:
        rgb[:] = tint
    out = np.dstack([rgb, alpha]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# Исходные картинки (цветок, кисть, каллиграфия) кладутся в assets/source.
# В публичный репозиторий они не входят — если файлов нет, бот рисует свои версии сам.

def _draw_lycoris(w: int = 750, h: int = 726) -> Image.Image:
    """Свой красный паучий цветок: стебель, загнутые лепестки и длинные тычинки."""
    ss = 2
    W, H = w * ss, h * ss
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(5)
    cx, cy = W * 0.5, H * 0.34
    # стебель
    pts = [(cx + math.sin(t / 20 * 1.3) * W * 0.02, cy + (H * 0.98 - cy) * t / 20) for t in range(21)]
    d.line(pts, fill=(40, 90, 40, 255), width=int(W * 0.012), joint="curve")
    # тычинки — длинные дуги с точками
    for i in range(14):
        ang = -math.pi / 2 + (i - 6.5) * 0.24 + rnd.uniform(-0.05, 0.05)
        L = W * rnd.uniform(0.30, 0.40)
        line = []
        for k in range(16):
            u = k / 15
            a = ang + (0.6 if math.cos(ang) > 0 else -0.6) * u * u
            line.append((cx + math.cos(a) * L * u, cy + math.sin(a) * L * u * 0.9))
        d.line(line, fill=DEEP_RED + (255,), width=max(2, int(W * 0.004)), joint="curve")
        x, y = line[-1]
        r = W * 0.008
        d.ellipse((x - r, y - r, x + r, y + r), fill=RED + (255,))
    # лепестки — узкие загнутые полоски
    for i in range(9):
        ang = i / 9 * math.tau + rnd.uniform(-0.1, 0.1)
        L = W * rnd.uniform(0.16, 0.22)
        wdt = W * 0.026
        side, back = [], []
        for k in range(18):
            u = k / 17
            a = ang + 1.4 * u * u
            r = L * u
            px, py = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.85
            nx, ny = -math.sin(a), math.cos(a)
            ww = wdt * math.sin(math.pi * min(1, u * 1.1)) + 1
            side.append((px + nx * ww, py + ny * ww))
            back.append((px - nx * ww, py - ny * ww))
        d.polygon(side + back[::-1], fill=(RED if i % 2 else DEEP_RED) + (255,))
    return im.resize((w, h), Image.LANCZOS)


def _draw_brush_x(w: int = 1983, h: int = 793) -> Image.Image:
    """Свой узор из кистевых крестиков."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rnd = random.Random(9)
    for _ in range(26):
        size = rnd.randint(int(h * 0.12), int(h * 0.30))
        x, y = rnd.randint(0, w - size), rnd.randint(0, h - size)
        for ang, seed in ((45, rnd.randint(0, 99)), (-45, rnd.randint(0, 99))):
            ln = brush_line(int(size * 1.3), 1.0, max(3, size // 16), seed=seed)
            ln = ln.rotate(ang + rnd.uniform(-8, 8), resample=Image.BICUBIC, expand=True)
            px = min(max(0, x + size // 2 - ln.width // 2), w - ln.width)
            py = min(max(0, y + size // 2 - ln.height // 2), h - ln.height)
            im.alpha_composite(ln, (max(0, px), max(0, py)))
    return im


def _draw_calligraphy(w: int = 900, h: int = 261, tint=BLACK) -> Image.Image:
    """Своя «каллиграфия»: строка иероглифов кистевым шрифтом."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((w / 2, h / 2), "赤 白 黒 十三", font=font(FONT_JP, int(h * 0.62)), fill=tint + (255,), anchor="mm")
    return im


@lru_cache(maxsize=None)
def lycoris() -> Image.Image:
    path = SRC / "lycoris.png"
    img = _unmatte_white(Image.open(path)) if path.exists() else _draw_lycoris()
    return img.crop(img.getbbox())


@lru_cache(maxsize=None)
def brush_pattern() -> Image.Image:
    path = SRC / "brush_x.webp"
    return _unmatte_white(Image.open(path)) if path.exists() else _draw_brush_x()


@lru_cache(maxsize=None)
def calligraphy(tint: tuple[int, int, int] = BLACK) -> Image.Image:
    path = SRC / "calligraphy.png"
    return _unmatte_white(Image.open(path), tint=tint) if path.exists() else _draw_calligraphy(tint=tint)


def _with_opacity(img: Image.Image, k: float) -> Image.Image:
    r, g, b, a = img.split()
    a = a.point(lambda v: int(v * k))
    return Image.merge("RGBA", (r, g, b, a))


# ---------------------------------------------------------------- элементы

class Petal:
    def __init__(self, w: int, h: int, rnd: random.Random):
        self.w, self.h = w, h
        self.x0 = rnd.uniform(0, w)
        self.y0 = rnd.uniform(-h, h)
        self.size = rnd.uniform(6, 15)
        self.speed = rnd.choice([1, 1, 2])  # целое число «проходов» за цикл → бесшовная петля
        self.sway = rnd.uniform(10, 35)
        self.phase = rnd.uniform(0, math.tau)
        self.spin = rnd.choice([-1, 1]) * rnd.choice([1, 2])
        self.shade = rnd.choice([RED, RED, DEEP_RED, (230, 40, 50)])

    def draw(self, d: ImageDraw.ImageDraw, t: float):
        span = self.h * 2 + 40
        y = (self.y0 + t * span * self.speed) % span - self.h * 0.5 - 20
        x = self.x0 + math.sin(t * math.tau + self.phase) * self.sway
        ang = t * math.tau * self.spin + self.phase
        s = self.size
        pts = []
        for i in range(12):  # вытянутый изогнутый лепесток
            u = i / 11 * math.pi
            px = math.cos(u) * s
            py = math.sin(u) * s * 0.28 * (1 if i < 6 else 0.6)
            pts.append((x + px * math.cos(ang) - py * math.sin(ang),
                        y + px * math.sin(ang) + py * math.cos(ang)))
        d.polygon(pts, fill=self.shade + (230,))


def petals(w: int, h: int, n: int, seed: int = 7) -> list[Petal]:
    rnd = random.Random(seed)
    return [Petal(w, h, rnd) for _ in range(n)]


def swaying_flower(height: int, t: float, amp: float = 3.0) -> Image.Image:
    fl = lycoris()
    k = height / fl.height
    fl = fl.resize((int(fl.width * k), height), Image.LANCZOS)
    ang = math.sin(t * math.tau) * amp
    # поворот вокруг основания стебля
    m = fl.width // 5
    pad = Image.new("RGBA", (fl.width + 2 * m, fl.height), (0, 0, 0, 0))
    pad.paste(fl, (m, 0), fl)
    return pad.rotate(ang, resample=Image.BICUBIC, center=(m + _stem_x() * fl.width, fl.height))


@lru_cache(maxsize=None)
def _stem_x() -> float:
    """Доля ширины, где стебель касается нижнего края картинки."""
    a = np.asarray(lycoris().split()[3])
    rows = a[-max(3, a.shape[0] // 40):]
    xs = np.nonzero(rows > 80)[1]
    return float(xs.mean() / a.shape[1]) if xs.size else 0.5


def glow(img: Image.Image, radius: int = 18, strength: float = 0.9) -> Image.Image:
    a = img.split()[3].filter(ImageFilter.GaussianBlur(radius))
    a = a.point(lambda v: int(min(255, v * strength)))
    g = Image.new("RGBA", img.size, RED + (0,))
    g.putalpha(a)
    return g


def background(w: int, h: int, t: float, pattern_opacity: float = 0.10) -> Image.Image:
    bg = Image.new("RGBA", (w, h), PAPER + (255,))
    # мягкая красная виньетка снизу
    grad = Image.linear_gradient("L").resize((w, h)).point(lambda v: int(v * 0.05))
    red = Image.new("RGBA", (w, h), RED + (0,))
    red.putalpha(grad)
    bg.alpha_composite(red)
    # медленно ползущий узор из мазков-крестов
    pat = brush_pattern()
    k = max(h / pat.height * 1.1, 0.5)
    pat = pat.resize((int(pat.width * k), int(pat.height * k)), Image.LANCZOS)
    pat = _with_opacity(pat, pattern_opacity)
    off = int(t * pat.width) % pat.width
    for x in range(-off, w, pat.width):
        bg.alpha_composite(pat, (x, (h - pat.height) // 2))
    return bg


def brush_line(w: int, progress: float, thickness: int = 6, seed: int = 3) -> Image.Image:
    """Красная «кисточная» линия, прорисовывающаяся слева направо."""
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, thickness * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cy = img.height / 2
    end = int(w * progress)
    for i in range(5):
        dy = rnd.uniform(-thickness * 0.6, thickness * 0.6)
        th = max(1, int(thickness * rnd.uniform(0.3, 1.0)))
        x0 = rnd.uniform(0, w * 0.05)
        d.line([(x0, cy + dy), (max(x0, end - rnd.uniform(0, w * 0.04)), cy + dy * 0.4)],
               fill=RED + (int(255 * rnd.uniform(0.6, 1.0)),), width=th)
    return img


def centered_text(d: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, fnt, fill):
    d.text(xy, text, font=fnt, fill=fill, anchor="mm")


def _chain(*lists: list[str], size: int) -> list[ImageFont.FreeTypeFont]:
    """Цепочка шрифтов для посимвольного выбора: первый, где есть глиф, побеждает."""
    out = []
    for lst in lists:
        for path in lst:
            try:
                out.append(ImageFont.truetype(path, size))
                break
            except OSError:
                continue
    return out or [ImageFont.load_default(size)]


def _has_glyph(f: ImageFont.FreeTypeFont, ch: str) -> bool:
    if ch.isspace():
        return True
    key = (id(f), ch)
    if key not in _GLYPHS:
        _GLYPHS[key] = _render(f, ch) != _render(f, "\U0010FFFD")
    return _GLYPHS[key]


_GLYPHS: dict = {}


def _render(f: ImageFont.FreeTypeFont, ch: str) -> bytes:
    im = Image.new("L", (int(f.size * 2), int(f.size * 2)))
    ImageDraw.Draw(im).text((0, 0), ch, font=f, fill=255)
    return im.tobytes()


def draw_mixed(d: ImageDraw.ImageDraw, xy: tuple[float, float], text: str,
               fonts: list[ImageFont.FreeTypeFont], fill):
    """Пишет строку слева направо, для каждой буквы беря первый шрифт, где она есть."""
    x, y = xy
    run, run_font = "", None
    for ch in text + "\0":
        f = None if ch == "\0" else next((f for f in fonts if _has_glyph(f, ch)), fonts[-1])
        if f is not run_font and run:
            d.text((x, y), run, font=run_font, fill=fill, anchor="lm")
            x += d.textlength(run, font=run_font)
            run = ""
        run_font = f
        run += ch if ch != "\0" else ""


# мс на кадр. Длина цикла = кадры × SLOW (≈ 4–6 с). Больше — медленнее.
SLOW = 120


def to_gif(frames: list[Image.Image], duration: int = SLOW) -> bytes:
    pal = [f.convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT,
                                     dither=Image.Dither.NONE) for f in frames]
    buf = io.BytesIO()
    pal[0].save(buf, "GIF", save_all=True, append_images=pal[1:], loop=0,
                duration=duration, optimize=True, disposal=2)
    return buf.getvalue()


# ---------------------------------------------------------------- композиции

def header_banner(title: str, jp: str, w: int = 960, h: int = 240, frames: int = 40) -> bytes:
    """Заголовок для каналов: «RULES · 規則» с качающимся ликорисом и лепестками."""
    ps = petals(w, h, 14, seed=hash(title) & 0xFFFF)
    f_title = font(FONT_DISPLAY, int(h * 0.42))  # главное — английское слово
    f_jp = font(FONT_JP, int(h * 0.14))          # подпись — японский кистью
    out = []
    for i in range(frames):
        t = i / frames
        im = background(w, h, t)
        fl = swaying_flower(int(h * 1.05), t, amp=2.5)
        pos = (w - fl.width + int(fl.width * 0.1), h - fl.height + int(h * 0.12))
        im.alpha_composite(glow(fl, 14, 0.22), pos)
        im.alpha_composite(fl, pos)
        im.alpha_composite(_mirror_flower(fl), (-int(fl.width * 0.25), pos[1] + int(h * 0.1)))
        d = ImageDraw.Draw(im)
        for p in ps:
            p.draw(d, t)
        cx = w * 0.46
        centered_text(d, (cx, h * 0.40), title.upper(), f_title, BLACK)
        centered_text(d, (cx, h * 0.80), "  ".join(jp), f_jp, RED)
        line = brush_line(int(w * 0.30), 1.0, 3)
        im.alpha_composite(line, (int(cx - line.width / 2), int(h * 0.65 - line.height / 2)))
        out.append(im)
    return to_gif(out, SLOW)


def _mirror_flower(fl: Image.Image) -> Image.Image:
    m = fl.transpose(Image.FLIP_LEFT_RIGHT)
    m = m.resize((int(m.width * 0.6), int(m.height * 0.6)), Image.LANCZOS)
    return _with_opacity(m, 0.55)


def _petal_layer(ps: list[Petal], w: int, h: int, t: float) -> Image.Image:
    """Лепестки со сглаженными краями (рисуются вдвое крупнее и уменьшаются)."""
    layer = Image.new("RGBA", (w * 2, h * 2), RED + (0,))
    d = ImageDraw.Draw(layer)
    for p in ps:
        p.draw(d, t)
    return layer.resize((w, h), Image.LANCZOS)


def server_banner(w: int = 960, h: int = 540, frames: int = 48, light: bool = True) -> bytes:
    """Баннер сервера: крупная XIII слева, ликорис в круге энсо справа.

    Discord пишет название сервера поверх верхней части, поэтому надпись опущена ниже центра.
    В списке каналов баннер шириной всего 240 px — мелкого текста здесь нет намеренно.
    """
    ps = petals(w * 2, h * 2, 20, seed=11)
    for p in ps:
        p.size *= 2.2
        p.sway *= 2
    f_big = font(FONT_DISPLAY, int(h * 0.60))
    cal = calligraphy(BLACK if light else WHITE)
    cal = _with_opacity(cal.resize((int(cal.width * h / cal.height), h), Image.LANCZOS), 0.06)
    ring_size = int(h * 0.86)
    ring = _with_opacity(enso(ring_size, -math.pi / 2 + 0.6), 0.55 if light else 0.8)
    cx, cy = int(w * 0.715), int(h * 0.50)  # центр круга
    tx, ty = w * 0.245, h * 0.56            # центр надписи
    line = brush_line(int(w * 0.36), 1.0, 7)
    if not light:
        pat = brush_pattern()
        pat = _with_opacity(pat.resize((int(pat.width * h * 1.1 / pat.height), int(h * 1.1)), Image.LANCZOS), 0.22)
        halo = Image.new("L", (w, h), 0)
        ImageDraw.Draw(halo).ellipse((cx - h * 0.45, cy - h * 0.45, cx + h * 0.45, cy + h * 0.45), fill=80)
        halo = halo.filter(ImageFilter.GaussianBlur(h // 7))
        red = Image.new("RGBA", (w, h), DEEP_RED + (0,))
        red.putalpha(halo)
    out = []
    for i in range(frames):
        t = i / frames
        if light:
            im = background(w, h, t, 0.10)
        else:
            im = Image.new("RGBA", (w, h), BLACK + (255,))
            for x in range(-(int(t * pat.width) % pat.width), w, pat.width):
                im.alpha_composite(pat, (x, (h - pat.height) // 2))
            im.alpha_composite(red)
        im.alpha_composite(cal, (0, 0))
        im.alpha_composite(ring, (cx - ring_size // 2, cy - ring_size // 2))
        fl = swaying_flower(int(h * 0.88), t, 3)
        pos = (cx - fl.width // 2, h - fl.height + 6)
        im.alpha_composite(glow(fl, 24, 0.25 if light else 0.3), pos)
        if not light:  # на чёрном тёмные лепестки и тычинки теряются — высветляем
            r, g, b, a = fl.split()
            fl = Image.merge("RGBA", (r.point(lambda v: min(255, int(v * 1.15 + 45))),
                                      g.point(lambda v: min(255, int(v * 1.5 + 8))),
                                      b.point(lambda v: min(255, int(v * 1.5 + 12))), a))
        im.alpha_composite(fl, pos)
        im.alpha_composite(_petal_layer(ps, w, h, t))
        d = ImageDraw.Draw(im)
        if not light:
            d.text((tx + 5, ty + 5), "XIII", font=f_big, fill=RED, anchor="mm")
        centered_text(d, (tx, ty), "XIII", f_big, RED if light else WHITE)
        im.alpha_composite(line, (int(tx - line.width / 2), int(h * 0.80)))
        out.append(im)
    return to_gif(out, SLOW)


def invite_splash(w: int = 1920, h: int = 1080) -> bytes:
    """Фон страницы приглашения: поле ликорисов без надписей (статичный PNG).

    Окно входа ложится по центру: его обрамляет круг энсо, а цветы растут по бокам.
    """
    im = background(w, h, 0.0, 0.08)
    ring_size = int(h * 0.94)
    im.alpha_composite(_with_opacity(enso(ring_size, -math.pi / 2 + 0.6), 0.50),
                       ((w - ring_size) // 2, (h - ring_size) // 2))
    # (центр по x, высота, наклон, отражён) в долях; слои от дальнего к ближнему
    layers = [
        (0.28, 5, [(0.05, 0.62, 4, False), (0.20, 0.50, -3, True), (0.33, 0.36, 3, False), (0.44, 0.27, -4, True),
                   (0.56, 0.29, 4, False), (0.68, 0.38, -3, True), (0.81, 0.52, 3, False), (0.96, 0.60, -4, True)]),
        (0.60, 2, [(0.01, 0.50, 5, True), (0.27, 0.40, -5, False), (0.38, 0.24, 4, True),
                   (0.62, 0.23, -4, False), (0.74, 0.42, 5, True), (0.99, 0.48, -5, False)]),
        (1.00, 0, [(0.13, 0.76, 5, False), (0.235, 0.36, -7, True), (0.02, 0.32, 6, False),
                   (0.87, 0.80, -5, True), (0.765, 0.33, 7, False), (0.98, 0.35, -6, True)]),
    ]
    for opacity, blur, flowers in layers:
        layer = Image.new("RGBA", (w, h), RED + (0,))
        for x, size, tilt, mirrored in flowers:
            fl = swaying_flower(int(h * size), 0.25, tilt)
            if mirrored:
                fl = fl.transpose(Image.FLIP_LEFT_RIGHT)
            pos = (int(w * x - fl.width / 2), h - fl.height + int(h * 0.02))
            stamp = Image.new("RGBA", (w, h), RED + (0,))
            stamp.paste(fl, pos)
            if opacity == 1:
                layer.alpha_composite(glow(stamp, 30, 0.22))
            layer.alpha_composite(stamp)
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(blur))
        im.alpha_composite(_with_opacity(layer, opacity))
    ps = petals(w * 2, h * 2, 60, seed=11)
    for p in ps:
        p.size *= 3
    im.alpha_composite(_petal_layer(ps, w, h, 0.0))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def server_icon(size: int = 512, frames: int = 48) -> bytes:
    ps = petals(size, size, 10, seed=5)
    out = []
    for i in range(frames):
        t = i / frames
        im = Image.new("RGBA", (size, size), PAPER + (255,))
        d = ImageDraw.Draw(im)
        pulse = 0.5 + 0.5 * math.sin(t * math.tau)
        for r, a in ((0.47, 60 + int(80 * pulse)), (0.44, 255)):
            rr = size * r
            d.ellipse((size / 2 - rr, size / 2 - rr, size / 2 + rr, size / 2 + rr),
                      outline=RED + (a,), width=max(2, size // 90))
        fl = swaying_flower(int(size * 0.78), t, 4)
        pos = ((size - fl.width) // 2, int(size * 0.12))
        im.alpha_composite(glow(fl, 20, 0.15 + 0.15 * pulse), pos)
        im.alpha_composite(fl, pos)
        for p in ps:
            p.draw(d, t)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
        bg = Image.new("RGBA", (size, size), PAPER + (255,))
        bg.paste(im, (0, 0), mask)
        out.append(bg)
    return to_gif(out, SLOW)


def enso(size: int, rot: float, seed: int = 8) -> Image.Image:
    """Красный круг энсо, нарисованный «кистью»: от толстого начала к тонкому сухому хвосту."""
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    cx = cy = S / 2
    R = S * 0.43
    bristles = [(rnd.uniform(-1, 1), rnd.uniform(0.75, 1.0), rnd.uniform(0.82, 1.0)) for _ in range(9)]
    steps = 420 if size <= 600 else size * 3  # на крупном круге редкие шаги видны как точки
    sweep = math.radians(318)
    for off, alpha_k, length_k in bristles:
        for i in range(int(steps * length_k)):
            u = i / steps
            ang = rot + u * sweep
            width = S * 0.045 * (1 - u * 0.85) * (1 + 0.15 * math.sin(u * 23))
            r = R + off * S * 0.022 * (1 - u * 0.5)
            x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
            rad = max(ss * 0.8, width * 0.22)
            a = int(255 * alpha_k * (1 - max(0, u - 0.75) * 2.5))
            if a > 10:
                d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=RED + (a,))
    return img.resize((size, size), Image.LANCZOS)



def bot_avatar(size: int = 512, frames: int = 48, light: bool = True) -> tuple[bytes, bytes]:
    """Аватар бота: энсо, ликорис, XIII. light=True — белый фон. Возвращает (gif, png)."""
    ps = petals(size, size, 9, seed=21)
    f_num = font(FONT_DISPLAY, int(size * 0.25))
    bg_col = PAPER if light else BLACK
    plate_col = PAPER if light else BLACK
    if light:  # бледные мазки-кресты и каллиграфия на фоне
        pat = brush_pattern()
        pat = _with_opacity(pat.resize((int(pat.width * size / pat.height), size), Image.LANCZOS), 0.10)
        cal = calligraphy(BLACK)
        cal = _with_opacity(cal.resize((int(cal.width * size / cal.height), size), Image.LANCZOS), 0.07)
    out = []
    for i in range(frames):
        t = i / frames
        im = Image.new("RGBA", (size, size), bg_col + (255,))
        if light:
            off = int(t * pat.width) % pat.width
            for x in range(-off, size, pat.width):
                im.alpha_composite(pat, (x, 0))
            im.alpha_composite(cal, (-int(cal.width * 0.25), 0))
        # свечение в центре: розоватое на белом, тёмно-красное на чёрном
        halo = Image.new("L", (size, size), 0)
        ImageDraw.Draw(halo).ellipse((size * 0.2, size * 0.15, size * 0.8, size * 0.75), fill=60 if light else 110)
        halo = halo.filter(ImageFilter.GaussianBlur(size // 8))
        red = Image.new("RGBA", (size, size), (RED if light else DEEP_RED) + (0,))
        red.putalpha(halo)
        im.alpha_composite(red)
        im.alpha_composite(enso(size, -math.pi / 2 + t * math.tau * 0.25 + 0.6))
        fl = swaying_flower(int(size * 0.66), t, 4)
        pos = ((size - fl.width) // 2 + int(size * 0.02), int(size * 0.10))
        if not light:
            im.alpha_composite(glow(fl, 16, 0.55), pos)
        im.alpha_composite(fl, pos)
        d = ImageDraw.Draw(im)
        for p in ps:
            p.draw(d, t)
        # подложка под надпись, чтобы стебель не спорил с цифрами
        plate = Image.new("L", (size, size), 0)
        ImageDraw.Draw(plate).rounded_rectangle((size * 0.30, size * 0.68, size * 0.70, size * 0.84),
                                                radius=size // 20, fill=220)
        plate = plate.filter(ImageFilter.GaussianBlur(size // 40))
        shade = Image.new("RGBA", (size, size), plate_col + (0,))
        shade.putalpha(plate)
        im.alpha_composite(shade)
        d = ImageDraw.Draw(im)
        d.text((size / 2 + 2, size * 0.76 + 2), "XIII", font=f_num, fill=RED if light else DEEP_RED, anchor="mm")
        d.text((size / 2, size * 0.76), "XIII", font=f_num, fill=BLACK if light else WHITE, anchor="mm")
        out.append(im)
    buf = io.BytesIO()
    out[0].convert("RGB").save(buf, "PNG")
    return to_gif(out, SLOW), buf.getvalue()


def divider(w: int = 960, h: int = 48, frames: int = 32) -> bytes:
    out = []
    f = font(FONT_DISPLAY, int(h * 0.80))
    for i in range(frames):
        p = min(1.0, (i + 1) / (frames * 0.6))
        im = Image.new("RGBA", (w, h), PAPER + (255,))
        line = brush_line(w - 80, p, 5)
        im.alpha_composite(line, (40, (h - line.height) // 2))
        d = ImageDraw.Draw(im)
        if p >= 1:
            d.rectangle((w / 2 - h * 1.0, 0, w / 2 + h * 1.0, h), fill=PAPER)
            centered_text(d, (w / 2, h / 2), "XIII", f, BLACK)
        out.append(im)
    out += [out[-1]] * 16
    return to_gif(out, SLOW)


def _circle_avatar(avatar: Image.Image, size: int) -> Image.Image:
    av = avatar.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4, size * 4), fill=255)
    av.putalpha(mask.resize((size, size), Image.LANCZOS))
    return av


def welcome_card(name: str, avatar_bytes: bytes | None, member_no: int, server: str,
                 w: int = 960, h: int = 360, frames: int = 32) -> bytes:
    """Анимированная приветственная карточка (генерируется ботом при входе участника)."""
    ps = petals(w, h, 18, seed=len(name) * 31 + member_no)
    f_hi = font(FONT_JP, 40)
    f_wel = font(FONT_DISPLAY, 28)
    size_name = 66 if len(name) < 16 else 50
    name_fonts = _chain(FONT_LATIN, FONT_JP, ["C:/Windows/Fonts/YuGothL.ttc", "C:/Windows/Fonts/seguisym.ttf"], size=size_name)
    sub_fonts = _chain(FONT_DISPLAY, FONT_JP, ["C:/Windows/Fonts/YuGothL.ttc"], size=34)
    av_size = 190
    avatar = None
    if avatar_bytes:
        try:
            avatar = _circle_avatar(Image.open(io.BytesIO(avatar_bytes)), av_size)
        except Exception:
            avatar = None
    out = []
    for i in range(frames):
        t = i / frames
        im = background(w, h, t)
        fl = swaying_flower(int(h * 1.1), t, 3)
        pos = (w - fl.width + 40, h - fl.height + 40)
        im.alpha_composite(glow(fl, 16, 0.22), pos)
        im.alpha_composite(fl, pos)
        d = ImageDraw.Draw(im)
        ax, ay = 70, (h - av_size) // 2
        pulse = 0.5 + 0.5 * math.sin(t * math.tau)
        rg = 10 + int(6 * pulse)
        d.ellipse((ax - rg, ay - rg, ax + av_size + rg, ay + av_size + rg), outline=RED + (255,), width=6)
        if avatar:
            im.alpha_composite(avatar, (ax, ay))
        else:
            d.ellipse((ax, ay, ax + av_size, ay + av_size), fill=DEEP_RED)
        for p in ps:
            p.draw(d, t)
        tx = ax + av_size + 50
        d.text((tx, h * 0.28), "ようこそ", font=f_hi, fill=RED, anchor="lm")
        d.text((tx + d.textlength("ようこそ", font=f_hi) + 16, h * 0.29), "W E L C O M E", font=f_wel, fill=RED, anchor="lm")
        shown = name if len(name) <= 22 else name[:21] + "…"
        draw_mixed(d, (tx, h * 0.50), shown, name_fonts, BLACK)
        line = brush_line(int(w * 0.40), 1.0, 4)
        im.alpha_composite(line, (tx, int(h * 0.62)))
        draw_mixed(d, (tx, h * 0.74), f"member #{member_no} · {server}"[:48], sub_fonts, INK_SOFT)
        out.append(im)
    return to_gif(out, SLOW)


def section_strip(title: str, jp: str, w: int = 960, h: int = 120) -> bytes:
    """Статичная плашка-заголовок раздела правил: 赤 кандзи + название рукописным шрифтом."""
    im = background(w, h, 0.0, pattern_opacity=0.06)
    d = ImageDraw.Draw(im)
    kf = font(FONT_JP, int(h * 0.62))
    tf = font(FONT_LATIN, int(h * 0.50))
    # кандзи в красном круге-печати
    cx, cy, r = 70, h / 2, h * 0.36
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED)
    d.text((cx, cy + 2), jp, font=font(FONT_JP, int(r * 1.25)), fill=WHITE, anchor="mm")
    d.text((cx + r + 26, h * 0.47), title, font=tf, fill=BLACK, anchor="lm")
    tw = d.textlength(title, font=tf)
    x0 = int(cx + r + 26 + tw + 30)
    if x0 < w - 60:
        line = brush_line(w - 40 - x0, 1.0, 4, seed=len(title))
        im.alpha_composite(line, (x0, int(h * 0.52 - line.height / 2)))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def rules_footer(w: int = 960, h: int = 56) -> bytes:
    """Статичная нижняя полоса правил: тонкая линия и XIII по центру."""
    im = background(w, h, 0.0, pattern_opacity=0.0)
    half = w // 2 - 60 - 80
    for x, seed in ((60, 11), (w // 2 + 80, 12)):
        line = brush_line(half, 1.0, 3, seed=seed)
        im.alpha_composite(line, (x, (h - line.height) // 2))
    d = ImageDraw.Draw(im)
    centered_text(d, (w / 2, h / 2), "XIII", font(FONT_DISPLAY, int(h * 0.8)), RED)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()
