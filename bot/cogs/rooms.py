"""Личные голосовые комнаты.

Заходишь в «➕ создать комнату» — бот создаёт твою комнату и переносит тебя туда.
В чате комнаты появляется панель с кнопками (переименовать, лимит, закрыть,
скрыть, выгнать, передать). Когда все выходят — комната удаляется.
"""
from __future__ import annotations

import discord
from discord.ext import commands

from core import BLACK, RED, embed, fail, ok, store

P = discord.PermissionOverwrite
OWNER = dict(view_channel=True, connect=True, speak=True, stream=True, move_members=True,
             mute_members=True, deafen_members=True, priority_speaker=True)


def room_name(member: discord.Member) -> str:
    return f"⤷ ⁝ {member.display_name[:60]}﹒✦"


def rooms(g: discord.Guild) -> dict[str, int]:
    """{id комнаты: id владельца}"""
    return store.get(g.id, "rooms", {})


def set_owner(g: discord.Guild, ch_id: int, owner_id: int | None):
    r = dict(rooms(g))
    if owner_id is None:
        r.pop(str(ch_id), None)
    else:
        r[str(ch_id)] = owner_id
    store.set(g.id, rooms=r)


def panel_embed(ch: discord.VoiceChannel, owner: discord.Member | None) -> discord.Embed:
    e = embed(f"₊ ⊹ 部屋 · твоя комната ⊹ ₊",
              f"Владелец: {owner.mention if owner else '—'}\n"
              "-# Управляй комнатой кнопками ниже. Когда все выйдут, она удалится сама.",
              RED)
    return e


# ---------------------------------------------------------------- модалки

class RenameModal(discord.ui.Modal, title="Название комнаты"):
    name = discord.ui.TextInput(label="Новое название", max_length=60)

    def __init__(self, ch: discord.VoiceChannel):
        super().__init__()
        self.ch = ch
        self.name.default = ch.name

    async def on_submit(self, inter: discord.Interaction):
        await self.ch.edit(name=str(self.name)[:100], reason=f"комната: {inter.user}")
        await inter.response.send_message(embed=ok(f"Название: **{self.name}**"), ephemeral=True)


class LimitModal(discord.ui.Modal, title="Лимит участников"):
    limit = discord.ui.TextInput(label="Сколько человек (0 — без лимита)", max_length=2, placeholder="5")

    def __init__(self, ch: discord.VoiceChannel):
        super().__init__()
        self.ch = ch

    async def on_submit(self, inter: discord.Interaction):
        try:
            n = max(0, min(99, int(str(self.limit))))
        except ValueError:
            return await inter.response.send_message(embed=fail("Нужно число от 0 до 99."), ephemeral=True)
        await self.ch.edit(user_limit=n, reason=f"комната: {inter.user}")
        await inter.response.send_message(embed=ok(f"Лимит: **{n or 'без лимита'}**"), ephemeral=True)


class KickSelect(discord.ui.UserSelect):
    def __init__(self, ch: discord.VoiceChannel, transfer: bool = False):
        super().__init__(placeholder="Передать комнату…" if transfer else "Кого выгнать?",
                         min_values=1, max_values=1)
        self.ch, self.transfer = ch, transfer

    async def callback(self, inter: discord.Interaction):
        target = self.values[0]
        if not isinstance(target, discord.Member) or target.bot or target.id == inter.user.id:
            return await inter.response.edit_message(embed=fail("Выбери другого участника."), view=None)
        if self.transfer:
            if target not in self.ch.members:
                return await inter.response.edit_message(embed=fail("Он должен быть в комнате."), view=None)
            await self.ch.set_permissions(inter.user, overwrite=None)
            await self.ch.set_permissions(target, overwrite=P(**OWNER))
            set_owner(self.ch.guild, self.ch.id, target.id)
            await inter.response.edit_message(embed=ok(f"Комната передана {target.mention}"), view=None)
            await self.ch.send(embed=ok(f"Новый владелец комнаты — {target.mention}"))
            return
        await self.ch.set_permissions(target, connect=False, reason=f"выгнан: {inter.user}")
        if target in self.ch.members:
            await target.move_to(None)
        await inter.response.edit_message(embed=ok(f"{target.mention} выгнан и не сможет зайти"), view=None)


# ---------------------------------------------------------------- панель

