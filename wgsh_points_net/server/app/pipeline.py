# -*- coding: utf-8 -*-
"""Port of the aggregation pipeline from client mod wgsh_points 0.21.0
(mod_wgsh_points.py, py2.7 -> py3). Semantics kept byte-compatible:

- _matchBattles: monotone 1:1 alignment combat<->journal (~10755s +-8s);
- MSK canon: prime day key = UTC-fields of (t - 3h) ('MM-DD'), battle time
  column rendered from the same epoch; journal times shifted by +10755;
- lineups/groups: rebuilt from raw_battles per-request with client groups,
  sanitizer, star heal, winrate/avg/share/last_fame formatting as before;
- history: rebuilt per-request from archived sprint snapshots + current raw,
  always under the requesting client's current grouping.
"""
import time

from . import config
from .upstream import TIME_SHIFT, TIME_TOL


# ============================ time canon (MSK) ===============================

def prime_key(finished_at):
    """Prime-night key 'MM-DD': battles after midnight belong to the previous
    evening's prime. gmtime(t - 3h) == old localtime(t - 6h) on MSK machines."""
    try:
        lt = time.gmtime(int(finished_at) - 3 * 3600)
        return '%02d-%02d' % (lt.tm_mon, lt.tm_mday)
    except Exception:
        return '?'


def prime_label(key):
    try:
        mon, day = key.split('-')
        return '%s.%s' % (day, mon)
    except Exception:
        return key


def ts_date(ts):
    """'DD.MM' for sprint labels: MSK date = UTC fields of (t + 3h)."""
    try:
        lt = time.gmtime(int(ts) + 3 * 3600)
        return '%02d.%02d' % (lt.tm_mday, lt.tm_mon)
    except Exception:
        return '?'


# ============================ battle matching ================================

def match_battles(journal, combat):
    """Monotone 1:1 alignment: combat time - journal time ~= TIME_SHIFT."""
    jt = sorted(journal.keys())
    ct = sorted(combat.keys())
    matches = []
    used = set()
    pos = 0
    for c in ct:
        target = c - TIME_SHIFT
        while pos < len(jt) and jt[pos] < target - TIME_TOL:
            pos += 1
        best = None
        for j in (pos - 1, pos, pos + 1):
            if 0 <= j < len(jt) and jt[j] not in used:
                d = abs(jt[j] - target)
                if d <= TIME_TOL and (best is None or d < best[0]):
                    best = (d, j)
        if best is not None:
            used.add(jt[best[1]])
            matches.append((combat[c], journal[jt[best[1]]]))
    return matches


# ============================ lineup groups ==================================

def sanitize_groups(groups):
    """Group name must not be a member of any group (legacy corruption)."""
    for gname in list(groups.keys()):
        members = groups.get(gname) or []
        clean = [m for m in members if m != gname and m not in groups]
        if clean != members:
            groups[gname] = clean
    return groups


def group_for(groups, name):
    for gname, members in groups.items():
        if name in members:
            return gname
    return name


