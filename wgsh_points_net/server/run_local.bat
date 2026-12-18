@echo off
rem Локальный запуск SH Points Net (порт 8000). Клиент переключается на него
rem файлом wgsh_points_net_cfg.json в корне игры: {"server": "http://127.0.0.1:8000"}
cd /d %~dp0
set MOD_KEY=bf3369c9f5c0988e5f4243ae763f4ba2
python -m uvicorn app.main:app --port 8000
