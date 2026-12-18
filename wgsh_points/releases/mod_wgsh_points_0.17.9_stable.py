# -*- coding: utf-8 -*-
# mod_wgsh_points.py v0.17.9
# "SH Очки составов" - sprint fame points per lineup for your clan.
#
# Data sources (all verified live):
#   WGSH  https://strongholds.tanki.su  /oauth/verify/token -> wgsh_ssid cookie
#         /game_api/clan_journal/battles?limit=N&until=T   (commander per battle, UTC)
#   WGCG  https://clientgw-ru.tanki.su  /login/access_token/ + X-Access-Token -> session
#         /wgshevents/settings                             (sprint_config, primetimes)
#         /wgshevents/clan/combat_log?offset&limit&tzone   (fame_points per battle, MSK+45s)
#         /wgshevents/account/stats                        (clan_fame_points)
#         /wgshevents/clan/leaderboard                     (clan place + rewards)
# Glue: combat.finished_at - journal.finished_at ~= 10755s (+-3s), monotone 1:1.
# UI: local panel http://127.0.0.1:38212 + WS :38213, opened from ModsList.
import BigWorld
import json
import os
import struct
import time
import zlib
import hashlib
import base64
import traceback

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass

from gui.Scaleform.framework.entities.View import View


def _log(msg):
    LOG_NOTE('SH_POINTS %s' % msg)


_HTTP_PORT = 38212
_WS_PORT = 38213
_WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
_CACHE_FILE = 'wgsh_points_cache.json'
_SAVE_FILE = 'wgsh_points_save.json'
_STATE_FILE = 'wgsh_points_state.json'
_HISTORY_DIR = 'wgsh_points_history'

_WGCG = 'https://clientgw-ru.tanki.su'
_WGSH = 'https://strongholds.tanki.su'
_TIME_SHIFT = 10755
_TIME_TOL = 8

_COOKIES = {}
_WS_CLIENTS = []
_IDENT = {'spa_id': 0, 'periphery_id': 0, 'clanDBID': 0, 'jwt': None}
_DATA = {
    'status': 'idle',          # idle | loading | ready | error
    'error': None,
    'sprint': {},
    'my_clan_fame': None,
    'my_fame': None,
    'clan_place': None,
    'clans_total': None,
    'lineups': [],             # [{name, battles, wins, fame, fame_by_key}]
    'keys': [],                # [{key, label}] prime buckets
    'my_commander': None,
    'generated_at': None,
    'battles': [],
    'players': [],
    'my_spa_id': 0,
    'clans_top': [],
    'season_top': [],
    'my_season_place': None,
    'clan_card': {},
    'elo_by_clan': {},
    'elo_loading': False,
}


# ============================ files =========================================

def _saveJSON(path, obj):
    try:
        with open(path, 'wb') as f:
            f.write(json.dumps(obj, default=str, ensure_ascii=False).encode('utf-8'))
    except Exception:
        _log('save %s failed: %s' % (path, traceback.format_exc()[-300:]))


def _loadJSON(path):
    try:
        with open(path, 'rb') as f:
            return json.loads(f.read())
    except Exception:
        return None


def _gamePath(name):
    return os.path.join(os.getcwd(), name)


def _historyPath(name):
    histDir = os.path.join(os.getcwd(), _HISTORY_DIR)
    if not os.path.isdir(histDir):
        os.makedirs(histDir)
    return os.path.join(histDir, name)


def _makeSnapshot(sprintInfo):
    """Снапшот всех данных текущего спринта (для истории - всё, что есть)."""
    return {'v': 1, 'archived_at': int(time.time()),
            'sprint': dict(sprintInfo or {}),
            'my_commander': _DATA.get('my_commander'),
            'my_spa_id': _DATA.get('my_spa_id'),
            'keys': _DATA.get('keys'),
            'lineups': _DATA.get('lineups'),
            'battles': _DATA.get('battles'),
            'raw_battles': _DATA.get('raw_battles'),
            'players': _DATA.get('players'),
            'clans_top': _DATA.get('clans_top'),
            'season_top': _DATA.get('season_top'),
            'elo_by_clan': _DATA.get('elo_by_clan'),
            'matches_count': _DATA.get('matches_count'),
            'generated_at': _DATA.get('generated_at')}


def _archiveSprintOnChange(newNumber):
    """При первом обновлении нового спринта - архивируем данные предыдущего
    (они ещё лежат в _DATA, новый агрегат их сейчас затрёт)."""
    try:
        state = _loadJSON(_gamePath(_STATE_FILE)) or {}
        prev = state.get('last_sprint')
        if newNumber and prev and int(prev) != int(newNumber) and _DATA.get('status') == 'ready':
            snap = _makeSnapshot(_DATA.get('sprint'))
            if snap.get('lineups'):
                path = _historyPath('sprint_%s.json' % prev)
                _saveJSON(path, snap)
                _log('sprint archived: #%s -> %s (%s lineups, %s battles)'
                     % (prev, os.path.basename(path), len(snap['lineups'] or []), len(snap['raw_battles'] or [])))
        if newNumber and prev != newNumber:
            state['last_sprint'] = newNumber
            _saveJSON(_gamePath(_STATE_FILE), state)
    except Exception:
        _log('archive error: %s' % traceback.format_exc()[-300:])


def _snapshotCurrentSprint(number):
    """Свежий снапшот текущего спринта - перезаписывается при каждом обновлении,
    так что самая свежая версия данных всегда есть в истории."""
    try:
        if number is None or _DATA.get('status') != 'ready':
            return
        snap = _makeSnapshot(_DATA.get('sprint'))
        if snap.get('lineups'):
            _saveJSON(_historyPath('sprint_%s_current.json' % number), snap)
    except Exception:
        pass


# ============================ http engine ===================================

def _hostOf(url):
    try:
        return url.split('/', 3)[2]
    except Exception:
        return url


def _storeCookies(host, setCookieList):
    jar = _COOKIES.setdefault(host, {})
    for raw in setCookieList or []:
        try:
            first = raw.split(';', 1)[0].strip()
            if '=' in first:
                name, value = first.split('=', 1)
                jar[name.strip()] = value.strip()
        except Exception:
            pass


def _fetch(url, method='GET', headers=None, post_data=None, timeout=30.0, callback=None):
    hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept': 'application/json', 'Accept-Encoding': 'compress, gzip'}
    if headers:
        hdrs.update(headers)
    jar = _COOKIES.get(_hostOf(url))
    if jar:
        hdrs['COOKIE'] = '; '.join('%s=%s' % (k, v) for k, v in jar.iteritems())
    header_tuples = tuple('%s: %s' % (k, v) for k, v in hdrs.iteritems() if v)
    args = [header_tuples, float(timeout), method]
    if post_data is not None:
        args.append(post_data if isinstance(post_data, str) else json.dumps(post_data))

    def onResponse(response):
        result = {'status': -1, 'data': None, 'body': '', 'set_cookie': []}
        try:
            result['status'] = response.responseCode
        except Exception:
            pass
        try:
            body = response.body or ''
        except Exception:
            body = ''
        try:
            body = zlib.decompress(body, 16 + zlib.MAX_WBITS)
        except Exception:
            pass
        result['body'] = body
        try:
            rawHeaders = response.headers()
            items = rawHeaders.items() if hasattr(rawHeaders, 'items') else rawHeaders
            for pair in items or []:
                if str(pair[0]).lower() == 'set-cookie':
                    values = pair[1] if isinstance(pair[1], (list, tuple)) else [pair[1]]
                    result['set_cookie'].extend(str(v) for v in values)
        except Exception:
            pass
        if result['set_cookie']:
            _storeCookies(_hostOf(url), result['set_cookie'])
        try:
            result['data'] = json.loads(body)
        except Exception:
            result['data'] = None
        callback(result)

    try:
        BigWorld.fetchURL(url, onResponse, *args)
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-400:])
        BigWorld.callback(0.0, lambda: callback({'status': -1, 'data': None, 'body': '', 'set_cookie': []}))


# ============================ auth ==========================================

def _requesterToken():
    try:
        from gui.shared.utils.requesters import getTokenRequester
        from constants import TOKEN_TYPE
        tokenData = getTokenRequester(TOKEN_TYPE.WGNI_JWT).getToken()
        if tokenData is not None:
            return str(getattr(tokenData, 'accessToken', '') or '')
    except Exception:
        _log('token requester error: %s' % traceback.format_exc()[-400:])
    return None