def regroup(target, groups, battles_limit, my_commander=None):
    """Rebuild lineups/keys/battles of `target` from its raw_battles using the
    current groups. Returns True if raw data existed. Port of _regroup()."""
    raw = target.get('raw_battles')
    if not raw:
        return False
    sanitize_groups(groups)
    per = {}
    rows = []
    my = my_commander
    for gname, members in groups.items():
        if my in members:
            my = gname
    target['my_commander'] = my
    keys_set = set()
    for r in raw:
        # group by the ORIGINAL commander nick: r['commander'] is frozen at
        # data collection and must not be affected by current groups
        nick = r.get('nick') or r['commander']
        gname = group_for(groups, nick)
        e = per.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                   'fame': 0, 'fame_by_key': {}, 'by_key': {}, 'members': []})
        if nick not in e['members']:
            e['members'].append(nick)
        for m in groups.get(gname) or []:
            if m not in e['members']:
                e['members'].append(m)
        e['battles'] += 1
        if r['result'] == 'win':
            e['wins'] += 1
        e['fame'] += r['fame'] or 0
        key = prime_key(r['time'])
        keys_set.add(key)
        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        # per-day split (draws count into battles, not into wins/losses)
        bk = e['by_key'].setdefault(key, {'battles': 0, 'wins': 0, 'losses': 0,
                                          'draws': 0, 'fame': 0})
        bk['battles'] += 1
        if r['result'] == 'win':
            bk['wins'] += 1
        elif r['result'] == 'loss':
            bk['losses'] += 1
        else:
            bk['draws'] += 1
        bk['fame'] += r['fame'] or 0
        rows.append({'time': r['time'], 'commander': gname, 'enemy': r['enemy'],
                     'result': r['result'], 'fame': r['fame'], 'map': r['map'],
                     'enemy_id': r.get('enemy_id'), 'ir': None})
    keys = sorted(keys_set)
    # heal: star on a dead name (renamed/split group) is dropped
    if my is not None:
        known = set(groups.keys())
        for e in per.values():
            known.add(e['name'])
            for m in e['members']:
                known.add(m)
        for r in raw:
            known.add(r.get('nick') or r['commander'])
        if my not in known:
            my = None
            target['my_commander'] = None
    total_fame = sum(e['fame'] for e in per.values())
    lineups = sorted(per.values(), key=lambda e: -e['fame'])
    for e in lineups:
        e['grouped'] = e['name'] in groups
        e['winrate'] = ('%.1f' % (100.0 * e['wins'] / e['battles'])) if e['battles'] else '-'
        e['avg'] = int(round(float(e['fame']) / e['battles'])) if e['battles'] else 0
        e['share'] = ('%.1f' % (100.0 * e['fame'] / total_fame)) if total_fame else '-'
        e['last_key'] = None
        e['last_fame'] = None
        for k in reversed(keys):
            if k in e['fame_by_key']:
                e['last_key'] = k
                e['last_fame'] = e['fame_by_key'][k]
                break
    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': prime_label(k)} for k in keys]
    rows.sort(key=lambda r: -(r['time'] or 0))
    target['battles'] = rows[:battles_limit]
    # raw_battles with commander remapped through CURRENT groups (client-side
    # 0.x froze the grouping at collection time; rivals filter follows groups
    # immediately now)
    target['raw_battles'] = [
        dict(r, commander=group_for(groups, r.get('nick') or r['commander']))
        for r in raw]
    return True


def enrich_players(target):
    """Per player: lineup (group) stats + is_commander flag. Port of _enrichPlayers."""
    try:
        by_member = {}
        for e in target.get('lineups') or []:
            for m in e.get('members') or []:
                by_member[m] = e
            by_member[e.get('name')] = e
        cmds = set()
        for r in target.get('raw_battles') or []:
            cmds.add(r.get('nick') or r.get('commander'))
        for pl in target.get('players') or []:
            nick = pl.get('nickname')
            e = by_member.get(nick)
            pl['group'] = e.get('name') if e is not None else None
            pl['group_battles'] = e.get('battles') if e is not None else None
            pl['group_fame'] = e.get('fame') if e is not None else None
            pl['group_winrate'] = e.get('winrate') if e is not None else None
            pl['is_commander'] = bool(nick) and nick in cmds
    except Exception:
        pass


# ============================ aggregate -> raw cache =========================

