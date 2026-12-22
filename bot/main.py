"""Точка входа бота XIII.  Запуск:  python bot/main.py"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import fail  # noqa: E402
from views import PERSISTENT_VIEWS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
log = logging.getLogger("lycoris")

COGS = ["cogs.setup", "cogs.welcome", "cogs.moderation", "cogs.utility", "cogs.onboarding", "cogs.emojis_cog", "cogs.stickers_cog", "cogs.rooms"]


class Lycoris(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True          # приветствия, роли
        intents.message_content = True  # логи изменённых/удалённых сообщений
        super().__init__(command_prefix=commands.when_mentioned, intents=intents,
                         activity=discord.Activity(type=discord.ActivityType.watching, name="XIII · /help"),
                         allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))

    async def setup_hook(self):
        if not (ROOT / "assets" / "generated" / "header_rules.gif").exists():
            log.info("Ассетов нет — генерирую…")
            sys.path.insert(0, str(ROOT))
            import generate_assets
            generate_assets.main()
        for view in PERSISTENT_VIEWS:
            self.add_view(view())
        for cog in COGS:
            await self.load_extension(cog)
        self.tree.on_error = self.on_app_error
        gid = os.getenv("GUILD_ID")
        if gid:  # мгновенная синхронизация на один сервер
            guild = discord.Object(int(gid))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
        else:    # глобально (может появиться не сразу)
            synced = await self.tree.sync()
        log.info("Слэш-команд синхронизировано: %d", len(synced))

    async def on_ready(self):
        log.info("🌺 Вошёл как %s (%s) · серверов: %d", self.user, self.user.id, len(self.guilds))

    async def on_app_error(self, inter: discord.Interaction, error: discord.app_commands.AppCommandError):
        original = getattr(error, "original", error)
        if isinstance(error, discord.app_commands.MissingPermissions):
            text = "Недостаточно прав."
        elif isinstance(original, discord.Forbidden):
            text = "Боту не хватает прав (или его роль ниже нужной)."
        else:
            log.exception("Ошибка команды", exc_info=original)
            text = f"Что-то пошло не так: `{type(original).__name__}`"
        send = inter.followup.send if inter.response.is_done() else inter.response.send_message
        try:
            await send(embed=fail(text), ephemeral=True)
        except discord.HTTPException:
            pass


def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token or token.startswith("вставь"):
        print("Нет токена. Скопируй .env.example → .env и впиши DISCORD_TOKEN.")
        sys.exit(1)
    Lycoris().run(token, root_logger=True)


if __name__ == "__main__":
    main()
