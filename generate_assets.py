"""Генерирует анимированные GIF-ассеты сервера в assets/generated/.

Запуск:  python generate_assets.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "bot"))
import art  # noqa: E402

HEADERS = {
    "welcome": ("Welcome", "ようこそ"),
    "rules": ("Rules", "規則"),
    "roles": ("Roles", "役割"),
    "verify": ("Verify", "認証"),
    "tickets": ("Support", "支援"),
    "news": ("News", "お知らせ"),
    "stream": ("Stream", "配信"),
}


def save(name: str, data: bytes):
    path = art.OUT / name
    path.write_bytes(data)
    print(f"  ✓ {name:<24} {len(data) / 1024:7.0f} КБ")


def main():
    art.OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print("Генерация ассетов XIII…")
    save("server_icon.gif", art.server_icon())
    gif, png = art.bot_avatar()
    save("bot_avatar.gif", gif)
    save("bot_avatar.png", png)
    gif, png = art.bot_avatar(light=False)
    save("bot_avatar_dark.gif", gif)
    save("bot_avatar_dark.png", png)
    save("server_banner.gif", art.server_banner())
    save("server_banner_dark.gif", art.server_banner(light=False))
    save("invite_splash.png", art.invite_splash())
    save("divider.gif", art.divider())
    for key, (title, jp) in HEADERS.items():
        save(f"header_{key}.gif", art.header_banner(title, jp))
    save("welcome_preview.gif", art.welcome_card("Newcomer", None, 1, "XIII"))
    import rules as rules_text
    for f in rules_text.files():
        print(f"  ✓ {f.filename}")
    import stickers
    for name, size in stickers.generate():
        print(f"  ✓ stickers/{name:<24} {size / 1024:5.0f} КБ")
    import emojis
    for name, size in emojis.generate():
        print(f"  ✓ emojis/{name:<24} {size / 1024:5.0f} КБ")
    print(f"Готово за {time.time() - t0:.1f} с → {art.OUT}")


if __name__ == "__main__":
    main()