def build_raw_cache(sess, data, generated_at=None):
    """Fetched upstream data -> clan-wide raw cache blob.

    data keys: sprint, stats, board_self, board_total, clans_top, season_self,
    season_top, boosters, account_info, stronghold_info, players, combat,
    journal, gm (collected probes).
    """
    journal = data['journal']
    combat = data['combat']
    matches = match_battles(journal, combat)
    battle_rows = []
    for cb, jb in matches:
        cmd = (jb.get('commander') or {}).get('name') or '?'
        fame = cb.get('fame_points') or 0
        battle_rows.append({
            'time': cb.get('finished_at'),
            'commander': cmd,   # identity nick; grouping happens per-request
            'nick': cmd,
            'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
            'enemy_id': str((cb.get('enemy_clan') or {}).get('id') or ''),
            'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
            'fame': fame,
            'map': ((jb.get('arena') or {}).get('name')) or '',
            'ir': jb.get('industrial_resource'),
            'dur': int(cb.get('duration') or 0),
        })
    battle_rows.sort(key=lambda r: -(r['time'] or 0))

    # players: personal leaderboard + roster members without games
    players = []
    try:
        for pl in data['players'] or []:
            players.append({'nickname': pl.get('nickname'), 'fame': pl.get('fame_points'),
                            'place': pl.get('place'), 'spa_id': pl.get('spa_id'),
                            'crystal': pl.get('crystal')})
    except Exception:
        pass

    # gm section: light probes + roster nickname resolution
    collected = data.get('gm') or {}
    stats = collected.get('gm_stats_q') or {}
    provinces = collected.get('gm_provinces_q') or []
    fronts = collected.get('gm_fronts') or []
    roster = collected.get('roster_members') or []
    if not isinstance(provinces, list):
        provinces = []
    if not isinstance(fronts, list):
        fronts = []
    if not isinstance(roster, list):
        roster = []
    acc_nick = {}
    for pl in players:
        if pl.get('spa_id') and pl.get('nickname'):
            acc_nick[pl['spa_id']] = pl.get('nickname')
    for m in roster:
        if acc_nick.get(m.get('account_id')):
            m['nickname'] = acc_nick[m['account_id']]
    names = collected.get('acc_names')
    if isinstance(names, list):
        id_name = {}
        for nm in names:
            if isinstance(nm, dict) and nm.get('id') is not None and nm.get('name'):
                id_name[nm['id']] = nm['name']
        for m in roster:
            if not m.get('nickname') and id_name.get(m.get('account_id')):
                m['nickname'] = id_name[m['account_id']]
        for pl in players:
            if not pl.get('nickname') and pl.get('spa_id') and id_name.get(pl['spa_id']):
                pl['nickname'] = id_name[pl['spa_id']]
    acc_known = set()
    for pl in players:
        if pl.get('spa_id'):
            acc_known.add(pl['spa_id'])
    for m in roster:
        acc = m.get('account_id')
        if acc and acc in acc_known:
            continue
        acc_known.add(acc)
        players.append({'nickname': m.get('nickname'), 'spa_id': acc, 'fame': None,
                        'place': None, 'crystal': None})
    players.sort(key=lambda x: -(x['fame'] or 0))

    # clan card
    clan_card = {}
    try:
        acc_info = data.get('account_info') or {}
        clan = acc_info.get('clan') or {}
        clan_card['tag'] = clan.get('tag')
        treasury = clan.get('treasury')
        if isinstance(treasury, dict):
            try:
                treasury = sum(int(v) for v in treasury.values() if isinstance(v, (int, float)))
            except Exception:
                treasury = None
        clan_card['treasury'] = treasury
        clan_card['industrial_resource'] = clan.get('industrial_resource')
        sh_info = data.get('stronghold_info') or {}
        clan_card['elo'] = sh_info.get('elo_leaderboards') or []
        clan_card['boosters'] = data.get('boosters')
    except Exception:
        pass

    board_self = data.get('board_self') or {}
    raw = {
        'v': 1,
        'clan_id': sess.clan_id,
        'sprint': data.get('sprint') or {},
        'sprint_number': (data.get('sprint') or {}).get('sprint_number'),
        'raw_battles': battle_rows,
        'players': players,
        'clans_top': data.get('clans_top') or [],
        'season_top': data.get('season_top') or [],
        'my_season_place': data.get('season_self'),
        'clan_card': clan_card,
        'gm': {'active': bool(stats or provinces or fronts),
               'raw': collected, 'stats': stats,
               'provinces': provinces, 'fronts': fronts,
               'roster': roster, 'updated_at': int(generated_at or time.time())},
        'matches_count': len(matches),
        'clan_place': board_self.get('place') or board_self.get('position'),
        'clans_total': data.get('board_total'),
        'generated_at': int(generated_at or time.time()),
    }
    return raw


# ============================ history ========================================

def lineup_sums(raw_battles, groups):
    """name -> {fame, battles, wins, winrate} for one sprint under `groups`."""
    per = {}
    for r in raw_battles or []:
        nick = r.get('nick') or r['commander']
        gname = group_for(groups, nick)
        e = per.setdefault(gname, {'fame': 0, 'battles': 0, 'wins': 0})
        e['battles'] += 1
        if r['result'] == 'win':
            e['wins'] += 1
        e['fame'] += r['fame'] or 0
    for e in per.values():
        e['winrate'] = ('%.1f' % (100.0 * e['wins'] / e['battles'])) if e['battles'] else '-'
    return per


