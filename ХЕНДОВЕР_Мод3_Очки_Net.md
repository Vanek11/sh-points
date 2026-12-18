# ХЕНДОВЕР — Мод «SH: Очки составов Net» (серверная версия, v1.0.0)

Создано: 2026-11-29. Старый мод 0.21.0 НЕ тронут и продолжает работать рядом
(разные id/alias/файлы). Актуальный хэндовер старого клиента —
`ХЕНДОВЕР_Мод2_Очки_составов.md`.

## Что это и зачем

Копия мода «SH: Очки составов», но **вся логика данных на сервере** (Vercel),
а mtmod — тонкий дисплей. Цель: человек, получивший mtmod, не может разобрать
мод и воспроизвести рецепт (эндпоинты WGSH/WGCG, auth-флоу, склейку боёв,
МСК-канон, ELO, историю) — в клиенте их больше нет. В клиенте только:
URL сервера + ключ, JWT-добыча из игры, DAAPI/SWF-клей, локальные группы.

## Архитектура

```
[mtmod py2.7 тонкий] --HTTPS GET, X-Mod-Key/X-WG-JWT в заголовках-->
[Vercel python-функция FastAPI] --> [WGSH/WGCG upstream] + [Vercel KV (Upstash)]
     <-- payload схемы _DATA 0.x (gzip) --
```

- SWF-панель переиспользована из 0.21.0 **без правок логики**: единственное
  изменение — заголовок `SH: Очки составов Net` и переименование класса
  (`SHPointsNetPanel`). Вход `as_setData(payload)` — тот же контракт.
- Локальный HTTP :38212 / WS :38213, browser-fallback, кэш v3 — убраны.

## Файлы

- `wgsh_points_net/server/` — сервер (самостоятельный git-репо, первый коммит есть):
  `api/payload.py`, `api/health.py` (входные точки Vercel), `app/main.py`
  (оркестрация: локи, ELO-порции, история), `app/upstream.py` (WGSH/WGCG),
  `app/pipeline.py` (порт логики 0.21.0, py2→py3), `app/store.py` (KV REST:
  gzip-блобы, L1-память, SET NX-локи, rate-limit), `app/config.py`,
  `requirements.txt` (fastapi, requests), `vercel.json` (maxDuration 60),
  `run_local.bat`, `README_DEPLOY.md` (шаги деплоя).
- `wgsh_points_net/src/mod_wgsh_points_net.py` — клиент (~700 строк):
  token/identity, `_fetch` (GET-only, gzip), DAAPI meta/view `ShPointsNetPanel`
  + swf `shPointsNetPanel.swf`, ModsList id `wgsh.points_net`, хэндлеры групп
  (merge/split/rename/звезда/лимит) → тихий перезапрос payload у сервера.
- `wgsh_points_net/swf/` — `src/SHPointsNetPanel.as` (форк SHPointsPanel.as),
  `shpoints-net-config.xml`, собранный `build/shPointsNetPanel.swf`.
- `scripts/pack_net_010.py` — сборка mtmod (pyc py2.7 + stage + ZIP_STORED).
- `scripts/test_net_pipeline.py` — офлайн-тесты порта (ПРОЙДЕНЫ).
- Установлено: `C:\Games\Tanki\mods\1.46.0.0\wgsh.points_net_1.0.0.mtmod` +
  `C:\Games\Tanki\wgsh_points_net_cfg.json` `{"server": "http://127.0.0.1:8000"}`
  (ПОКА ЛОКАЛЬНЫЙ СЕРВЕР; для прода заменить на URL Vercel — пересборка не нужна).
- Ключ доступа (X-Mod-Key, зашит в клиент): `bf3369c9f5c0988e5f4243ae763f4ba2`.

## Контракт /api/payload

GET, заголовки `X-Mod-Key` + `X-WG-JWT`; query `spa_id, periphery_id,
battles_limit, my_commander, groups=<urlencoded json>`. Ответ — payload схемы
`_DATA` 0.x (lineups с by_key/fame_by_key, keys, battles, raw_battles, players,
clans_top, season_top, clan_card, elo_by_clan, elo_loading, gm, history,
battles_limit, generated_at). JWT+ключ в ЗАГОЛОВКАХ (не в query — не светятся
в логах). Группы/звезда/лимит шлются с каждым запросом; составы сервер
пересобирает из кэша за миллисекунды.