class RoomPanel(discord.ui.View):
    """Постоянная панель (работает и после перезапуска бота)."""

    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, inter: discord.Interaction) -> bool:
        ch = inter.channel
        owner = rooms(inter.guild).get(str(getattr(ch, "id", 0)))
        if owner is None:
            await inter.response.send_message(embed=fail("Это уже не комната."), ephemeral=True)
            return False
        if inter.data.get("custom_id") == "room:claim":
            return True
        if inter.user.id != owner:
            await inter.response.send_message(embed=fail("Управлять может только владелец комнаты."),
                                              ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Название", emoji="✏️", style=discord.ButtonStyle.secondary, custom_id="room:rename", row=0)
    async def rename(self, inter: discord.Interaction, _):
        await inter.response.send_modal(RenameModal(inter.channel))

    @discord.ui.button(label="Лимит", emoji="👥", style=discord.ButtonStyle.secondary, custom_id="room:limit", row=0)
    async def limit(self, inter: discord.Interaction, _):
        await inter.response.send_modal(LimitModal(inter.channel))

    @discord.ui.button(label="Закрыть", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="room:lock", row=0)
    async def lock(self, inter: discord.Interaction, _):
        await self._toggle(inter, "connect", "🔒 Комната закрыта — зайти нельзя",
                           "🔓 Комната открыта")

    @discord.ui.button(label="Скрыть", emoji="👁️", style=discord.ButtonStyle.secondary, custom_id="room:hide", row=0)
    async def hide(self, inter: discord.Interaction, _):
        await self._toggle(inter, "view_channel", "🙈 Комната скрыта из списка", "👁️ Комната снова видна")

    @discord.ui.button(label="Выгнать", emoji="👢", style=discord.ButtonStyle.secondary, custom_id="room:kick", row=1)
    async def kick(self, inter: discord.Interaction, _):
        v = discord.ui.View(timeout=60)
        v.add_item(KickSelect(inter.channel))
        await inter.response.send_message(view=v, ephemeral=True)

    @discord.ui.button(label="Передать", emoji="👑", style=discord.ButtonStyle.secondary, custom_id="room:transfer", row=1)
    async def transfer(self, inter: discord.Interaction, _):
        v = discord.ui.View(timeout=60)
        v.add_item(KickSelect(inter.channel, transfer=True))
        await inter.response.send_message(view=v, ephemeral=True)

    @discord.ui.button(label="Забрать", emoji="🌺", style=discord.ButtonStyle.danger, custom_id="room:claim", row=1)
    async def claim(self, inter: discord.Interaction, _):
        ch: discord.VoiceChannel = inter.channel
        owner_id = rooms(inter.guild).get(str(ch.id))
        if inter.user.id == owner_id:
            return await inter.response.send_message(embed=fail("Комната и так твоя."), ephemeral=True)
        if any(m.id == owner_id for m in ch.members):
            return await inter.response.send_message(embed=fail("Владелец ещё в комнате."), ephemeral=True)
        if inter.user not in ch.members:
            return await inter.response.send_message(embed=fail("Сначала зайди в комнату."), ephemeral=True)
        old = inter.guild.get_member(owner_id) if owner_id else None
        if old:
            await ch.set_permissions(old, overwrite=None)
        await ch.set_permissions(inter.user, overwrite=P(**OWNER))
        set_owner(inter.guild, ch.id, inter.user.id)
        await inter.response.send_message(embed=ok(f"Теперь комната принадлежит {inter.user.mention}"))

    async def _toggle(self, inter: discord.Interaction, perm: str, on: str, off: str):
        ch: discord.VoiceChannel = inter.channel
        g = inter.guild
        targets = [g.default_role]
        member_role_id = store.get(g.id, "member_role")
        if member_role_id and (r := g.get_role(member_role_id)):
            targets.append(r)
        closed = getattr(ch.overwrites_for(g.default_role), perm) is False
        for t in targets:
            ow = ch.overwrites_for(t)
            setattr(ow, perm, None if closed else False)
            await ch.set_permissions(t, overwrite=ow, reason=f"комната: {inter.user}")
        await inter.response.send_message(embed=ok(off if closed else on), ephemeral=True)


# ---------------------------------------------------------------- логика

class Rooms(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        # комнаты, которые опустели, пока бот был выключен
        for g in self.bot.guilds:
            for ch_id in list(rooms(g)):
                ch = g.get_channel(int(ch_id))
                if ch is None:
                    set_owner(g, int(ch_id), None)
                elif not ch.members:
                    await self._delete(ch)

    async def _delete(self, ch: discord.VoiceChannel):
        set_owner(ch.guild, ch.id, None)
        try:
            await ch.delete(reason="XIII: комната опустела")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState,
                                    after: discord.VoiceState):
        g = member.guild
        creator = store.get(g.id, "voice_create")
        if after.channel and after.channel.id == creator and not member.bot:
            await self._create(member, after.channel)
        if before.channel and str(before.channel.id) in rooms(g) and not before.channel.members:
            await self._delete(before.channel)

    async def _create(self, member: discord.Member, creator: discord.VoiceChannel):
        g = member.guild
        # уже есть своя комната — просто перенести туда
        for ch_id, owner in rooms(g).items():
            if owner == member.id and (ch := g.get_channel(int(ch_id))):
                return await member.move_to(ch)
        overwrites = dict(creator.category.overwrites) if creator.category else {}
        overwrites[member] = P(**OWNER)
        try:
            ch = await g.create_voice_channel(
                room_name(member), category=creator.category, overwrites=overwrites,
                bitrate=min(g.bitrate_limit, 96000), reason=f"XIII: комната {member}")
            set_owner(g, ch.id, member.id)
            await member.move_to(ch)
        except discord.HTTPException:
            return
        if not ch.members:  # успел выйти, пока создавалась
            return await self._delete(ch)
        try:
            await ch.send(content=member.mention, embed=panel_embed(ch, member), view=RoomPanel())
        except discord.HTTPException:
            pass


async def setup(bot: commands.Bot):
    bot.add_view(RoomPanel())
    await bot.add_cog(Rooms(bot))
