"""Полезное: help, инфо, аватар, оформленные объявления, повторная выдача панелей."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import anketa
from core import asset, channel, embed, fail, ok, RED, WHITE, BLACK

COLORS = {"красный": RED, "белый": WHITE, "чёрный": BLACK}
HEADERS = ["нет", "news", "stream", "welcome", "rules", "roles", "tickets", "verify"]


class EmbedModal(discord.ui.Modal, title="Объявление · XIII"):
    head = discord.ui.TextInput(label="Заголовок", max_length=200)
    body = discord.ui.TextInput(label="Текст", style=discord.TextStyle.paragraph, max_length=3500)

    def __init__(self, color: int, header: str, ping: discord.Role | None):
        super().__init__()
        self.color, self.header, self.ping = color, header, ping

    async def on_submit(self, inter: discord.Interaction):
        e = embed(self.head.value, self.body.value, self.color)
        e.set_author(name=inter.user.display_name, icon_url=inter.user.display_avatar.url)
        kwargs = {}
        if self.header != "нет":
            name = f"header_{self.header}.gif"
            e.set_image(url=f"attachment://{name}")
            kwargs["file"] = asset(name)
        await inter.channel.send(content=self.ping.mention if self.ping else None, embed=e,
                                 allowed_mentions=discord.AllowedMentions(roles=True), **kwargs)
        await inter.response.send_message(embed=ok("Опубликовано."), ephemeral=True)


class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="help", description="Все команды бота")
    async def help(self, inter: discord.Interaction):
        e = embed("XIII · команды", "Красный, белый, чёрный — и немного магии.")
        e.add_field(name="🌺 Оформление", value="`/setup` `/art` `/onboarding` `/onboarding-off` `/stickers` `/emojis` `/embed` `/welcome-test` `/divider`", inline=False)
        e.add_field(name="⚔ Модерация", value="`/ban` `/unban` `/kick` `/mute` `/unmute` `/clear`\n"
                                              "`/warn` `/warns` `/clearwarns`", inline=False)
        e.add_field(name="🎴 Разное", value="`/invite` `/anketa` `/userinfo` `/serverinfo` `/avatar` `/ping` `/perms`", inline=False)
        e.add_field(name="🔘 Кнопки", value="Верификация, уведомления, тикеты, голосовые комнаты — "
                                            "появляются после `/setup`.", inline=False)
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        await inter.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="anketa", description="Открыть анкету: пол, возраст, игры")
    @app_commands.guild_only()
    async def anketa_cmd(self, inter: discord.Interaction):
        if not anketa.ready(inter.guild):
            return await inter.response.send_message(embed=fail("Сервер ещё не настроен: /setup"), ephemeral=True)
        await inter.response.send_modal(anketa.ProfileModal(inter.user, verify=False))

    @app_commands.command(name="perms", description="Проверить, что участник видит и может в каналах")
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    async def perms(self, inter: discord.Interaction, member: discord.Member):
        need_text = {"view_channel": "видеть", "read_message_history": "читать историю",
                     "send_messages": "писать"}
        need_voice = {"view_channel": "видеть", "connect": "подключаться", "speak": "говорить"}
        lines = []
        for ch in inter.guild.channels:
            if isinstance(ch, discord.CategoryChannel):
                continue
            p = ch.permissions_for(member)
            need = need_voice if isinstance(ch, discord.VoiceChannel) else need_text
            if not p.view_channel:
                continue  # скрытые каналы — так задумано (например, персонал)
            missing = [txt for attr, txt in need.items() if not getattr(p, attr)]
            if missing:
                lines.append(f"{ch.mention}: нет — {', '.join(missing)}")
        roles = ", ".join(r.mention for r in reversed(member.roles) if r != inter.guild.default_role) or "только @everyone"
        e = embed(f"Права · {member.display_name}", f"**Роли:** {roles}")
        if member.is_timed_out():
            e.add_field(name="⚠ Тайм-аут", value="Участник в тайм-ауте — это урезает права.", inline=False)
        if member.pending:
            e.add_field(name="⚠ Не принял правила Discord",
                        value="На сервере включён экран правил: участник должен нажать «Принять» внизу чата.",
                        inline=False)
        e.add_field(name="Видимые каналы без нужных прав",
                    value="\n".join(lines)[:1000] or "Всё в порядке 🌺", inline=False)
        if lines:
            e.add_field(name="Как исправить", value="Запусти `/setup` ещё раз — он выдаст права явно.", inline=False)
        await inter.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="invite", description="Получить ссылку-приглашение на сервер")
    @app_commands.guild_only()
    async def invite(self, inter: discord.Interaction):
        ch = channel(inter.guild, "welcome_channel") or inter.channel
        try:
            inv = await ch.create_invite(max_age=7 * 86400, max_uses=0, unique=False,
                                         reason=f"/invite от {inter.user}")
        except discord.HTTPException:
            return await inter.response.send_message(embed=fail("Не получилось создать приглашение."), ephemeral=True)
        e = embed("Пригласи друзей в XIII", f"Отправь эту ссылку другу:\n**{inv.url}**\n\nСсылка действует 7 дней.")
        await inter.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="ping", description="Задержка бота")
    async def ping(self, inter: discord.Interaction):
        await inter.response.send_message(embed=ok(f"Понг · {round(self.bot.latency * 1000)} мс"), ephemeral=True)

    @app_commands.command(name="embed", description="Опубликовать оформленное объявление")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    @app_commands.describe(color="Цвет полосы", header="Анимированная шапка", ping="Кого пингануть")
    @app_commands.choices(
        color=[app_commands.Choice(name=n, value=n) for n in COLORS],
        header=[app_commands.Choice(name=h, value=h) for h in HEADERS])
    async def embed_cmd(self, inter: discord.Interaction, color: str = "красный", header: str = "news",
                        ping: discord.Role | None = None):
        await inter.response.send_modal(EmbedModal(COLORS[color], header, ping))

    @app_commands.command(name="divider", description="Вставить анимированный разделитель")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def divider(self, inter: discord.Interaction):
        await inter.response.send_message(embed=ok("Готово."), ephemeral=True)
        await inter.channel.send(file=asset("divider.gif"))

    @app_commands.command(name="userinfo", description="Информация об участнике")
    @app_commands.guild_only()
    async def userinfo(self, inter: discord.Interaction, member: discord.Member | None = None):
        m = member or inter.user
        e = embed(m.display_name, m.mention, m.color.value or RED)
        e.set_thumbnail(url=m.display_avatar.url)
        e.add_field(name="Аккаунт создан", value=f"<t:{int(m.created_at.timestamp())}:D>")
        e.add_field(name="На сервере с", value=f"<t:{int(m.joined_at.timestamp())}:D>" if m.joined_at else "—")
        roles = [r.mention for r in reversed(m.roles) if r != inter.guild.default_role]
        e.add_field(name=f"Роли ({len(roles)})", value=" ".join(roles[:20]) or "—", inline=False)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="serverinfo", description="Информация о сервере")
    @app_commands.guild_only()
    async def serverinfo(self, inter: discord.Interaction):
        g = inter.guild
        e = embed(g.name, g.description)
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        if g.banner:
            e.set_image(url=g.banner.url)
        e.add_field(name="Владелец", value=f"<@{g.owner_id}>")
        e.add_field(name="Участники", value=str(g.member_count))
        e.add_field(name="Бусты", value=f"{g.premium_subscription_count} · ур. {g.premium_tier}")
        e.add_field(name="Каналы", value=f"💬 {len(g.text_channels)} · 🔊 {len(g.voice_channels)}")
        e.add_field(name="Роли", value=str(len(g.roles)))
        e.add_field(name="Создан", value=f"<t:{int(g.created_at.timestamp())}:D>")
        await inter.response.send_message(embed=e)

    @app_commands.command(name="avatar", description="Аватар участника")
    async def avatar(self, inter: discord.Interaction, user: discord.User | None = None):
        u = user or inter.user
        e = embed(f"Аватар · {u.display_name}")
        e.set_image(url=u.display_avatar.replace(size=1024).url)
        await inter.response.send_message(embed=e)


async def setup(bot):
    await bot.add_cog(Utility(bot))
