# SH Points Net — сервер (Vercel)

Бэкенд мода «SH: Очки составов Net»: собирает данные спринта «Сила времени»
(WGSH/WGCG), склеивает бои, считает составы/ELO/историю и отдаёт готовый
payload тонкому клиенту (mtmod `wgsh.points_net`).

```
api/payload.py, api/health.py   — входные точки Vercel (FastAPI app из app/main.py)
app/upstream.py                 — клиент WGSH/WGCG (эндпоинты, auth, пагинации, зонды)
app/pipeline.py                 — склейка боёв (±10755с), МСК-канон, составы, история, ELO
app/store.py                    — KV (Upstash REST) + L1 память, локи, rate-limit
app/config.py                   — все env-переменные
```

## Локальный запуск

```
run_local.bat            (MOD_KEY уже внутри, порт 8000)
```
Проверка: http://127.0.0.1:8000/api/health → {"ok":true,...,"store":"memory"}
(без KV-кредов кэш только в памяти процесса — для одного пользователя хватит).

Клиент переключается на локальный сервер файлом `wgsh_points_net_cfg.json`
в корне игры: `{"server": "http://127.0.0.1:8000"}`.

## Деплой на Vercel (сделано один раз, дальше автоматом)

Репо: https://github.com/Vanek11/sh-points-net-server (приватный).
**Любой `git push` в `main` → Vercel сам передеплоит** (GitHub-интеграция).
Ручных передеплоев нет.

Одноразовая настройка в Vercel:
1. **Vercel**: Add New... → Project → импортировать `sh-points-net-server`.
   Framework Preset: **Other** (build command пустой, Output Directory пустой).
2. **Переменные окружения** (Project → Settings → Environment Variables):
   - `MOD_KEY` = `bf3369c9f5c0988e5f4243ae763f4ba2` (тот же, что в mtmod;
     смена ключа = пересборка mtmod)
   - `KV_REST_API_URL` + `KV_REST_API_TOKEN` — Vercel KV/Upstash:
     либо Project → Storage → создать KV-стор и прилинковать (env сами),
     либо скопировать переменные из проекта HaIIuJla_Hub (тот же Upstash).
     БЕЗ KV сервер работает memory-only: кэш теряется между инстансами —
     каждый запрос может пересчитывать данные. Для прода KV обязателен.
3. После первого деплоя: `https://<project>.vercel.app/api/health` → {"ok":true,"store":"kv"}.

Дальнейшие изменения кода: правки → `git commit` → `git push` → деплой сам.

## Контракт /api/payload

```
GET /api/payload
headers:  X-Mod-Key: <MOD_KEY>,  X-WG-JWT: <JWT из игры>
query:    spa_id, periphery_id, battles_limit (1..5000),
          my_commander (urlencoded имя/ник), groups (urlencoded json {группа: [ники]})
ответ:    payload схемы as_setData мода 0.x (status/error/sprint/lineups/keys/
          battles/raw_battles/players/clans_top/season_top/clan_card/elo_by_clan/
          elo_loading/gm/history/...), gzip.
```

Кэши (KV): `clan:{id}:raw` (TTL 6ч, свежесть 120с), `clan:{id}:elo` (TTL записей
1ч, fail-backoff 5мин), `clan:{id}:hist:{N}` + `clan:{id}:sprints` (архив
спринтов, 120 дней), `jwt:{hash}` (wgsh-куки + clan_id, 10 мин), `rl:{spa}:{мин}`
(rate limit 20/мин).

Защита: без `MOD_KEY` — 403; JWT проверяется живым verify к WGSH, данные
отдаются только по клану из этого JWT; rate limit per spa_id.

## Ограничение круга лиц (белые списки)

Env-переменные (пустые = не ограничивать):

```
ALLOWED_CLANS=57776,194984        # только эти кланы (clan.id из verify WGSH)
ALLOWED_SPA_IDS=63280344          # точечно: только эти аккаунты
```

Порядок: Settings → Environment Variables → добавить/править →
Deployments → Redeploy (env применяется только с передеплоем).
Убрать человека = убрать его spa_id + Redeploy: его копия мода сразу
получает 403, пересборка mtmod не нужна.

Утёк сам ключ MOD_KEY → ротация: сменить `MOD_KEY` в env + вписать новое
значение в клиент (`_MOD_KEY`) + пересобрать mtmod (бамп версии!).

Слои защиты итог: 1) без mtmod нет ни URL ни ключа → 403; 2) с mtmod —
данные только СВОЕГО клана через СВОЙ живой JWT; 3) белые списки режут
круг; 4) rate limit 20/мин; 5) ротация ключа против утечки ключа.

## Проверки

```
python -I ../../scripts/test_net_pipeline.py   # офлайн-тесты порта логики
curl http://127.0.0.1:8000/api/health
curl -H "X-Mod-Key: <KEY>" https://<host>/api/payload?spa_id=1   # -> "no jwt"
```
