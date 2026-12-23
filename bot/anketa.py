"""Анкета: всплывающее окно с выбором пола, возраста, игр и ранга в Valorant.

Каждый вариант — это роль. Списки ниже можно свободно менять: ключ (слева) — внутреннее
имя для хранилища, справа — название роли, символ и цвет. После правки запусти /setup ещё раз,
чтобы бот создал новые роли.
"""
from __future__ import annotations

import discord

from core import embed, fail, log, ok, role, store, WHITE

# название, символ, цвет роли. Символы — текстовые, как в названиях каналов: Discord не принимает
# их в поле emoji, поэтому они стоят прямо в тексте. \ufe0e просит показать ♂ и ♀ текстом, а не эмодзи.
# В Discord роль называется «⁝ название﹒символ»,
# а цвет виден точкой у роли в профиле.
GENDER = {
    "gender_male": ("boy", "♂\ufe0e", 0x5B8DEF),
    "gender_female": ("girl", "♀\ufe0e", 0xF06292),
}
AGE = {  # Discord разрешает аккаунты с 13 лет; цвета — от светло-розового к тёмно-красному
    "age_13": ("13–15", "⋆", 0xFFC1CC),
    "age_16": ("16+", "⊹", 0xFF8FA3),
    "age_18": ("18+", "✧", 0xE8506A),
    "age_21": ("20+", "✦", 0xC81020),
    "age_25": ("25+", "✮", 0x7A0A18),
}
GAMES = {  # цвета — фирменные цвета игр
    "game_valorant": ("valorant", "⌖", 0xFF4655),
    "game_fortnite": ("fortnite", "⌂", 0x9D4DBB),
    "game_dota": ("dota 2", "⟁", 0xA72714),
    "game_cs2": ("cs2", "✹", 0xDE9B35),
    "game_deadlock": ("deadlock", "☥", 0xB08D57),
    "game_roblox": ("roblox", "⧈", 0x00A2FF),
    "game_dbd": ("dead by daylight", "♰", 0x9E1B1B),
    "game_overwatch": ("overwatch 2", "⊚", 0xF99E1A),
    "game_rivals": ("marvel rivals", "✯", 0xE62429),
    "game_lol": ("league of legends", "❖", 0xC8AA6E),
    "game_minecraft": ("minecraft", "⌗", 0x62B47A),
    "game_osu": ("osu!", "♫", 0xFF66AA),
    "game_pubg": ("pubg", "⊕", 0xF2A900),
    "game_sims": ("the sims", "⟡", 0x3FBF3F),
}
RANKS = {  # ранги Valorant: цвета как в игре
    "rank_iron": ("iron", "⌑", 0x6B6B6B),
    "rank_bronze": ("bronze", "◦", 0xA5855D),
    "rank_silver": ("silver", "☽", 0xBBC2C2),
    "rank_gold": ("gold", "✶", 0xECB13D),
    "rank_platinum": ("platinum", "⬦", 0x59A9B6),
    "rank_diamond": ("diamond", "◇", 0xB489C4),
    "rank_ascendant": ("ascendant", "▵", 0x2FA866),
    "rank_immortal": ("immortal", "♱", 0xBB3D65),
    "rank_radiant": ("radiant", "☼", 0xFFF2A8),
}
SKIP = "skip"
GROUPS = {"gender": GENDER, "age": AGE, "games": GAMES, "rank": RANKS}


def role_name(name: str, emoji: str) -> str:
    """Как роль называется в Discord — в стиле каналов: «⁝ название﹒символ»."""
    return f"⁝ {name}﹒{emoji}"


def _options(group: dict, member: discord.Member, skip_label: str | None):
    opts = []
    for key, (name, emoji, *_) in group.items():
        r = role(member.guild, key)
        opts.append(discord.SelectOption(label=role_name(name, emoji), value=key,
                                         default=bool(r and r in member.roles)))
    if skip_label:
        opts.append(discord.SelectOption(label=f"⁝ {skip_label.lower()}﹒✕", value=SKIP))
    return opts


class ProfileModal(discord.ui.Modal):
    def __init__(self, member: discord.Member, verify: bool):
        super().__init__(title="Анкета · XIII", timeout=600)
        self.verify = verify
        self.gender = discord.ui.Select(placeholder="Выбери пол", min_values=1, max_values=1,
                                        options=_options(GENDER, member, "Не указывать"))
        self.age = discord.ui.Select(placeholder="Выбери возраст", min_values=1, max_values=1,
                                     options=_options(AGE, member, "Не указывать"))
        self.games = discord.ui.Select(placeholder="Во что играешь? (можно несколько)",
                                       min_values=0, max_values=len(GAMES), required=False,
                                       options=_options(GAMES, member, None))
        self.add_item(discord.ui.Label(text="Пол", component=self.gender))
        self.add_item(discord.ui.Label(text="Возраст", component=self.age))
        self.rank = discord.ui.Select(placeholder="Твой ранг (если играешь)", min_values=1, max_values=1,
                                      options=_options(RANKS, member, "Не играю / без ранга"))
        self.add_item(discord.ui.Label(text="Игры", description="Получишь роли и доступ к пингам по играм",
                                       component=self.games))
        self.add_item(discord.ui.Label(text="Ранг в Valorant", component=self.rank))

    async def on_submit(self, inter: discord.Interaction):
        member = inter.user
        g = inter.guild
        chosen = (set(self.gender.values) | set(self.age.values) | set(self.games.values)
                  | set(self.rank.values))
        add, remove = [], []
        for group in GROUPS.values():
            for key in group:
                r = role(g, key)
                if not r:
                    continue
                if key in chosen and r not in member.roles:
                    add.append(r)
                elif key not in chosen and r in member.roles:
                    remove.append(r)
        if remove:
            await member.remove_roles(*remove, reason="Анкета")
        if add:
            await member.add_roles(*add, reason="Анкета")

        text = summary(member, chosen)
        if self.verify:
            r_member = role(g, "member_role")
            if r_member and r_member not in member.roles:
                await member.add_roles(r_member, reason="Анкета")
            msg = f"Спасибо, {member.mention}! Анкета сохранена.\n\n{text}"
        else:
            msg = f"Анкета обновлена.\n\n{text}"
        await inter.response.send_message(embed=ok(msg), ephemeral=True)
        await log(g, embed("📝 Анкета" + (" · верификация" if self.verify else ""),
                           f"{member.mention}\n{text}", WHITE))

    async def on_error(self, inter: discord.Interaction, error: Exception):
        text = ("Боту не хватает прав выдать роли: подними его роль выше ролей анкеты."
                if isinstance(error, discord.Forbidden) else "Не получилось сохранить анкету.")
        send = inter.followup.send if inter.response.is_done() else inter.response.send_message
        await send(embed=fail(text), ephemeral=True)


def summary(member: discord.Member, chosen: set[str]) -> str:
    def names(group):
        return ", ".join(f"{n} {e}" for k, (n, e, *_) in group.items() if k in chosen) or "—"
    return (f"**Пол:** {names(GENDER)}\n**Возраст:** {names(AGE)}\n**Игры:** {names(GAMES)}\n"
            f"**Ранг Valorant:** {names(RANKS)}")


def ready(guild: discord.Guild) -> bool:
    """Созданы ли роли анкеты (их делает /setup)."""
    return bool(store.get(guild.id, "gender_male"))
