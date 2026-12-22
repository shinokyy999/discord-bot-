"""Стикеры сервера в бело-красном стиле: статичные PNG 320×320 (лимит Discord 512 КБ).

У каждого белая обводка, как у вырезанной наклейки. Общие инструменты рисования — в emojis.py.
Файлы кладутся в assets/generated/stickers; загрузить на сервер — командой /stickers.
"""
from __future__ import annotations

import io
import math
import random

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


# имя, описание, связанный эмодзи (тег Discord), функция кадра, кадров, мс на кадр
def ghoul_eye(size: int) -> Image.Image:
    """Круглый значок: белая «кожа», глаз гуля (чёрный белок, алая радужка), прожилки и капля."""
    ss = 3
    S = size * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, S, S), fill=(250, 247, 243, 255))
    d.ellipse((S * 0.03, S * 0.03, S * 0.97, S * 0.97), outline=RED + (255,), width=int(S * 0.018))
    cx, cy = S / 2, S * 0.47
    ew, eh = S * 0.36, S * 0.17
    rnd = random.Random(6)
    # прожилки от уголков глаза
    for side in (-1, 1):
        for i in range(6):
            x, y = cx + side * ew * 0.96, cy + (i - 2.5) * eh * 0.18
            ang = (0 if side > 0 else math.pi) + (i - 2.5) * 0.32 + rnd.uniform(-0.15, 0.15)
            width = S * 0.010
            for _ in range(rnd.randint(4, 6)):
                L = S * rnd.uniform(0.02, 0.035)
                nx, ny = x + math.cos(ang) * L, y + math.sin(ang) * L
                d.line((x, y, nx, ny), fill=RED + (200,), width=max(2, int(width)))
                x, y, ang, width = nx, ny, ang + rnd.uniform(-0.5, 0.5), width * 0.78
    # миндалевидная форма с острыми уголками
    pts = []
    for i in range(120):
        u = -1 + 2 * i / 119
        pts.append((cx + ew * u, cy - eh * (1 - u * u) ** 1.1))
    for i in range(120):
        u = 1 - 2 * i / 119
        pts.append((cx + ew * u, cy + eh * 0.8 * (1 - u * u) ** 1.1))
    eye = Image.new("RGBA", im.size, (0, 0, 0, 0))
    e = ImageDraw.Draw(eye)
    e.polygon(pts, fill=(12, 8, 10, 255))
    r = eh * 0.95
    for k in range(40, 0, -1):
        rr = r * k / 40
        c = tuple(int(a + (b - a) * (1 - k / 40)) for a, b in zip((110, 0, 10), (255, 36, 52)))
        e.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=c + (255,))
    rp = r * 0.30
    e.ellipse((cx - rp, cy - rp, cx + rp, cy + rp), fill=(8, 0, 2, 255))
    e.ellipse((cx - r * 0.50, cy - r * 0.58, cx - r * 0.22, cy - r * 0.30), fill=(255, 255, 255, 230))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    im.paste(eye, mask=mask)
    # веко — тонкий мазок кистью сверху
    d = ImageDraw.Draw(im)
    d.line(pts[:120], fill=(12, 8, 10, 255), width=int(S * 0.016), joint="curve")
    # капля крови
    dx, dy = cx + ew * 0.12, cy + eh * 0.72
    d.line((dx, dy, dx, dy + S * 0.13), fill=RED + (255,), width=int(S * 0.014))
    rr = S * 0.022
    d.ellipse((dx - rr, dy + S * 0.13 - rr, dx + rr, dy + S * 0.13 + rr * 1.5), fill=RED + (255,))
    return im.resize((size, size), Image.LANCZOS)


