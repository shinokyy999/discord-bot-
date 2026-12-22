#!/usr/bin/env bash
# Обновить бота до версии с GitHub и перезапустить:  bash deploy/update.sh
set -e
cd "$(dirname "$0")/.."
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
sudo systemctl restart xiii-bot
echo "Бот обновлён и перезапущен."