def _ensureToken(onReady):
    if _IDENT['jwt']:
        onReady(_IDENT['jwt'])
        return
    fired = [False]

    def fire(token):
        # single-shot guard: adisp callback and 20s safety net must not run start twice
        if fired[0]:
            return
        fired[0] = True
        onReady(token)

    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                _IDENT['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
            fire(_IDENT['jwt'] or _requesterToken())

        _acquire()
    except Exception:
        _log('token adisp error: %s' % traceback.format_exc()[-400:])
        BigWorld.callback(1.0, lambda: fire(_requesterToken()))
    # safety net
    BigWorld.callback(20.0, lambda: fire(_IDENT['jwt'] or _requesterToken()))


def _identity():
    try:
        from helpers import dependency
        from skeletons.connection_mgr import IConnectionManager
        connectionMgr = dependency.instance(IConnectionManager)
        _IDENT['spa_id'] = connectionMgr.databaseID
        _IDENT['periphery_id'] = connectionMgr.peripheryID
    except Exception:
        _log('identity error: %s' % traceback.format_exc()[-300:])
    try:
        from gui.clans.clan_cache import g_clanCache
        _IDENT['clanDBID'] = getattr(g_clanCache, 'clanDBID', 0) or 0
    except Exception:
        pass


# ============================ loader (chained) ==============================

def _fmtName(path):
    return path.split('?')[0].strip('/').replace('/', '_')


class _Loader(object):
    """Sequential request chain with shared state."""

    def __init__(self, onDone):
        self.steps = []
        self.onDone = onDone
        self.results = {}
        self.sprint = {}
        self.journal = {}     # finished_at -> battle
        self.combat = {}      # finished_at -> battle
        self.stats = None
        self.boardSelf = None
        self.boardTotal = None
        self.players = []
        self.my_place = None
        self.clansTop = []
        self.seasonTop = []
        self.seasonSelfPlace = None
        self.boosters = None

    def run(self):
        self._runAt(0)

    def _runAt(self, index):
        if index >= len(self.steps):
            self.onDone(self)
            return
        name, step = self.steps[index]

        def done(result):
            self.results[name] = result
            BigWorld.callback(0.15, lambda: self._runAt(index + 1))

        try:
            step(done)
        except Exception:
            _log('step %s error: %s' % (name, traceback.format_exc()[-400:]))
            BigWorld.callback(0.15, lambda: self._runAt(index + 1))

    # ---- steps ----

    def wgshAuth(self, done):
        url = (_WGSH + '/oauth/verify/token?access_token=%s&periphery_id=%s&spa_id=%s'
               % (_IDENT['jwt'], _IDENT['periphery_id'], _IDENT['spa_id']))
        _fetch(url, callback=lambda res: done(res))

    def wgcgAuth(self, done):
        _fetch(_WGCG + '/login/access_token/',
               headers={'X-Access-Token': _IDENT['jwt']},
               callback=lambda res: (done(res)))

    def _wgshGet(self, path, done):
        headers = {}
        jar = _COOKIES.get(_hostOf(_WGSH)) or {}
        if 'wgsh_csrf_token' in jar:
            headers['X-CSRF-Token'] = jar['wgsh_csrf_token']
        _fetch(_WGSH + path, headers=headers, callback=done)

    def _wgcgGet(self, path, done):
        _fetch(_WGCG + path, headers={'X-Access-Token': _IDENT['jwt']}, callback=done)

    def loadSettings(self, done):
        def after(res):
            try:
                cfg = res['data']['event_config']
                self.sprint = cfg.get('sprint_config') or {}
                self.sprint['primetimes'] = cfg.get('primetimes') or []
                self.sprint['name'] = cfg.get('name')
                _CURRENT_SPRINT['number'] = self.sprint.get('sprint_number')
                _CURRENT_SPRINT['start'] = self.sprint.get('sprint_start_date')
                _CURRENT_SPRINT['end'] = self.sprint.get('sprint_end_date')
                _CURRENT_SPRINT['type'] = self.sprint.get('sprint_type')
                _CURRENT_SPRINT['id'] = self.sprint.get('sprint_id')
                # старые данные предыдущего спринта ещё в _DATA - архивируем
                # до того, как агрегат нового спринта их затрёт
                _archiveSprintOnChange(self.sprint.get('sprint_number'))
            except Exception:
                _log('settings parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgshevents/settings', after)

    def loadStats(self, done):
        def after(res):
            if res['status'] == 200 and isinstance(res['data'], dict):
                self.stats = res['data']
            done(res)
        self._wgcgGet('/wgshevents/account/stats', after)

    def loadLeaderboard(self, done):
        def after(res):
            self.clansTop = []
            if res['status'] == 200 and isinstance(res['data'], dict):
                self.boardSelf = res['data'].get('self')
                meta = res['data'].get('meta') or {}
                self.boardTotal = meta.get('clans_total') or meta.get('total_count')
                for idx, pl in enumerate(res['data'].get('participants') or []):
                    clan = pl.get('clan') or {}
                    rewards = pl.get('rewards') or {}
                    self.clansTop.append({'place': pl.get('place') or (idx + 1),
                                          'tag': clan.get('tag') or '?',
                                          'name': clan.get('name') or '',
                                          'fame': pl.get('fame_points'),
                                          'gold': rewards.get('gold'),
                                          'mult': rewards.get('multiplier')})
            done(res)
        self._wgcgGet('/wgshevents/clan/leaderboard?page_number=1&page_size=30&search_term=', after)

    def loadSeason(self, done):
        self.seasonTop = []
        self.seasonSelfPlace = None

        def after(res):
            try:
                if res['status'] == 200 and isinstance(res['data'], dict):
                    for idx, pl in enumerate(res['data'].get('participants') or []):
                        clan = pl.get('clan') or {}
                        rewards = pl.get('rewards') or {}
                        self.seasonTop.append({'place': pl.get('place') or (idx + 1),
                                               'tag': clan.get('tag') or '?',
                                               'name': clan.get('name') or '',
                                               'points': pl.get('total_season_points'),
                                               'medal': rewards.get('medal'),
                                               'level': rewards.get('level')})
                    me = res['data'].get('self') or {}
                    if me:
                        self.seasonSelfPlace = me.get('place')
            except Exception:
                _log('season parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgshevents/clan/season_leaderboard?page_number=1&page_size=30&search_term=', after)

    def loadElo(self, done):
        """Level-10 ELO for every enemy clan seen in journal/combat."""
        self.eloByClan = {}
        ids = []
        seen = {}
        for cb in self.combat.values():
            ec = cb.get('enemy_clan') or {}
            if ec.get('id') and not seen.get(ec['id']):
                seen[ec['id']] = 1
                ids.append(ec['id'])
        for jb in self.journal.values():
            ec = jb.get('enemy_clan') or {}
            if ec.get('id') and not seen.get(ec['id']):
                seen[ec['id']] = 1
                ids.append(ec['id'])
        if not ids:
            _log('elo: no enemy clans')
            done(None)
            return
        state = {'i': 0}

        def nextOne():
            if state['i'] >= len(ids):
                _log('elo loaded for %d clans' % len(self.eloByClan))
                done(None)
                return
            cid = ids[state['i']]

            def after(res):
                try:
                    if state['i'] == 0:
                        body = res.get('body')
                        head = ''
                        try:
                            head = (body or b'')[:200].decode('utf-8', 'replace') if isinstance(body, (str, bytes)) else str(res.get('data'))[:200]
                        except Exception:
                            head = '?'
                        _log('elo probe %s -> %s %s' % (cid, res.get('status'), head))
                    if res.get('status') == 200 and isinstance(res.get('data'), dict):
                        for e in res['data'].get('elo_leaderboards') or []:
                            if e.get('vehicle_level') == 10:
                                self.eloByClan[str(cid)] = e.get('elo')
                                break
                except Exception:
                    pass
                state['i'] += 1
                BigWorld.callback(0.15, nextOne)

            self._wgshGet('/game_api/stronghold_info/clan/%d' % cid, after)

        nextOne()

    def loadAccountInfo(self, done):
        self._wgshGet('/game_api/account_info', done)

    def loadStrongholdInfo(self, done):
        self._wgshGet('/game_api/stronghold_info', done)

    def loadBoosters(self, done):
        self.boosters = None

        def after(res):
            if res['status'] == 200:
                self.boosters = res['data']
            done(res)
        self._wgcgGet('/wgshevents/clan/clan_boosters', after)

    def loadPlayers(self, done):
        self.players = []
        self.my_place = None
        state = {'page': 1, 'max': 5}

        def after(res):
            try:
                if res.get('status') == 200 and isinstance(res.get('data'), dict):
                    participants = res['data'].get('participants') or []
                    known = [pl.get('spa_id') for pl in self.players]
                    for pl in participants:
                        pl['crystal'] = (pl.get('rewards') or {}).get('crystal')
                        if pl.get('spa_id') not in known:
                            known.append(pl.get('spa_id'))
                            self.players.append(pl)
                    me = res['data'].get('self') or {}
                    if me and me.get('spa_id') is not None:
                        me['crystal'] = (me.get('rewards') or {}).get('crystal')
                        if me.get('spa_id') not in known:
                            self.players.append(me)
                        if self.my_place is None:
                            self.my_place = me.get('place')
                    # полная страница -> есть ещё игроки за топ-30, листаем дальше
                    if len(participants) >= 30 and state['page'] < state['max']:
                        state['page'] += 1
                        self._wgcgGet('/wgshevents/account/leaderboard?page_number=%d&page_size=30&search_term=&only_my_clan=1' % state['page'], after)
                        return
            except Exception:
                _log('players parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgshevents/account/leaderboard?page_number=1&page_size=30&search_term=&only_my_clan=1', after)

    def loadClanRoster(self, done):
        """Полный ростер клана (включая не игравших в спринте) через gateway.
        id клана берём из account_info (фаза 2 к этому моменту завершена).
        Форма ответа заранее неизвестна - парсим защищённо и пишем дамп."""
        self.roster = []
        cid = 0
        try:
            accInfo = (self.results.get('wgsh_game_api_account_info') or {}).get('data') or {}
            cid = int((accInfo.get('clan') or {}).get('id') or 0)
        except Exception:
            cid = 0
        if not cid:
            cid = _IDENT.get('clanDBID') or 0
        if not cid:
            _log('roster: no clan id, skip')
            done(None)
            return

        def after(res):
            try:
                if res.get('status') == 200 and isinstance(res.get('data'), dict):
                    data = res['data']
                    _saveJSON(_gamePath('wgsh_roster_dump.json'), data)
                    members = None
                    for key in ('members', 'accounts', 'clan_members', 'roster', 'players'):
                        v = data.get(key)
                        if isinstance(v, list) and v and isinstance(v[0], dict):
                            members = v
                            break
                    if members is None:
                        for v in data.values():
                            if isinstance(v, dict):
                                for v2 in v.values():
                                    if isinstance(v2, list) and v2 and isinstance(v2[0], dict):
                                        members = v2
                                        break
                            elif isinstance(v, list) and v and isinstance(v[0], dict):
                                members = v
                            if members:
                                break
                    if members:
                        for m in members:
                            nick = m.get('nickname') or m.get('name')
                            if nick:
                                self.roster.append({'nickname': nick,
                                                    'spa_id': m.get('account_id') or m.get('spa_id') or m.get('id'),
                                                    'role': m.get('role') or m.get('role_name')})
                        _log('roster: %d members (top keys: %s)' % (len(self.roster), list(data.keys())[:8]))
                    else:
                        _log('roster: no members found (top keys: %s)' % list(data.keys())[:8])
            except Exception:
                _log('roster parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgsh/clans/%d' % cid, after)

    def combatPages(self, done):
        state = {'offset': 0, 'limit': 100, 'pages': 0, 'maxPages': 20}
        sprintStart = int(self.sprint.get('sprint_start_date') or 0)
        if not sprintStart:
            done(None)
            return
        combatUntil = getattr(self, 'combatUntil', None)

        def page():
            path = '/wgshevents/clan/combat_log?offset=%d&limit=%d&tzone=3' % (state['offset'], state['limit'])
            if combatUntil is not None:
                path += '&until=%d' % int(combatUntil)

            def after(res):
                groups = []
                try:
                    groups = res['data']['data']
                except Exception:
                    pass
                oldest = None
                for group in groups:
                    for battle in group.get('battles') or []:
                        ft = battle.get('finished_at')
                        if ft:
                            self.combat[int(ft)] = battle
                            if oldest is None or ft < oldest:
                                oldest = ft
                state['pages'] += 1
                state['offset'] += state['limit']
                enough = (oldest is not None and sprintStart and oldest <= sprintStart)
                if enough or not groups or state['pages'] >= state['maxPages']:
                    _log('combat pages done: %d battles' % len(self.combat))
                    done(None)
                else:
                    BigWorld.callback(0.2, page)

            self._wgcgGet(path, after)

        page()

    def journalPages(self, done):
        untilDefault = getattr(self, 'journalUntil', None)
        if untilDefault is None:
            untilDefault = int(time.time()) + 86400
        state = {'until': int(untilDefault), 'pages': 0, 'maxPages': 35}
        sprintStart = int(self.sprint.get('sprint_start_date') or 0)
        if not sprintStart:
            done(None)
            return
        sprintStartLocal = sprintStart - _TIME_SHIFT  # journal times are ~3h behind

        def page():
            path = '/game_api/clan_journal/battles?limit=100&until=%d' % state['until']

            def after(res):
                battles = []
                try:
                    battles = res['data']['data']
                except Exception:
                    pass
                oldest = None
                for battle in battles:
                    ft = battle.get('finished_at')
                    if ft:
                        self.journal[int(ft)] = battle
                        if oldest is None or ft < oldest:
                            oldest = ft
                state['pages'] += 1
                if oldest is not None:
                    state['until'] = int(oldest) - 1
                enough = (oldest is not None and oldest <= sprintStartLocal)
                if enough or not battles or state['pages'] >= state['maxPages']:
                    _log('journal pages done: %d battles' % len(self.journal))
                    done(None)
                else:
                    BigWorld.callback(0.2, page)

            self._wgshGet(path, after)

        page()


# ============================ aggregation ===================================

def _matchBattles(journal, combat):
    """Monotone 1:1 alignment: combat time - journal time ~= _TIME_SHIFT."""
    jt = sorted(journal.keys())
    ct = sorted(combat.keys())
    matches = []
    used = set()
    pos = 0
    for c in ct:
        target = c - _TIME_SHIFT
        while pos < len(jt) and jt[pos] < target - _TIME_TOL:
            pos += 1
        best = None
        for j in (pos - 1, pos, pos + 1):
            if 0 <= j < len(jt) and jt[j] not in used:
                d = abs(jt[j] - target)
                if d <= _TIME_TOL and (best is None or d < best[0]):
                    best = (d, j)
        if best is not None:
            used.add(jt[best[1]])
            matches.append((combat[c], journal[jt[best[1]]]))
    return matches


def _primeKey(finishedAtLocal):
    """Session-night key: battles 00:00-11:59 local belong to the previous
    evening's prime, so one prime night = one key (date of start)."""
    try:
        lt = time.localtime(finishedAtLocal - 6 * 3600)
        return '%02d-%02d' % (lt.tm_mon, lt.tm_mday)
    except Exception:
        return '?'


def _primeLabel(key):
    try:
        mon, day = key.split('-')
        return '%s.%s' % (day, mon)
    except Exception:
        return key


# Группы составов: несколько аккаунтов/командиров одной роты объединяются
# в одну строку. Задаются в панели (меню «...» у состава), хранятся в файле.
_GROUPS_FILE = 'wgsh_points_groups.json'
_DEFAULT_GROUPS = {
    'ШОК ТИМ': ['FyT6oJlucT_KpacaB4uk', 'FyT6oJlucT_SHOCK_TEAM_'],
    'Скрим': ['ScreamMyNames', 'exCJIa6blu', 'xAqua'],
}
_GROUPS = [None]


def _loadGroups():
    if _GROUPS[0] is not None:
        return _GROUPS[0]
    data = _loadJSON(_gamePath(_GROUPS_FILE))
    if isinstance(data, dict) and data:
        _GROUPS[0] = data
    else:
        _GROUPS[0] = dict(_DEFAULT_GROUPS)
        _saveJSON(_gamePath(_GROUPS_FILE), _GROUPS[0])
    return _GROUPS[0]


def _saveGroups(groups):
    _GROUPS[0] = groups
    _saveJSON(_gamePath(_GROUPS_FILE), groups)


def _groupFor(name):
    groups = _loadGroups()
    for gname, members in groups.items():
        if name in members:
            return gname
    return name


def _groupMembers(gname):
    return _loadGroups().get(gname) or [gname]


def _regroup(target):
    """Rebuild lineups/battles of a sprint payload from its raw battles
    using the current lineup groups. Returns True if raw data existed."""
    raw = target.get('raw_battles')
    if not raw:
        return False
    groups = _loadGroups()
    # санитизация: имя группы не может быть членом группы (след старых
    # битых объединений) — вычищаем и сохраняем при изменениях
    _changed = False
    for gname in list(groups.keys()):
        members = groups.get(gname) or []
        clean = [m for m in members if m != gname and m not in groups]
        if clean != members:
            groups[gname] = clean
            _changed = True
    if _changed:
        _saveGroups(groups)
        _log('groups sanitized')
    per = {}
    rows = []
    my = target.get('my_commander')
    for gname, members in groups.items():
        if my in members:
            my = gname
    target['my_commander'] = my
    keysSet = set()
    for r in raw:
        # группируем по ИСХОДНОМУ нику командира: имя группы в r['commander']
        # застыло на момент сбора данных и не учитывает текущие группы
        nick = r.get('nick') or r['commander']
        gname = _groupFor(nick)
        e = per.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                   'fame': 0, 'fame_by_key': {}, 'members': []})
        if nick not in e['members']:
            e['members'].append(nick)
        for m in groups.get(gname) or []:
            if m not in e['members']:
                e['members'].append(m)
        e['battles'] += 1
        if r['result'] == 'win':
            e['wins'] += 1
        e['fame'] += r['fame'] or 0
        key = _primeKey(r['time'])
        keysSet.add(key)
        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        rows.append({'time': r['time'], 'commander': gname, 'enemy': r['enemy'],
                     'result': r['result'], 'fame': r['fame'], 'map': r['map'],
                     'ir': None})
    keys = sorted(keysSet)
    # heal: звезда на мёртвое имя (разъединённая/переименованная группа,
    # клик по устаревшей строке) — снимаем, имя не соответствует ни одному
    # реальному составу
    if my is not None:
        known = set(groups.keys())
        for e in per.values():
            known.add(e['name'])
            for m in e['members']:
                known.add(m)
        for r in raw:
            known.add(r.get('nick') or r['commander'])
        if my not in known:
            _log('my commander cleared (stale name): %s' % my)
            my = None
            target['my_commander'] = None
    totalFame = sum(e['fame'] for e in per.values())
    lineups = sorted(per.values(), key=lambda e: -e['fame'])
    for e in lineups:
        e['grouped'] = e['name'] in groups
        e['winrate'] = ('%.1f' % (100.0 * e['wins'] / e['battles'])) if e['battles'] else '-'
        e['avg'] = int(round(float(e['fame']) / e['battles'])) if e['battles'] else 0
        e['share'] = ('%.1f' % (100.0 * e['fame'] / totalFame)) if totalFame else '-'
        e['last_key'] = None
        e['last_fame'] = None
        for k in reversed(keys):
            if k in e['fame_by_key']:
                e['last_key'] = k
                e['last_fame'] = e['fame_by_key'][k]
                break
    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': _primeLabel(k)} for k in keys]
    rows.sort(key=lambda r: -(r['time'] or 0))
    target['battles'] = rows[:60]
    target['raw_battles'] = raw
    _enrichPlayers(target)
    return True


