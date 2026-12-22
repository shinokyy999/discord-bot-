#!/usr/bin/env bash
# Установка бота XIII на Linux-сервер (Ubuntu/Debian): Python, зависимости, swap и автозапуск.
# Запуск из папки репозитория:  bash deploy/install.sh
set -e
cd "$(dirname "$0")/.."
DIR="$(pwd)"

echo "==> Пакеты"
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip unzip fonts-dejavu-core fonts-noto-cjk

echo "==> Виртуальное окружение и зависимости"
python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "==> Swap 1 ГБ (страховка для серверов с 1 ГБ памяти)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 1G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null
  sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "==> Архив с картинками и настройками (если загружен)"
if [ -f "$HOME/xiii-pack.zip" ]; then
  unzip -oq "$HOME/xiii-pack.zip" -d "$DIR"
  echo "    распакован xiii-pack.zip"
fi

[ -f .env ] || cp .env.example .env
chmod 600 .env

echo "==> Служба автозапуска"
sudo tee /etc/systemd/system/xiii-bot.service >/dev/null <<UNIT
[Unit]
Description=XIII Discord bot
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR
ExecStart=$DIR/.venv/bin/python bot/main.py
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable xiii-bot >/dev/null

echo
echo "Готово. Осталось:"
echo "  1) nano .env            — вписать DISCORD_TOKEN и GUILD_ID, сохранить (Ctrl+O, Enter, Ctrl+X)"
echo "  2) sudo systemctl start xiii-bot"
echo "  3) journalctl -u xiii-bot -f   — смотреть логи (выход: Ctrl+C)"
