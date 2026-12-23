"""Стикеры сервера в бело-красном стиле: статичные PNG 320×320 (лимит Discord 512 КБ).

У каждого белая обводка, как у вырезанной наклейки. Общие инструменты рисования — в emojis.py.
Файлы кладутся в assets/generated/stickers; загрузить на сервер — командой /stickers.
"""
from __future__ import annotations

import io
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import art
from art import BLACK, RED, FONT_DISPLAY, FONT_JP
from emojis import canvas, fit, flower, hanko, heart, outline, paste_center, text_img

STICKER = 320
STICKER_LIMIT = 500 * 1024


def png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def st_lycoris(t: float) -> Image.Image:
    im = canvas(STICKER)
    paste_center(im, flower(int(STICKER * 0.86), t, 5), STICKER / 2, STICKER / 2)
    im = outline(im, 9)
    d = ImageDraw.Draw(im)
    for p in art.petals(STICKER, STICKER, 5, seed=4):
        p.draw(d, t)
    return im


def st_seal(t: float) -> Image.Image:
    im = canvas(STICKER)
    # штамп «падает» и отпечатывается, потом держится
    k = 1.0 if t > 0.25 else 1.35 - 0.35 * (t / 0.25)
    seal = hanko(int(STICKER * 0.62 * k)).rotate(-8, resample=Image.BICUBIC, expand=True)
    if t < 0.25:
        seal = art._with_opacity(seal, 0.3 + 0.7 * t / 0.25)
    paste_center(im, seal, STICKER / 2, STICKER * 0.52)
    sprig = fit(art.lycoris(), STICKER * 0.38, STICKER * 0.38)
    im.alpha_composite(sprig, (int(STICKER * 0.56), int(STICKER * 0.04)))
    return outline(im, 9)


def _reveal(img: Image.Image, p: float) -> Image.Image:
    """Прорисовка надписи кистью слева направо."""
    if p >= 1:
        return img
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rectangle((0, 0, int(img.width * p), img.height), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(6))
    out = img.copy()
    out.putalpha(ImageChops.darker(img.split()[3], m))
    return out


def st_text(word: str, color, under: str | None = None):
    big = fit(text_img(word, FONT_JP, 160, color + (255,)), STICKER * 0.9, STICKER * 0.45)
    small = fit(text_img(under, FONT_DISPLAY, 70, RED + (255,)), STICKER * 0.6, STICKER * 0.16) if under else None

    def make(t: float) -> Image.Image:
        im = canvas(STICKER)
        paste_center(im, _reveal(big, min(1.0, t / 0.45)), STICKER / 2, STICKER * 0.44)
        if small is not None and t > 0.45:
            paste_center(im, art._with_opacity(small, min(1.0, (t - 0.45) / 0.15)),
                         STICKER / 2, STICKER * 0.72)
        sprig = fit(art.lycoris(), STICKER * 0.3, STICKER * 0.3)
        im.alpha_composite(sprig, (int(STICKER * 0.66), int(STICKER * 0.02)))
        return outline(im, 8)
    return make


_thanks_text = st_text("ありがとう", BLACK, "thank you")


def st_thanks(t: float) -> Image.Image:
    im = _thanks_text(1.0)
    for x, y, k in ((0.10, 0.70, 0.13), (0.78, 0.74, 0.10), (0.84, 0.56, 0.07)):  # сердечки
        h = outline(heart(int(STICKER * k)), 4)
        im.alpha_composite(h, (int(STICKER * x), int(STICKER * y)))
    return im


def st_gg(t: float) -> Image.Image:
    im = canvas(STICKER)
    im.alpha_composite(art.enso(STICKER, -math.pi / 2 + t * math.tau))
    gg = fit(text_img("GG", FONT_DISPLAY, 200, RED + (255,)), STICKER * 0.5, STICKER * 0.38)
    s = 1 + 0.06 * math.sin(t * math.tau)
    gg = gg.resize((int(gg.width * s), int(gg.height * s)), Image.LANCZOS)
    paste_center(im, gg, STICKER / 2, STICKER / 2 + 6)
    return outline(im, 8)


def moon(size: int) -> Image.Image:
    ss = 3
    S = size * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, S, S), fill=RED + (255,))
    d.ellipse((S * 0.30, -S * 0.08, S * 1.18, S * 0.80), fill=(0, 0, 0, 0))
    return im.resize((size, size), Image.LANCZOS)


def st_night(t: float) -> Image.Image:
    im = st_text("おやすみ", BLACK, "good night")(1.0)
    im.alpha_composite(outline(moon(int(STICKER * 0.24)), 5), (int(STICKER * 0.06), int(STICKER * 0.06)))
    d = ImageDraw.Draw(im)
    for x, y, r in ((0.80, 0.84, 7), (0.16, 0.80, 5), (0.88, 0.62, 4)):  # звёздочки
        cx, cy = STICKER * x, STICKER * y
        d.polygon([(cx, cy - r * 2), (cx + r * 0.5, cy - r * 0.5), (cx + r * 2, cy), (cx + r * 0.5, cy + r * 0.5),
                   (cx, cy + r * 2), (cx - r * 0.5, cy + r * 0.5), (cx - r * 2, cy), (cx - r * 0.5, cy - r * 0.5)],
                  fill=RED + (255,))
    return im


STICKERS = [  # имя, описание, связанный эмодзи (тег Discord), функция, момент кадра
    ("youkoso", "ようこそ — добро пожаловать", "👋", st_text("ようこそ", RED, "welcome"), 1.0),
    ("arigatou", "ありがとう — спасибо", "❤️", st_thanks, 1.0),
    ("gg", "GG", "🎮", st_gg, 0.92),
    ("oyasumi", "おやすみ — спокойной ночи", "🌙", st_night, 1.0),
]

# имена прошлых стикеров — их удаляет /stickers replace:True
OLD_NAMES = {"lycoris", "xiii seal", "ghoul"}


def file_name(name: str) -> str:
    return f"{name.replace(' ', '_')}.png"


def generate() -> list[tuple[str, int]]:
    """Рисует стикеры в assets/generated/stickers. Возвращает список файлов с размерами."""
    s_dir = art.OUT / "stickers"
    s_dir.mkdir(parents=True, exist_ok=True)
    report = []
    for name, _, _, make, moment in STICKERS:
        data = png(make(moment))
        (s_dir / file_name(name)).write_bytes(data)
        report.append((file_name(name), len(data)))
    return report