def build_history(raw, archives, groups):
    """History tab data: sprints + rows (lineup x sprint), rebuilt per-request
    under the client's CURRENT groups. archives: {number: {sprint, raw_battles}}."""
    try:
        entries = []
        for number in sorted((archives or {}).keys()):
            entries.append((int(number), archives[number]))
        cur_number = raw.get('sprint_number')
        if cur_number is not None:
            entries.append((int(cur_number), {'sprint': raw.get('sprint') or {},
                                              'raw_battles': raw.get('raw_battles') or []}))
        entries.sort(key=lambda x: x[0])
        sprints = []
        sums_by_number = {}
        for number, blob in entries:
            s = blob.get('sprint') or {}
            label = '#%s' % number
            if s.get('sprint_start_date') and s.get('sprint_end_date'):
                label += ' %s-%s' % (ts_date(s['sprint_start_date']), ts_date(s['sprint_end_date']))
            sprints.append({'number': number, 'label': label, 'name': s.get('name')})
            sums_by_number[number] = lineup_sums(blob.get('raw_battles'), groups)
        totals = {}
        for number, sums in sums_by_number.items():
            for nm, e in sums.items():
                totals[nm] = totals.get(nm, 0) + (e['fame'] or 0)
        names = sorted(totals.keys(), key=lambda nm: -totals[nm])
        rows = []
        for nm in names:
            cells = []
            for number, _blob in entries:
                e = sums_by_number[number].get(nm)
                cells.append({'fame': e['fame'], 'battles': e['battles'],
                              'wins': e['wins'], 'winrate': e['winrate']} if e else None)
            rows.append({'name': nm, 'cells': cells})
        return {'sprints': sprints, 'rows': rows}
    except Exception:
        return {'sprints': [], 'rows': []}


# ============================ elo ============================================

def needed_elo_ids(raw_battles):
    ids = []
    seen = set()
    for r in raw_battles or []:
        cid = r.get('enemy_id')
        if cid and str(cid) != '' and str(cid) not in seen:
            try:
                cid = str(int(cid))
            except Exception:
                continue
            seen.add(cid)
            ids.append(cid)
    return ids


def elo_split(elo_state, ids, now=None):
    """elo_state: {str(cid): [elo_or_None, ts]}. -> (elo_by_clan, pending_ids).
    Fresh values go to elo; stale values and expired fail-marks go to pending."""
    now = now or time.time()
    elo = {}
    pending = []
    for cid in ids:
        entry = (elo_state or {}).get(str(cid))
        if entry and len(entry) >= 2:
            val, ts = entry[0], entry[1]
            if val is not None:
                if now - ts < config.ELO_TTL:
                    elo[str(cid)] = val
                    continue
                pending.append(str(cid))  # TTL expired: refetch
                continue
            # failed attempt: retry only after backoff
            if now - ts > config.ELO_FAIL_BACKOFF:
                pending.append(str(cid))
            continue
        pending.append(str(cid))
    return elo, pending


# ============================ payload assembly ===============================

def build_payload(raw, elo_by_clan, elo_loading, groups, my_commander, battles_limit,
                  my_fame, my_clan_fame, spa_id, history):
    """Full payload in the client `as_setData` schema (same as mod 0.x _DATA)."""
    target = {
        'status': 'ready',
        'error': None,
        'sprint': raw.get('sprint') or {},
        'my_clan_fame': my_clan_fame,
        'my_fame': my_fame,
        'clan_place': raw.get('clan_place'),
        'clans_total': raw.get('clans_total'),
        'players': raw.get('players') or [],
        'clans_top': raw.get('clans_top') or [],
        'season_top': raw.get('season_top') or [],
        'my_season_place': raw.get('my_season_place'),
        'clan_card': raw.get('clan_card') or {},
        'gm': raw.get('gm') or {'active': False, 'raw': {}, 'updated_at': None},
        'matches_count': raw.get('matches_count'),
        'elo_by_clan': elo_by_clan,
        'elo_loading': bool(elo_loading),
        'history': history or {'sprints': [], 'rows': []},
        'my_spa_id': spa_id,
        'generated_at': raw.get('generated_at'),
        'battles_limit': battles_limit,
        'raw_battles': raw.get('raw_battles') or [],
        'lineups': [],
        'keys': [],
        'battles': [],
    }
    regroup(target, groups, battles_limit, my_commander)
    enrich_players(target)
    return target
