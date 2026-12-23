"""/setup — разворачивает оформленный сервер XIII за одну команду.

Ничего не удаляет: существующие роли/каналы с теми же названиями переиспользуются.
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from core import ASSETS, asset, channel, embed, fail, ok, role, store, RED, DEEP, WHITE, BLACK
import anketa
import rules as rules_text
from views import PING_ROLES, RolesView, TicketPanelView, StreamerView, VerifyView, TWITCH_URL

P = discord.PermissionOverwrite

# Права выдаются явно, а не берутся из роли @everyone: если у неё что-то отключено,
# новички всё равно смогут читать, писать и заходить в голосовые.
READ = dict(view_channel=True, read_message_history=True, use_application_commands=True,
            create_instant_invite=True)  # приглашать друзей может каждый
CHAT = dict(READ, send_messages=True, embed_links=True, attach_files=True, add_reactions=True,
            use_external_emojis=True, send_messages_in_threads=True)
VOICE = dict(connect=True, speak=True, stream=True, use_voice_activation=True, use_soundboard=True)
BOT = dict(CHAT, manage_messages=True, manage_channels=True, connect=True, move_members=True,
           manage_roles=True)

ROLES = [  # ключ, название, цвет, отображать отдельно, права
    ("admin_role", "⁝ xiii · overlord﹒𓆩♱𓆪", RED, True, discord.Permissions(administrator=True)),
    ("staff_role", "⁝ keeper﹒⊰⊱", DEEP, True, discord.Permissions(
        kick_members=True, ban_members=True, moderate_members=True, manage_messages=True,
        manage_nicknames=True, mute_members=True, move_members=True, view_audit_log=True)),
    # выдаётся вручную; открывает войсы из STREAMER_ONLY
    ("streamer_role", "⁝ streamer﹒⊚", 0x9146FF, True, discord.Permissions.none()),
    # выдаётся всем при входе; стоит в самом низу, поэтому её цвет виден, только если других нет
    ("member_role", "⁝ botik﹒୨୧", 0xE8DCD6, True, discord.Permissions.none()),
]

# Названия категорий и каналов. Меняй как хочешь и запускай /setup — бот переименует
# существующие каналы (по сохранённым ID), дублей не будет.
# В текстовых каналах обычный пробел Discord превращает в «-», поэтому вместо него
# стоит невидимый символ «⠀» (U+2800). В категориях и голосовых пробелы можно.
_ = "⠀"
TOP, MID, END, ALT = "╭", "┊", "╰", "⤷"   # «дерево» каналов
# символы взяты из шаблонов emojicombos.com/discord-template


def cat(no: int, title: str, left: str, right: str) -> str:
    return f"{left} {no:03d} ⌗ {title} {right}"


def ch(tree: str, emoji: str, name: str, tail: str) -> str:
    """emoji не выводится в название — оставлен, чтобы помнить, какой канал какой."""
    return f"{tree}{_}⁝{_}{name}﹒{tail}"


def vc(tree: str, emoji: str, name: str, tail: str) -> str:
    return f"{tree} ⁝ {name}﹒{tail}"


def _ch_emoji(tree, emoji, name, tail):  # прошлый вариант — с эмодзи
    return f"{tree}{_}⁝{_}{emoji}﹒{name}﹒{tail}"


def _vc_emoji(tree, emoji, name, tail):
    return f"{tree} ⁝ {emoji}﹒{name}﹒{tail}"


N = {
    "cat_info": cat(1, "ИНФОРМАЦИЯ", "⋆˚࿔", "𝜗𝜚˚⋆"),
    "welcome": ch(TOP, "🌺", "приветствие", "⟡"),
    "rules": ch(MID, "📜", "правила", "✦"),
    "anketa": ch(MID, "🩸", "анкета", "♡"),
    "roles": ch(MID, "🎴", "роли", "୨୧"),
    "news": ch(END, "🕊️", "стрим", "✧"),

    "cat_chat": cat(2, "ОБЩЕНИЕ", "︶꒷꒦", "꒷꒦︶"),
    "general": ch(TOP, "💬", "общий", "⊹"),
    "lfg": ch(MID, "🎮", "поиск-пати", "⪩⪨"),
    "media": ch(MID, "🎬", "клипы", "✮"),
    "memes": ch(MID, "🍒", "мемы", "ᶻ𝗓𐰁"),
    "commands": ch(END, "🧧", "команды", "⌑"),

    "cat_voice": cat(3, "ГОЛОС", "☾ ⋆⋅", "⋅⋆ ☽"),
    "voice_create": vc(ALT, "➕", "создать комнату", "⟡"),
    "cat_games": cat(4, "ИГРЫ", "✦ ⋆⋅", "⋅⋆ ✦"),
    "cat_cinema": cat(5, "КИНО", "✧ ⊹₊", "₊⊹ ✧"),
    "cat_stream": cat(6, "СТРИМ", "⊚ ˖⁺", "⁺˖ ⊚"),

    "cat_support": cat(7, "ПОДДЕРЖКА", "୨୧ ‧₊˚", "˚₊‧ ୨୧"),
    "tickets": ch(ALT, "🏮", "тикеты", "♡"),

    "cat_staff": cat(8, "ПЕРСОНАЛ", "♱ ⊰", "⊱ ♱"),
    "logs": ch(ALT, "🗝️", "логи", "⌗"),
    "mod": ch(ALT, "⚔️", "модерация", "♱"),
}

# Голосовые каналы по категориям: (ключ хранилища, название, символ). Порядок в списке = порядок
# на сервере. Каналы запоминаются по ключу: переставлять и переносить строки можно свободно,
# а новому войсу нужен новый ключ (следующий номер; voice_0, 1, 2, 7, 8, 9, 11, 12 уже были заняты).
VOICES = {
    "cat_voice": [("voice_10", "сплетни", "𝜗𝜚"), ("voice_6", "свидание", "♡"),
                  ("voice_20", "одиночество", "♱"), ("voice_13", "афк", "ᶻ𝗓𐰁")],
    "cat_games": [("voice_3", "дуо", "⪩⪨"), ("voice_4", "трио", "⟁"), ("voice_5", "фулл", "✮"),
                  ("voice_19", "кастом", "⊕")],
    "cat_cinema": [("voice_17", "сериалы", "⊹"), ("voice_18", "аниме", "❀")],
    "cat_stream": [("voice_14", "в эфире", "⊚"), ("voice_15", "стрим со зрителями", "✧"),
                   ("voice_16", "за кадром", "⌗")],
}
# лимит мест (ставится при создании канала; потом его можно менять вручную)
VOICE_LIMITS = {"voice_3": 2, "voice_4": 3, "voice_5": 5, "voice_6": 2, "voice_20": 1}
# сюда заходят только streamer и персонал (остальные видят канал, но войти не могут)
STREAMER_ONLY = ("voice_14", "voice_16")
# сюда Discord сам переносит молчащих участников (время — в секундах: 60, 300, 900, 1800, 3600)
# 3600 — максимум Discord. Вручную зайти нельзя: вход закрыт для всех, кроме администраторов
AFK_KEY, AFK_TIMEOUT = "voice_13", 3600
# порядок категорий на сервере
CAT_ORDER = ["cat_info", "cat_chat", "cat_voice", "cat_games", "cat_cinema", "cat_stream",
             "cat_support", "cat_staff"]

_cat_same = cat
_WITH_EMOJI = {
    "cat_info": _cat_same(1, "ИНФОРМАЦИЯ", "⋆˚࿔", "𝜗𝜚˚⋆"),
    "welcome": _ch_emoji(TOP, "🌺", "приветствие", "⟡"),
    "rules": _ch_emoji(MID, "📜", "правила", "✦"),
    "anketa": _ch_emoji(MID, "🩸", "анкета", "♡"),
    "roles": _ch_emoji(MID, "🎴", "роли", "୨୧"),
    "news": _ch_emoji(END, "🕊️", "новости", "✧"),

    "cat_chat": _cat_same(2, "ОБЩЕНИЕ", "︶꒷꒦", "꒷꒦︶"),
    "general": _ch_emoji(TOP, "💬", "общий", "⊹"),
    "lfg": _ch_emoji(MID, "🎮", "поиск-пати", "⪩⪨"),
    "media": _ch_emoji(MID, "🎬", "клипы", "✮"),
    "memes": _ch_emoji(MID, "🍒", "мемы", "ᶻ𝗓𐰁"),
    "commands": _ch_emoji(END, "🧧", "команды", "⌑"),

    "cat_voice": _cat_same(3, "ГОЛОС", "☾ ⋆⋅", "⋅⋆ ☽"),
    "voice_create": _vc_emoji(ALT, "➕", "создать комнату", "⟡"),
    "voice": [_vc_emoji(TOP, "🌙", "Лунный сад", "☾"), _vc_emoji(MID, "🥀", "Тихий уголок", "♱"),
              _vc_emoji(END, "🎮", "Игровая", "✦")],

    "cat_support": _cat_same(4, "ПОДДЕРЖКА", "୨୧ ‧₊˚", "˚₊‧ ୨୧"),
    "tickets": _ch_emoji(ALT, "🏮", "тикеты", "♡"),

    "cat_staff": _cat_same(5, "ПЕРСОНАЛ", "♱ ⊰", "⊱ ♱"),
    "logs": _ch_emoji(ALT, "🗝️", "логи", "⌗"),
    "mod": _ch_emoji(ALT, "⚔️", "модерация", "♱"),
}

# названия прошлого варианта (◜ ⁝ 🌺 · приветствие .ˎˊ) — чтобы /setup их нашёл и переименовал
_PREV = {
    "cat_info": "001 ⁝ ʚ . ˵  ИНФОРМАЦИЯ —— ₊ ⊹", "cat_chat": "002 ⁝ ʚ . ˵  ОБЩЕНИЕ —— ₊ ⊹",
    "cat_voice": "003 ⁝ ʚ . ˵  ГОЛОС —— ₊ ⊹", "cat_support": "004 ⁝ ʚ . ˵  ПОДДЕРЖКА —— ₊ ⊹",
    "cat_staff": "005 ⁝ ʚ . ˵  ПЕРСОНАЛ —— ₊ ⊹",
}
for _k, (_t, _e, _n) in {
    "welcome": ("◜", "🌺", "приветствие"), "rules": ("┊", "📜", "правила"), "anketa": ("┊", "🩸", "анкета"),
    "roles": ("┊", "🎴", "роли"), "news": ("◟", "🕊️", "новости"), "general": ("◜", "💬", "общий"),
    "lfg": ("┊", "🎮", "поиск-пати"), "media": ("┊", "🎬", "клипы"), "memes": ("┊", "🍒", "мемы"),
    "commands": ("◟", "🧧", "команды"), "tickets": ("≂˵", "🏮", "тикеты"), "logs": ("≂˵", "🗝️", "логи"),
    "mod": ("≂˵", "⚔️", "модерация"),
}.items():
    _PREV[_k] = f"{_t}{_}⁝{_}{_e}{_}·{_}{_n}{_}.ˎˊ"
_PREV["voice_create"] = "≂˵ ⁝ ➕ · создать комнату .ˎˊ"
_PREV_VOICE = ["◜ ⁝ 🌙 · Лунный сад .ˎˊ", "┊ ⁝ 🥀 · Тихий уголок .ˎˊ", "◟ ⁝ 🎮 · Игровая .ˎˊ"]


# прошлые варианты названий — чтобы найти и переименовать каналы со старых /setup
OLD = {
    "cat_info": ["⋆｡˚ ❀ 「 XIII 」 информация ❀ ˚｡⋆", "「 XIII 」информация"],
    "welcome": ["╭・꒰🌺꒱・приветствие", "┃🌺・приветствие"],
    "rules": ["┊・꒰📜꒱・правила", "┃📜・правила"],
    "anketa": ["┊・꒰📝꒱・анкета", "┃📝・анкета", "┃🩸・верификация"],
    "roles": ["┊・꒰🎴꒱・роли", "┃🎴・роли"],
    "news": ["╰・꒰🔔꒱・новости", "┃🔔・новости"],
    "cat_chat": ["⋆｡˚ ✿ 「 赤 」 общение ✿ ˚｡⋆", "「 赤 」общение"],
    "general": ["╭・꒰💬꒱・общий", "┃💬・общий"],
    "lfg": ["┊・꒰🎮꒱・поиск-пати", "┃🎮・поиск-пати"],
    "media": ["┊・꒰🎬꒱・клипы", "┊・꒰🖼꒱・медиа", "┃🖼・медиа"],
    "memes": ["┊・꒰😂꒱・мемы", "┃😂・мемы"],
    "commands": ["╰・꒰🤖꒱・команды", "┃🤖・команды"],
    "cat_voice": ["⋆｡˚ ☾ 「 黒 」 голос ☽ ˚｡⋆", "「 黒 」голос"],
    "voice": [["╭ 🌙 ⋆ Лунный сад", "🌙 Лунный сад"], ["┊ 🥀 ⋆ Тихий уголок", "🥀 Тихий уголок"],
              ["╰ 🎮 ⋆ Игровая", "🎮 Игровая"]],
    "cat_support": ["⋆｡˚ ♡ 「 白 」 поддержка ♡ ˚｡⋆", "「 白 」поддержка"],
    "tickets": ["╰・꒰🎫꒱・тикеты", "┃🎫・тикеты"],
    "cat_staff": ["⋆｡˚ ✧ 「 封 」 персонал ✧ ˚｡⋆", "「 封 」персонал"],
    "logs": ["╭・꒰🗝꒱・логи", "┃🗝・логи"],
    "mod": ["╰・꒰⚔꒱・модерация", "┃⚔・модерация"],
}
for _k, _v in _PREV.items():
    OLD.setdefault(_k, []).insert(0, _v)
OLD["voice"] = [[p, *o] for p, o in zip(_PREV_VOICE, OLD["voice"])]
for _k, _v in _WITH_EMOJI.items():
    if _k == "voice":
        OLD["voice"] = [[w, *o] for w, o in zip(_v, OLD["voice"])]
    elif not _k.startswith("cat_"):
        OLD.setdefault(_k, []).insert(0, _v)
OLD["news"].insert(0, ch(END, "🕊️", "новости", "✧"))  # канал новостей стал каналом стримов
OLD["cat_support"].insert(0, cat(4, "ПОДДЕРЖКА", "୨୧ ‧₊˚", "˚₊‧ ୨୧"))
OLD["cat_staff"].insert(0, cat(5, "ПЕРСОНАЛ", "♱ ⊰", "⊱ ♱"))


OLD_TITLES = {"voice_13": [("АФК", "ᶻ𝗓𐰁"), ("Сонное царство", "ᶻ𝗓𐰁")]}  # прошлые названия войсов


def voice_plan(cat_key: str):
    """(ключ, название с «деревом», прошлые названия) для войсов категории."""
    items = VOICES[cat_key]
    for i, (key, title, tail) in enumerate(items):
        tree = END if i == len(items) - 1 else TOP if i == 0 else MID
        n = int(key.split("_")[1])
        legacy = OLD["voice"][n] if n < len(OLD["voice"]) else []
        yield key, vc(tree, "", title, tail), [
            vc(t, "", a, b) for a, b in [(title, tail), (title[0].upper() + title[1:], tail),
                                               *OLD_TITLES.get(key, [])] for t in (TOP, MID, END)] + legacy


class Setup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _role(self, g: discord.Guild, key: str, name: str, color: int, hoist: bool,
                    perms: discord.Permissions, rename: bool = False) -> discord.Role:
        r = role(g, key) or discord.utils.get(g.roles, name=name)
        if r is not None and rename and (r.name != name or r.color.value != color):
            try:
                await r.edit(name=name, color=discord.Color(color), reason="XIII /setup")
            except discord.Forbidden:
                pass  # роль выше роли бота — оставляем как есть
        if r is None:
            r = await g.create_role(name=name, color=discord.Color(color), hoist=hoist,
                                    permissions=perms, mentionable=False, reason="XIII /setup")
        store.set(g.id, **{key: r.id})
        return r

    async def _drop_stale(self, g: discord.Guild) -> list[str]:
        """Удаляет роли анкеты, которых больше нет в списках (например, убранные игры).
        Трогает только роли, которые создал сам бот (их ID записаны в хранилище)."""
        current = {k for group in anketa.GROUPS.values() for k in group}
        prefixes = ("gender_", "age_", "game_", "rank_")
        removed = []
        for key in [k for k in store.guild(g.id) if k.startswith(prefixes) and k not in current]:
            r = g.get_role(store.guild(g.id).pop(key) or 0)
            if r is not None:
                try:
                    await r.delete(reason="XIII /setup: игры больше нет в анкете")
                    removed.append(r.name)
                except discord.HTTPException:
                    pass
        store.save()
        return removed

    async def _order_roles(self, g: discord.Guild, upper: list[discord.Role],
                           lower: list[discord.Role]) -> str:
        """upper — сразу под ролью бота, lower — в самый низ. Роли, которые уже были
        на сервере, остаются между ними в прежнем порядке и сохраняют цвет и группы."""
        roles = await g.fetch_roles()  # свежие позиции: кэш мог не успеть за созданием ролей
        by_id = {r.id: r for r in roles}
        bot_role = by_id[g.me.top_role.id]
        ours = {r.id for r in upper + lower}
        if any(by_id[i] >= bot_role for i in ours):
            return ("Подними роль бота **на самый верх** в настройках ролей и запусти /setup ещё раз — "
                    "тогда бот выстроит роли по порядку и сможет их выдавать.")
        existing = [r for r in sorted(roles, reverse=True)
                    if r < bot_role and not r.is_default() and r.id not in ours]
        full = upper + existing + lower
        positions = {r: len(full) - i for i, r in enumerate(full)}
        try:
            await g.edit_role_positions(positions, reason="XIII /setup: порядок ролей")
        except discord.HTTPException as e:
            return f"Не удалось упорядочить роли: {e.text}"
        return "Роли выстроены по порядку."

    @staticmethod
    def _find(g, key, kind, names, pool):
        """Ищет канал: по сохранённому ID, потом по новому и старым названиям."""
        ch = g.get_channel(store.get(g.id, key) or 0) if key else None
        if isinstance(ch, kind):
            return ch
        for n in names:
            if found := discord.utils.get(pool, name=n):
                return found
        return None

    async def _cat(self, g, key, name, overwrites, old=()):
        c = self._find(g, key, discord.CategoryChannel, (name, *old), g.categories)
        if c is None:
            c = await g.create_category(name, overwrites=overwrites, reason="XIII /setup")
        else:  # повторный /setup обновляет название и права
            await c.edit(name=name, overwrites=overwrites, reason="XIII /setup")
        store.set(g.id, **{key: c.id})
        return c

    async def _text(self, g, cat, name, key=None, topic=None, overwrites=None, old=()):
        ch = self._find(g, key, discord.TextChannel, (name, *old), g.text_channels)
        if ch is None:
            ch = await g.create_text_channel(name, category=cat, topic=topic,
                                             overwrites=overwrites or {}, reason="XIII /setup")
        # название, категория и права: права канала = права категории (+ свои, если заданы)
        perms = {"sync_permissions": True} if overwrites is None else {"overwrites": overwrites}
        if topic is not None:
            perms["topic"] = topic
        await ch.edit(name=name, category=cat, reason="XIII /setup", **perms)
        if key:
            store.set(g.id, **{key: ch.id})
        return ch

    async def _voice(self, g, cat, key, name, old=(), limit=0, overwrites=None):
        ch = self._find(g, key, discord.VoiceChannel, (name, *old), g.voice_channels)
        if ch is None:
            ch = await g.create_voice_channel(name, category=cat, user_limit=limit,
                                               overwrites=overwrites or {}, reason="XIII /setup")
        perms = {"sync_permissions": True} if overwrites is None else {"overwrites": overwrites}
        await ch.edit(name=name, category=cat, reason="XIII /setup", **perms)
        store.set(g.id, **{key: ch.id})

    async def _order_channels(self, g: discord.Guild):
        """Ставит категории и войсы по порядку одним запросом. Чужие категории не перемешиваются."""
        ours = [store.get(g.id, k) for k in CAT_ORDER]
        current = [c.id for c in sorted(g.categories, key=lambda c: (c.position, c.id))]
        others = [i for i in current if i not in ours]
        first = min((current.index(i) for i in ours if i in current), default=0)
        before = [i for i in current[:first] if i in others]
        cats = before + ours + others[len(before):]
        voices = [store.get(g.id, k) for k in
                  ["voice_create"] + [key for items in VOICES.values() for key, *_ in items]]
        payload = [{"id": i, "position": n} for ids in (cats, voices) for n, i in enumerate(ids)]
        # в discord.py нет публичного метода для порядка сразу многих каналов
        await g._state.http.bulk_channel_update(g.id, payload, reason="XIII /setup: порядок каналов")

    @app_commands.command(name="setup", description="Развернуть оформление сервера XIII: роли, каналы, панели")
    @app_commands.describe(icon_and_banner="Поставить анимированную иконку и баннер (нужны бусты)")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def setup(self, inter: discord.Interaction, icon_and_banner: bool = True):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        me = g.me
        if not me.guild_permissions.administrator:
            return await inter.followup.send(embed=fail("Боту нужна роль с правом «Администратор»."))

        # --- роли
        roles = {}
        for key, name, color, hoist, perms in ROLES:
            roles[key] = await self._role(g, key, name, color, hoist, perms, rename=True)
        none = discord.Permissions.none()
        groups = {}
        for group_name, group in anketa.GROUPS.items():  # пол, возраст, игры, ранги
            groups[group_name] = [await self._role(g, k, anketa.role_name(n, em), c, False, none, rename=True)
                                  for k, (n, em, c) in group.items()]
        ping_roles = [await self._role(g, k, anketa.role_name(n, em), c, False, none, rename=True)
                      for k, (n, em, c) in PING_ROLES.items()]
        removed = await self._drop_stale(g)
        for r in groups["games"] + ping_roles:  # игровые и пинг-роли можно упоминать
            if not r.mentionable:
                await r.edit(mentionable=True)
        member, staff = roles["member_role"], roles["staff_role"]

        # сверху — персонал и стримеры, затем роли, которые уже были на сервере,
        # внизу — роли анкеты, пинги и последним «ботик»
        order_note = await self._order_roles(
            g, [roles["admin_role"], staff, roles["streamer_role"]],
            groups["rank"] + groups["gender"] + groups["age"] + groups["games"] + ping_roles + [member])
        # роль «ботик» — всем, кто уже на сервере
        given = 0
        for m in g.members:
            if not m.bot and member not in m.roles:
                try:
                    await m.add_roles(member, reason="XIII /setup")
                    given += 1
                except discord.HTTPException:
                    pass
        everyone = g.default_role

        # --- категории и каналы (названия — в N, вверху файла)
        # информация: читать могут все, писать — никто, кроме бота
        info = await self._cat(g, "cat_info", N["cat_info"], {
            everyone: P(**READ, send_messages=False, add_reactions=False),
            member: P(**READ, send_messages=False, add_reactions=False),
            me: P(**BOT)}, old=OLD["cat_info"])
        ch_welcome = await self._text(g, info, N["welcome"], "welcome_channel", "Новые цветы нашего сада",
                                      old=OLD["welcome"])
        ch_rules = await self._text(g, info, N["rules"], "rules_channel", old=OLD["rules"])
        ch_verify = await self._text(g, info, N["anketa"], "verify_channel", old=OLD["anketa"])
        ch_roles = await self._text(g, info, N["roles"], "roles_channel", old=OLD["roles"])
        # стрим: читают все, анонсы пишут стримеры
        ch_stream = await self._text(g, info, N["news"], "news_channel", "Анонсы стримов", overwrites={
            everyone: P(**READ, send_messages=False, add_reactions=False),
            member: P(**READ, send_messages=False, add_reactions=False),
            roles["streamer_role"]: P(**CHAT), me: P(**BOT)}, old=OLD["news"])

        # общение и голос открыты всем: это нужно для онбординга Discord
        # (минимум 5 каналов, где @everyone может писать)
        open_ = {everyone: P(**CHAT, **VOICE), member: P(**CHAT, **VOICE), me: P(**BOT)}
        # поддержка — только для «ботика» (его получают все при входе)
        hidden = {everyone: P(view_channel=False), member: P(**CHAT, **VOICE), me: P(**BOT)}
        chat = await self._cat(g, "cat_chat", N["cat_chat"], open_, old=OLD["cat_chat"])
        await self._text(g, chat, N["general"], "general_channel", "Главный зал сада", old=OLD["general"])
        await self._text(g, chat, N["lfg"], "lfg_channel", "Ищешь тиммейтов? Пингуй роль игры",
                         old=OLD["lfg"])
        await self._text(g, chat, N["media"], "media_channel", "Клипы и лучшие моменты из игр",
                         old=OLD["media"])
        await self._text(g, chat, N["memes"], "memes_channel", "Мемы и смешное", old=OLD["memes"])
        await self._text(g, chat, N["commands"], "commands_channel", "Команды ботов", old=OLD["commands"])

        voice = await self._cat(g, "cat_voice", N["cat_voice"], open_, old=OLD["cat_voice"])
        closed = dict(VOICE, connect=False)
        streamers = {everyone: P(**CHAT, **closed), member: P(**CHAT, **closed),
                     roles["streamer_role"]: P(**CHAT, **VOICE), staff: P(**CHAT, **VOICE), me: P(**BOT)}
        afk_only = {everyone: P(**CHAT, **closed), member: P(**CHAT, **closed), me: P(**BOT)}
        special = {**{k: streamers for k in STREAMER_ONLY}, AFK_KEY: afk_only}
        # зайди сюда — бот создаст личную комнату (cogs/rooms.py)
        await self._voice(g, voice, "voice_create", N["voice_create"], old=OLD["voice_create"])
        for cat_key in VOICES:
            c = voice if cat_key == "cat_voice" else await self._cat(g, cat_key, N[cat_key], open_)
            for key, v, old_v in voice_plan(cat_key):
                await self._voice(g, c, key, v, old=old_v, limit=VOICE_LIMITS.get(key, 0),
                                  overwrites=special.get(key))

        support = await self._cat(g, "cat_support", N["cat_support"], hidden, old=OLD["cat_support"])
        store.set(g.id, ticket_category=support.id)
        ch_tickets = await self._text(g, support, N["tickets"], "ticket_panel_channel", overwrites={
            everyone: P(view_channel=False), member: P(**READ, send_messages=False), me: P(**BOT)},
            old=OLD["tickets"])

        staff_cat = await self._cat(g, "cat_staff", N["cat_staff"], {
            everyone: P(view_channel=False), member: P(view_channel=False),
            staff: P(**CHAT, **VOICE), me: P(**BOT)}, old=OLD["cat_staff"])
        await self._text(g, staff_cat, N["logs"], "log_channel", old=OLD["logs"])
        await self._text(g, staff_cat, N["mod"], "mod_channel", old=OLD["mod"])

        await self._order_channels(g)
        afk = g.get_channel(store.get(g.id, AFK_KEY) or 0)
        if afk is not None:
            await g.edit(afk_channel=afk, afk_timeout=AFK_TIMEOUT, reason="XIII /setup")

        # --- оформленные панели (повторный /setup пересоздаёт их)
        await self._post_panels(ch_rules, ch_verify, ch_roles, ch_tickets, ch_welcome)
        await self._stream_panel(ch_stream)

        # --- иконка и баннер
        note = ""
        if icon_and_banner:
            note = await self._apply_art(g)

        await inter.followup.send(embed=ok("Сад распустился. Роли, каналы и панели готовы.\n"
                                           f"Роль «{member.name}» выдана участникам: {given}.\n"
                                           + order_note
                                           + (f"\nУдалены старые роли: {', '.join(removed)}." if removed else "")
                                           + note))

    @app_commands.command(name="art", description="Поставить иконку, баннер и фон приглашения, больше ничего не меняя")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def art_cmd(self, inter: discord.Interaction):
        if not inter.guild.me.guild_permissions.manage_guild:
            return await inter.response.send_message(
                embed=fail("Боту нужно право «Управлять сервером»."), ephemeral=True)
        await inter.response.defer(ephemeral=True, thinking=True)
        note = (await self._apply_art(inter.guild)).strip()
        await inter.followup.send(embed=(fail if "✗" in note else ok)(note))

    @app_commands.command(name="rules", description="Обновить панель правил (текст — в bot/rules.py)")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def rules_cmd(self, inter: discord.Interaction):
        ch = channel(inter.guild, "rules_channel")
        if not isinstance(ch, discord.TextChannel):
            return await inter.response.send_message(embed=fail("Сначала запусти /setup."), ephemeral=True)
        await inter.response.defer(ephemeral=True, thinking=True)
        await self._purge_bot(ch)
        await self._send_rules(ch)
        await inter.followup.send(embed=ok(f"Правила обновлены: {ch.mention}"))

    async def _send_rules(self, ch: discord.TextChannel):
        """Правила — одно сообщение (текст в bot/rules.py)."""
        await ch.send(view=rules_text.build(ch.guild),
                      files=rules_text.files(),
                      allowed_mentions=discord.AllowedMentions.none())

    async def _purge_bot(self, ch: discord.TextChannel):
        async for m in ch.history(limit=50):
            if m.author == self.bot.user:
                await m.delete()

    async def _post_panels(self, rules, verify, roles, tickets, welcome):
        for ch in (rules, verify, roles, tickets):
            await self._purge_bot(ch)

        # правила: сверху анимированная шапка, под ней разделы (текст — в bot/rules.py)
        await self._send_rules(rules)

        e = embed("Анкета", "Расскажи о себе — нажми кнопку ниже.\n"
                  "Откроется окно: **пол**, **возраст**, **игры** и **ранг в Valorant**. "
                  "По ответам ты получишь роли, а по игровым тебя смогут звать в пати.\n\n"
                  "*Изменить ответы можно в любой момент — здесь, в канале ролей или командой /anketa.*")
        e.set_image(url="attachment://header_verify.gif")
        await verify.send(file=asset("header_verify.gif"), embed=e, view=VerifyView())

        e = embed("Роли", "**🔔 Уведомления** — выбери, о чём тебя пинговать.\n"
                  "**📝 Анкета** — поменять пол, возраст, игры и ранг.")
        e.set_image(url="attachment://header_roles.gif")
        await roles.send(file=asset("header_roles.gif"), embed=e, view=RolesView())

        e = embed("Поддержка", "Вопрос, жалоба или идея? Открой тикет — увидишь его только ты и персонал.")
        e.set_image(url="attachment://header_tickets.gif")
        await tickets.send(file=asset("header_tickets.gif"), embed=e, view=TicketPanelView())

        if not [m async for m in welcome.history(limit=1)]:
            await welcome.send(file=asset("header_welcome.gif"))

    async def _stream_panel(self, ch: discord.TextChannel):
        """Панель с кнопкой на Twitch. Повторный /setup правит то же сообщение, анонсы не трогает."""
        name = TWITCH_URL.rstrip("/").rsplit("/", 1)[-1]
        e = embed(f"twitch · {name}", "Здесь появляются анонсы стримов.\n"
                  "Кнопки ниже открывают twitch и telegram-канал — подпишись, чтобы не пропустить эфир.")
        e.set_image(url="attachment://header_stream.gif")
        if mid := store.get(ch.guild.id, "twitch_panel"):
            try:
                await ch.get_partial_message(mid).edit(embed=e, view=StreamerView())
                return
            except discord.NotFound:
                pass  # панель удалили вручную — отправим новую
        m = await ch.send(file=asset("header_stream.gif"), embed=e, view=StreamerView())
        store.set(ch.guild.id, twitch_panel=m.id)
        try:
            await m.pin(reason="XIII /setup")
        except discord.HTTPException:
            pass

    async def _apply_art(self, g: discord.Guild) -> str:
        """Ставит иконку, баннер и фон приглашения. Ошибка в одном не мешает остальным."""
        plan = [  # поле, файл, название, что нужно для картинки, что нужно для анимации, подсказка
            ("icon", "server_icon.gif", "иконка", None, "ANIMATED_ICON", ""),
            ("banner", "server_banner.gif", "баннер", "BANNER", "ANIMATED_BANNER", "нужен 2 уровень бустов"),
            ("splash", "invite_splash.png", "фон приглашения", "INVITE_SPLASH", None, "нужен 1 уровень бустов"),
        ]
        msgs = []
        for field, file, title, need, animated, hint in plan:
            moving = animated is not None and animated in g.features
            if need and need not in g.features and not moving:
                msgs.append(f"{title} — {hint}")
                continue
            path = ASSETS / file
            if not path.exists():
                msgs.append(f"{title} ✗ (нет файла {file}, запусти python generate_assets.py)")
                continue
            data = path.read_bytes()
            if animated and not moving:  # анимация недоступна — ставим первый кадр
                data = _first_frame(data)
            try:
                await g.edit(**{field: data}, reason="XIII: оформление")
                msgs.append(f"{title} ✓" + (" (без анимации: не хватает бустов)" if animated and not moving else ""))
            except discord.HTTPException as e:
                msgs.append(f"{title} ✗ ({e.text or e.status})")
        return "\n\n" + " · ".join(msgs)


def _first_frame(gif: bytes) -> bytes:
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.open(io.BytesIO(gif)).convert("RGB").save(buf, "PNG")
    return buf.getvalue()


async def setup(bot):
    await bot.add_cog(Setup(bot))
