**English** · [Українська](README.uk.md)

![XIII](docs/images/banner.gif)

# XIII: Discord server bot

A Discord bot that builds and runs a fully styled community server: roles, channels, welcome cards, a member survey, support tickets, private voice rooms and moderation. It draws its own graphics in code, including the animated GIFs, in one red, white and black style with spider lilies and Japanese calligraphy.

**Stack:** Python · discord.py · Pillow · NumPy · systemd · Google Cloud

> The bot's interface in Discord is in Russian, because it was made for a Russian-speaking community.

## Highlights

- **One command sets up the whole server.** `/setup` creates roles, categories, channels and button panels. It is safe to run again: it reuses what already exists and refreshes the panels.
- **Graphics are generated in code.** Pillow and NumPy render the banners, headers, stickers, emojis and a personal welcome card for each new member.
- **Buttons, menus and forms.** The survey, role menu, tickets and voice room controls all work through Discord's own interface.
- **Runs around the clock.** Install and update scripts set the bot up as a systemd service on a Linux server, with automatic restart.

## Gallery

**Welcome card** with the new member's avatar, name and number:

![Welcome card](docs/images/welcome.gif)

**Channel headers:**

![Rules header](docs/images/header_rules.gif)
![Support header](docs/images/header_support.gif)

**Stickers:**

![Stickers](docs/images/stickers.png)

## Features

| Feature | What it does |
|---|---|
| **Server setup** | `/setup` builds the server; `/art` updates only the icon, banner and invite background; `/rules` refreshes the rules panel |
| **Welcome and farewell** | Animated card for new members, automatic member role, farewell message |
| **Survey** | A form for gender, age, games and Valorant rank that assigns matching roles. Members can edit it at any time with `/anketa` |
| **Discord onboarding** | `/onboarding` asks the same questions as members join; `/onboarding-off` turns this off and keeps the questions |
| **Tickets** | A button opens a private channel with the staff, another one closes it |
| **Private voice rooms** | Joining a special channel creates a personal room. Its owner can rename, limit, lock or hide it, remove members and hand it over. Empty rooms are deleted |
| **Moderation** | `/ban` `/unban` `/kick` `/mute` `/unmute` `/clear` `/warn` `/warns` `/clearwarns`. Three warnings lead to a one-hour timeout |
| **Logs** | Joins, leaves, edited and deleted messages, moderator actions |
| **Stickers and emojis** | `/stickers` uploads 4 stickers, `/emojis` uploads 15 emojis |
| **Utilities** | `/embed` `/divider` `/invite` `/userinfo` `/serverinfo` `/avatar` `/perms` `/ping` `/help` |

## Getting started

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications). On the **Bot** tab, copy the token and enable **Server Members Intent** and **Message Content Intent**.
2. In **OAuth2 → URL Generator**, select `bot` and `applications.commands` with the **Administrator** permission, then invite the bot to your server.
3. Download the code and create the settings file:

   ```bash
   git clone https://github.com/shinokyy999/discord-bot-.git
   cd discord-bot-
   pip install -r requirements.txt
   cp .env.example .env
   ```

4. Put your `DISCORD_TOKEN` and server ID (`GUILD_ID`) in `.env`, then start the bot:

   ```bash
   python bot/main.py
   ```

   On Windows you can run `start.bat` instead: it installs the dependencies and starts the bot.
5. In the server settings, move the bot's role to the top of the role list and run `/setup`.

An animated server icon needs boost level 1, a server banner level 2 and an animated banner level 3.

### Running on a Linux server

On Ubuntu or Debian, from the repository folder:

```bash
bash deploy/install.sh   # dependencies, swap, systemd service
nano .env                # token and server ID
sudo systemctl start xiii-bot
```

To update to the latest version: `bash deploy/update.sh`.

## Project structure

```
bot/main.py             startup, intents, command sync
bot/core.py             settings storage, embed style, logs
bot/art.py              banners, headers, welcome cards
bot/stickers.py         stickers
bot/emojis.py           emojis
bot/anketa.py           survey form and role lists
bot/rules.py            server rules text and panel
bot/views.py            buttons and menus
bot/cogs/               commands: setup, welcome, onboarding, moderation, rooms, utility…
deploy/                 install and update scripts for Linux
generate_assets.py      renders all graphics into assets/generated
generate_docs_images.py renders the images for this README
```

## Customisation

- Channel names: `N` and `VOICES` in `bot/cogs/setup.py`
- Survey options: `bot/anketa.py`
- Rules text: `bot/rules.py`
- Streamer links: `TWITCH_URL` and `TELEGRAM_URL` in `bot/views.py`
- Graphics: edit `bot/art.py`, then run `python generate_assets.py`. You can put your own base images in `assets/source/` (`lycoris.png`, `brush_x.webp`, `calligraphy.png`); without them the bot draws its own.

## Fonts

[Yuji Syuku](https://fonts.google.com/specimen/Yuji+Syuku) and [Marck Script](https://fonts.google.com/specimen/Marck+Script), both under the SIL Open Font License. The license texts are in `assets/fonts/`.