def ghoul_manga(size: int) -> Image.Image:
    """Гуль XIII анфас в манга-стиле (свой персонаж): чёрные волосы с алыми кончиками,
    один глаз какугана со свечением, ухмылка, воротник-маска с XIII."""
    INK = (16, 12, 14, 255)
    SKIN = (246, 241, 238, 255)
    ss = 3
    S = size * ss
    X = lambda v: v * S  # noqa: E731
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(21)
    LW = int(S * 0.008)

    # --- воротник-маска (снизу)
    d.polygon([(X(0.18), X(1.0)), (X(0.24), X(0.80)), (X(0.38), X(0.74)), (X(0.62), X(0.74)),
               (X(0.76), X(0.80)), (X(0.82), X(1.0))], fill=INK)
    # шея
    d.polygon([(X(0.40), X(0.62)), (X(0.60), X(0.62)), (X(0.58), X(0.78)), (X(0.42), X(0.78))], fill=SKIN)
    d.polygon([(X(0.40), X(0.66)), (X(0.60), X(0.66)), (X(0.58), X(0.78)), (X(0.42), X(0.78))], fill=(200, 192, 190, 255))
    # складки воротника поверх шеи
    d.polygon([(X(0.30), X(0.78)), (X(0.50), X(0.71)), (X(0.70), X(0.78)), (X(0.66), X(0.84)), (X(0.34), X(0.84))], fill=INK)
    for i in range(4):
        y = 0.86 + i * 0.035
        d.line((X(0.28 + i * 0.01), X(y), X(0.72 - i * 0.01), X(y - 0.005)), fill=(60, 52, 56, 255), width=LW)

    # --- волосы сзади: силуэт с шипами
    cx, cy = X(0.5), X(0.36)
    back = []
    n = 30
    for i in range(n + 1):
        t = math.pi * 0.95 + i / n * math.pi * 1.10
        r = X(0.30) * (1.0 if i % 2 else 1.10 + rnd.uniform(0, 0.08))
        back.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    # пряди по бокам, свисают до скул
    back += [(X(0.80), X(0.46)), (X(0.77), X(0.60)), (X(0.73), X(0.50)), (X(0.70), X(0.58)),
             (X(0.30), X(0.58)), (X(0.27), X(0.50)), (X(0.23), X(0.60)), (X(0.20), X(0.46))]
    d.polygon(back, fill=INK)

    # --- лицо: узкий овал с острым подбородком
    face = []
    for i in range(160):
        t = i / 160 * math.tau
        y = math.sin(t)
        a = X(0.205) * (1 - 0.32 * max(0, y) ** 1.6)
        b = X(0.255) * (1.18 if y > 0 else 1)
        face.append((X(0.5) + a * math.cos(t), X(0.43) + b * y))
    d.polygon(face, fill=SKIN)
    # тень на половине лица
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.polygon([(X(0.29), X(0.30)), (X(0.47), X(0.30)), (X(0.44), X(0.50)), (X(0.49), X(0.58)),
                (X(0.47), X(0.72)), (X(0.30), X(0.60))], fill=(150, 140, 145, 120))
    shade = shade.filter(ImageFilter.GaussianBlur(S * 0.012))
    fm = Image.new("L", im.size, 0)
    ImageDraw.Draw(fm).polygon(face, fill=255)
    im.paste(Image.alpha_composite(im, shade), mask=fm)
    d = ImageDraw.Draw(im)
    d.line(face + face[:1], fill=INK, width=LW, joint="curve")

    # --- глаза
    def eye(ex, ey, kakugan):
        w, h = X(0.065), X(0.024)
        pts = []
        for i in range(60):
            u = -1 + 2 * i / 59
            pts.append((ex + w * u, ey - h * (1 - u * u) ** 0.9 - h * 0.25 * u))
        for i in range(60):
            u = 1 - 2 * i / 59
            pts.append((ex + w * u, ey + h * 0.7 * (1 - u * u) ** 0.9 - h * 0.25 * u))
        d.polygon(pts, fill=INK if kakugan else (255, 255, 255, 255))
        r = h * 1.15
        if kakugan:
            glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse((ex - r * 2.4, ey - r * 2.4, ex + r * 2.4, ey + r * 2.4), fill=RED + (150,))
            im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(S * 0.02)))
            dd = ImageDraw.Draw(im)
            dd.polygon(pts, fill=INK)
            dd.ellipse((ex - r, ey - r, ex + r, ey + r), fill=(255, 30, 50, 255))
            dd.ellipse((ex - r * 0.55, ey - r * 0.55, ex + r * 0.55, ey + r * 0.55), fill=INK)
            dd.ellipse((ex - r * 0.3, ey - r * 0.3, ex + r * 0.3, ey + r * 0.3), fill=(255, 30, 50, 255))
        else:
            ImageDraw.Draw(im).ellipse((ex - r, ey - r, ex + r, ey + r), fill=(70, 64, 68, 255))
            ImageDraw.Draw(im).ellipse((ex - r * 0.35, ey - r * 0.35, ex + r * 0.35, ey + r * 0.35), fill=INK)
        dd = ImageDraw.Draw(im)
        dd.line(pts[:60], fill=INK, width=int(LW * 2.2), joint="curve")  # верхнее веко
        dd.line(pts[60:], fill=INK, width=max(2, LW // 2), joint="curve")
        return dd

    eye(X(0.41), X(0.455), False)
    d = eye(X(0.59), X(0.455), True)
    # прожилки у какугана
    for i in range(7):
        x, y = X(0.645), X(0.44) + i * X(0.008)
        ang = -0.6 + i * 0.25
        w = S * 0.004
        for _ in range(4):
            L = S * rnd.uniform(0.012, 0.022)
            nx, ny = x + math.cos(ang) * L, y + math.sin(ang) * L
            d.line((x, y, nx, ny), fill=RED + (220,), width=max(2, int(w)))
            x, y, ang, w = nx, ny, ang + rnd.uniform(-0.5, 0.5), w * 0.8
    # брови — острые
    d.polygon([(X(0.34), X(0.405)), (X(0.47), X(0.415)), (X(0.46), X(0.425)), (X(0.35), X(0.418))], fill=INK)
    d.polygon([(X(0.66), X(0.395)), (X(0.53), X(0.415)), (X(0.54), X(0.425)), (X(0.65), X(0.41))], fill=INK)
    # нос
    d.line((X(0.505), X(0.50), X(0.515), X(0.555), X(0.495), X(0.565)), fill=INK, width=LW, joint="curve")
    # ухмылка с зубами
    mouth = [(X(0.40), X(0.605)), (X(0.46), X(0.625)), (X(0.54), X(0.625)), (X(0.62), X(0.595))]
    low = [(X(0.62), X(0.595)), (X(0.55), X(0.645)), (X(0.46), X(0.645)), (X(0.40), X(0.605))]
    d.polygon(mouth + low, fill=(255, 255, 255, 255))
    d.line(mouth, fill=INK, width=int(LW * 1.4), joint="curve")
    d.line(low, fill=INK, width=LW, joint="curve")
    for x in (0.47, 0.51, 0.55):
        d.line((X(x), X(0.627), X(x + 0.004), X(0.642)), fill=(120, 110, 115, 255), width=max(2, LW // 2))
    d.line((X(0.62), X(0.595), X(0.635), X(0.58)), fill=INK, width=LW)  # уголок вверх
    # тёмные потёки на щеке (как кровь тушью)
    for x0, y0, L in ((0.36, 0.50, 0.09), (0.385, 0.52, 0.06), (0.34, 0.54, 0.05), (0.63, 0.50, 0.07)):
        pts = [(X(x0), X(y0)), (X(x0 + 0.012), X(y0 + 0.004)), (X(x0 + 0.006), X(y0 + L))]
        d.polygon(pts, fill=(60, 8, 14, 230))

    # --- чёлка: длинные острые пряди поверх лба, одна закрывает часть глаза
    def strand(x_top, y_top, x_tip, y_tip, w, red_tip=False):
        p = [(X(x_top - w), X(y_top)), (X(x_top + w), X(y_top)), (X(x_tip), X(y_tip))]
        d.polygon(p, fill=INK)
        if red_tip:
            k = 0.45
            q = [(X(x_tip + (x_top - w - x_tip) * k), X(y_tip + (y_top - y_tip) * k)),
                 (X(x_tip + (x_top + w - x_tip) * k), X(y_tip + (y_top - y_tip) * k)), (X(x_tip), X(y_tip))]
            d.polygon(q, fill=RED + (255,))

    strands = [  # x_top, y_top, x_tip, y_tip, ширина, алый кончик
        (0.30, 0.18, 0.27, 0.46, 0.05, False), (0.36, 0.16, 0.33, 0.43, 0.05, True),
        (0.42, 0.15, 0.40, 0.40, 0.05, False), (0.47, 0.15, 0.47, 0.47, 0.045, True),
        (0.53, 0.15, 0.55, 0.39, 0.05, False), (0.58, 0.16, 0.62, 0.43, 0.05, True),
        (0.64, 0.17, 0.69, 0.40, 0.05, False), (0.70, 0.20, 0.74, 0.47, 0.045, False),
        (0.25, 0.22, 0.22, 0.56, 0.04, False), (0.75, 0.24, 0.79, 0.58, 0.04, True),
        (0.40, 0.16, 0.44, 0.50, 0.03, False),  # прядь через глаз
    ]
    for st in strands:
        strand(*st)
    # «XIII» на воротнике
    f = art.font(FONT_DISPLAY, int(S * 0.075))
    d.text((X(0.5), X(0.92)), "XIII", font=f, fill=RED + (255,), anchor="mm")
    return im.resize((size, size), Image.LANCZOS)


def st_ghoul(t: float) -> Image.Image:
    im = canvas(STICKER)
    paste_center(im, ghoul_manga(int(STICKER * 0.94)), STICKER / 2, STICKER / 2)
    return outline(im, 9)


STICKERS = [  # имя, описание, связанный эмодзи (тег Discord), функция, момент кадра
    ("youkoso", "ようこそ — добро пожаловать", "👋", st_text("ようこそ", RED, "welcome"), 1.0),
    ("arigatou", "ありがとう — спасибо", "❤️", st_thanks, 1.0),
    ("gg", "GG", "🎮", st_gg, 0.92),
    ("oyasumi", "おやすみ — спокойной ночи", "🌙", st_night, 1.0),
    ("ghoul", "Гуль XIII", "🩸", st_ghoul, 1.0),
]

# имена прошлых (анимированных) стикеров — их удаляет /stickers replace:True
OLD_NAMES = {"lycoris", "xiii seal"}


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