def _enrichPlayers(target):
    """Каждому игроку клана - его состав и статистика этого состава
    (состав = группа, в которую входит ник, либо одиночный состав,
    которым игрок командовал)."""
    try:
        byMember = {}
        for e in target.get('lineups') or []:
            for m in e.get('members') or []:
                byMember[m] = e
            byMember[e.get('name')] = e
        cmds = set()
        for r in target.get('raw_battles') or []:
            # исходный ник командира (не имя группы - оно меняется при объединении)
            cmds.add(r.get('nick') or r.get('commander'))
        for pl in target.get('players') or []:
            nick = pl.get('nickname')
            e = byMember.get(nick)
            pl['group'] = e.get('name') if e is not None else None
            pl['group_battles'] = e.get('battles') if e is not None else None
            pl['group_fame'] = e.get('fame') if e is not None else None
            pl['group_winrate'] = e.get('winrate') if e is not None else None
            pl['is_commander'] = bool(nick) and nick in cmds
    except Exception:
        _log('enrich players error: %s' % traceback.format_exc()[-300:])


def _aggregate(loader, target=None, sprintOverride=None):
    isPast = sprintOverride is not None
    if target is None:
        target = _DATA
    journalOnly = isPast and len(loader.combat) == 0 and len(loader.journal) > 0
    if journalOnly:
        matches = []
        _log('past sprint: journal-only aggregation (%d journal battles)' % len(loader.journal))
    else:
        matches = _matchBattles(loader.journal, loader.combat)
        _log('matched %d battles (combat %d, journal %d)' % (len(matches), len(loader.combat), len(loader.journal)))
    perCmd = {}
    keysSet = set()
    battleRows = []
    if journalOnly:
        for jf, jl in loader.journal.items():
            cmd = (jl.get('commander') or {}).get('name') or '?'
            entry = perCmd.setdefault(cmd, {'name': cmd, 'battles': 0, 'wins': 0, 'draws': 0,
                                            'fame': 0, 'fame_by_key': {}})
            entry['battles'] += 1
            if jl.get('result') == 'victory':
                entry['wins'] += 1
            battleRows.append({
                'time': jf,
                'commander': _groupFor(cmd),
                'nick': cmd,
                'enemy': ((jl.get('enemy_clan') or {}).get('tag')) or '?',
                'enemy_id': str((jl.get('enemy_clan') or {}).get('id') or ''),
                'result': 'win' if jl.get('result') == 'victory' else ('loss' if jl.get('result') == 'defeat' else 'draw'),
                'fame': None,
                'map': ((jl.get('arena') or {}).get('name')) or '',
                'ir': jl.get('industrial_resource'),
                'dur': int(jl.get('duration') or 0),
            })
    for cb, jb in matches:
        cmd = (jb.get('commander') or {}).get('name') or '?'
        fame = cb.get('fame_points') or 0
        won = 1 if cb.get('is_winner') else 0
        entry = perCmd.setdefault(cmd, {'name': cmd, 'battles': 0, 'wins': 0, 'draws': 0,
                                        'fame': 0, 'fame_by_key': {}})
        entry['battles'] += 1
        if cb.get('is_draw'):
            entry['draws'] += 1
        entry['wins'] += won
        entry['fame'] += fame
        key = _primeKey(cb['finished_at'])
        keysSet.add(key)
        entry['fame_by_key'][key] = entry['fame_by_key'].get(key, 0) + fame
        battleRows.append({
            'time': cb.get('finished_at'),
            'commander': _groupFor(cmd),
            'nick': cmd,
            'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
            'enemy_id': str((cb.get('enemy_clan') or {}).get('id') or ''),
            'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
            'fame': fame,
            'map': ((jb.get('arena') or {}).get('name')) or '',
            'ir': jb.get('industrial_resource'),
            'dur': int(cb.get('duration') or 0),
        })
    totalFame = sum(e['fame'] for e in perCmd.values())
    keys = sorted(keysSet)
    lineups = sorted(perCmd.values(), key=lambda e: -e['fame'])
    for e in lineups:
        e['winrate'] = ('%.1f' % (100.0 * e['wins'] / e['battles'])) if e['battles'] else '-'
        e['avg'] = int(round(float(e['fame']) / e['battles'])) if e['battles'] else 0
        e['share'] = ('%.1f' % (100.0 * e['fame'] / totalFame)) if totalFame else '-'
        e['last_key'] = None
        e['last_fame'] = None
        for k in reversed(keys):
            if k in e['fame_by_key']:
                e['last_key'] = k
                e['last_fame'] = e['fame_by_key'][k]
                break
    battleRows.sort(key=lambda r: -(r['time'] or 0))
    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': _primeLabel(k)} for k in keys]
    target['battles'] = battleRows[:60]
    target['matches_count'] = len(matches)
    target['raw_battles'] = [{'time': r['time'], 'commander': r['commander'],
                              'nick': r.get('nick'),
                              'fame': r['fame'], 'result': r['result'],
                              'enemy': r['enemy'], 'map': r['map'],
                              'dur': r['dur'], 'enemy_id': r['enemy_id']} for r in battleRows]
    # ELO соперников: loader.eloByClan больше не заполняется (фоновая догрузка),
    # для текущего спринта сохраняем уже накопленное _DATA['elo_by_clan']
    if isPast:
        target['elo_by_clan'] = dict(getattr(loader, 'eloByClan', {}) or {})
    players = []
    try:
        for pl in loader.players or []:
            players.append({'nickname': pl.get('nickname'), 'fame': pl.get('fame_points'),
                            'place': pl.get('place'), 'spa_id': pl.get('spa_id'),
                            'crystal': pl.get('crystal')})
        # полный ростер: члены клана без очков (не играли в спринте)
        known = set(pl.get('nickname') for pl in players)
        for m in getattr(loader, 'roster', None) or []:
            nick = m.get('nickname')
            if nick and nick not in known:
                known.add(nick)
                players.append({'nickname': nick, 'fame': None, 'place': None,
                                'spa_id': m.get('spa_id'), 'crystal': None})
        players.sort(key=lambda x: -(x['fame'] or 0))
    except Exception:
        pass
    _DATA['my_spa_id'] = _IDENT['spa_id']

    clansTop = []
    try:
        for c in loader.clansTop or []:
            clansTop.append({'place': c['place'], 'tag': c['tag'], 'name': c['name'],
                             'fame': c['fame'], 'gold': c['gold'], 'mult': c['mult']})
    except Exception:
        pass
    if not isPast:
        _DATA['clans_top'] = clansTop

    seasonTop = []
    try:
        for c in loader.seasonTop or []:
            seasonTop.append({'place': c['place'], 'tag': c['tag'], 'name': c['name'],
                              'points': c['points'], 'medal': c['medal'], 'level': c['level']})
    except Exception:
        pass
    if not isPast:
        _DATA['season_top'] = seasonTop
        _DATA['my_season_place'] = loader.seasonSelfPlace

    clanCard = {}
    try:
        accInfo = (loader.results.get('wgsh_game_api_account_info') or {}).get('data') or {}
        clan = accInfo.get('clan') or {}
        clanCard['tag'] = clan.get('tag')
        treasury = clan.get('treasury')
        if isinstance(treasury, dict):
            # казна приходит словарём (по валютам) - сворачиваем в число
            try:
                treasury = sum(int(v) for v in treasury.values() if isinstance(v, (int, float)))
            except Exception:
                treasury = None
        clanCard['treasury'] = treasury
        clanCard['industrial_resource'] = clan.get('industrial_resource')
        shInfo = (loader.results.get('wgsh_game_api_stronghold_info') or {}).get('data') or {}
        clanCard['elo'] = shInfo.get('elo_leaderboards') or []
        clanCard['boosters'] = loader.boosters
    except Exception:
        _log('clan card error: %s' % traceback.format_exc()[-300:])
    if not isPast:
        _DATA['clan_card'] = clanCard
    if isPast:
        target['sprint'] = dict(sprintOverride)
        target['players'] = []
        target['clans_top'] = []
        target['season_top'] = []
        target['clan_card'] = {}
        target['my_fame'] = None
        target['my_clan_fame'] = None
        target['clan_place'] = None
    else:
        target['sprint'] = loader.sprint or {}
        target['players'] = players
        target['my_clan_fame'] = (loader.stats or {}).get('clan_fame_points')
        target['my_fame'] = (loader.stats or {}).get('account_fame_points')
        if loader.boardSelf:
            target['clan_place'] = loader.boardSelf.get('place') or loader.boardSelf.get('position')
        target['clans_total'] = loader.boardTotal
    target['generated_at'] = int(time.time())
    target['status'] = 'ready'
    target['error'] = None
    _regroup(target)
    _enrichPlayers(target)
    if not isPast:
        _saveJSON(_gamePath(_CACHE_FILE), {'v': 3, 'generated_at': target['generated_at'],
                                           'data': target,
                                           'sprints': {str(k): v for k, v in _SPRINT_DATA.items()}})
        _snapshotCurrentSprint(target.get('sprint', {}).get('sprint_number'))


