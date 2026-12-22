"""Модерация: бан, кик, тайм-аут, очистка, предупреждения + логи сообщений."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands
from discord.ext import commands

from core import embed, fail, log, ok, store, BLACK, DEEP, RED, WHITE


def can_act(inter: discord.Interaction, target: discord.Member) -> str | None:
    if target == inter.user:
        return "Нельзя применить это к себе."
    if target == inter.guild.owner:
        return "Это владелец сервера."
    if target.top_role >= inter.user.top_role and inter.user != inter.guild.owner:
        return "Роль цели выше или равна твоей."
    if target.top_role >= inter.guild.me.top_role:
        return "Роль цели выше роли бота."
    return None


async def mod_log(inter: discord.Interaction, action: str, target, reason: str, color: int = RED):
    e = embed(action, f"**Кто:** {target.mention} · `{target}`\n**Модератор:** {inter.user.mention}\n"
                      f"**Причина:** {reason}", color)
    await log(inter.guild, e)


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ban", description="Забанить участника")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    @app_commands.describe(delete_days="Удалить сообщения за N дней (0–7)")
    async def ban(self, inter: discord.Interaction, member: discord.Member, reason: str = "не указана",
                  delete_days: app_commands.Range[int, 0, 7] = 0):
        if err := can_act(inter, member):
            return await inter.response.send_message(embed=fail(err), ephemeral=True)
        try:
            await member.send(embed=embed("Бан", f"Ты забанен(а) на **{inter.guild.name}**.\nПричина: {reason}", BLACK))
        except discord.HTTPException:
            pass
        await member.ban(reason=f"{inter.user}: {reason}", delete_message_seconds=delete_days * 86400)
        await inter.response.send_message(embed=ok(f"**{member}** забанен(а). Причина: {reason}"))
        await mod_log(inter, "⛔ Бан", member, reason, BLACK)

    @app_commands.command(name="unban", description="Разбанить по ID")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    async def unban(self, inter: discord.Interaction, user_id: str, reason: str = "не указана"):
        try:
            user = await self.bot.fetch_user(int(user_id))
            await inter.guild.unban(user, reason=f"{inter.user}: {reason}")
        except (ValueError, discord.NotFound):
            return await inter.response.send_message(embed=fail("Такого бана нет."), ephemeral=True)
        await inter.response.send_message(embed=ok(f"**{user}** разбанен(а)."))
        await mod_log(inter, "🌱 Разбан", user, reason, WHITE)

    @app_commands.command(name="kick", description="Выгнать участника")
    @app_commands.default_permissions(kick_members=True)
    @app_commands.guild_only()
    async def kick(self, inter: discord.Interaction, member: discord.Member, reason: str = "не указана"):
        if err := can_act(inter, member):
            return await inter.response.send_message(embed=fail(err), ephemeral=True)
        await member.kick(reason=f"{inter.user}: {reason}")
        await inter.response.send_message(embed=ok(f"**{member}** выгнан(а). Причина: {reason}"))
        await mod_log(inter, "👢 Кик", member, reason, DEEP)

    @app_commands.command(name="mute", description="Тайм-аут участника")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    @app_commands.describe(minutes="Длительность в минутах (до 40320 = 28 дней)")
    async def mute(self, inter: discord.Interaction, member: discord.Member,
                   minutes: app_commands.Range[int, 1, 40320], reason: str = "не указана"):
        if err := can_act(inter, member):
            return await inter.response.send_message(embed=fail(err), ephemeral=True)
        await member.timeout(timedelta(minutes=minutes), reason=f"{inter.user}: {reason}")
        await inter.response.send_message(embed=ok(f"{member.mention} в тайм-ауте на {minutes} мин."))
        await mod_log(inter, f"🔇 Тайм-аут {minutes} мин", member, reason, DEEP)

    @app_commands.command(name="unmute", description="Снять тайм-аут")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def unmute(self, inter: discord.Interaction, member: discord.Member):
        await member.timeout(None, reason=f"{inter.user}: снятие тайм-аута")
        await inter.response.send_message(embed=ok(f"С {member.mention} снят тайм-аут."))
        await mod_log(inter, "🔊 Тайм-аут снят", member, "—", WHITE)

    @app_commands.command(name="clear", description="Удалить последние сообщения в канале")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    @app_commands.describe(amount="Сколько (1–100)", member="Только сообщения этого участника")
    async def clear(self, inter: discord.Interaction, amount: app_commands.Range[int, 1, 100],
                    member: discord.Member | None = None):
        await inter.response.defer(ephemeral=True)
        left = [amount]

        def check(m: discord.Message) -> bool:
            if left[0] <= 0 or (member and m.author != member):
                return False
            left[0] -= 1
            return True

        deleted = await inter.channel.purge(limit=amount if not member else 300, check=check,
                                            after=datetime.now(timezone.utc) - timedelta(days=14))
        await inter.followup.send(embed=ok(f"Удалено сообщений: **{len(deleted)}**"))
        await log(inter.guild, embed("🧹 Очистка", f"{inter.user.mention} удалил(а) {len(deleted)} сообщ. "
                                                  f"в {inter.channel.mention}", DEEP))

    # ---------------------------------------------------------- предупреждения

    @app_commands.command(name="warn", description="Выдать предупреждение")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def warn(self, inter: discord.Interaction, member: discord.Member, reason: str):
        if err := can_act(inter, member):
            return await inter.response.send_message(embed=fail(err), ephemeral=True)
        warns = store.guild(inter.guild.id).setdefault("warns", {}).setdefault(str(member.id), [])
        warns.append({"reason": reason, "by": inter.user.id, "at": int(datetime.now().timestamp())})
        store.save()
        await inter.response.send_message(embed=ok(f"{member.mention} получил(а) предупреждение №{len(warns)}: {reason}"))
        await mod_log(inter, f"⚠ Предупреждение №{len(warns)}", member, reason, DEEP)
        if len(warns) % 3 == 0:  # каждые 3 предупреждения — тайм-аут на час
            try:
                await member.timeout(timedelta(hours=1), reason="3 предупреждения")
                await inter.followup.send(embed=embed(desc=f"🔇 {member.mention}: 3 предупреждения → тайм-аут на 1 час", color=BLACK))
            except discord.HTTPException:
                pass

    @app_commands.command(name="warns", description="Посмотреть предупреждения участника")
    @app_commands.guild_only()
    async def warns(self, inter: discord.Interaction, member: discord.Member):
        items = store.guild(inter.guild.id).get("warns", {}).get(str(member.id), [])
        if not items:
            return await inter.response.send_message(embed=ok(f"У {member.mention} чистая история."), ephemeral=True)
        e = embed(f"Предупреждения · {member.display_name}")
        for i, w in enumerate(items[-15:], 1):
            e.add_field(name=f"№{i} · <t:{w['at']}:d>", value=f"{w['reason']} — <@{w['by']}>", inline=False)
        await inter.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="clearwarns", description="Сбросить предупреждения участника")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def clearwarns(self, inter: discord.Interaction, member: discord.Member):
        store.guild(inter.guild.id).get("warns", {}).pop(str(member.id), None)
        store.save()
        await inter.response.send_message(embed=ok(f"Предупреждения {member.mention} сброшены."))
        await mod_log(inter, "🧾 Сброс предупреждений", member, "—", WHITE)

    # ---------------------------------------------------------- логи сообщений

    @commands.Cog.listener()
    async def on_message_delete(self, msg: discord.Message):
        if not msg.guild or msg.author.bot:
            return
        e = embed("🗑 Сообщение удалено", f"{msg.author.mention} в {msg.channel.mention}\n\n"
                                         f"{(msg.content or '*без текста*')[:1500]}", BLACK)
        if msg.attachments:
            e.add_field(name="Вложения", value="\n".join(a.filename for a in msg.attachments)[:1000])
        await log(msg.guild, e)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not before.guild or before.author.bot or before.content == after.content:
            return
        e = embed("✏ Сообщение изменено", f"{before.author.mention} в {before.channel.mention} · "
                                          f"[перейти]({after.jump_url})", WHITE)
        e.add_field(name="Было", value=(before.content or "—")[:1000], inline=False)
        e.add_field(name="Стало", value=(after.content or "—")[:1000], inline=False)
        await log(before.guild, e)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
