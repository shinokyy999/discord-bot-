"""/onboarding — анкета прямо при входе на сервер.

Использует встроенный онбординг Discord: новичок видит вопросы (пол, возраст, игры,
ранг) сразу после нажатия «Присоединиться», ещё до каналов. Роли выдаёт сам Discord.
Изменить ответы потом можно в меню сервера → «Каналы и роли», кнопкой в ┃📝・анкета
или командой /anketa.
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import anketa
from core import channel, fail, ok, role, store

MC, DD = discord.OnboardingPromptType.multiple_choice, discord.OnboardingPromptType.dropdown
# Основные игры по важности: если все не влезают в вопрос, остаются первые из списка.
MAIN_GAMES = ["game_valorant", "game_cs2", "game_dota", "game_fortnite", "game_minecraft",
              "game_roblox", "game_lol", "game_overwatch", "game_rivals", "game_deadlock",
              "game_dbd", "game_pubg", "game_osu", "game_sims"]


def _layout(games, kind):
    # вопрос: (группа, ключи вариантов или None = все, заголовок, тип, один ответ, обязательный)
    return [
        ("gender", None, "Твой пол", MC, True, True),
        ("age", None, "Сколько тебе лет?", MC, True, True),
        ("games", games, "Во что играешь?", kind, False, False),
        ("rank", None, "Твой ранг в Valorant", DD, True, False),
    ]


# Бот пробует по очереди, пока Discord не примет: у Discord есть лимит вариантов в вопросе.
LAYOUTS = [
    ("все игры", _layout(None, DD)),
    ("10 основных игр", _layout(MAIN_GAMES[:10], MC)),
    ("6 основных игр", _layout(MAIN_GAMES[:6], MC)),
]

# каналы, которые новичок видит сразу (минимум 7, из них 5 — где @everyone может писать)
DEFAULT_CHANNELS = ["welcome_channel", "rules_channel", "news_channel", "roles_channel",
                    "general_channel", "lfg_channel", "media_channel", "memes_channel", "commands_channel"]


class Onboarding(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _community(self, g: discord.Guild) -> str | None:
        """Включает режим «Сообщество» — без него онбординга нет."""
        if "COMMUNITY" in g.features:
            return None
        rules = channel(g, "rules_channel")
        updates = channel(g, "mod_channel") or channel(g, "log_channel")
        if not rules or not updates:
            return "Сначала запусти /setup — нужны каналы правил и модерации."
        try:
            await g.edit(community=True, rules_channel=rules, public_updates_channel=updates,
                         verification_level=max(g.verification_level, discord.VerificationLevel.low),
                         explicit_content_filter=discord.ContentFilter.all_members,
                         reason="XIII /onboarding")
        except discord.HTTPException as e:
            return f"Не удалось включить «Сообщество»: {e.text}"
        return None

    @staticmethod
    def _prompts(g: discord.Guild, layout) -> list[discord.OnboardingPrompt]:
        prompts = []
        for group_key, keys, title, kind, single, required in layout:
            group = anketa.GROUPS[group_key]
            options = []
            for key in keys or group:
                name, emoji, _ = group[key]
                if r := role(g, key):
                    options.append(discord.OnboardingPromptOption(title=name, emoji=emoji, roles=[r]))
            if options:
                prompts.append(discord.OnboardingPrompt(type=kind, title=title, options=options,
                                                        single_select=single, required=required,
                                                        in_onboarding=True))
        return prompts

    @app_commands.command(name="onboarding", description="Анкета сразу при входе на сервер (онбординг Discord)")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def onboarding(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        if not anketa.ready(g):
            return await inter.followup.send(embed=fail("Сначала запусти /setup — он создаст роли анкеты."))
        if err := await self._community(g):
            return await inter.followup.send(embed=fail(err))

        defaults = [ch for k in DEFAULT_CHANNELS if (ch := channel(g, k))]
        last_error = None
        for variant, layout in LAYOUTS:
            try:
                await g.edit_onboarding(prompts=self._prompts(g, layout), default_channels=defaults,
                                        enabled=True, mode=discord.OnboardingMode.default,
                                        reason="XIII /onboarding")
                break
            except discord.HTTPException as e:
                last_error = e.text
        else:
            return await inter.followup.send(embed=fail(
                f"Discord не принял настройки онбординга: {last_error}\n"
                "Запусти /setup ещё раз (он откроет общие каналы для всех) и повтори /onboarding."))

        store.set(g.id, onboarding=True)
        await inter.followup.send(embed=ok(
            "Готово! Теперь каждый, кто заходит на сервер, сразу видит анкету: "
            "**пол**, **возраст**, **игры** и **ранг в Valorant**. Роли выдаются по ответам.\n"
            f"Игры в онбординге: {variant} (полный список — в /anketa).\n\n"
            "Проверь с другого аккаунта: выйди с сервера и зайди по приглашению.\n"
            "Изменить вопросы вручную: **Настройки сервера → Онбординг**."))


async def setup(bot):
    await bot.add_cog(Onboarding(bot))