def _applyCache():
    cache = _loadJSON(_gamePath(_CACHE_FILE))
    if not cache or cache.get('v') != 3:
        return False
    for k, v in (cache.get('sprints') or {}).items():
        try:
            _SPRINT_DATA[int(k)] = v
        except Exception:
            pass
    data = cache.get('data')
    if not data or data.get('status') != 'ready':
        return False
    for key in _DATA:
        if key in data:
            _DATA[key] = data[key]
    return True


# ============================ elo background (stage B) =======================

_ELO_CACHE_FILE = 'wgsh_points_elo.json'
_ELO_TTL = 3600          # секунды жизни кэша ELO клана
_ELO_PUSH_EVERY = 50     # промежуточный push каждые N докачанных кланов
_ELO_GEN = [0]


def _loadEloBackground(loader):
    """Догрузка ELO соперников фоном: кэш первым, push каждые _ELO_PUSH_EVERY."""
    _ELO_GEN[0] += 1
    gen = _ELO_GEN[0]
    ids = []
    seen = {}
    for src in (loader.combat, loader.journal):
        for b in src.values():
            ec = b.get('enemy_clan') or {}
            cid = ec.get('id')
            if cid and not seen.get(cid):
                seen[cid] = 1
                ids.append(cid)
    if not ids:
        _DATA['elo_loading'] = False
        _pushAll()
        return
    cache = _loadJSON(_gamePath(_ELO_CACHE_FILE))
    if not isinstance(cache, dict):
        cache = {}
    now = int(time.time())
    elo = {}
    pending = []
    for cid in ids:
        c = cache.get(str(cid)) or {}
        if c.get('elo') is not None and now - (c.get('ts') or 0) < _ELO_TTL:
            elo[str(cid)] = c.get('elo')
        else:
            pending.append(cid)
    _DATA['elo_by_clan'] = elo
    _DATA['elo_loading'] = bool(pending)
    _log('elo bg: %d from cache, %d to fetch' % (len(ids) - len(pending), len(pending)))
    _pushAll()
    if not pending:
        return

    def nextOne():
        if gen != _ELO_GEN[0]:
            return  # начался новый refresh — этот цикл отменяется
        if state['i'] >= len(pending):
            _DATA['elo_loading'] = False
            _saveJSON(_gamePath(_ELO_CACHE_FILE), cache)
            _log('elo bg done: +%d clans (%.1fs)' % (len(pending), time.time() - t0))
            _pushAll()
            return
        cid = pending[state['i']]

        def after(res):
            try:
                if gen == _ELO_GEN[0] and res.get('status') == 200 and isinstance(res.get('data'), dict):
                    for e in res['data'].get('elo_leaderboards') or []:
                        if e.get('vehicle_level') == 10:
                            _DATA.setdefault('elo_by_clan', {})[str(cid)] = e.get('elo')
                            cache[str(cid)] = {'elo': e.get('elo'), 'ts': int(time.time())}
                            break
            except Exception:
                pass
            state['i'] += 1
            if state['i'] % _ELO_PUSH_EVERY == 0:
                _pushAll()
            BigWorld.callback(0.15, nextOne)

        headers = {}
        jar = _COOKIES.get(_hostOf(_WGSH)) or {}
        if 'wgsh_csrf_token' in jar:
            headers['X-CSRF-Token'] = jar['wgsh_csrf_token']
        _fetch(_WGSH + '/game_api/stronghold_info/clan/%d' % cid, headers=headers, callback=after)

    t0 = time.time()
    state = {'i': 0}
    nextOne()


# ============================ swf panel (clickable, in-game) =================

_SWF_VIEW = [None]
_SWF_ALIAS = 'SHPointsPanel'


def _buildSwfPayload():
    return _DATA


class SHPointsPanelViewMeta(View):
    """DAAPI meta: python methods onRefresh/onSelectLineup/onClosePanel are
    bound into the movie's Function vars by name; as_setDataS pushes data."""

    def onRefresh(self):
        self._printOverrideError('onRefresh')
        return

    def onSelectLineup(self, name):
        self._printOverrideError('onSelectLineup')
        return

    def onClosePanel(self):
        self._printOverrideError('onClosePanel')
        return

    def onDebugPing(self, tag):
        _log('as3 ping: %s' % tag)
        return

    def as_setDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setData(data)
        return


class SHPointsPanelView(SHPointsPanelViewMeta):

    def _populate(self):
        super(SHPointsPanelView, self)._populate()
        _SWF_VIEW[0] = self
        _PUSH_RETRY[0] = 0
        _identity()
        # быстрый первый пуш: пока он не прошёл, AS3-колбэки (объединение/
        # разъединение/звезда) не привязаны и клики в меню не отвечают
        BigWorld.callback(0.6, self._initialPush)
        return

    def _initialPush(self, attempt=0):
        if _SWF_VIEW[0] is not self:
            return
        try:
            self.as_setDataS(_buildSwfPayload())
            _log('swf initial push ok (attempt %d)' % (attempt + 1))
            return
        except Exception:
            _log('swf initial push attempt %d failed: %s' % (attempt + 1, traceback.format_exc()[-200:]))
        if attempt < 10:
            BigWorld.callback(0.6, lambda: self._initialPush(attempt + 1))

    def _dispose(self):
        if _SWF_VIEW[0] is self:
            _SWF_VIEW[0] = None
        super(SHPointsPanelView, self)._dispose()
        return

    def onRefresh(self):
        _refresh()
        return

    def _lineupExists(self, name):
        """Имя должно быть реальной строкой панели: имя группы, ник в группе
        или имя состава с боями. Защита от кликов по устаревшим строкам,
        когда панель ещё не перерисовалась после объединения/разъединения."""
        if not name:
            return False
        groups = _loadGroups()
        for gname, members in groups.items():
            if name == gname or name in members:
                return True
        for l in _DATA.get('lineups') or []:
            if l.get('name') == name:
                return True
        return False

    def onSelectLineup(self, name):
        try:
            if not self._lineupExists(name):
                _log('lineup select ignored (stale name): %s' % name)
                return
            _DATA['my_commander'] = _groupFor(name)
            _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': _DATA['my_commander']})
            _log('commander set via swf: %s' % _DATA['my_commander'])
            if _SWF_VIEW[0] is not None:
                _SWF_VIEW[0].as_setDataS(_buildSwfPayload())
            _pushAll()
        except Exception:
            _log('swf lineup select error: %s' % traceback.format_exc()[-300:])
        return

    def onClosePanel(self):
        try:
            self.destroy()
        except Exception:
            _log('swf close error: %s' % traceback.format_exc()[-300:])
        return

    def onSelectMerge(self, a, b):
        try:
            if not self._lineupExists(a) or not self._lineupExists(b):
                _log('merge ignored (stale name): %r + %r' % (a, b))
                return
            groups = _loadGroups()
            ga = None
            gb = None
            for gname, members in groups.items():
                # a/b могут быть именем ГРУППЫ (после переименования) или ником
                if a == gname or a in members:
                    ga = gname
                if b == gname or b in members:
                    gb = gname
            mergedName = a if ga is None else ga
            members = []
            for gname in (ga, gb):
                if gname is not None:
                    for m in groups.get(gname) or []:
                        if m not in members:
                            members.append(m)
            if a not in members:
                members.append(a)
            if b not in members:
                members.append(b)
            for gname in (ga, gb):
                if gname is not None:
                    groups.pop(gname, None)
            groups[mergedName] = members
            _saveGroups(groups)
            _log('lineups merged into [%s]: %s' % (mergedName, members))
            self._afterGroupsChanged()
        except Exception:
            _log('merge error: %s' % traceback.format_exc()[-300:])
        return

    def _myNickname(self):
        try:
            spa = _IDENT.get('spa_id') or _DATA.get('my_spa_id') or 0
            for pl in _DATA.get('players') or []:
                if pl.get('spa_id') == spa and pl.get('nickname'):
                    return pl.get('nickname')
        except Exception:
            pass
        return None

    def onSplitLineup(self, name):
        try:
            if not self._lineupExists(name):
                _log('split ignored (stale name): %s' % name)
                return
            groups = _loadGroups()
            # name может быть именем группы («ШОК ТИМ») или ником участника
            popped = None
            for gname, members in groups.items():
                if name == gname or name in members:
                    popped = list(members)
                    groups.pop(gname, None)
                    break
            if popped is not None and _DATA.get('my_commander') == name:
                # группа была «моим составом»: звезда переезжает на СОБСТВЕННЫЙ
                # состав игрока — его ник среди распавшихся членов, либо его
                # группа, либо его сольный ник
                myNick = self._myNickname()
                alt = None
                if myNick and myNick in popped:
                    alt = myNick
                elif myNick:
                    for gname, members in groups.items():
                        if myNick in members:
                            alt = gname
                            break
                    if alt is None:
                        alt = myNick
                _DATA['my_commander'] = alt
                _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': _DATA.get('my_commander')})
            _saveGroups(groups)
            _log('lineup split: %s (my commander -> %s)' % (name, _DATA.get('my_commander')))
            self._afterGroupsChanged()
        except Exception:
            _log('split error: %s' % traceback.format_exc()[-300:])
        return

    def onRenameLineup(self, oldName, newName):
        try:
            newName = (newName or '').strip()
            if not newName or newName == oldName:
                return
            if not self._lineupExists(oldName):
                _log('rename ignored (stale name): %s' % oldName)
                return
            groups = _loadGroups()
            target = None
            for gname, members in groups.items():
                if oldName == gname or oldName in members:
                    target = gname
                    break
            if target is not None:
                members = groups.pop(target)
                groups[newName] = members
            else:
                # одиночный состав: заводим группу с его ником внутри
                groups[newName] = [oldName]
            if _DATA.get('my_commander') == oldName:
                _DATA['my_commander'] = newName
                _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': newName})
            _saveGroups(groups)
            _log('lineup renamed: %s -> %s' % (oldName, newName))
            self._afterGroupsChanged()
        except Exception:
            _log('rename error: %s' % traceback.format_exc()[-300:])
        return

    def _afterGroupsChanged(self):
        number = _VIEW_SPRINT[0]
        if number is not None and number != _CURRENT_SPRINT.get('number') and number in _SPRINT_DATA:
            _regroup(_SPRINT_DATA[number])
            _pushSprintPayload(number)
        else:
            _regroup(_DATA)
            _pushAll()
        return

    def onSelectSprint(self, number):
        try:
            number = int(number)
            _VIEW_SPRINT[0] = number
            _log('sprint tab selected: %d' % number)
            _pushSprintPayload(number)
            if number != _CURRENT_SPRINT.get('number') and number not in _SPRINT_DATA:
                _loadSprint(number)
        except Exception:
            _log('sprint select error: %s' % traceback.format_exc()[-300:])
        return


