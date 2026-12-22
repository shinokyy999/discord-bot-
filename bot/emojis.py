"""Эмодзи сервера в бело-красном стиле: PNG/GIF 128×128 (лимит Discord 256 КБ).

У каждого белая обводка. Файлы кладутся в assets/generated/emojis;
загрузить на сервер — командой /emojis.
"""
from __future__ import annotations

import io
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import art
from art import BLACK, DEEP_RED, RED, WHITE, FONT_DISPLAY, FONT_JP, font

EMOJI = 128
EMOJI_LIMIT = 250 * 1024


# ---------------------------------------------------------------- инструменты

def canvas(size: int) -> Image.Image:
    return Image.new("RGBA", (size, size), (0, 0, 0, 0))


def outline(img: Image.Image, px: int, color=(255, 255, 255)) -> Image.Image:
    """Белая обводка вокруг непрозрачной части — эффект наклейки."""
    a = img.split()[3].point(lambda v: 255 if v > 40 else 0)
    k = px * 2 + 1
    a = a.filter(ImageFilter.MaxFilter(k if k % 2 else k + 1)).filter(ImageFilter.GaussianBlur(px * 0.25))
    base = Image.new("RGBA", img.size, color + (0,))
    base.putalpha(a)
    # лёгкая тень, чтобы наклейка читалась и на белом фоне Discord
    shadow = Image.new("RGBA", img.size, (60, 0, 8, 0))
    shadow.putalpha(a.filter(ImageFilter.GaussianBlur(px)).point(lambda v: v * 35 // 100))
    out = canvas(img.width)
    out.alpha_composite(shadow, (0, max(1, px // 3)))
    out.alpha_composite(base)
    out.alpha_composite(img)
    return out


def text_img(text: str, candidates: list[str], size: int, fill) -> Image.Image:
    f = font(candidates, size)
    x0, y0, x1, y1 = ImageDraw.Draw(canvas(1)).textbbox((0, 0), text, font=f)
    im = Image.new("RGBA", (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, 2 - y0), text, font=f, fill=fill)
    return im


def fit(img: Image.Image, w: int, h: int) -> Image.Image:
    k = min(w / img.width, h / img.height)
    return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)


def paste_center(dst: Image.Image, src: Image.Image, cx: float, cy: float):
    dst.alpha_composite(src, (int(cx - src.width / 2), int(cy - src.height / 2)))


def heart(size: int, color=RED) -> Image.Image:
    ss = 4
    S = size * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    pts = []
    for i in range(200):
        t = i / 200 * math.tau
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((S / 2 + x * S / 36, S / 2 + y * S / 36 - S * 0.03))
    d = ImageDraw.Draw(im)
    d.polygon(pts, fill=color + (255,))
    # блик
    d.ellipse((S * 0.26, S * 0.26, S * 0.38, S * 0.36), fill=(255, 255, 255, 110))
    return im.resize((size, size), Image.LANCZOS)


def hanko(size: int, text: str = "XIII") -> Image.Image:
    """Красная печать-ханко с неровными краями и белым текстом."""
    ss = 3
    S = size * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = S * 0.08
    d.rounded_rectangle((pad, pad, S - pad, S - pad), radius=S * 0.12, fill=RED + (255,))
    # потёртости штампа
    rnd = random.Random(13)
    for _ in range(60):
        x, y = rnd.uniform(pad, S - pad), rnd.uniform(pad, S - pad)
        r = rnd.uniform(S * 0.004, S * 0.015)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(0, 0, 0, 0))
    d.rounded_rectangle((pad * 1.9, pad * 1.9, S - pad * 1.9, S - pad * 1.9), radius=S * 0.08,
                        outline=(255, 255, 255, 230), width=int(S * 0.018))
    t = fit(text_img(text, FONT_DISPLAY, int(S * 0.5), (255, 255, 255, 255)), S * 0.62, S * 0.5)
    paste_center(im, t, S / 2, S / 2 + S * 0.02)
    return im.resize((size, size), Image.LANCZOS)


def brush_x(size: int) -> Image.Image:
    im = canvas(size * 2)
    for ang, seed in ((45, 3), (-45, 7)):
        line = art.brush_line(int(size * 1.5), 1.0, max(4, size // 14), seed=seed)
        line = line.rotate(ang, resample=Image.BICUBIC, expand=True)
        paste_center(im, line, size, size)
    bb = im.getbbox()
    return fit(im.crop(bb), size, size)


def flower(size: int, t: float = 0.0, amp: float = 4) -> Image.Image:
    fl = art.swaying_flower(int(size * 1.15), t, amp)
    return fit(fl, size, size)


def gif_alpha(frames: list[Image.Image], duration: int) -> bytes:
    """GIF с прозрачностью (для анимированных эмодзи)."""
    pal = []
    for f in frames:
        a = f.split()[3]
        rgb = Image.new("RGB", f.size, (255, 255, 255))
        rgb.paste(f, mask=a)
        p = rgb.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        p.paste(255, mask=a.point(lambda v: 255 if v < 110 else 0))
        pal.append(p)
    buf = io.BytesIO()
    pal[0].save(buf, "GIF", save_all=True, append_images=pal[1:], duration=duration, loop=0,
                transparency=255, disposal=2, optimize=False)
    return buf.getvalue()


def png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------- эмодзи

def em(img: Image.Image, pad: float = 0.84, line: int = 5) -> Image.Image:
    im = canvas(EMOJI)
    paste_center(im, fit(img, EMOJI * pad, EMOJI * pad), EMOJI / 2, EMOJI / 2)
    return outline(im, line)


def kanji(ch: str, fill, stroke=None) -> Image.Image:
    f = font(FONT_JP, 110)
    im = canvas(EMOJI)
    ImageDraw.Draw(im).text((EMOJI / 2, EMOJI / 2), ch, font=f, fill=fill + (255,), anchor="mm",
                            stroke_width=4 if stroke else 0, stroke_fill=(stroke + (255,)) if stroke else None)
    return im


def petal_img() -> Image.Image:
    im = canvas(EMOJI)
    d = ImageDraw.Draw(im)
    pts = []
    for i in range(40):
        u = i / 39 * math.pi
        pts.append((EMOJI / 2 + math.cos(u) * EMOJI * 0.42, EMOJI / 2 + math.sin(u) * EMOJI * 0.16 - EMOJI * 0.04))
    for i in range(40):
        u = math.pi - i / 39 * math.pi
        pts.append((EMOJI / 2 + math.cos(u) * EMOJI * 0.42, EMOJI / 2 - math.sin(u) * EMOJI * 0.08 - EMOJI * 0.04))
    d.polygon(pts, fill=RED + (255,))
    return im.rotate(-30, resample=Image.BICUBIC)


def dot(color) -> Image.Image:
    im = canvas(EMOJI)
    r = EMOJI * 0.22
    ImageDraw.Draw(im).ellipse((EMOJI / 2 - r, EMOJI / 2 - r, EMOJI / 2 + r, EMOJI / 2 + r), fill=color + (255,))
    return im


def line_piece() -> Image.Image:
    im = canvas(EMOJI)
    ln = art.brush_line(EMOJI, 1.0, 8, seed=5)
    paste_center(im, ln, EMOJI / 2, EMOJI / 2)
    return im


def static_emojis() -> dict[str, bytes]:
    return {
        "xiii_lycoris": png(em(art.lycoris(), 0.9)),
        "xiii_seal": png(em(hanko(256), 0.9)),
        "xiii_heart": png(em(heart(256), 0.86)),
        "xiii_petal": png(em(petal_img(), 1.0)),
        "xiii_enso": png(em(art.enso(256, -math.pi / 2 + 0.6), 0.95)),
        "xiii_x": png(em(brush_x(256), 0.8)),
        "xiii_aka": png(em(kanji("赤", RED), 1.0)),
        "xiii_shiro": png(em(kanji("白", WHITE, stroke=RED), 1.0)),
        "xiii_kuro": png(em(kanji("黒", BLACK), 1.0)),
        "xiii_dot_red": png(em(dot(RED), 1.0, 4)),
        "xiii_dot_white": png(outline(dot(WHITE), 4, RED)),  # белая точка с красной каймой
        "xiii_line": png(line_piece()),
    }


def animated_emojis() -> dict[str, bytes]:
    n = 16
    sway = [em(flower(256, i / n, 6), 0.95) for i in range(n)]
    beat = []
    for i in range(n):
        s = 0.78 + 0.12 * max(0, math.sin(i / n * math.tau * 2)) ** 3
        beat.append(em(heart(256), s))
    spin = [em(art.enso(256, -math.pi / 2 + i / n * math.tau), 0.95) for i in range(n)]
    return {
        "xiii_lycoris_sway": gif_alpha(sway, 110),
        "xiii_heartbeat": gif_alpha(beat, 80),
        "xiii_enso_spin": gif_alpha(spin, 90),
    }


def generate() -> list[tuple[str, int]]:
    """Рисует эмодзи в assets/generated/emojis. Возвращает список файлов с размерами."""
    e_dir = art.OUT / "emojis"
    e_dir.mkdir(parents=True, exist_ok=True)
    report = []
    for name, data in {**static_emojis(), **animated_emojis()}.items():
        ext = "gif" if data[:3] == b"GIF" else "png"
        path = e_dir / f"{name}.{ext}"
        path.write_bytes(data)
        report.append((path.name, len(data)))
    return report
