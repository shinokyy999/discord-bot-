"""Правила сервера XIII. Текст правь здесь, потом запусти /setup — панель обновится.

В тексте можно писать {канал}, чтобы бот подставил ссылку на канал:
{general} {lfg} {clips} {memes} {commands} {tickets} {news} {anketa} {roles}
"""
from __future__ import annotations

import discord

from core import RED, WHITE, BLACK, DEEP, FOOTER, channel

# раздел: (имя файла плашки, кандзи на печати, название, цвет, [правила])
SECTIONS = [
    ("chat", "話", "chat", RED, [
        "Уважай участников — без оскорблений и токсичности",
        "Без травли и дискриминации",
        "Без спама, флуда и капса",
        "Не пингуй `@everyone`, роли и персонал без причины",
        "Пиши по теме канала",
    ]),
    ("content", "映", "content", WHITE, [
        "Без 18+ и шок-контента",
        "Реклама — только с разрешения персонала",
        "Спойлеры — под `||спойлер||`",
    ]),
    ("voice", "声", "voice", BLACK, [
        "Без саундпадов, крика и музыки на фоне",
        "Не мешай другим общаться и играть",
    ]),
    ("safety", "守", "safety", DEEP, [
        "Не публикуй личные данные — свои и чужие",
        "Без скама, читов и подозрительных ссылок",
        "Обход бана с другого аккаунта — бан всех аккаунтов",
        "Ник и аватар — без оскорблений и 18+",
    ]),
    ("general", "律", "general", RED, [
        "Споры с решениями персонала — только через {tickets}",
        "Соблюдай [правила Discord](https://discord.com/guidelines)",
    ]),
]

PUNISH = "⚠️ предупреждение  ⁝  🔇 мут  ⁝  👢 кик  ⁝  ⛔ бан"

CHANNEL_KEYS = {"general": "general_channel", "lfg": "lfg_channel", "clips": "media_channel",
                "memes": "memes_channel", "commands": "commands_channel", "news": "news_channel",
                "tickets": "ticket_panel_channel", "anketa": "verify_channel", "roles": "roles_channel"}


def _emoji(g: discord.Guild, name: str, fallback: str) -> str:
    e = discord.utils.get(g.emojis, name=name)
    return str(e) if e else fallback


def _links(g: discord.Guild) -> dict[str, str]:
    out = {}
    for k, key in CHANNEL_KEYS.items():
        ch = channel(g, key)
        out[k] = ch.mention if ch else f"#{k}"
    return out


HEADER = "header_rules.gif"
FOOTER_IMG = "rules_footer.png"
PUNISH_STRIP = ("punish", "罰", "punishments")


def _strip_name(key: str) -> str:
    return f"rules_{key}.png"


def files() -> list[discord.File]:
    """Картинки для сообщения правил; плашки дорисовываются, если их ещё нет."""
    import art
    for key, jp, title, *_ in [*SECTIONS, PUNISH_STRIP]:
        path = art.OUT / _strip_name(key)
        if not path.exists():
            path.write_bytes(art.section_strip(title, jp))
    if not (art.OUT / FOOTER_IMG).exists():
        (art.OUT / FOOTER_IMG).write_bytes(art.rules_footer())
    names = [HEADER, *(_strip_name(k) for k, *_ in [*SECTIONS, PUNISH_STRIP]), FOOTER_IMG]
    return [discord.File(art.OUT / n, filename=n) for n in names]


def _strip(key: str):
    return discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{_strip_name(key)}"))


def build(g: discord.Guild) -> discord.ui.LayoutView:
    """Правила одним сообщением: шапка, плашки разделов (рукописный шрифт), текст правил.

    Отправлять так: channel.send(view=build(g), files=files())
    """
    ui = discord.ui
    links = _links(g)
    card = ui.Container(accent_colour=RED)
    card.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{HEADER}")))
    card.add_item(ui.TextDisplay("-# находясь на сервере, ты соглашаешься с правилами"))
    n = 0
    for key, _jp, _title, _color, items in SECTIONS:
        card.add_item(_strip(key))
        lines = []
        for rule in items:
            n += 1
            lines.append(f"**{n:02d}** ⁝ {rule.format(**links)}")
        card.add_item(ui.TextDisplay("\n".join(lines)))
    card.add_item(_strip(PUNISH_STRIP[0]))
    card.add_item(ui.TextDisplay(PUNISH))
    card.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{FOOTER_IMG}")))
    view = ui.LayoutView(timeout=None)
    view.add_item(card)
    return view