def _registerSwfView():
    try:
        from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, ScopeTemplates
        from frameworks.wulf import WindowLayer
        settings = ViewSettings(_SWF_ALIAS, SHPointsPanelView, 'shPointsPanel.swf',
                                WindowLayer.WINDOW, None, ScopeTemplates.DEFAULT_SCOPE)
        g_entitiesFactories.addSettings(settings)
        _log('swf view registered')
        return True
    except Exception:
        _log('swf view registration failed: %s' % traceback.format_exc()[-400:])
        return False


def _openSwfPanel():
    from gui.shared.personality import ServicesLocator
    from gui.app_loader.settings import APP_NAME_SPACE
    from gui.Scaleform.framework.managers.loaders import SFViewLoadParams
    app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
    if not app:
        return False
    app.loadView(SFViewLoadParams(_SWF_ALIAS))
    return True


# ============================ my commander auto-detect ======================

def _detectMyCommander():
    """When the player sits in a stronghold unit room, the unit's commander
    is the lineup commander - remember it as 'my commander'."""
    try:
        from gui.prb_control.dispatcher import g_prbLoader
        from constants import PREBATTLE_TYPE
        dispatcher = g_prbLoader.getDispatcher()
        entity = dispatcher.getEntity() if dispatcher else None
        if entity is None or entity.getEntityType() != PREBATTLE_TYPE.STRONGHOLD:
            return
        unitInfo = entity.getUnit()
        unit = unitInfo[1] if isinstance(unitInfo, tuple) else unitInfo
        if unit is None:
            return
        creator = None
        try:
            creator = unit.getCreator()
        except Exception:
            creator = None
        name = None
        if isinstance(creator, dict):
            name = creator.get('name')
        if name and name != _DATA.get('my_commander'):
            _DATA['my_commander'] = name
            _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': name})
            _log('my commander auto-detected: %s' % name)
            _pushAll()
    except Exception:
        pass


# ============================ refresh flow ==================================

_LOADING = [False]
_SPRINT_DATA = {}
_CURRENT_SPRINT = {'number': None, 'start': None, 'end': None, 'type': None, 'id': None}
_SPRINT_HISTORY = 2
_VIEW_SPRINT = [None]
_PUSH_RETRY = [0]


def _buildSprintTabs():
    tabs = []
    num = _CURRENT_SPRINT.get('number')
    if num is None:
        return tabs
    for k in range(0, _SPRINT_HISTORY + 1):
        n = num - k
        if n < 1:
            break
        label = '#' + str(n) + (' тек.' if k == 0 else '')
        win = _sprintWindow(n)
        if win is not None and win.get('name'):
            label = '#' + str(n) + ' ' + win['name'] if k > 0 else '#' + str(n) + ' тек.'
        tabs.append({'number': n, 'label': label, 'current': k == 0})
    return tabs


def _payloadWithTabs(payload):
    payload['sprint_tabs'] = _buildSprintTabs()
    payload['view_sprint'] = _VIEW_SPRINT[0] if _VIEW_SPRINT[0] is not None else _CURRENT_SPRINT.get('number')
    return payload


KNOWN_SPRINTS = {1: {'start': 1788778800, 'end': 1789333200, 'name': 'Закатное безмолвие'}, 2: {'start': 1791802800, 'end': 1792357200, 'name': 'Сумерки мира'}}

def _sprintWindow(number):
    """Past sprint window: official calendar first, weekly fallback second."""
    if number in KNOWN_SPRINTS:
        k = KNOWN_SPRINTS[number]
        return {'sprint_start_date': k['start'], 'sprint_end_date': k['end'],
                'sprint_number': number, 'sprint_type': _CURRENT_SPRINT.get('type'),
                'name': k.get('name')}
    start = _CURRENT_SPRINT.get('start')
    num = _CURRENT_SPRINT.get('number')
    if not start or num is None:
        return None
    back = num - number
    if back < 1:
        return None
    wEnd = int(start) - (back - 1) * 7 * 86400
    wStart = wEnd - 7 * 86400
    return {'sprint_start_date': wStart, 'sprint_end_date': wEnd,
            'sprint_number': number, 'sprint_type': _CURRENT_SPRINT.get('type')}


def _pushSprintPayload(number):
    def mainThread():
        payload = None
        if number == _CURRENT_SPRINT.get('number') or number is None:
            payload = _DATA
        elif number in _SPRINT_DATA:
            payload = _SPRINT_DATA[number]
        if payload is None:
            payload = {'status': 'loading', 'sprint': _sprintWindow(number) or {},
                       'lineups': [], 'keys': [], 'battles': [], 'players': [],
                       'clans_top': [], 'season_top': [], 'clan_card': {},
                       'error': None}
        _SWF_VIEW[0] and _SWF_VIEW[0].as_setDataS(_payloadWithTabs(json.loads(json.dumps(payload, default=str))))
    BigWorld.callback(0, mainThread)


def _loadSprint(number):
    """Lazy-load a past sprint window, aggregate, cache, push to swf."""
    win = _sprintWindow(number)
    if win is None:
        _log('no window for sprint %s' % number)
        return
    if number in _SPRINT_DATA:
        _pushSprintPayload(number)
        return
    _log('loading past sprint %d window %s..%s' % (number, win['sprint_start_date'], win['sprint_end_date']))
    _identity()

    def tokenReady():
        _startHTTPWhenTokenSprint(number)

    BigWorld.callback(0.3, tokenReady)


def _startHTTPWhenTokenSprint(number):
    started = [False]

    def launch():
        if started[0]:
            return
        started[0] = True
        if not _IDENT['jwt']:
            _IDENT['jwt'] = _requesterToken()
        if not _IDENT['jwt']:
            _log('sprint %d: no jwt' % number)
            return
        _runSprintFlow(number)

    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                _IDENT['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
            launch()

        _acquire()
    except Exception:
        _log('sprint token error: %s' % traceback.format_exc()[-300:])
    BigWorld.callback(20.0, launch)


def _runSprintFlow(number):
    win = _sprintWindow(number)
    _identity()
    loader = _Loader(lambda ld: _onSprintLoaded(ld, number, win))
    loader.steps.append(('wgsh_auth', loader.wgshAuth))
    loader.steps.append(('wgcg_auth', loader.wgcgAuth))
    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}
    loader.combatUntil = win['sprint_end_date'] + 120
    loader.journalUntil = win['sprint_end_date'] - _TIME_SHIFT
    loader.steps.append(('journal', loader.journalPages))
    BigWorld.callback(0.3, loader.run)


def _onSprintLoaded(loader, number, win):
    try:
        target = {'status': 'ready'}
        _aggregate(loader, target, sprintOverride={
            'sprint_number': number, 'sprint_start_date': win['sprint_start_date'],
            'sprint_end_date': win['sprint_end_date'], 'sprint_type': _CURRENT_SPRINT.get('type'),
            'name': win.get('name')})
        _SPRINT_DATA[number] = target
        _log('sprint %d cached (%s lineups)' % (number, len(target.get('lineups') or [])))
    except Exception:
        _log('sprint %d aggregate error: %s' % (number, traceback.format_exc()[-400:]))
    _pushSprintPayload(number)


def _refresh(onDone=None):
    if _LOADING[0]:
        return
    _LOADING[0] = True
    _VIEW_SPRINT[0] = None
    _DATA['status'] = 'loading'
    _pushAll()

    def start(token):
        if not token:
            _DATA['status'] = 'error'
            _DATA['error'] = 'нет токена'
            _LOADING[0] = False
            _pushAll()
            return
        _identity()
        _COOKIES.clear()
        t0 = time.time()
        loader = _Loader(lambda ld: None)

        # ---- фаза 1: обе авторизации параллельно ----
        def phase2():
            # ---- фаза 2: 8 одиночных запросов параллельно ----
            n = {'v': 0}

            def one(res=None):
                n['v'] += 1
                if n['v'] >= 8:
                    BigWorld.callback(0.2, phase3)

            def accDone(res):
                loader.results['wgsh_game_api_account_info'] = res
                one(res)

            def shDone(res):
                loader.results['wgsh_game_api_stronghold_info'] = res
                one(res)

            loader.loadSettings(one)
            loader.loadStats(one)
            loader.loadLeaderboard(one)
            loader.loadPlayers(one)
            loader.loadSeason(one)
            loader.loadBoosters(one)
            loader.loadAccountInfo(accDone)
            loader.loadStrongholdInfo(shDone)

        # ---- фаза 3: combat, journal и ростер параллельно ----
        def phase3():
            pj = {'n': 0}

            def partDone(res=None):
                pj['n'] += 1
                if pj['n'] >= 3:
                    BigWorld.callback(0.2, finish)

            loader.combatPages(partDone)
            loader.journalPages(partDone)
            loader.loadClanRoster(partDone)

        # ---- фаза 4: агрегат + пуш (быстрые данные в панели) ----
        def finish():
            try:
                _log('refresh fast phase: %.1fs (combat %d, journal %d)'
                     % (time.time() - t0, len(loader.combat), len(loader.journal)))
                _aggregate(loader)
            except Exception:
                _DATA['status'] = 'error'
                _DATA['error'] = traceback.format_exc()[-300:]
                _log('aggregate error: %s' % traceback.format_exc()[-600:])
            _LOADING[0] = False
            _pushAll()
            if onDone is not None:
                onDone()
            # ---- фаза 5: ELO соперников фоном (кэш + догрузка) ----
            _loadEloBackground(loader)

        def authDone(_res=None):
            authDone.n += 1
            if authDone.n >= 2:
                BigWorld.callback(0.15, phase2)

        authDone.n = 0
        loader.wgshAuth(authDone)
        loader.wgcgAuth(authDone)

    _ensureToken(start)


