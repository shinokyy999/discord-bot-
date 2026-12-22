"""Постоянные кнопки и меню (работают и после перезапуска бота)."""
from __future__ import annotations

import asyncio

import discord

import anketa
from core import embed, fail, log, ok, role, store, BLACK, WHITE

COLOR_ROLES = {  # ключ хранилища → (название, цвет, эмодзи)
    "color_red": ("Алый", 0xC81020, "🩸"),
    "color_white": ("Белый", 0xF5F0EC, "🤍"),
    "color_black": ("Чёрный", 0x1A1A1A, "🖤"),
}
PING_ROLES = {  # название, эмодзи, цвет
    "ping_news": ("Новости", "🔔", 0xFFD166),
    "ping_events": ("Ивенты", "🎉", 0xEF476F),
    "ping_games": ("Игры", "🎮", 0x06D6A0),
}


# ---------------------------------------------------------------- верификация

class VerifyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Заполнить анкету", emoji="📝",
                       style=discord.ButtonStyle.danger, custom_id="lyc:verify")
    async def verify(self, inter: discord.Interaction, _):
        member = inter.user
        r_member = role(inter.guild, "member_role")
        if not r_member or not anketa.ready(inter.guild):
            return await inter.response.send_message(embed=fail("Сервер ещё не настроен: /setup"), ephemeral=True)
        # окно анкеты; роль участника выдаётся после отправки
        await inter.response.send_modal(anketa.ProfileModal(member, verify=r_member not in member.roles))


# ---------------------------------------------------------------- роли

class ColorSelect(discord.ui.Select):
    def __init__(self):
        opts = [discord.SelectOption(label=n, emoji=em, value=k) for k, (n, _, em) in COLOR_ROLES.items()]
        opts.append(discord.SelectOption(label="Без цвета", emoji="✖️", value="none"))
        super().__init__(placeholder="🎨 Цвет ника", options=opts, custom_id="lyc:colors")

    async def callback(self, inter: discord.Interaction):
        member = inter.user
        all_colors = [r for k in COLOR_ROLES if (r := role(inter.guild, k))]
        await member.remove_roles(*[r for r in all_colors if r in member.roles], reason="Смена цвета")
        choice = self.values[0]
        if choice != "none" and (r := role(inter.guild, choice)):
            await member.add_roles(r, reason="Смена цвета")
            return await inter.response.send_message(embed=ok(f"Теперь твой цвет — {r.mention}"), ephemeral=True)
        await inter.response.send_message(embed=ok("Цвет снят."), ephemeral=True)


class PingSelect(discord.ui.Select):
    def __init__(self):
        opts = [discord.SelectOption(label=n, emoji=em, value=k) for k, (n, em, _) in PING_ROLES.items()]
        super().__init__(placeholder="🔔 Уведомления (можно несколько)", options=opts,
                         min_values=0, max_values=len(opts), custom_id="lyc:pings")

    async def callback(self, inter: discord.Interaction):
        member = inter.user
        add, remove = [], []
        for k in PING_ROLES:
            r = role(inter.guild, k)
            if not r:
                continue
            (add if k in self.values else remove).append(r)
        await member.add_roles(*[r for r in add if r not in member.roles], reason="Роли уведомлений")
        await member.remove_roles(*[r for r in remove if r in member.roles], reason="Роли уведомлений")
        names = ", ".join(r.mention for r in add) or "ничего"
        await inter.response.send_message(embed=ok(f"Подписки: {names}"), ephemeral=True)


class RolesView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ColorSelect())
        self.add_item(PingSelect())

    @discord.ui.button(label="Изменить анкету", emoji="📝", style=discord.ButtonStyle.secondary,
                       custom_id="lyc:anketa", row=2)
    async def edit_anketa(self, inter: discord.Interaction, _):
        if not anketa.ready(inter.guild):
            return await inter.response.send_message(embed=fail("Сервер ещё не настроен: /setup"), ephemeral=True)
        await inter.response.send_modal(anketa.ProfileModal(inter.user, verify=False))


# ---------------------------------------------------------------- тикеты

class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Открыть тикет", emoji="🎫", style=discord.ButtonStyle.danger,
                       custom_id="lyc:ticket_open")
    async def open(self, inter: discord.Interaction, _):
        g, user = inter.guild, inter.user
        cat = g.get_channel(store.get(g.id, "ticket_category") or 0)
        staff = role(g, "staff_role")
        existing = discord.utils.get(g.text_channels, topic=f"ticket:{user.id}")
        if existing:
            return await inter.response.send_message(embed=fail(f"У тебя уже есть тикет: {existing.mention}"),
                                                     ephemeral=True)
        overwrites = {
            g.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, read_message_history=True, send_messages=True,
                                        attach_files=True, embed_links=True),
            g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        if staff:
            overwrites[staff] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                            send_messages=True, attach_files=True)
        n = store.get(g.id, "ticket_counter", 0) + 1
        store.set(g.id, ticket_counter=n)
        ch = await g.create_text_channel(f"⤷⠀⁝⠀тикет-{n:04d}﹒♡", category=cat if isinstance(cat, discord.CategoryChannel) else None,
                                         overwrites=overwrites, topic=f"ticket:{user.id}")
        e = embed("Тикет открыт", f"{user.mention}, опиши свой вопрос — {staff.mention if staff else 'команда'} скоро ответит.\n"
                  "Когда всё решится, нажми кнопку ниже.")
        await ch.send(content=user.mention, embed=e, view=TicketCloseView())
        await inter.response.send_message(embed=ok(f"Тикет создан: {ch.mention}"), ephemeral=True)
        await log(g, embed("Тикет открыт", f"{user.mention} → {ch.mention}", WHITE))


class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Закрыть", emoji="🔒", style=discord.ButtonStyle.secondary,
                       custom_id="lyc:ticket_close")
    async def close(self, inter: discord.Interaction, _):
        ch = inter.channel
        owner = ch.topic.split(":")[1] if ch.topic and ch.topic.startswith("ticket:") else None
        staff = role(inter.guild, "staff_role")
        allowed = (str(inter.user.id) == owner or inter.user.guild_permissions.manage_channels
                   or (staff and staff in inter.user.roles))
        if not allowed:
            return await inter.response.send_message(embed=fail("Закрыть тикет может автор или персонал."), ephemeral=True)
        await inter.response.send_message(embed=embed(desc="🥀 Тикет закроется через 5 секунд…", color=BLACK))
        await log(inter.guild, embed("Тикет закрыт", f"`#{ch.name}` закрыл(а) {inter.user.mention}", BLACK))
        await asyncio.sleep(5)
        await ch.delete(reason=f"Тикет закрыт: {inter.user}")


PERSISTENT_VIEWS = (VerifyView, RolesView, TicketPanelView, TicketCloseView)
