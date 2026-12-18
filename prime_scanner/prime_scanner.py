#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Прайм-сканер кланов — прайм-таймы спринта «Сила времени» через API Лесты.

Как узнаётся прайм:
  - СВОЙ клан: /wgshevents/clan/info → primetime_selected_id (сегодня) +
    primetime_requested_id (заявка; применится к следующему дню, менять можно до 05:59 МСК).
  - ЧУЖИЕ кланы: Леста НЕ отдаёт прайм чужого клана нигде (проверено живьём 29.11:
    clan/info?clan_id → 400 «extra fields not permitted»; /wgsh/clans/{id} — только
    ELO/статы УР; combat_log?clan_id → 400). Поэтому прайм врага ВЫЧИСЛЯЕТСЯ из
    /wgshevents/clan/combat_log: бой спринта может начаться только пока враг стоит
    в матчмейкинге, а он там только в свой прайм → времена встреч врага попадают
    в его 2ч-слот. Оценка «на завтра» = слот последних боёв клана.

Запуск (JWT берётся из C:\\Games\\Tanki\\wgsh_scout_v2\\identity.json — scout v0.3.5+
освежает его каждые 60с, пока игра запущена и открыт ангар):
  python prime_scanner.py                 # все кланы лидерборда (до 300)
  python prime_scanner.py --tags TAGE,XY  # только указанные теги
  python prime_scanner.py --all           # весь лидерборд (до 100 страниц)
  python prime_scanner.py --probe         # диагностика эндпоинтов