# ============================ mini websocket ================================

class _WSClient(object):

    def __init__(self, sock):
        self.sock = sock
        self.alive = True

    def _recvExact(self, count):
        chunks = ''
        while len(chunks) < count and self.alive:
            try:
                chunk = self.sock.recv(count - len(chunks))
            except Exception:
                self.alive = False
                break
            if not chunk:
                self.alive = False
                break
            chunks += chunk
        return chunks

    def readMessage(self):
        header = self._recvExact(2)
        if len(header) < 2:
            return None
        b1, b2 = struct.unpack('BB', header)
        opcode = b1 & 15
        masked = b2 & 128
        length = b2 & 127
        if length == 126:
            ext = self._recvExact(2)
            if len(ext) < 2:
                return None
            length = struct.unpack('>H', ext)[0]
        elif length == 127:
            ext = self._recvExact(8)
            if len(ext) < 8:
                return None
            length = struct.unpack('>Q', ext)[0]
        mask = ''
        if masked:
            mask = self._recvExact(4)
            if len(mask) < 4:
                return None
        payload = self._recvExact(length)
        if len(payload) < length:
            return None
        if masked:
            payload = ''.join(payload[i] if not mask else chr(ord(payload[i]) ^ ord(mask[i % 4])) for i in range(len(payload)))
        if opcode == 8:
            self.alive = False
            return None
        return payload

    def sendText(self, text):
        try:
            payload = text.encode('utf-8') if isinstance(text, unicode) else text
        except Exception:
            payload = str(text)
        length = len(payload)
        if length < 126:
            header = struct.pack('BB', 129, length)
        elif length < 65536:
            header = struct.pack('BB', 129, 126) + struct.pack('>H', length)
        else:
            header = struct.pack('BB', 129, 127) + struct.pack('>Q', length)
        try:
            self.sock.sendall(header + payload)
        except Exception:
            self.alive = False


def _broadcast(text):
    for cl in list(_WS_CLIENTS):
        if cl.alive:
            cl.sendText(text)
        else:
            try:
                _WS_CLIENTS.remove(cl)
            except ValueError:
                pass


def _pushAll():
    def mainThread():
        try:
            _broadcast(json.dumps({'type': 'data', 'data': _DATA}))
        except Exception:
            pass
        if _SWF_VIEW[0] is not None and (_VIEW_SPRINT[0] is None or _VIEW_SPRINT[0] == _CURRENT_SPRINT.get('number')):
            try:
                _SWF_VIEW[0].as_setDataS(_payloadWithTabs(_buildSwfPayload()))
            except Exception:
                _log('swf push failed: %s' % traceback.format_exc()[-300:])
    BigWorld.callback(0, mainThread)


def _onWidgetMessage(client, raw):
    try:
        msg = json.loads(raw)
    except Exception:
        return
    if not isinstance(msg, dict):
        return
    cmd = msg.get('cmd')
    if cmd == 'ping':
        _log('page click ping: %s (ws alive, clicks reach the page)' % msg.get('tag'))
        return
    if cmd == 'get_data':
        _pushAll()
    elif cmd == 'refresh':
        BigWorld.callback(0, lambda: _refresh())
    elif cmd == 'set_commander':
        _DATA['my_commander'] = msg.get('name')
        _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': _DATA['my_commander']})
        _pushAll()


# ============================ panel html ====================================

