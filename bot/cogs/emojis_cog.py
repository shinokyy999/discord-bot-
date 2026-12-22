"""/emojis — загружает на сервер эмодзи XIII (бело-красные)."""
from __future__ import annotations

import asyncio

import discord
from discord import app_commands
from discord.ext import commands

import emojis as art_emojis
from art import OUT
from core import fail, ok


class Emojis(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="emojis", description="Загрузить на сервер эмодзи XIII")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def emojis(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        e_dir = OUT / "emojis"
        if not e_dir.exists():
            await asyncio.to_thread(art_emojis.generate)

        existing = {e.name for e in g.emojis}
        static_free = g.emoji_limit - sum(not e.animated for e in g.emojis)
        anim_free = g.emoji_limit - sum(e.animated for e in g.emojis)
        added, errors, skipped = 0, [], []
        for path in sorted(e_dir.iterdir()):
            name = path.stem
            if name in existing:
                continue
            animated = path.suffix == ".gif"
            if (anim_free if animated else static_free) <= 0:
                skipped.append(f":{name}:")
                continue
            try:
                await g.create_custom_emoji(name=name, image=path.read_bytes(), reason="XIII /emojis")
                added += 1
                if animated:
                    anim_free -= 1
                else:
                    static_free -= 1
            except discord.HTTPException as e:
                errors.append(f"🥀 :{name}: — {e.text}")

        lines = [f"🌺 Эмодзи добавлено: **{added}**", *errors]
        if skipped:
            lines.append("Не хватило мест: " + ", ".join(skipped))
        if added == 0 and not errors and not skipped:
            lines.append("Всё уже было загружено раньше.")
        text = "\n".join(lines)
        await inter.followup.send(embed=fail(text) if added == 0 and (errors or skipped) else ok(text))


async def setup(bot):
    await bot.add_cog(Emojis(bot))
