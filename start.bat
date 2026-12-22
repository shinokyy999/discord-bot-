@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .env (copy .env.example .env >nul & echo Впиши токен в файл .env и запусти снова. & notepad .env & pause & exit /b)
python -m pip install -q -r requirements.txt
python bot\main.py
pause
