"""/stickers — загружает на сервер анимированные стикеры XIII."""
from __future__ import annotations

import asyncio

import discord
from discord import app_commands
from discord.ext import commands

import stickers as art_stickers
from art import OUT
from core import fail, ok


class Stickers(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="stickers", description="Загрузить на сервер стикеры XIII")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(replace="Удалить старые стикеры XIII (в т.ч. анимированные) и загрузить новые")
    @app_commands.guild_only()
    async def stickers(self, inter: discord.Interaction, replace: bool = False):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        s_dir = OUT / "stickers"
        if not all((s_dir / art_stickers.file_name(n)).exists() for n, *_ in art_stickers.STICKERS):
            await asyncio.to_thread(art_stickers.generate)

        current = await g.fetch_stickers()
        removed = 0
        if replace:
            ours = {n for n, *_ in art_stickers.STICKERS} | art_stickers.OLD_NAMES
            for st in current:
                if st.name in ours:
                    try:
                        await st.delete(reason="XIII /stickers replace")
                        removed += 1
                    except discord.HTTPException:
                        pass
            current = await g.fetch_stickers()
        have = {s.name for s in current}
        free = g.sticker_limit - len(have)  # без бустов — 5 мест
        added, errors, skipped = 0, [], []
        for name, desc, tag, *_ in art_stickers.STICKERS:
            if name in have:
                continue
            if free <= 0:
                skipped.append(f"«{name}»")
                continue
            try:
                await g.create_sticker(name=name, description=desc, emoji=tag,
                                       file=discord.File(s_dir / art_stickers.file_name(name)),
                                       reason="XIII /stickers")
                added += 1
                free -= 1
            except discord.HTTPException as e:
                errors.append(f"🥀 «{name}» — {e.text}")

        lines = [f"🌺 Стикеров добавлено: **{added}**", *errors]
        if removed:
            lines.insert(0, f"🗑 Старых стикеров удалено: **{removed}**")
        if skipped:
            lines.append("Не хватило мест (нужны бусты): " + ", ".join(skipped))
        if added == 0 and not errors and not skipped:
            lines.append("Всё уже было загружено раньше.")
        text = "\n".join(lines)
        await inter.followup.send(embed=fail(text) if added == 0 and (errors or skipped) else ok(text))


async def setup(bot):
    await bot.add_cog(Stickers(bot))