Поток: Обновить → status=loading → запрос (до 45с) → push; пока
`elo_loading` — опрос каждые 5с до 100 раз (сервер за опрос добирает до 30
ELO-кланов). Групповые операции — тихий перезапрос (30с timeout).

## Сервер: кэши и поведение

- `clan:{id}:raw` — клановый raw (raw_battles/players/gm/tops/clan_card),
  свежесть 120с, KV TTL 6ч; пересчёт под локом (SET NX, ждущие инстансы
  опрашивают до 15с). Пересчёт ~5-12с (пагинации/зонды в ThreadPool 12).
- `clan:{id}:elo` — {cid: [elo|None, ts]}, TTL записи 1ч (как в 0.x),
  fail-backoff 5мин; за один запрос добирается до 30 кланов.
- `clan:{id}:hist:{N}` + `clan:{id}:sprints` — архив спринтов при смене номера
  (TTL 120 дней). ИСТОРИЯ пересчитывается per-request под ТЕКУЩИЕ группы
  клиента (в 0.x имена замораживались в снапшоте) — вкладка «История» на новом
  сервере копится с нуля.
- `jwt:{hash}` — clan_id + wgsh-куки (10 мин) — экономит verify.
- `rl:{spa}:{мин}` — 20 запросов/мин per spa_id (429).
- my_fame/my_clan_fame — per-request через account/stats с JWT пользователя.
- Без KV-кредов — memory-only (локальная отладка ок, для прода KV обязателен).

## Отличия от 0.21.0 (сознательные)

1. Вкладки прошлых спринтов и так были удалены из UI — загрузка прошлых
   спринтов по запросу не портирована; KNOWN_SPRINTS не нужен.
2. raw_battles в payload отдаётся с ТЕКУЩИМ группированием (в 0.x имена
   командира в raw застывали на момент сбора — «Соперники» с фильтром по
   новому составу требовали «Обновить»; теперь работает сразу).
3. Звезда: клиент шлёт сырая my_commander, сервер делает heal (как 0.x, но
   результат приходит в payload и сохраняется клиентом).
4. Миграция: первый запуск читает старые `wgsh_points_groups.json` и
   `wgsh_points_save.json` (копия в новые `wgsh_points_net_*` файлы).

## Сборка (как в 0.x, инструменты те же)

```
1. python -I scripts/pack_net_010.py     # pyc (py27) + stage + mtmod  — ВСЁ В ОДНОМ
2. SWF (при правках AS): cd wgsh_points_net\swf
   mxmlc -load-config shpoints-net-config.xml "-source-path=C:\Users\ПК\Desktop\Project\Ratte\razlom_research\lib_src\scripts,src" src/SHPointsNetPanel.as -output build/shPointsNetPanel.swf
3. install: ЗАКРЫТЬ ИГРУ → build\wgsh.points_net_X.Y.Z.mtmod → C:\Games\Tanki\mods\1.46.0.0\
```

## Что уже проверено

- py2.7-компиляция клиента OK; mxmlc strict: 0 ошибок (1 старое предупреждение
  var-redefine, было и в 0.x); mtmod 1.0.0 собран и установлен.
- Сервер локально (uvicorn :8000): health OK; 403 без/с чужим ключом;
  «no jwt» с валидным ключом; фейковый JWT → реальный verify WGSH → HTTP 401
  → клиенту 403 «wgsh verify: HTTP 401» (upstream-связка живая).
- Офлайн-тесты порта логики (`scripts/test_net_pipeline.py`): склейка ±10755с,
  шум не матчится, raw-кэш (казна-словарь, ростер+acc_names), regroup
  (объединение/соло/heal звезды/санитайзер), payload-схема (все ключи),
  история (архив+текущий), elo ids/fresh/fail-mark, прайм-ключ МСК-полуночи.

## ПРОД (развёрнуто 2026-11-29)

- **Сервер**: https://sh-points-net-server.vercel.app (FastAPI, store: kv)
- **GitHub**: https://github.com/Vanek11/sh-points-net-server (приватный; пуш в
  `main` → Vercel деплоит САМ — проверено, никаких ручных деплоев)
