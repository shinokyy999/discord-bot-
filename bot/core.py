"""Общие вещи: хранилище настроек, оформление эмбедов, отправка логов."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import discord

from art import OUT as ASSETS

DATA = Path(__file__).resolve().parent.parent / "data" / "guilds.json"

RED = 0xC81020
DEEP = 0x78060F
WHITE = 0xF5F0EC
BLACK = 0x111111
FOOTER = "XIII"


class Store:
    """Простой JSON-файл: настройки и предупреждения по серверам."""

    def __init__(self, path: Path = DATA):
        self.path = path
        self.lock = threading.Lock()
        self.data: dict = json.loads(path.read_text("utf-8")) if path.exists() else {}

    def guild(self, gid: int) -> dict:
        return self.data.setdefault(str(gid), {})

    def get(self, gid: int, key: str, default=None):
        return self.guild(gid).get(key, default)

    def set(self, gid: int, **values):
        self.guild(gid).update(values)
        self.save()

    def save(self):
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")
            tmp.replace(self.path)


store = Store()


def embed(title: str | None = None, desc: str | None = None, color: int = WHITE) -> discord.Embed:
    e = discord.Embed(title=title, description=desc, color=color,
                      timestamp=datetime.now(timezone.utc))
    e.set_footer(text=FOOTER)
    return e


def asset(name: str) -> discord.File:
    return discord.File(ASSETS / name, filename=name)


def ok(text: str) -> discord.Embed:
    return embed(desc=f"🌺 {text}", color=WHITE)


def fail(text: str) -> discord.Embed:
    return embed(desc=f"🥀 {text}", color=BLACK)


def channel(guild: discord.Guild, key: str):
    cid = store.get(guild.id, key)
    return guild.get_channel(cid) if cid else None


def role(guild: discord.Guild, key: str):
    rid = store.get(guild.id, key)
    return guild.get_role(rid) if rid else None


async def log(guild: discord.Guild, e: discord.Embed):
    ch = channel(guild, "log_channel")
    if isinstance(ch, discord.TextChannel):
        try:
            await ch.send(embed=e)
        except discord.HTTPException:
            pass