Флаги допускают --insecure (verify=False) на случай проблем с сертификатами.
"""

import argparse
import csv
import datetime
import json
import os
import sys
from collections import Counter, defaultdict

import requests

CLIENTGW = "https://clientgw-ru.tanki.su"
MSK = datetime.timezone(datetime.timedelta(hours=3))
DEFAULT_IDENTITY = r"C:\Games\Tanki\wgsh_scout_v2\identity.json"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
UA = "prime_scanner/1.0"


def msk_hhmm(unix):
    if not unix:
        return "-"
    return datetime.datetime.fromtimestamp(int(unix), MSK).strftime("%H:%M")


def msk_day(unix):
    return datetime.datetime.fromtimestamp(int(unix), MSK).strftime("%d.%m")


class LestaSession:
    """Сессия кланового gateway clientgw-ru.tanki.su."""

    def __init__(self, jwt, verify=True):
        self.verify = verify
        self.http = requests.Session()
        self.http.headers.update(
            {"User-Agent": UA, "Accept": "application/json", "Accept-Language": "ru"}
        )
        self.session_id = None
        self._login(jwt)

    def _login(self, jwt):
        r = self.http.get(
            CLIENTGW + "/login/access_token/",
            headers={"X-Access-Token": jwt},
            timeout=20,
            verify=self.verify,
        )
        if r.status_code in (401, 403):
            sys.exit(
                "[!] JWT не принят (HTTP %d). Токен просрочен — запусти игру и зайди "
                "в ангар: scout v0.3.5+ освежит identity.json, потом перезапусти."
                % r.status_code
            )
        r.raise_for_status()
        data = r.json()
        self.session_id = data.get("session")
        self.account_id = data.get("account_id")
        if not self.session_id:
            sys.exit("[!] В ответе /login/access_token/ нет session: " + r.text[:200])
        print("[+] Сессия clientgw открыта (account_id=%s)" % self.account_id)

    def get(self, path, params=None):
        return self.http.get(
            CLIENTGW + path,
            params=params or {},
            cookies={"session": self.session_id},
            timeout=25,
            verify=self.verify,
        )


def load_identity(path):
    if not os.path.exists(path):
        sys.exit(
            "[!] Нет файла %s\n    Запусти игру, зайди в ангар (scout дампит JWT), "
            "или передай путь через --identity." % path
        )
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    jwt = d.get("jwt")
    if not jwt:
        sys.exit("[!] В identity.json нет поля jwt: " + json.dumps(d)[:200])
    print("[+] identity.json: spa_id=%s, jwt=***%s" % (d.get("spa_id"), jwt[-6:]))
    return d["jwt"]


def fetch_settings(sess):
    r = sess.get("/wgshevents/settings")
    r.raise_for_status()
    cfg = r.json().get("event_config") or {}
    slots = {}
    for p in cfg.get("primetimes") or []:
        pid = int(p["primetime_id"])
        slots[pid] = (int(p["start_time"]), int(p["end_time"]))
    sprint = cfg.get("sprint_config") or {}
    return slots, sprint


def slots_legend(slots):
    return "\n".join(
        "  #%d: %s-%s МСК" % (pid, msk_hhmm(s), msk_hhmm(e))
        for pid, (s, e) in sorted(slots.items())
    )


def slot_contains(slot_id, slots, ts):
    """Содержит ли слот (по часам МСК) момент ts. None если совсем рядом нет."""
    hhmm = datetime.datetime.fromtimestamp(ts, MSK).strftime("%H:%M")
    return nearest_slot(hhmm, slots, exact_only=False) == slot_id


def nearest_slot(hhmm, slots, exact_only=False):
    """Час 'HH:MM' -> id слота, содержащего этот момент (или ближайший)."""
    h, m = map(int, hhmm.split(":"))
    minutes = h * 60 + m
    best, best_d = None, 10 ** 9
    for pid, (s, e) in slots.items():
        sm = datetime.datetime.fromtimestamp(s, MSK).hour * 60 + datetime.datetime.fromtimestamp(s, MSK).minute
        em = datetime.datetime.fromtimestamp(e, MSK).hour * 60 + datetime.datetime.fromtimestamp(e, MSK).minute
        if em < sm:  # слот через полночь
            em += 24 * 60
            mm = minutes if minutes >= sm else minutes + 24 * 60
        else:
            mm = minutes
        if sm <= mm <= em:
            return pid
        if not exact_only:
            d = min(abs(mm - sm), abs(mm - em))
            if d < best_d:
                best, best_d = pid, d
    return best


def fetch_leaderboard(sess, max_pages=10, page_size=30):
    clans = []
    self_clan = None
    page = 1
    while page <= max_pages:
        r = sess.get(
            "/wgshevents/clan/leaderboard",
            params={"page_number": page, "page_size": page_size},
        )
        if r.status_code != 200:
            print("[!] leaderboard стр.%d: HTTP %d" % (page, r.status_code))
            break
        data = r.json()
        if self_clan is None and data.get("self"):
            self_clan = data["self"]
        parts = data.get("participants") or []
        if not parts:
            break
        for p in parts:
            c = p.get("clan") or {}
            clans.append(
                {
                    "id": int(c.get("id") or 0),
                    "tag": c.get("tag") or "?",
                    "name": c.get("name") or "",
                    "place": p.get("place"),
                    "fame_points": p.get("fame_points"),
                }
            )
        page += 1
    return clans, self_clan


def fetch_own_clan_info(sess):
    r = sess.get("/wgshevents/clan/info")
    return r.json() if r.status_code == 200 else {}


def fetch_combat_log(sess):
    """Весь журнал спринта: [{enemy_clan{id,tag}, finished_at, fame_points...}]."""
    battles = []
    offset = 0
    while True:
        r = sess.get(
            "/wgshevents/clan/combat_log",
            params={"offset": offset, "limit": 30, "tzone": 3},
        )
        if r.status_code != 200:
            print("[!] combat_log: HTTP %d" % r.status_code)
            break
        groups = r.json().get("data") or []
        if not groups:
            break
        for g in groups:
            battles.extend(g.get("battles") or [])
        if len(groups) < 30:
            break
        offset += 30
    return battles


def infer_enemy_primes(battles, slots):
    """enemy clan -> {'counts': Counter{slot_id: n}, 'recent': [slot_id...] (посл. 3 боя)}"""
    per_clan = defaultdict(list)
    for b in battles:
        ec = b.get("enemy_clan") or {}
        cid = ec.get("id")
        ts = b.get("finished_at")
        if not cid or not ts:
            continue
        per_clan[int(cid)].append((int(ts), ec.get("tag") or "?"))

    result = {}
    for cid, entries in per_clan.items():
        entries.sort()
        counts = Counter()
        for ts, _tag in entries:
            hhmm = datetime.datetime.fromtimestamp(ts, MSK).strftime("%H:%M")
            counts[nearest_slot(hhmm, slots)] += 1
        recent = []
        for ts, _tag in reversed(entries[-3:]):
            hhmm = datetime.datetime.fromtimestamp(ts, MSK).strftime("%H:%M")
            recent.append(nearest_slot(hhmm, slots))
        result[cid] = {
            "tag": entries[0][1],
            "battles": len(entries),
            "counts": counts,
            "recent": recent,
            "last_ts": entries[-1][0],
        }
    return result


def fmt_slot(pid, slots):
    if not pid or pid not in slots:
        return "-"
    s, e = slots[pid]
    return "#%d %s-%s" % (pid, msk_hhmm(s), msk_hhmm(e))


def main():
    ap = argparse.ArgumentParser(description="Прайм-таймы кланов спринта через Лесту")
    ap.add_argument("--identity", default=DEFAULT_IDENTITY)
    ap.add_argument("--tags", help="только кланы с этими тегами (через запятую)")
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--page-size", type=int, default=30)
    ap.add_argument("--all", action="store_true", help="весь лидерборд (до 100 страниц)")
    ap.add_argument("--probe", action="store_true", help="диагностика эндпоинтов")
    ap.add_argument("--insecure", action="store_true", help="verify=False у requests")
    args = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    os.makedirs(OUT_DIR, exist_ok=True)
    jwt = load_identity(args.identity)
    sess = LestaSession(jwt, verify=not args.insecure)

    slots, sprint = fetch_settings(sess)
    print(
        "[+] Спринт №%s (%s)  %s-%s МСК"
        % (
            sprint.get("sprint_number"),
            sprint.get("sprint_type"),
            msk_day(sprint.get("sprint_start_date")),
            msk_day(sprint.get("sprint_end_date")),
        )
    )
    print("[+] Слоты праймов:\n%s" % slots_legend(slots))

    own_info = fetch_own_clan_info(sess)
    own_sel = own_info.get("primetime_selected_id")
    own_req = own_info.get("primetime_requested_id")
    if own_sel:
        print(
            "[+] Свой прайм: сегодня %s, заявка на смену: %s"
            % (fmt_slot(own_sel, slots), fmt_slot(own_req, slots) if own_req else "нет")
        )

    if args.probe:
        print("[*] ПРОБА: карточка клана УР /wgsh/clans/{id}/ ...")
        r = sess.get("/wgsh/clans/472206/")
        print("    HTTP %d | primetime-поля: нет в ответе" % r.status_code if r.status_code == 200 else "    HTTP %d | %s" % (r.status_code, r.text[:200]))
        r = sess.get("/wgshevents/clan/combat_log", params={"clan_id": 472206, "offset": 0, "limit": 1, "tzone": 3})
        print("    combat_log?clan_id -> HTTP %d" % r.status_code)
        return

    max_pages = 100 if args.all else args.max_pages
    clans, self_lb = fetch_leaderboard(sess, max_pages, args.max_pages and args.page_size)
    print("[+] Кланов в лидерборде скачано: %d" % len(clans))

    battles = fetch_combat_log(sess)
    print("[+] Боёв в журнале спринта: %d (вычисляю слоты врагов...)" % len(battles))
    inferred = infer_enemy_primes(battles, slots)

    own_id = (self_lb or {}).get("clan", {}).get("id")
    rows = []
    for c in clans:
        row = dict(c)
        if c["id"] == own_id:
            row.update({"own": True, "today": own_sel, "tomorrow": own_req})
        elif c["id"] in inferred:
            inf = inferred[c["id"]]
            row.update({"own": False, "inf": inf})
        rows.append(row)
    # кланы из боёв, которых нет в скачанном лидерборде
    known = set(c["id"] for c in clans)
    for cid, inf in inferred.items():
        if cid not in known and cid != own_id:
            rows.append(
                {
                    "id": cid,
                    "tag": inf["tag"],
                    "name": "",
                    "place": None,
                    "fame_points": None,
                    "own": False,
                    "inf": inf,
                }
            )

    tag_filter = (
        set(t.strip().upper() for t in args.tags.split(",")) if args.tags else None
    )
    if tag_filter:
        rows = [r for r in rows if r["tag"].upper() in tag_filter]

    def row_sort(r):
        if r.get("own"):
            top = own_req or own_sel or 99
        elif r.get("inf"):
            top = r["inf"]["recent"][0] if r["inf"]["recent"] else 99
        else:
            top = 99
        return (top, r.get("place") if r.get("place") else 9999)

    rows.sort(key=row_sort)

    # --- вывод ---
    now = datetime.datetime.now(MSK)
    stamp = now.strftime("%Y%m%d_%H%M")
    print(
        "\n%-5s %-9s %-13s %-13s %-8s %-14s %s"
        % ("место", "тег", "прайм (оценка)", "окна за спринт", "боёв", "очки", "клан")
    )
    print("-" * 100)
    for r in rows:
        fame = format(int(r["fame_points"]), ",") if r["fame_points"] else "-"
        if r.get("own"):
            est = fmt_slot(own_req or own_sel, slots)
            windows = "сегодня: " + fmt_slot(own_sel, slots)
            mark = " ← ТЫ"
        elif r.get("inf"):
            inf = r["inf"]
            est = fmt_slot(inf["recent"][0], slots) if inf["recent"] else "-"
            if len(set(inf["recent"])) > 1:
                est = "? " + est
            windows = " ".join(
                "#%d(x%d)" % (pid, n)
                for pid, n in inf["counts"].most_common()
            )[:13]
            mark = ""
        else:
            est, windows, mark = "нет боёв", "-", ""
        print(
            "%-5s %-9s %-13s %-13s %-8s %-14s %s%s"
            % (
                r.get("place") or "-",
                r["tag"],
                est,
                windows,
                r["inf"]["battles"] if r.get("inf") else "-",
                fame,
                (r.get("name") or "")[:30],
                mark,
            )
        )
    covered = sum(1 for r in rows if r.get("inf") or r.get("own"))
    print(
        "\nОценка слота = бои врага из ТВОЕГО журнала (бой стартует только в прайм врага)."
        "\n«прайм (оценка)» = слот последних 3 боёв (? — последние бои в разных слотах, вероятно меняли прайм)."
        "\nПокрыто: %d из %d кланов; без данных — не встречались (их прайм не пересекается с твоим или нет боёв)."
        "\nСвой клан: сегодня %s, заявка на завтра %s (менять до 05:59 МСК)."
        % (
            covered,
            len(rows),
            fmt_slot(own_sel, slots),
            fmt_slot(own_req, slots) if own_req else "без изменений",
        )
    )

    # --- сохранение ---
    json_path = os.path.join(OUT_DIR, "prime_%s.json" % stamp)
    csv_path = os.path.join(OUT_DIR, "prime_%s.csv" % stamp)
    out_rows = []
    for r in rows:
        inf = r.get("inf")
        out_rows.append(
            {
                "place": r.get("place"),
                "tag": r["tag"],
                "name": r.get("name"),
                "fame_points": r.get("fame_points"),
                "own": r.get("own", False),
                "prime_today": fmt_slot(own_sel, slots) if r.get("own") else None,
                "prime_requested": fmt_slot(own_req, slots) if r.get("own") and own_req else None,
                "inferred_slot_recent": fmt_slot(inf["recent"][0], slots) if inf and inf["recent"] else None,
                "inferred_windows": (
                    {str(pid): n for pid, n in inf["counts"].most_common()} if inf else {}
                ),
                "battles_seen": inf["battles"] if inf else 0,
                "last_battle_msk": (
                    datetime.datetime.fromtimestamp(inf["last_ts"], MSK).strftime("%d.%m %H:%M")
                    if inf
                    else None
                ),
            }
        )
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_msk": now.isoformat(),
                "sprint": sprint,
                "slots": {
                    pid: {"msk": msk_hhmm(s) + "-" + msk_hhmm(e)}
                    for pid, (s, e) in slots.items()
                },
                "own_clan_id": own_id,
                "clans": out_rows,
            },
            f,
            ensure_ascii=False,
            indent=1,
        )
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["place", "tag", "name", "fame", "prime_est", "windows", "battles", "last_battle"])
        for r in rows:
            inf = r.get("inf")
            est = (
                fmt_slot(own_req or own_sel, slots)
                if r.get("own")
                else (fmt_slot(inf["recent"][0], slots) if inf and inf["recent"] else "")
            )
            windows = (
                " ".join("#%d(x%d)" % (pid, n) for pid, n in inf["counts"].most_common())
                if inf
                else ""
            )
            w.writerow(
                [
                    r.get("place"),
                    r["tag"],
                    r.get("name"),
                    r.get("fame_points"),
                    est,
                    windows,
                    inf["battles"] if inf else 0,
                    (
                        datetime.datetime.fromtimestamp(inf["last_ts"], MSK).strftime("%d.%m %H:%M")
                        if inf
                        else ""
                    ),
                ]
            )
    print("Отчёт: %s\n       %s" % (json_path, csv_path))


if __name__ == "__main__":
    main()
