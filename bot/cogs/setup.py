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
from views import COLOR_ROLES, PING_ROLES, RolesView, TicketPanelView, VerifyView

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
    ("admin_role", "👑 XIII · Владыка", RED, True, discord.Permissions(administrator=True)),
    ("staff_role", "⚔ Хранитель", DEEP, True, discord.Permissions(
        kick_members=True, ban_members=True, moderate_members=True, manage_messages=True,
        manage_nicknames=True, mute_members=True, move_members=True, view_audit_log=True)),
    # выдаётся всем при входе; стоит в самом низу, поэтому её цвет виден, только если других нет
    ("member_role", "🌺 ботик", 0xE8DCD6, True, discord.Permissions.none()),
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
    "news": ch(END, "🕊️", "новости", "✧"),

    "cat_chat": cat(2, "ОБЩЕНИЕ", "︶꒷꒦", "꒷꒦︶"),
    "general": ch(TOP, "💬", "общий", "⊹"),
    "lfg": ch(MID, "🎮", "поиск-пати", "⪩⪨"),
    "media": ch(MID, "🎬", "клипы", "✮"),
    "memes": ch(MID, "🍒", "мемы", "ᶻ𝗓𐰁"),
    "commands": ch(END, "🧧", "команды", "⌑"),

    "cat_voice": cat(3, "ГОЛОС", "☾ ⋆⋅", "⋅⋆ ☽"),
    "voice_create": vc(ALT, "➕", "создать комнату", "⟡"),
    "voice": [vc(TOP, "🌙", "Лунный сад", "☾"), vc(MID, "🥀", "Тихий уголок", "♱"),
              vc(END, "🎮", "Игровая", "✦")],

    "cat_support": cat(4, "ПОДДЕРЖКА", "୨୧ ‧₊˚", "˚₊‧ ୨୧"),
    "tickets": ch(ALT, "🏮", "тикеты", "♡"),

    "cat_staff": cat(5, "ПЕРСОНАЛ", "♱ ⊰", "⊱ ♱"),
    "logs": ch(ALT, "🗝️", "логи", "⌗"),
    "mod": ch(ALT, "⚔️", "модерация", "♱"),
}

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

    async def _order_roles(self, g: discord.Guild, order: list[discord.Role]) -> str:
        top = g.me.top_role.position
        movable = [r for r in order if r.position < top]
        if len(movable) < len(order) or top <= len(order):
            return ("Подними роль бота **на самый верх** в настройках ролей и запусти /setup ещё раз — "
                    "тогда бот выстроит роли по порядку и сможет их выдавать.")
        positions = {r: top - 1 - i for i, r in enumerate(order)}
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

    async def _voice(self, g, cat, key, name, old=()):
        ch = self._find(g, key, discord.VoiceChannel, (name, *old), g.voice_channels)
        if ch is None:
            ch = await g.create_voice_channel(name, category=cat, reason="XIII /setup")
        await ch.edit(name=name, category=cat, sync_permissions=True, reason="XIII /setup")
        store.set(g.id, **{key: ch.id})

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
        color_roles = [await self._role(g, k, anketa.role_name(n, em), c, False, none, rename=True)
                       for k, (n, c, em) in COLOR_ROLES.items()]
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

        # порядок сверху вниз: цвет ника из меню важнее всего, «ботик» — в самом низу
        order = ([roles["admin_role"], staff] + color_roles + groups["rank"] + groups["gender"]
                 + groups["age"] + groups["games"] + ping_roles + [member])
        order_note = await self._order_roles(g, order)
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
        await self._text(g, info, N["news"], "news_channel", old=OLD["news"])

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
        for i, (v, old_v) in enumerate(zip(N["voice"], OLD["voice"])):
            await self._voice(g, voice, f"voice_{i}", v, old=old_v)
        # зайди сюда — бот создаст личную комнату (cogs/rooms.py)
        await self._voice(g, voice, "voice_create", N["voice_create"], old=OLD["voice_create"])
        creator = g.get_channel(store.get(g.id, "voice_create"))
        if creator:
            await creator.edit(position=0, reason="XIII /setup")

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

        # --- оформленные панели (повторный /setup пересоздаёт их)
        await self._post_panels(ch_rules, ch_verify, ch_roles, ch_tickets, ch_welcome)

        # --- иконка и баннер
        note = ""
        if icon_and_banner:
            note = await self._apply_art(g)

        await inter.followup.send(embed=ok("Сад распустился. Роли, каналы и панели готовы.\n"
                                           f"Роль «{member.name}» выдана участникам: {given}.\n"
                                           + order_note
                                           + (f"\nУдалены старые роли: {', '.join(removed)}." if removed else "")
                                           + note))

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

        e = embed("Роли", "**🎨 Цвет ника** — алый, белый или чёрный.\n"
                  "**🔔 Уведомления** — выбери, о чём тебя пинговать.\n"
                  "**📝 Анкета** — поменять пол, возраст, игры и ранг.")
        e.set_image(url="attachment://header_roles.gif")
        await roles.send(file=asset("header_roles.gif"), embed=e, view=RolesView())

        e = embed("Поддержка", "Вопрос, жалоба или идея? Открой тикет — увидишь его только ты и персонал.")
        e.set_image(url="attachment://header_tickets.gif")
        await tickets.send(file=asset("header_tickets.gif"), embed=e, view=TicketPanelView())

        if not [m async for m in welcome.history(limit=1)]:
            await welcome.send(file=asset("header_welcome.gif"))

    async def _apply_art(self, g: discord.Guild) -> str:
        msgs = []
        icon = (ASSETS / "server_icon.gif").read_bytes()
        banner = (ASSETS / "server_banner.gif").read_bytes()
        if "ANIMATED_ICON" in g.features:
            await g.edit(icon=icon)
            msgs.append("иконка ✓")
        else:  # без бустов анимация недоступна — ставим первый кадр
            await g.edit(icon=_first_frame(icon))
            msgs.append("иконка ✓ (статичная: для анимации нужен 1 уровень бустов)")
        if "BANNER" in g.features or "ANIMATED_BANNER" in g.features:
            try:
                await g.edit(banner=banner if "ANIMATED_BANNER" in g.features else _first_frame(banner))
                msgs.append("баннер ✓")
            except discord.HTTPException as e:
                msgs.append(f"баннер ✗ ({e.text})")
        else:
            msgs.append("баннер — нужен 2 уровень бустов, файл лежит в assets/generated")
        return "\n\n" + " · ".join(msgs)


def _first_frame(gif: bytes) -> bytes:
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.open(io.BytesIO(gif)).convert("RGB").save(buf, "PNG")
    return buf.getvalue()


async def setup(bot):
    await bot.add_cog(Setup(bot))
