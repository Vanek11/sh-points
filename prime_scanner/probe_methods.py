#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Диагностика per-clan эндпоинтов Лесты (поиск источника прайма чужих кланов).

Пробует всё, что принимает clan_id или может отдать прайм чужого клана:
  clientgw (сессия из JWT):
    - /strongholds/info/?clan_id=X        (конвертер defence_hour в декомпиле!)
    - /strongholds/state/?clan_id=X       (defence_hour)
    - /strongholds/statistics/?clan_id=X
    - /global_map/wgapi/clan_provinces/?clan_id=X   (конвертер prime_time!)
    - /global_map/wgapi/clan_stats/?clan_id=X
    - /global_map/wgapi/new_fronts/       (праймы фронтов ЛМ)
  strongholds.tanki.su (cookie wgsh_ssid):
    - /game_api/schedule                  (окна вылазок по перифериям)
"""
import datetime
import json
import sys

import requests

MSK = datetime.timezone(datetime.timedelta(hours=3))
IDENT = r"C:\Games\Tanki\wgsh_scout_v2\identity.json"
GW = "https://clientgw-ru.tanki.su"
SH = "https://strongholds.tanki.su"


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    d = json.load(open(IDENT))
    jwt, spa, pid = d["jwt"], d["spa_id"], d["periphery_id"]

    s = requests.Session()
    s.headers.update(
        {"User-Agent": "prime_scanner/1.0", "Accept": "application/json", "Accept-Language": "ru"}
    )
    r = s.get(GW + "/login/access_token/", headers={"X-Access-Token": jwt}, timeout=20)
    if r.status_code != 200:
        print("[!] JWT не принят (%d) — нужен запущенный клиент" % r.status_code)
        return
    sid = r.json()["session"]
    print("[+] clientgw сессия OK")

    foreign = 472206  # IGASI
    own = 57776  # TAGE

    def gw(path, params=None):
        return s.get(GW + path, params=params or {}, cookies={"session": sid}, timeout=20)

    tests = [
        ("strongholds/info ОРУЖ", "/strongholds/info/", {"clan_id": foreign}),
        ("strongholds/info СВОЙ", "/strongholds/info/", {"clan_id": own}),
        ("strongholds/state чужой", "/strongholds/state/", {"clan_id": foreign}),
        ("strongholds/statistics чужой", "/strongholds/statistics/", {"clan_id": foreign}),
        ("gm clan_provinces чужой", "/global_map/wgapi/clan_provinces/", {"clan_id": foreign}),
        ("gm clan_stats чужой", "/global_map/wgapi/clan_stats/", {"clan_id": foreign}),
        ("gm clan_stats свой", "/global_map/wgapi/clan_stats/", {"clan_id": own}),
        ("gm new_fronts", "/global_map/wgapi/new_fronts/", {}),
    ]
    for name, path, params in tests:
        r = gw(path, params)
        body = r.text.replace("\n", " ")
        print("[%s] %s %s" % (r.status_code, name, body[:600]))

    # strongholds-хост
    r = s.get(SH + "/oauth/verify/token", params={"access_token": jwt, "periphery_id": pid, "spa_id": spa}, timeout=20)
    cookies = {c.name: c.value for c in s.cookies if "wgsh" in c.name}
    csrf = s.cookies.get("wgsh_csrf_token")
    hdrs = {"X-CSRF-Token": csrf} if csrf else {}
    r = s.get(SH + "/game_api/schedule", cookies=cookies, headers=hdrs, timeout=20)
    print("[%s] game_api/schedule %s" % (r.status_code, r.text.replace("\n", " ")[:500]))


if __name__ == "__main__":
    main()