_PANEL_HTML = u"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>SH Очки составов</title><style>
html{height:100%}
body{background:#14161c;color:#dfe6f0;font-family:Arial,sans-serif;margin:0;padding:14px;
border:2px solid #3d5a78;box-sizing:border-box;width:100%;height:100%;overflow-y:auto}
body.mini{padding:0;overflow:hidden;border-color:#4a6d92}
body.mini #root{width:193px;transform-origin:0 0}

body.board{overflow:hidden}
h2{margin:0 0 4px;font-size:19px;color:#5ad1ff;display:inline-block}
.sprint{color:#8b95a7;font-size:12px;margin-bottom:10px}
.tabs{margin:6px 0 10px}
.tab{display:inline-block;background:#1c2029;border:1px solid #2c3342;border-bottom:none;
padding:6px 16px;border-radius:8px 8px 0 0;cursor:pointer;color:#8b95a7;font-size:13px}
.tab.on{background:#232a36;color:#5ad1ff;border-color:#2f6a94}
.cards{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
.card{background:#1c2029;border:1px solid #2c3342;border-radius:10px;padding:10px 14px;min-width:130px}
.card .v{font-size:20px;font-weight:bold;color:#fff}
.card .l{font-size:11px;color:#8b95a7;margin-top:2px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:6px 9px;text-align:left;border-bottom:1px solid #262c38;white-space:nowrap}
th{color:#8b95a7;font-weight:normal;font-size:11px;text-transform:uppercase}
tr.me{background:#1d2b3a}
tbody tr:hover{background:#1e242f}
.pos{color:#9fd894}
.neg{color:#ff8a80}
button.rf{background:#173247;border:1px solid #2f6a94;color:#bfe3ff;border-radius:6px;
padding:6px 14px;font-size:13px;cursor:pointer;float:right}
button.rf:hover{background:#1e4b6b}
.hint{color:#8b95a7;font-size:12px;margin:8px 0}
.status{color:#8b95a7;font-size:11px;margin-top:8px}
.pane{display:none;border:1px solid #2c3342;border-radius:0 8px 8px 8px;padding:8px;background:#181c24}
.pane.on{display:block}
.res-win{color:#9fd894}.res-loss{color:#ff8a80}.res-draw{color:#e5c07b}
.sect{color:#5ad1ff;font-size:14px;margin:14px 0 6px}
/* mini mode */
.mini .mrow{display:flex;justify-content:space-between;align-items:baseline}
.mini .ml{font-size:10px;color:#8b95a7}
.mini .mname{font-size:12px;color:#dfe6f0;font-weight:bold}
.mini .mval{font-size:16px;font-weight:bold;color:#5ad1ff}
.mini .mval2{font-size:13px;font-weight:bold;color:#9fd894}
body.board table{font-size:11px}
body.board th,body.board td{padding:3px 7px}
body.board .card{padding:6px 10px;min-width:110px}
body.board .card .v{font-size:16px}
body.board .sect{font-size:12px;margin:8px 0 4px}
</style></head><body>
<div id="root"><div class="hint">Загрузка...</div></div>
<script>
var MODE='full';
(function(){var q=location.search||'';if(q.indexOf('mode=mini')>=0)MODE='mini';else if(q.indexOf('mode=board')>=0)MODE='board';
 if(MODE=='mini')document.body.className='mini';
 if(MODE=='board')document.body.className='board';})();
var ws=null,data={};
function fmt(n){if(n==null)return '-';return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,' ');}
function signed(n){return (n>0?'+':'')+fmt(n);}
function myLineup(){var l=null;(data.lineups||[]).forEach(function(x){if(x.name===data.my_commander)l=x;});return l;}
function spark(vals){
 if(!vals||!vals.length)return '';
 var w=150,h=30,bw=Math.max(2,Math.floor(w/vals.length)-2);
 var max=1;vals.forEach(function(v){if(Math.abs(v)>max)max=Math.abs(v);});
 var svg='<svg width="'+w+'" height="'+h+'">';
 vals.forEach(function(v,i){
  var bh=Math.max(1,Math.round(Math.abs(v)/max*(h/2-2)));
  var x=i*(bw+2),y=v>=0?(h/2-bh):h/2;
  svg+='<rect x="'+x+'" y="'+y+'" width="'+bw+'" height="'+bh+'" fill="'+(v>=0?'#4fc3f7':'#ef5350')+'"/>';
 });
 return svg+'</svg>';
}
function render(){
 if(MODE=='mini'){renderMini();return;}
 if(MODE=='board'){renderBoard();return;}
 renderFull();
}
window.addEventListener('resize',function(){if(MODE=='mini')render();});
window.addEventListener('load',function(){if(MODE=='mini')render();});
function renderMini(){
 var el=document.getElementById('root');
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var lp=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 var h='<div class="mini">';
 h+='<div class="mrow"><span class="ml">МОЙ СОСТАВ</span><span class="ml">клан '+fmt(data.my_clan_fame)+(data.clan_place?' · #'+data.clan_place:'')+'</span></div>';
 h+='<div class="mname">'+(me?me.name:(data.my_commander||'не задан'))+'</div>';
 h+='<div class="mrow"><span><span class="mval">'+(me?fmt(me.fame):'-')+'</span> <span class="ml">за спринт</span></span>';
 h+='<span><span class="mval2">'+(lp==null?'-':signed(lp))+'</span> <span class="ml">посл. прайм</span></span></div>';
 h+='</div>';
 el.innerHTML=h;
 var k=window.innerWidth/193;
 if(isFinite(k)&&k>0){el.style.transform='scale('+k+')';}
 send({cmd:'ping',tag:'mini viewport '+window.innerWidth+'x'+window.innerHeight+' k='+k.toFixed(2)});
}
window.addEventListener('resize',function(){if(MODE=='mini')render();});
window.addEventListener('load',function(){if(MODE=='mini')render();});
var _lastDims='';
setInterval(function(){
 var d=window.innerWidth+'x'+window.innerHeight;
 if(d!=_lastDims){_lastDims=d;send({cmd:'ping',tag:'mini RESIZE '+d});}
},1000);
function renderBoard(){
 var el=document.getElementById('root');
 var sp=data.sprint||{};
 var h='<div class="sprint">Спринт #'+(sp.sprint_number||'?')+' ('+(sp.sprint_type||'')+') '+
  (sp.sprint_start_date?new Date(sp.sprint_start_date*1000).toLocaleDateString():'')+' - '+
  (sp.sprint_end_date?new Date(sp.sprint_end_date*1000).toLocaleDateString():'')+'</div>';
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var lp=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 h+='<div class="cards">';
 h+='<div class="card"><div class="v">'+fmt(data.my_clan_fame)+'</div><div class="l">Очки клана'+(data.clan_place?' · #'+data.clan_place:'')+'</div></div>';
 h+='<div class="card"><div class="v">'+(me?fmt(me.fame):'-')+'</div><div class="l">'+(me?me.name:'Мой состав')+'</div></div>';
 h+='<div class="card"><div class="v">'+(lp==null?'-':signed(lp))+'</div><div class="l">последний прайм</div></div>';
 h+='<div class="card"><div class="v">'+fmt(data.my_fame)+'</div><div class="l">личные очки</div></div>';
 h+='</div>';
 if(data.lineups&&data.lineups.length){
  h+='<div class="sect">Составы</div><table><thead><tr><th>Командир</th><th>Боёв</th><th>%</th><th>Очки</th><th>Доля</th><th>Посл. прайм</th></tr></thead><tbody>';
  data.lineups.forEach(function(l){
   h+='<tr'+(l.name===data.my_commander?' class="me"':'')+'><td>'+(l.name===data.my_commander?'&#9733; ':'')+l.name+'</td>';
   h+='<td>'+l.battles+'</td><td>'+(l.winrate!=null?l.winrate+'%':'-')+'</td>';
   h+='<td class="'+(l.fame>=0?'pos':'neg')+'">'+fmt(l.fame)+'</td>';
   h+='<td>'+(l.share!=null?l.share+'%':'-')+'</td>';
   h+='<td>'+(l.last_fame!=null?signed(l.last_fame):'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 if(data.players&&data.players.length){
  h+='<div class="sect">Игроки клана (топ-10)</div><table><thead><tr><th>#</th><th>Игрок</th><th>Очки</th><th>Место</th></tr></thead><tbody>';
  var pls=data.players.slice(0,10);
  pls.forEach(function(pl,i){
   h+='<tr'+(data.my_spa_id&&pl.spa_id==data.my_spa_id?' class="me"':'')+'><td>'+(i+1)+'</td><td>'+(pl.nickname||'?')+'</td>';
   h+='<td class="'+((pl.fame||0)>=0?'pos':'neg')+'">'+fmt(pl.fame)+'</td><td>'+(pl.place!=null?fmt(pl.place):'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 if(data.battles&&data.battles.length){
  h+='<div class="sect">Последние бои</div><table><thead><tr><th>Время</th><th>Состав</th><th>Противник</th><th>Результат</th><th>Очки</th><th>Карта</th></tr></thead><tbody>';
  var bts=data.battles.slice(0,6);
  bts.forEach(function(b){
   var rc=b.result=='win'?'res-win':(b.result=='loss'?'res-loss':'res-draw');
   var rn=b.result=='win'?'победа':(b.result=='loss'?'поражение':'ничья');
   h+='<tr><td>'+(b.time?new Date(b.time*1000).toLocaleString():'-')+'</td><td>'+b.commander+'</td><td>'+b.enemy+'</td>';
   h+='<td class="'+rc+'">'+rn+'</td><td class="'+(b.fame>=0?'pos':'neg')+'">'+signed(b.fame)+'</td><td>'+(b.map||'-')+'</td></tr>';
  });
  h+='</tbody></table>';
 }
 el.innerHTML=h;
}
function renderFull(){
 var root=document.getElementById('root');
 if(!document.getElementById('cards')){
  root.innerHTML='<div><button class="rf" id="btnRefresh">&#8635; Обновить</button>'+
   '<h2>&#9876; Очки составов</h2><div class="sprint" id="sprint"></div></div>'+
   '<div class="cards" id="cards"></div>'+
   '<div class="tabs"><span class="tab on" id="tab0" onclick="showTab(0)">Составы</span>'+
   '<span class="tab" id="tab1" onclick="showTab(1)">Игроки клана</span>'+
   '<span class="tab" id="tab2" onclick="showTab(2)">Последние бои</span></div>'+
   '<div class="pane on" id="pane0"></div><div class="pane" id="pane1"></div><div class="pane" id="pane2"></div>'+
   '<div class="hint">Клик по составу — назначить «моим составом» (звёздочка).</div>'+
   '<div class="status" id="status"></div>';
  var b=document.getElementById('btnRefresh');
  if(b){b.onclick=function(){send({cmd:'refresh'});};}
 }
 var sp=data.sprint||{};
 document.getElementById('sprint').textContent='Спринт #'+(sp.sprint_number||'?')+' ('+(sp.sprint_type||'')+') '+
  (sp.sprint_start_date?new Date(sp.sprint_start_date*1000).toLocaleDateString():'')+' - '+
  (sp.sprint_end_date?new Date(sp.sprint_end_date*1000).toLocaleDateString():'');
 var me=myLineup();
 var lastKey=data.keys&&data.keys.length?data.keys[data.keys.length-1].key:null;
 var mePrime=(me&&lastKey&&me.fame_by_key)?(me.fame_by_key[lastKey]||0):null;
 var myVals=[];
 if(me&&me.fame_by_key)(data.keys||[]).forEach(function(k){myVals.push(me.fame_by_key[k.key]||0);});
 var place=data.clan_place?('место '+data.clan_place+(data.clans_total?' из '+fmt(data.clans_total):'')):'';
 var html='';
 html+='<div class="card"><div class="v">'+fmt(data.my_clan_fame)+'</div><div class="l">Очки клана'+(place?' · '+place:'')+'</div></div>';
 html+='<div class="card"><div class="v">'+(me?fmt(me.fame):'-')+'</div><div class="l">Мой состав: за спринт</div></div>';
 html+='<div class="card"><div class="v">'+(mePrime==null?'-':signed(mePrime))+'</div><div class="l">Мой состав: последний прайм</div></div>';
 html+='<div class="card"><div class="v">'+fmt(data.my_fame)+'</div><div class="l">Мои личные очки</div></div>';
 html+='<div class="card"><div class="v" style="padding-top:2px">'+(me?spark(myVals):'')+'</div><div class="l">Мой состав по праймам</div></div>';
 document.getElementById('cards').innerHTML=html;
 var p0=document.getElementById('pane0');
 if(!data.lineups||!data.lineups.length){p0.innerHTML='<div class="hint">Нет данных. Нажми «Обновить».</div>';}
 else{
  var h='<table><thead><tr><th>Состав (командир)</th><th>Боёв</th><th>Побед</th><th>%</th><th>Очки</th><th>Ср/бой</th><th>Доля</th><th>Посл. прайм</th>';
  (data.keys||[]).forEach(function(k){h+='<th>'+k.label+'</th>';});
  h+='</tr></thead><tbody>';
  data.lineups.forEach(function(l,i){
   var cls=l.name===data.my_commander?' class="me"':'';
   h+='<tr'+cls+' onclick="selLineup('+i+')">';
   h+='<td>'+(l.name===data.my_commander?'&#9733; ':'')+l.name+'</td>';
   h+='<td>'+l.battles+'</td><td>'+l.wins+'</td><td>'+(l.winrate!=null?l.winrate+'%':'-')+'</td>';
   h+='<td class="'+(l.fame>=0?'pos':'neg')+'"><b>'+fmt(l.fame)+'</b></td>';
   h+='<td>'+signed(l.avg)+'</td><td>'+(l.share!=null?l.share+'%':'-')+'</td>';
   h+='<td>'+(l.last_fame!=null?signed(l.last_fame):'-')+'</td>';
   (data.keys||[]).forEach(function(k){
    var v=l.fame_by_key?l.fame_by_key[k.key]:null;
    h+='<td>'+(v==null?'-':'<span class="'+(v>=0?'pos':'neg')+'">'+signed(v)+'</span>')+'</td>';
   });
   h+='</tr>';
  });
  h+='</tbody></table>';
  p0.innerHTML=h;
 }
 var p1=document.getElementById('pane1');
 if(!data.players||!data.players.length){p1.innerHTML='<div class="hint">Нет данных об игроках.</div>';}
 else{
  var h2='<table><thead><tr><th>#</th><th>Игрок</th><th>Очки славы</th><th>Место в событии</th></tr></thead><tbody>';
  data.players.forEach(function(pl,i){
   var isMe=data.my_spa_id&&pl.spa_id==data.my_spa_id;
   h2+='<tr'+(isMe?' class="me"':'')+'><td>'+(i+1)+'</td><td>'+(pl.nickname||'?')+'</td>';
   h2+='<td class="'+((pl.fame||0)>=0?'pos':'neg')+'">'+fmt(pl.fame)+'</td>';
   h2+='<td>'+(pl.place!=null?fmt(pl.place):'-')+'</td></tr>';
  });
  h2+='</tbody></table>';
  p1.innerHTML=h2;
 }
 var p2=document.getElementById('pane2');
 if(!data.battles||!data.battles.length){p2.innerHTML='<div class="hint">Нет боёв.</div>';}
 else{
  var h3='<table><thead><tr><th>Время</th><th>Состав</th><th>Противник</th><th>Результат</th><th>Очки</th><th>Карта</th><th>Промресурс</th></tr></thead><tbody>';
  data.battles.forEach(function(b){
   var rc=b.result=='win'?'res-win':(b.result=='loss'?'res-loss':'res-draw');
   var rn=b.result=='win'?'победа':(b.result=='loss'?'поражение':'ничья');
   h3+='<tr><td>'+(b.time?new Date(b.time*1000).toLocaleString():'-')+'</td>';
   h3+='<td>'+b.commander+'</td><td>'+b.enemy+'</td>';
   h3+='<td class="'+rc+'">'+rn+'</td>';
   h3+='<td class="'+(b.fame>=0?'pos':'neg')+'">'+signed(b.fame)+'</td>';
   h3+='<td>'+(b.map||'-')+'</td><td>'+(b.ir!=null?b.ir:'-')+'</td></tr>';
  });
  h3+='</tbody></table>';
  p2.innerHTML=h3;
 }
 document.getElementById('status').textContent='Обновлено: '+(data.generated_at?new Date(data.generated_at*1000).toLocaleTimeString():'-')+' · статус: '+data.status+(data.error?(' · '+data.error):'');
}
function selLineup(i){var l=(data.lineups||[])[i];if(l)send({cmd:'set_commander',name:l.name});}
document.addEventListener('click',function(ev){send({cmd:'ping',tag:(ev.target&&ev.target.tagName)||'?'});},true);
function httpGet(url){
 try{var x=new XMLHttpRequest();x.open('GET',url,true);x.send();}catch(e){}
}
function send(o){
 if(ws&&ws.readyState==1){ws.send(JSON.stringify(o));return;}
 var cmd=o.cmd||'';
 if(cmd=='ping'){httpGet('/ping?tag='+(o.tag||'x'));return;}
 if(cmd=='refresh'){httpGet('/refresh');return;}
 if(cmd=='set_commander'&&o.name){httpGet('/cmd/set_commander?name='+encodeURIComponent(o.name));}
}
function pollData(){
 var x=new XMLHttpRequest();
 x.open('GET','/data.json?'+(new Date()).getTime(),true);
 x.onload=function(){try{var m=JSON.parse(x.responseText);data=m.data;render();}catch(e){}};
 x.send();
}
var wsDead=false;
function connect(){
 ws=new WebSocket('ws://127.0.0.1:__WS_PORT__/');
 ws.onmessage=function(e){var m=JSON.parse(e.data);if(m.type=='data'){data=m.data;render();}};
 ws.onopen=function(){console.log('SH_POINTS WS_OPEN');send({cmd:'get_data'});};
 ws.onerror=function(){console.log('SH_POINTS WS_ERROR');};
 ws.onclose=function(ev){console.log('SH_POINTS WS_CLOSE '+ev.code);
  if(!wsDead){wsDead=true;setInterval(pollData,2000);pollData();}
  if(MODE!='mini'){var s=document.getElementById('status');if(s)s.textContent='Соединение потеряно - данные обновляются опросом';}};
}
connect();
setTimeout(function(){if(!ws||ws.readyState!=1){wsDead=true;setInterval(pollData,2000);pollData();}},2500);
</script></body></html>""".replace('__WS_PORT__', str(_WS_PORT))


# ============================ servers =======================================

_HTTP_HITS = [0]


def _startPanelServer():
    import socket
    import threading
    from BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer

    page = _PANEL_HTML.encode('utf-8')

    import urllib

    class Handler(BaseHTTPRequestHandler):

        def _send(self, body, ctype='text/html; charset=utf-8', code=200):
            if isinstance(body, unicode):
                body = body.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            _HTTP_HITS[0] += 1
            path = self.path.split('?')[0]
            query = urllib.splitquery(self.path)[1] or ''
            if path == '/data.json':
                payload = json.dumps({'type': 'data', 'data': _DATA})
                self._send(payload, 'application/json; charset=utf-8')
                return
            if path == '/ping':
                _log('http click ping: %s' % query[:40])
                self._send('ok', 'text/plain')
                return
            if path == '/refresh':
                self._send('ok', 'text/plain')
                BigWorld.callback(0, lambda: _refresh())
                return
            if path.startswith('/cmd/set_commander'):
                params = urllib.splitvalue(query)
                name = query.split('name=')[-1] if 'name=' in query else ''
                name = urllib.unquote_plus(name).decode('utf-8', 'replace')
                if name:
                    _DATA['my_commander'] = name
                    _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': name})
                    _log('commander set via http: %s' % name)
                    BigWorld.callback(0, _pushAll)
                self._send('ok', 'text/plain')
                return
            self._send(page)

        def log_message(self, *args):
            pass

    class ThreadedHTTPServer(HTTPServer):
        daemon_threads = True

    def httpLoop():
        try:
            server = ThreadedHTTPServer(('127.0.0.1', _HTTP_PORT), Handler)
            server.serve_forever()
        except Exception:
            _log('http server error: %s' % traceback.format_exc()[-400:])

    httpThread = threading.Thread(target=httpLoop)
    httpThread.setDaemon(True)
    httpThread.start()

    def wsLoop():
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(('127.0.0.1', _WS_PORT))
            srv.listen(2)
            while True:
                sock, addr = srv.accept()
                try:
                    handshake = sock.recv(4096).decode('utf-8', 'replace')
                    keyLine = [line for line in handshake.split('\r\n') if line.lower().startswith('sec-websocket-key')]
                    if not keyLine:
                        sock.close()
                        continue
                    key = keyLine[0].split(':', 1)[1].strip()
                    digest = hashlib.sha1(key + _WS_GUID).digest()
                    accept = base64.b64encode(digest)
                    response = ('HTTP/1.1 101 Switching Protocols\r\n'
                                'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                                'Sec-WebSocket-Accept: %s\r\n\r\n' % accept)
                    sock.sendall(response.encode('utf-8'))
                    client = _WSClient(sock)
                    _WS_CLIENTS.append(client)

                    def clientLoop(cl=client):
                        while cl.alive:
                            msg = cl.readMessage()
                            if msg is None:
                                break
                            BigWorld.callback(0, lambda m=msg, c=cl: _onWidgetMessage(c, m))

                    clThread = threading.Thread(target=clientLoop)
                    clThread.setDaemon(True)
                    clThread.start()
                    _pushAll()
                except Exception:
                    _log('ws accept error: %s' % traceback.format_exc()[-400:])
        except Exception:
            _log('ws server error: %s' % traceback.format_exc()[-400:])

    wsThread = threading.Thread(target=wsLoop)
    wsThread.setDaemon(True)
    wsThread.start()
    _log('panel http://127.0.0.1:%d ws://127.0.0.1:%d' % (_HTTP_PORT, _WS_PORT))


# ============================ modslist entry ================================

_WIDGET_URL_MARKERS = ('127.0.0.1:38212', 'localhost:38212')
_BOARD_PARAMS = 'mode=board'
_MINI_PARAMS = 'mode=mini'


def _wotstatFindWidget(param):
    """Return wid of our widget whose url contains the param, or None."""
    from gui.mods.wotstat_widgets.main.WidgetStorage import WidgetStorage
    for w in WidgetStorage.instance().getAllWidgets():
        u = getattr(w, 'url', '') or ''
        if param in u:
            return getattr(w, 'wid', None)
    return None


def _wotstatHideWidget(wid, hidden):
    from gui.mods.wotstat_widgets.main.WidgetStorage import WidgetStorage
    from gui.mods.wotstat_widgets.main.CefServer import server
    WidgetStorage.instance().updateWidget(wid, None, isHidden=hidden)
    if hidden:
        server.suspenseWidget(wid)
    else:
        server.resumeWidget(wid)
        server.redrawWidget(wid)


_MINI_REMOVED = [False]


def _removeMiniWidget():
    """The mini widget is removed (resizes unusably inside wotstat CEF)."""
    if _MINI_REMOVED[0]:
        return
    try:
        wid = _wotstatFindWidget(_MINI_PARAMS)
        if wid is None:
            _MINI_REMOVED[0] = True
            return
        from gui.shared.personality import ServicesLocator
        from gui.app_loader.settings import APP_NAME_SPACE
        from gui.Scaleform.framework.managers.containers import POP_UP_CRITERIA
        from frameworks.wulf import WindowLayer
        app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
        if not app or not app.containerManager:
            return
        container = app.containerManager.getContainer(WindowLayer.SERVICE_LAYOUT)
        if not container:
            return
        view = container.getView(criteria={(POP_UP_CRITERIA.VIEW_ALIAS): 'WOTSTAT_CEF_MAIN_VIEW'})
        if view is None:
            return
        view.closeWidget(wid)
        _MINI_REMOVED[0] = True
        _log('mini widget removed (%s)' % wid)
    except Exception:
        _MINI_REMOVED[0] = True


def _wotstatToggleBoardWidget():
    """Show/hide the big board widget. Returns True if handled via wotstat."""
    try:
        wid = _wotstatFindWidget(_BOARD_PARAMS)
        if wid is None:
            from gui.mods.wotstat_widgets.main.EventsManager import manager
            manager.createWidget('http://127.0.0.1:%d/?%s' % (_HTTP_PORT, _BOARD_PARAMS), 1120, 640)
            try:
                from gui.mods.wotstat_widgets.main.WidgetStorage import WidgetStorage
                newWid = _wotstatFindWidget(_BOARD_PARAMS)
                if newWid is not None:
                    WidgetStorage.instance().updateWidget(newWid, None, flags=32)  # UNLIMITED_SIZE
                    _log('board widget flags set to UNLIMITED_SIZE')
            except Exception:
                pass
            _log('wotstat board widget created')
            return True
        from gui.mods.wotstat_widgets.main.WidgetStorage import WidgetStorage
        widget = WidgetStorage.instance().getWidgetByWid(wid)
        isHidden = bool(widget.hangar.isHidden) if widget is not None else False
        _wotstatHideWidget(wid, not isHidden)
        _log('wotstat board widget %s' % ('hidden' if not isHidden else 'shown'))
        return True
    except ImportError:
        return False
    except Exception:
        _log('board toggle failed: %s' % traceback.format_exc()[-400:])
        return True


def _openPanel():
    """ModsList button: open the clickable in-game SWF panel. Fallbacks:
    wotstat board widget toggle, then native OS browser."""
    try:
        if _openSwfPanel():
            _log('swf panel opened')
            return
    except Exception:
        _log('swf open failed: %s' % traceback.format_exc()[-400:])
    try:
        if _wotstatToggleBoardWidget():
            return
    except Exception:
        _log('board toggle error: %s' % traceback.format_exc()[-400:])
    try:
        import os
        os.startfile('http://127.0.0.1:%d/' % _HTTP_PORT)
        _log('panel opened in native browser')
    except Exception:
        _log('startfile failed: %s' % traceback.format_exc()[-300:])


def _registerModsList():
    try:
        from gui.modsListApi import g_modsListApi
        g_modsListApi.addModification(id='wgsh_points', name='SH: Очки составов',
            description='Очки славы спринта по составам клана (за прайм и за спринт)',
            icon='../maps/icons/buttons/portal.png', enabled=True, login=False, lobby=True,
            callback=_openPanel)
        _log('registered in modsListApi')
        return True
    except Exception:
        return False


_REG_ATTEMPTS = [0]


def _tryRegister():
    if _registerModsList():
        return
    if _REG_ATTEMPTS[0] < 40:
        _REG_ATTEMPTS[0] += 1
        BigWorld.callback(5.0, _tryRegister)


def _onAvatarBecomeNonPlayer(*args):
    # автообновление убрано (0.17.1): данные обновляются только кнопкой «Обновить»
    BigWorld.callback(20.0, lambda: _detectMyCommander())


_AUTO_REFRESH = [None]
_PREV_STD_HANGAR = [True]


def _hangarIsStandard():
    """True in the normal hangar (hq_base*), False in mode hangars
    (Razlom portal hangar etc.), None while loading/unknown."""
    try:
        from helpers import dependency
        from skeletons.gui.shared.utils import IHangarSpace
        hs = dependency.instance(IHangarSpace)
        path = hs.spacePath
        if not path:
            return None
        return 'hq_base' in path
    except Exception:
        return None


def _updateWidgetsVisibility():
    std = _hangarIsStandard()
    if std is None or std == _PREV_STD_HANGAR[0]:
        return
    _PREV_STD_HANGAR[0] = std
    try:
        for param in (_BOARD_PARAMS,):
            wid = _wotstatFindWidget(param)
            if wid is not None:
                _wotstatHideWidget(wid, not std)
        _log('hangar mode changed, widgets %s' % ('shown' if std else 'hidden'))
    except Exception:
        pass


_BOARD_REMOVED = [False]


def _removeLegacyBoardWidget():
    """The wotstat board widget is superseded by the SWF panel - remove it."""
    if _BOARD_REMOVED[0]:
        return
    try:
        wid = _wotstatFindWidget(_BOARD_PARAMS)
        if wid is None:
            _BOARD_REMOVED[0] = True
            return
        from gui.shared.personality import ServicesLocator
        from gui.app_loader.settings import APP_NAME_SPACE
        from gui.Scaleform.framework.managers.containers import POP_UP_CRITERIA
        from frameworks.wulf import WindowLayer
        app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
        if not app or not app.containerManager:
            return
        container = app.containerManager.getContainer(WindowLayer.SERVICE_LAYOUT)
        if not container:
            return
        view = container.getView(criteria={(POP_UP_CRITERIA.VIEW_ALIAS): 'WOTSTAT_CEF_MAIN_VIEW'})
        if view is None:
            return
        view.closeWidget(wid)
        _BOARD_REMOVED[0] = True
        _log('legacy board widget removed (%s)' % wid)
    except Exception:
        _log('legacy board removal failed: %s' % traceback.format_exc()[-300:])
        _BOARD_REMOVED[0] = True


def _autoRefreshLoop():
    _detectMyCommander()
    _updateWidgetsVisibility()
    _removeLegacyBoardWidget()
    # автообновление по возрасту данных убрано (0.17.1): только кнопка «Обновить»
    _AUTO_REFRESH[0] = BigWorld.callback(5.0, _autoRefreshLoop)


def _onAccountBecomePlayer(*args):
    _REG_ATTEMPTS[0] = 0
    _IDENT['jwt'] = None
    _COOKIES.clear()
    _applyCache()
    _pushAll()
    BigWorld.callback(10.0, _tryRegister)
    # автообновление при входе убрано (0.17.1): панель сразу показывает кэш,
    # обновление - только по кнопке «Обновить»
    BigWorld.callback(20.0, _removeMiniWidget)
    if _AUTO_REFRESH[0] is None:
        _AUTO_REFRESH[0] = BigWorld.callback(30.0, _autoRefreshLoop)


def _initialize():
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
    g_playerEvents.onAvatarBecomeNonPlayer += _onAvatarBecomeNonPlayer
    _registerSwfView()
    save = _loadJSON(_gamePath(_SAVE_FILE))
    if save and save.get('my_commander'):
        _DATA['my_commander'] = save.get('my_commander')
    _applyCache()
    _startPanelServer()
    _log('initialized v0.17.9')
    if BigWorld.player() is not None:
        _log('already in lobby')
        BigWorld.callback(5.0, _tryRegister)


BigWorld.callback(10.0, _initialize)
