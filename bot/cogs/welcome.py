"""Приветствия с анимированной GIF-карточкой и прощания."""
from __future__ import annotations

import asyncio
import io

import discord
from discord import app_commands
from discord.ext import commands

import art
from core import channel, embed, log, role, BLACK, WHITE, store


async def make_card(member: discord.Member) -> discord.File:
    try:
        avatar = await member.display_avatar.replace(size=256, format="png").read()
    except discord.HTTPException:
        avatar = None
    data = await asyncio.to_thread(art.welcome_card, member.display_name, avatar,
                                   member.guild.member_count or 0, member.guild.name)
    return discord.File(io.BytesIO(data), filename="welcome.gif")


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def greet(self, member: discord.Member, ch: discord.abc.Messageable):
        rules = channel(member.guild, "rules_channel")
        verify = channel(member.guild, "verify_channel")
        desc = f"{member.mention}, добро пожаловать в XIII.\n"
        if rules:
            desc += f"\n📜 Прочитай {rules.mention}"
        if verify:
            if store.get(member.guild.id, "onboarding"):
                desc += f"\n📝 Изменить ответы анкеты — {verify.mention}"
            else:
                desc += f"\n📝 Заполни анкету в {verify.mention}"
        e = embed(f"ようこそ · {member.display_name}", desc)
        e.set_image(url="attachment://welcome.gif")
        e.set_thumbnail(url=member.display_avatar.url)
        await ch.send(content=member.mention, embed=e, file=await make_card(member))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        if r := role(member.guild, "member_role"):  # «ботик» — всем, кто зашёл
            try:
                await member.add_roles(r, reason="Новый участник")
            except discord.HTTPException:
                pass
        if ch := channel(member.guild, "welcome_channel"):
            await self.greet(member, ch)
        e = embed("Вход", f"{member.mention} · `{member}`\nАккаунт создан <t:{int(member.created_at.timestamp())}:R>", WHITE)
        e.set_thumbnail(url=member.display_avatar.url)
        await log(member.guild, e)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        if ch := channel(member.guild, "welcome_channel"):
            await ch.send(embed=embed(desc=f"🥀 **{member.display_name}** покинул(а) сад. "
                                           "Лепестки опадают, но корни остаются.", color=BLACK))
        await log(member.guild, embed("Выход", f"`{member}` ({member.id})", BLACK))

    @app_commands.command(name="welcome-test", description="Показать приветственную карточку на себе")
    @app_commands.guild_only()
    async def welcome_test(self, inter: discord.Interaction):
        await inter.response.defer(thinking=True)
        e = embed(f"ようこそ · {inter.user.display_name}", "Так увидят приветствие новые участники.")
        e.set_image(url="attachment://welcome.gif")
        await inter.followup.send(embed=e, file=await make_card(inter.user))


async def setup(bot):
    await bot.add_cog(Welcome(bot))