- **KV**: база Upstash `upstash-kv-celeste-pillar` (Free: 500К команд/мес,
  250МБ), подключена к проекту через маркетплейс-интеграцию; env
  `KV_REST_API_URL/TOKEN` втираются интеграцией; config.py также принимает
  `UPSTASH_REDIS_REST_URL/TOKEN`
- **MOD_KEY** в Vercel env = `bf3369c9f5c0988e5f4243ae763f4ba2` (тот же в клиенте)
- **Клиент 1.0.3**: `_SERVER_DEFAULT` = прод-URL; локальный override —
  `C:\Games\Tanki\wgsh_points_net_cfg.json` (сейчас указывает на ПРОД; для
  отладки с локальным сервером поменять на `http://127.0.0.1:8000`)
- Файл для раздачи: `wgsh_points_net/build/wgsh.points_net_1.0.3.mtmod`
  (у кланов cfg-файла НЕТ — они сразу идут на прод)

## ОСТАЛОСЬ СДЕЛАТЬ (пользователь)

1. **Игровой тест**: в основном ПРОЙДЕН на 1.0.1/1.0.2 (локальный сервер :
   8000, пересчёт клана 57776 за 4.8с: combat 427 / journal 550 / matched 426
   / players 59; данные в панели подтвердлены пользователем). Прогнать по
   кнопкам: вкладки, дни, объединение/переименование составов, звезда, лимит
   боёв. Логи: `C:\Games\Tanki\python.log` метки `SH_NET`.
   Примечание: в папке модов лежат и `wgsh.points_0.20.1.mtmod`, и 0.21.0 —
   старую 0.20.1 стоит удалить (к хэндоверу 0.21.0: «одна версия мода»).
2. ~~Деплой~~ — СДЕЛАН (см. «ПРОД» выше).
3. ~~Переключить cfg на Vercel-URL~~ — сделано.
4. Раздать clanmates `wgsh.points_net_1.0.3.mtmod` (у них без cfg — сразу прод).
   Перед раздачей желательно: удалить старый `wgsh.points_0.20.1.mtmod` из
   mods\1.46.0.0 и поставить у себя 1.0.3 (копировать при ЗАКРЫТОЙ игре).

## Грабли, найденные при первом игровом тесте (ВАЖНО)

1. **Лоадер кэширует mtmod по имени файла**: замена `wgsh.points_net_X.Y.Z.mtmod`
   на файл с тем же именем молча ИГНОРИРУЕТСЯ при следующем запуске игры
   (пакет не монтируется, никаких ошибок в логе). Правило: **при каждой
   пересборке бампать VERSION в pack_net_010.py + meta.xml** (старый файл
   из mods\1.46.0.0 удалять).
2. **pyc обязан компилироваться с ОТНОСИТЕЛЬНЫМ путём исходника** (pack_net_010
   делает cwd=PROJ + `src\mod_wgsh_points_net.py`): при абсолютном пути
   (`C:\Users\ПК\...`) cp1251-байты попадают в co_filename, и форматтер лога
   игры падает на UnicodeDecodeError при КАЖДОЙ LOG_NOTE из мода — логи молча
   пропадают (мод при этом работает!). Симптом: мод функционирует, а SH_NET-
   строк в python.log ноль.
3. **_log в клиенте пуленепробиваемый** (перекодировка cp1251→utf-8 + полное
   подавление исключений) — падение лога не должно ронять инициализацию
   (первая версия без этого падала в _initialize целиком).

## Честные ограничения

- Ключ лежит в pyc (декомпилируется) → владелец мода может дёргать сервер,
  но только по данным СВОЕГО клана через свой JWT и в рамках rate-limit.
  Ротация ключа = правка константы в клиенте + пересборка.
- Vercel KV лимиты бесплатного тарифа: ~2-6 команд на запрос, bloбы 30-150КБ.
- maxDuration 60с: пересчёт ~5-12с + ELO-порция ~6с — запас есть; если Vercel
  откажется принимать 60 на Hobby — снизить в vercel.json.
- ELO-опросы с одного JWT: если JWT протухнет во время опроса — панель
  получит ошибку верификации; повторный «Обновить» после перезахода в игру.
