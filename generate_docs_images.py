"""Картинки для README → docs/images/.

Рисуются только собственной графикой бота: папка assets/source не используется,
чтобы чужие изображения не попали в репозиторий.

Запуск:  python generate_docs_images.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "bot"))
import art  # noqa: E402

art.SRC = ROOT / "docs" / "_no_source"  # такой папки нет → бот рисует цветок и узоры сам
import stickers  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / "docs" / "images"


def sticker_sheet(cell: int = 190, gap: int = 10) -> Image.Image:
    items = stickers.STICKERS
    sheet = Image.new("RGBA", (len(items) * (cell + gap) + gap, cell + 2 * gap), (49, 51, 56, 255))
    for i, (_, _, _, draw, moment) in enumerate(items):
        img = draw(moment).convert("RGBA")
        img.thumbnail((cell, cell), Image.LANCZOS)
        x = gap + i * (cell + gap) + (cell - img.width) // 2
        sheet.alpha_composite(img, (x, gap + (cell - img.height) // 2))
    return sheet.convert("RGB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "banner.gif": art.server_banner(800, 450, 32, light=False),
        "welcome.gif": art.welcome_card("Newcomer", None, 13, "XIII"),
        "header_rules.gif": art.header_banner("Rules", "規則", 800, 200, 28),
        "header_support.gif": art.header_banner("Support", "支援", 800, 200, 28),
    }
    for name, data in files.items():
        (OUT / name).write_bytes(data)
    sticker_sheet().save(OUT / "stickers.png", optimize=True)
    for f in sorted(OUT.iterdir()):
        print(f"  ✓ {f.name:<20} {f.stat().st_size / 1024:6.0f} КБ")


if __name__ == "__main__":
    main()
