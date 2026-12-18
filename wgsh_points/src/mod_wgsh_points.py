# -*- coding: utf-8 -*-
# mod_wgsh_points.py v0.23.3
# "SH Очки составов" - sprint fame points per lineup for your clan.
#
# Data sources (all verified live):
#   WGSH  https://strongholds.tanki.su  /oauth/verify/token -> wgsh_ssid cookie
#         /game_api/clan_journal/battles?limit=N&until=T   (commander per battle, UTC;
#                                                           FORT_BATTLE_SERIES = ГК-роты)
#   WGCG  https://clientgw-ru.tanki.su  /login/access_token/ + X-Access-Token -> session
#         /wgshevents/settings                             (sprint_config, primetimes)
#         /wgshevents/clan/combat_log?offset&limit&tzone   (fame_points per battle, MSK+45s)
#         /wgshevents/account/stats                        (clan_fame_points)
#         /wgshevents/clan/leaderboard                     (clan place + rewards)
#   LESTA https://lesta.ru/globalmap/game_api (публично, без авторизации):
#         /clan/{id}/battles                               (текущие/будущие бои ГК)
#         /clan/{id}/log?category=battles&page_size=100    (завершённые бои ГК)
#   v0.23.3: роты ГК A-T (DIVISIONS) + локальная привязка командиров
#            (wgsh_points_gm_rotas.json) + буква роты на провинции в «Сетке».
# Glue: combat.finished_at - journal.finished_at ~= 10755s (+-3s), monotone 1:1.
# UI: local panel http://127.0.0.1:38212 + WS :38213, opened from ModsList.
import BigWorld
import calendar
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
_GM_ROTAS_FILE = 'wgsh_points_gm_rotas.json'  # роты ГК: буква -> командир, провинция -> буква
_OLD_GRID_FILE = 'wgsh_points_grid.json'       # legacy-файл «сетки» (миграция провинций v0.23.3)
_GM_ROTAS_STORE = {'commanders': {}, 'provinces': {}}
# Роты ГК (DIVISIONS из site bundle: A..T = Альфа..Танго)
_GM_DIVISION_NAMES = ['Альфа', 'Браво', 'Чарли', 'Дельта', 'Эхо', 'Фокстрот',
                      'Гольф', 'Хотел', 'Индиа', 'Джульетт', 'Кило', 'Лима',
                      'Майк', 'Новембер', 'Оскар', 'Папа', 'Квебек', 'Ромео',
                      'Сиерра', 'Танго']
_GM_LETTERS = [chr(ord('A') + i) for i in range(20)]
_GM_LESTA_BASE = 'https://lesta.ru/globalmap/game_api'
_GM_LESTA = {'battles': None, 'log': [], 'updated_at': None, 'status': None, 'cid': 0,
             'planned': [], 'log_battles': [], 'battles_loaded': False,
             'log_loaded': False, 'attempted': False, 'error': None}
_GM_JOURNAL = {'rounds': {}, 'updated_at': None}
_GM_JOURNAL_FILE = 'wgsh_points_gm_rounds.json'  # кэш раундов WGSH для командиров ГК

_WGCG = 'https://clientgw-ru.tanki.su'
_WGSH = 'https://strongholds.tanki.su'
_TIME_SHIFT = 10755
_TIME_TOL = 8

_BATTLES_LIMIT = [60]  # сколько последних боёв показывать (меняется из панели)
_STATE = {'battles_limit': 60}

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
    'gm': {'active': False, 'raw': {}, 'updated_at': None, 'rotas': [],
           'battles': [], 'planned_battles': [], 'grid_rows': [],
           'lineup_stats': [], 'commanders': {}, 'candidates': [],
           'grid': {}},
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


def _saveState():
    """wgsh_points_save.json: «мой состав» + лимит боёв журнала."""
    _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': _DATA.get('my_commander'),
                                      'battles_limit': _STATE['battles_limit']})


def _historyPath(name):
    histDir = os.path.join(os.getcwd(), _HISTORY_DIR)
    if not os.path.isdir(histDir):
        os.makedirs(histDir)
    return os.path.join(histDir, name)


def _makeSnapshot(sprintInfo):
    """Снапшот всех данных текущего спринта (для истории - всё, что есть).
    tframe='msk': времена raw_battles в МСК-фрейме (combat/журнал+сдвиг)."""
    return {'v': 1, 'tframe': 'msk', 'archived_at': int(time.time()),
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
        _rebuildHistory()
    except Exception:
        pass


def _tsDate(ts):
    """'DD.MM' по unix-времени (для подписей спринтов в истории).
    Границы спринтов - полуночи МСК: MSK-дата = UTC-поля (t + 3ч),
    не зависит от часового пояса машины."""
    try:
        lt = time.gmtime(int(ts) + 3 * 3600)
        return '%02d.%02d' % (lt.tm_mday, lt.tm_mon)
    except Exception:
        return '?'


def _rebuildHistory():
    """Сводка по снапшотам истории для вкладки «История»: спринты + строка на
    состав (объединение имён по всем спринтам), ячейки fame/бои/винрейт."""
    try:
        histDir = os.path.join(os.getcwd(), _HISTORY_DIR)
        byNumber = {}
        if os.path.isdir(histDir):
            for fn in os.listdir(histDir):
                if not (fn.startswith('sprint_') and fn.endswith('.json')):
                    continue
                isCurrent = fn.endswith('_current.json')
                numPart = fn[len('sprint_'):-len('.json')]
                if isCurrent:
                    numPart = numPart[:-len('_current')]
                try:
                    number = int(numPart)
                except Exception:
                    continue
                snap = _loadJSON(os.path.join(histDir, fn))
                if not isinstance(snap, dict) or not snap.get('lineups'):
                    continue
                prev = byNumber.get(number)
                # _current всегда свежее архивной копии того же номера
                if prev is None or (isCurrent and not prev.get('_current')):
                    byNumber[number] = {'_current': isCurrent,
                                        'sprint': snap.get('sprint') or {},
                                        'lineups': snap.get('lineups') or []}
        numbers = sorted(byNumber.keys())
        sprints = []
        for n in numbers:
            s = byNumber[n]['sprint']
            label = '#%s' % n
            if s.get('sprint_start_date') and s.get('sprint_end_date'):
                label += ' %s-%s' % (_tsDate(s['sprint_start_date']), _tsDate(s['sprint_end_date']))
            sprints.append({'number': n, 'label': label, 'name': s.get('name')})
        totals = {}
        for n in numbers:
            for e in byNumber[n]['lineups']:
                nm = e.get('name')
                if nm is not None:
                    totals[nm] = totals.get(nm, 0) + (e.get('fame') or 0)
        names = sorted(totals.keys(), key=lambda nm: -totals[nm])
        rows = []
        for nm in names:
            cells = []
            for n in numbers:
                cell = None
                for e in byNumber[n]['lineups']:
                    if e.get('name') == nm:
                        cell = {'fame': e.get('fame'), 'battles': e.get('battles'),
                                'wins': e.get('wins'), 'winrate': e.get('winrate')}
                        break
                cells.append(cell)
            rows.append({'name': nm, 'cells': cells})
        _DATA['history'] = {'sprints': sprints, 'rows': rows}
    except Exception:
        _log('history rebuild error: %s' % traceback.format_exc()[-300:])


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

    def loadGmProbes(self, done, light=False):
        """Зонды ГК: /global_map/wgapi/* и ростера; дамп в gm_probe/.
        light=True - лёгкий список (статистика/провинции/фронты/рейтинг)
        для минутного опроса из _gmLightPoll."""
        cid = 0
        try:
            accInfo = (self.results.get('wgsh_game_api_account_info') or {}).get('data') or {}
            cid = int((accInfo.get('clan') or {}).get('id') or 0)
        except Exception:
            cid = 0
        if not cid:
            cid = _GM_STATE.get('cid') or 0
        if not cid:
            cid = _IDENT.get('clanDBID') or 0
        if cid:
            _GM_STATE['cid'] = cid
        # 0.23.3: публичные бои/лог ГК lesta.ru тянем параллельно зондам
        # (не требуют авторизации и не ждут wgsh-цепочку). В light-опросах -
        # не чаще раза в 2 минуты, чтобы не долбить lesta.ru каждую минуту.
        try:
            if cid:
                lastLesta = int(_GM_LESTA.get('updated_at') or 0)
                if (not light) or (not _GM_LESTA.get('attempted')) or (int(time.time()) - lastLesta >= 120):
                    _gmFetchLesta(cid, light=light)
        except Exception:
            _log('gm lesta start error: %s' % traceback.format_exc()[-300:])
        probeDir = os.path.join(os.getcwd(), 'gm_probe')
        if not os.path.isdir(probeDir):
            os.makedirs(probeDir)
        if light:
            probes = [
                ('gm_stats_q', '/global_map/wgapi/clan_stats/?clan_id=%d' % cid),
                ('gm_provinces_q', '/global_map/wgapi/clan_provinces/?clan_id=%d' % cid),
                ('gm_fronts', '/global_map/wgapi/new_fronts/'),
                ('ratings_clans', '/ratings/clans/?clan_ids=%d' % cid),
            ]
        else:
            probes = [
            # подтверждённые пути (из client_request_lib/gateway.pyc)
            ('gm_stats_id', '/global_map/wgapi/clan_stats/%d' % cid),
            ('gm_stats_q', '/global_map/wgapi/clan_stats/?clan_id=%d' % cid),
            ('gm_provinces_id', '/global_map/wgapi/clan_provinces/%d' % cid),
            ('gm_provinces_q', '/global_map/wgapi/clan_provinces/?clan_id=%d' % cid),
            ('gm_fronts', '/global_map/wgapi/new_fronts/'),
            ('gm_favorites', '/cwh/gm/clans/favorite_attributes?clan_id=%d' % cid),
            # спекулятивные ГК-пути (аналоги известного WG GM API) - отказ = тоже инфа
            ('g_fronts', '/global_map/wgapi/fronts/'),
            ('g_seasons', '/global_map/wgapi/seasons/'),
            ('g_events', '/global_map/wgapi/events/'),
            ('g_schedule', '/global_map/wgapi/schedule/'),
            ('g_clans', '/global_map/wgapi/clans/%d' % cid),
            ('g_clan_fame', '/global_map/wgapi/clan_fame/?clan_id=%d' % cid),
            ('g_fame', '/global_map/wgapi/fame/?clan_id=%d' % cid),
            ('g_provinces_all', '/global_map/wgapi/provinces/'),
            ('g_battles', '/global_map/wgapi/battles/?clan_id=%d' % cid),
            ('g_maps', '/global_map/wgapi/maps/'),
            ('g_turn', '/global_map/wgapi/turn/'),
            ('g_config', '/global_map/wgapi/config/'),
            # сервис кланов: полный ростер + карточка + рейтинги
            ('roster_members', '/clans/%d/members/' % cid),
            ('clans_info', '/clans/info/?clan_ids=%d' % cid),
            ('ratings_clans', '/ratings/clans/?clan_ids=%d' % cid),
            # сервис укрепрайонов на шлюзе
            ('sh_info', '/strongholds/info/?clan_id=%d' % cid),
            ('sh_state', '/strongholds/state/?clan_id=%d' % cid),
            ('sh_statistics', '/strongholds/statistics/?clan_id=%d' % cid),
            # журнал WGSH целиком (типы боёв, ГК «специальный бой»),
            # по-игроковый журнал, испытания спринта, расписание боёв
            ('journal_full', '/game_api/clan_journal/'),
            ('journal_players', '/game_api/journal/players/'),
            ('challenges', '/game_api/challenges/'),
            ('schedule', '/game_api/schedule?schedule_period=week'),
            # никнеймы по account_id (параметры выведаны 400-ками: id / account_ids)
            ('acc_names', None),
            ('acc_info', None),
            # сетка/заявки ГК: пути собираются из уже полученных фронтов/провинций
            ('front_provinces', None),
            ('front_schedule', None),
            ('province_detail', None),
            ('province_bids', None),
        ]
        state = {'i': 0}
        collected = {}
        # тяжёлые зонды: дамп на диск нужен, в payload панели не летят
        heavy = ('journal_full', 'journal_players')

        def dump(name, path, res):
            body = res.get('body')
            if isinstance(body, str):
                # 0.23.2 (Б8): тело в дампе - читаемый текст, а не "b'...'"
                body = body.decode('utf-8', 'replace')
            envelope = {'name': name, 'url': path, 'status': res.get('status'),
                        'body': body}
            _saveJSON(os.path.join(probeDir, '%s.json' % name), envelope)
            data = res.get('data')
            if isinstance(data, dict):
                keys = list(data.keys())[:10]
                if data and name not in heavy:
                    collected[name] = data
            elif isinstance(data, list):
                keys = ['list len %d' % len(data)]
                if data and name not in heavy:
                    collected[name] = data
            else:
                keys = ['non-json']
            _log('gm probe %s: status=%s keys=%s' % (name, res.get('status'), keys))

        def nextOne():
            if state['i'] >= len(probes):
                try:
                    prevGm = _DATA.get('gm') or {}
                    stats = collected.get('gm_stats_q') or {}
                    provinces = collected.get('gm_provinces_q') or []
                    fronts = collected.get('gm_fronts') or []
                    roster = collected.get('roster_members') or []
                    if light and not roster:
                        # light-опрос не запрашивает ростер - сохраняем прежний
                        roster = prevGm.get('roster') or []
                    if not isinstance(provinces, list):
                        provinces = []
                    if not isinstance(fronts, list):
                        fronts = []
                    if not isinstance(roster, list):
                        roster = []
                    # ники ростеру: account_id == spa_id игрока из личного зачёта
                    spaNick = {}
                    for pl in self.players or []:
                        if pl.get('spa_id') and pl.get('nickname'):
                            spaNick[pl['spa_id']] = pl['nickname']
                    for m in roster:
                        if spaNick.get(m.get('account_id')):
                            m['nickname'] = spaNick[m['account_id']]
                    # ники из /accounts/names (id -> name): ростеру и игрокам
                    names = collected.get('acc_names')
                    if isinstance(names, list):
                        idName = {}
                        for nm in names:
                            if isinstance(nm, dict) and nm.get('id') is not None and nm.get('name'):
                                idName[nm['id']] = nm['name']
                        for m in roster:
                            if not m.get('nickname') and idName.get(m.get('account_id')):
                                m['nickname'] = idName[m['account_id']]
                        for pl in _DATA.get('players') or []:
                            if not pl.get('nickname') and pl.get('spa_id') and idName.get(pl['spa_id']):
                                pl['nickname'] = idName[pl['spa_id']]
                        if idName:
                            _log('acc_names: %d nicknames applied' % len(idName))

                    # ростер: ник знаем для совпавших account_id==spa_id,
                    # остальных добавляем в таблицу игроков ('аккаунт N')
                    accKnown = set()
                    for pl in _DATA.get('players') or []:
                        if pl.get('spa_id'):
                            accKnown.add(pl['spa_id'])
                    for m in roster:
                        acc = m.get('account_id')
                        if acc and acc in accKnown:
                            continue
                        accKnown.add(acc)
                        _DATA.setdefault('players', []).append(
                            {'nickname': m.get('nickname'), 'spa_id': acc, 'fame': None,
                             'place': None, 'crystal': None})
                    _DATA['players'].sort(key=lambda x: -(x['fame'] or 0))
                    if light:
                        # лёгкий опрос: тянет за собой прежние тяжёлые ответы,
                        # чтобы «Игроки»/ростер не пустели между полными сборами
                        prevRaw = prevGm.get('raw') or {}
                        for k in ('roster_members', 'clans_info', 'acc_names',
                                  'acc_info', 'gm_favorites'):
                            if not collected.get(k) and prevRaw.get(k) is not None:
                                collected[k] = prevRaw[k]
                    _gmDiffProvinces(provinces)
                    _DATA['gm'] = {
                        'active': bool(stats or provinces or fronts),
                        'raw': collected, 'stats': stats,
                        'provinces': provinces, 'fronts': fronts,
                        'roster': roster, 'updated_at': int(time.time()),
                        'events': prevGm.get('events') or [],
                        'battles': prevGm.get('battles') or [],
                        'planned_battles': prevGm.get('planned_battles') or [],
                        'lineup_stats': prevGm.get('lineup_stats') or [],
                        'battles_total': prevGm.get('battles_total'),
                        'battles_note': prevGm.get('battles_note'),
                        'rotas': prevGm.get('rotas') or [],
                        'grid_rows': prevGm.get('grid_rows') or [],
                        'commanders': prevGm.get('commanders') or {},
                        'candidates': prevGm.get('candidates') or [],
                        'grid': dict(_GM_ROTAS_STORE.get('provinces') or {})}
                    # 0.23.3: пересобираем бои/роты/сетку из lesta+журнала
                    _gmRebuildBattles()
                    # пересохраняем кэш с полным списком игроков - иначе при
                    # следующем входе кэш без ростера, и список «прыгает».
                    # 0.23.1: минутный light-опрос кэш не перезаписывает и
                    # историю не пересобирает - только полный «Обновить»
                    if not light:
                        _saveJSON(_gamePath(_CACHE_FILE), {'v': 3, 'generated_at': _DATA.get('generated_at'),
                                                           'data': _DATA,
                                                           'sprints': {str(k): v for k, v in _SPRINT_DATA.items()}})
                        _snapshotCurrentSprint(_CURRENT_SPRINT.get('number'))
                    if collected:
                        _log('gm data collected: %s (provinces %s, roster %s, players %s)'
                             % (sorted(collected.keys()), len(provinces), len(roster), len(_DATA['players'])))
                except Exception:
                    _log('gm collect error: %s' % traceback.format_exc()[-300:])
                done(None)
                return
            name, path = probes[state['i']]
            if path is None and name == 'acc_names':
                ids = [str(m.get('account_id')) for m in (collected.get('roster_members') or [])
                       if m.get('account_id')]
                path = '/accounts/names/?id=%s' % ','.join(ids)
            elif path is None and name == 'acc_info':
                ids = [str(m.get('account_id')) for m in (collected.get('roster_members') or [])
                       if m.get('account_id')]
                path = '/accounts/info/?account_ids=%s' % ','.join(ids)
            elif path is None and name in ('front_provinces', 'front_schedule',
                                           'province_detail', 'province_bids'):
                front = None
                for f in collected.get('gm_fronts') or []:
                    if isinstance(f, dict) and f.get('front_name'):
                        front = f['front_name']
                        break
                if front is None:
                    for p in collected.get('gm_provinces_q') or []:
                        if isinstance(p, dict) and p.get('front_name'):
                            front = p['front_name']
                            break
                pid = None
                for p in collected.get('gm_provinces_q') or []:
                    if isinstance(p, dict) and p.get('province_id'):
                        pid = p['province_id']
                        break
                if front and name == 'front_provinces':
                    path = '/global_map/wgapi/fronts/%s/provinces/' % front
                elif front and name == 'front_schedule':
                    path = '/global_map/wgapi/fronts/%s/schedule/' % front
                elif front and pid and name == 'province_detail':
                    path = '/global_map/wgapi/fronts/%s/provinces/%s/' % (front, pid)
                elif front and pid and name == 'province_bids':
                    path = '/global_map/wgapi/fronts/%s/provinces/%s/bids/' % (front, pid)
                else:
                    path = ''
            if not path:
                # не удалось собрать путь (нет фронтов/провинций) - пропускаем
                state['i'] += 1
                BigWorld.callback(0.1, nextOne)
                return

            def after(res):
                try:
                    dump(name, path, res)
                except Exception:
                    _log('gm probe %s dump error: %s' % (name, traceback.format_exc()[-300:]))
                state['i'] += 1
                BigWorld.callback(0.2, nextOne)

            try:
                if path.startswith('/game_api'):
                    # game_api живёт на strongholds.tanki.su (сайт WGSH), не на шлюзе
                    self._wgshGet(path, after)
                else:
                    self._wgcgGet(path, after)
            except Exception:
                _log('gm probe %s fetch error: %s' % (name, traceback.format_exc()[-300:]))
                state['i'] += 1
                BigWorld.callback(0.2, nextOne)

        nextOne()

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


# ============================ gm journal / provinces =========================

_GM_STATE = {'cid': 0}
_GM_POLL = {'last': 0.0}
_GM_PREV = {'provinces': None}
_UI_STATE = {'mode': 'sprints', 'gm_tab': 'overview'}  # 0.23.2: отчёт SWF о режиме


def _gmNormProvince(pid):
    """Нормализация id провинции: lesta alias ('baganalakh') ==
    WGSH 'province_baganalakh' -> один ключ для привязки роты."""
    if pid is None:
        return ''
    try:
        s = unicode(pid).strip().lower()
    except Exception:
        s = str(pid).strip().lower()
    if s.startswith('province_'):
        s = s[9:]
    return s


def _gmLetterName(letter):
    try:
        idx = _GM_LETTERS.index(str(letter).strip().upper())
        return _GM_DIVISION_NAMES[idx]
    except Exception:
        return ''


def _gmCleanLetter(letter):
    try:
        s = str(letter or '').strip().upper()
    except Exception:
        s = ''
    return s if s in _GM_LETTERS else ''


def _gmParseUtcString(s):
    """'YYYY-MM-DD HH:MM:SS[.ffffff]' (UTC lesta) -> unix UTC."""
    if not s:
        return None
    try:
        return int(calendar.timegm(time.strptime(str(s)[:19], '%Y-%m-%d %H:%M:%S')))
    except Exception:
        return None


def _gmToMskFrame(utcEpoch):
    """UTC-эпоха -> «МСК-стена в epoch» (как combat_log/tzone=3 и UI
    fmtTimeMsk): +3ч. None остаётся None."""
    if utcEpoch is None:
        return None
    try:
        return int(utcEpoch) + 10800
    except Exception:
        return None


def _gmFrontLabel(frontId):
    if not frontId:
        return ''
    try:
        for f in (_DATA.get('gm') or {}).get('fronts') or []:
            if isinstance(f, dict) and f.get('front_name') == frontId:
                return f.get('front_name_localized') or str(frontId)
    except Exception:
        pass
    return str(frontId)


def _gmNormalizeLestaBattle(b, stage):
    """Бой из публичного lesta /clan/{id}/battles (текущий или план)."""
    if not isinstance(b, dict):
        return None
    pid = _gmNormProvince(b.get('province_id'))
    if not pid:
        return None
    t = _gmParseUtcString(b.get('battle_time'))
    enemy = b.get('enemy')
    if not isinstance(enemy, dict):
        enemy = {}
    ptype = str(b.get('province_type') or '')
    atype = str(b.get('attack_type') or '')
    isAtt = bool(b.get('is_attacker'))
    parts = []
    if ptype == 'landing':
        parts.append('высадка')
    elif ptype:
        parts.append(ptype)
    parts.append('атака' if isAtt else 'защита')
    if atype == 'TOURNAMENT':
        parts.append('турнир')
    elif atype == 'AUCTION':
        parts.append('аукцион')
    elif atype:
        parts.append(atype.lower())
    return {
        'province_id': pid,
        'province': b.get('province_name') or pid,
        'map': b.get('arena_name') or '',
        'front': b.get('front_id') or '',
        'front_label': _gmFrontLabel(b.get('front_id')),
        'prime': '',
        'stage': stage,
        'time': _gmToMskFrame(t),
        'time_utc': t,
        'battle_time': b.get('battle_time'),
        'province_type': ptype,
        'attack_type': atype,
        'is_attacker': isAtt,
        'enemy': enemy.get('tag') or enemy.get('name') or '',
        'enemy_id': str(enemy.get('id') or ''),
        'enemy_name': enemy.get('name') or '',
        'owner_id': b.get('province_owner_id'),
        'winner_id': b.get('winner_id'),
        'round_number': b.get('round_number'),
        'attack_type_label': ' · '.join(parts),
        'source': 'lesta_battles',
    }


def _gmNormalizeLogEntry(e, cid):
    """Событие боя из lesta /clan/{id}/log?category=battles."""
    if not isinstance(e, dict):
        return None
    etype = str(e.get('type') or '')
    if 'BATTLE' not in etype or etype.startswith('LANDING_') or 'BET_' in etype:
        return None
    tp = e.get('target_province')
    if not isinstance(tp, dict):
        tp = {}
    alias = _gmNormProvince(tp.get('alias') or tp.get('id') or e.get('province_id'))
    pname = tp.get('name') or alias or '?'
    t = _gmParseUtcString(e.get('created_at'))
    enemy = e.get('enemy_clan')
    if not isinstance(enemy, dict):
        enemy = {}
    winner = e.get('winner_id')
    result = ''
    try:
        if winner is not None and cid:
            result = 'win' if int(winner) == int(cid) else 'loss'
    except Exception:
        result = ''
    if not result:
        if etype.endswith('_WON'):
            result = 'win'
        elif etype.endswith('_LOST'):
            result = 'loss'
        else:
            result = 'draw'
    return {
        'id': e.get('id'),
        'province_id': alias,
        'province': pname,
        'map': '',
        'front': '',
        'front_label': '',
        'prime': '',
        'time': _gmToMskFrame(t),
        'time_utc': t,
        'enemy': enemy.get('tag') or enemy.get('name') or '?',
        'enemy_id': str(enemy.get('id') or ''),
        'enemy_name': enemy.get('name') or '',
        'result': result,
        'ir': None,
        'fame': None,
        'duration': None,
        'commander': '',
        'battle_commander': '',
        'nick': '',
        'finish_reason': e.get('finish_reason'),
        'is_technical': e.get('is_technical'),
        'battle_type': etype.replace('TOURNAMENT_BATTLE_', '').lower(),
        'source': 'lesta_log',
    }


def _gmExtractJournalRounds(journal):
    """WGSH clan_journal/battles: FORT_BATTLE_SERIES -> раунды ГК с
    командиром/картой/результатом. Возвращает {id: row}."""
    out = {}
    if not isinstance(journal, dict):
        return out
    for key, series in journal.items():
        if not isinstance(series, dict) or series.get('type') != 'FORT_BATTLE_SERIES':
            continue
        enemy = series.get('enemy_clan')
        if not isinstance(enemy, dict):
            enemy = {}
        for rnd in series.get('rounds') or []:
            if not isinstance(rnd, dict):
                continue
            rid = rnd.get('id')
            if rid is None:
                rid = '%s_%s' % (series.get('series_id') or series.get('id'), rnd.get('round'))
            ft = rnd.get('finished_at') or series.get('finished_at')
            try:
                ft = int(ft) if ft is not None else None
            except Exception:
                ft = None
            cmd = rnd.get('commander')
            cmdName = ''
            if isinstance(cmd, dict):
                cmdName = cmd.get('name') or ''
            elif isinstance(cmd, basestring):
                cmdName = cmd
            if not cmdName:
                for rv in (rnd.get('reserves') or series.get('reserves') or []):
                    if isinstance(rv, dict) and isinstance(rv.get('account'), dict):
                        if rv['account'].get('name'):
                            cmdName = rv['account']['name']
                            break
            arena = rnd.get('arena')
            amap = arena.get('name') if isinstance(arena, dict) else ''
            res = rnd.get('result') or series.get('result')
            resS = str(res or '').lower()
            result = 'win' if resS in ('victory', 'win') else ('loss' if resS in ('defeat', 'loss') else ('draw' if resS else ''))
            eid = enemy.get('id')
            if eid is None and isinstance(rnd.get('enemy_clan'), dict):
                eid = rnd['enemy_clan'].get('id')
            out[str(rid)] = {
                'id': rid,
                'series_id': series.get('series_id') or series.get('id'),
                'round': rnd.get('round'),
                'time': _gmToMskFrame(ft),
                'time_utc': ft,
                'commander': cmdName or '',
                'battle_commander': cmdName or '',
                'result': result,
                'enemy': enemy.get('tag') or enemy.get('name') or '?',
                'enemy_id': str(eid or ''),
                'map': amap or '',
                'duration': rnd.get('duration'),
                'frags': rnd.get('frags'),
                'ir': rnd.get('industrial_resource'),
                'front': series.get('direction') or '',
                'province_id': '',
                'province': '',
                'fame': None,
                'source': 'wgsh_round',
            }
    return out


def _gmSaveJournalRounds():
    try:
        _saveJSON(_gamePath(_GM_JOURNAL_FILE), {
            'updated_at': _GM_JOURNAL.get('updated_at'),
            'rounds': dict(_GM_JOURNAL.get('rounds') or {}),
        })
    except Exception:
        _log('gm save rounds error: %s' % traceback.format_exc()[-200:])


def _gmLoadJournalRounds():
    """Загрузка кэша раундов WGSH (командиры/карты/время) с диска."""
    _GM_JOURNAL['rounds'] = {}
    _GM_JOURNAL['updated_at'] = None
    data = _loadJSON(_gamePath(_GM_JOURNAL_FILE))
    if not isinstance(data, dict):
        return
    rounds = data.get('rounds')
    if not isinstance(rounds, dict):
        return
    clean = {}
    for k, r in rounds.items():
        if not isinstance(r, dict):
            continue
        rid = r.get('id')
        if rid is None:
            rid = k
        if rid is None:
            continue
        clean[str(rid)] = r
    if len(clean) > 400:
        items = sorted(clean.values(), key=lambda r: -(r.get('time') or 0))[:400]
        clean = {}
        for r in items:
            clean[str(r.get('id'))] = r
    _GM_JOURNAL['rounds'] = clean
    _GM_JOURNAL['updated_at'] = data.get('updated_at')
    if clean:
        _log('gm wgsh rounds loaded from cache: %d' % len(clean))


def _gmCollectJournalRounds(journal):
    """Вызывается после journalPages: копим раунды ГК из WGSH-журнала."""
    try:
        rounds = _gmExtractJournalRounds(journal)
        if rounds:
            store = _GM_JOURNAL.setdefault('rounds', {})
            store.update(rounds)
            _GM_JOURNAL['updated_at'] = int(time.time())
            # sane-лимит: 400 последних раундов
            if len(store) > 400:
                items = sorted(store.values(), key=lambda r: -(r.get('time') or 0))[:400]
                store.clear()
                for r in items:
                    store[str(r.get('id'))] = r
            _gmSaveJournalRounds()
            _log('gm wgsh rounds collected: +%d (total %d)' % (len(rounds), len(store)))
    except Exception:
        _log('gm journal rounds error: %s' % traceback.format_exc()[-300:])


def _gmMergeRounds(logBattles, rounds):
    """Склейка завершённых боёв lesta /log с раундами WGSH по времени и
    клану-сопернику; непарные раунды добавляем как отдельные бои."""
    roundsList = sorted((rounds or {}).values(), key=lambda r: -(r.get('time_utc') or 0))
    used = set()
    out = []
    for b in logBattles or []:
        if not isinstance(b, dict):
            continue
        rb = dict(b)
        bt = rb.get('time_utc')
        eid = rb.get('enemy_id') or ''
        best = None
        if bt is not None:
            for r in roundsList:
                if not isinstance(r, dict):
                    continue
                rid = r.get('id')
                if rid in used:
                    continue
                rt = r.get('time_utc')
                if rt is None:
                    continue
                diff = abs(int(rt) - int(bt))
                if diff > 900:
                    continue
                reid = r.get('enemy_id') or ''
                if eid and reid and eid != reid:
                    continue
                score = diff - (1000 if (eid and reid and eid == reid) else 0)
                if best is None or score < best[0]:
                    best = (score, r)
        if best is not None:
            r = best[1]
            used.add(r.get('id'))
            rb['battle_commander'] = r.get('battle_commander') or r.get('commander') or ''
            if not rb.get('map'):
                rb['map'] = r.get('map') or ''
            if rb.get('duration') is None:
                rb['duration'] = r.get('duration')
            if rb.get('frags') is None:
                rb['frags'] = r.get('frags')
            if rb.get('ir') is None:
                rb['ir'] = r.get('ir')
            if not rb.get('front') and r.get('front'):
                rb['front'] = r.get('front')
            if (not rb.get('result')) and r.get('result'):
                rb['result'] = r.get('result')
            rb['source'] = 'lesta_log+wgsh'
        out.append(rb)
    for r in roundsList:
        if not isinstance(r, dict) or r.get('id') in used:
            continue
        row = dict(r)
        row['commander'] = r.get('battle_commander') or r.get('commander') or ''
        row['battle_commander'] = row['commander']
        out.append(row)
    return out


def _gmEnrichBattleRow(b, commanders, provStore, completed=False, cmdLetter=None):
    if not isinstance(b, dict):
        return
    pid = b.get('province_id') or ''
    key = _gmNormProvince(pid)
    if key:
        b['province_id'] = key
    letter = provStore.get(key, '')
    if not letter and pid:
        letter = provStore.get(_gmNormProvince(pid), '')
    letter = _gmCleanLetter(letter)
    if not letter and completed and cmdLetter:
        # буква не задана провинции - определяем роту по привязанному
        # командиру (фактический командир боя из WGSH-журнала)
        actual = b.get('battle_commander') or ''
        if not actual and b.get('source') == 'wgsh_round':
            actual = b.get('commander') or ''
        if actual:
            try:
                actualKey = unicode(actual).strip().lower()
            except Exception:
                actualKey = str(actual).strip().lower()
            letter = _gmCleanLetter(cmdLetter.get(actualKey, ''))
    bound = commanders.get(letter, '') if letter else ''
    b['rota'] = letter
    b['rota_name'] = _gmLetterName(letter)
    b['rota_commander'] = bound
    if b.get('front') and str(b.get('front')).startswith('cs_'):
        b['front_label'] = _gmFrontLabel(b.get('front'))
    elif b.get('front') and len(str(b.get('front'))) > 1:
        b['front_label'] = _gmFrontLabel(b.get('front'))
    elif b.get('front'):
        b['front_label'] = 'направление ' + str(b.get('front'))
    else:
        b.setdefault('front_label', '')
    if completed:
        actual = b.get('battle_commander') or ''
        if not actual and b.get('source') == 'wgsh_round':
            actual = b.get('commander') or ''
        if not actual and b.get('source') not in ('lesta_log', 'lesta_log+wgsh', 'lesta_battles'):
            actual = b.get('commander') or ''
        b['battle_commander'] = actual
        b['commander'] = bound or actual or ''
        b['nick'] = actual or bound or ''
    else:
        b['commander'] = bound or ''
        b['nick'] = ''
    if b.get('time') is None and b.get('time_utc') is not None:
        b['time'] = _gmToMskFrame(b.get('time_utc'))


def _gmBuildGridRows(provinces, planned, commanders, provStore):
    rows = []
    byKey = {}
    for p in provinces or []:
        if not isinstance(p, dict):
            continue
        pid = p.get('province_id') or ''
        key = _gmNormProvince(pid)
        if not key:
            continue
        row = {
            'key': key, 'province_id': pid, 'alias': key,
            'name': p.get('province_id_localized') or pid,
            'map': p.get('game_map') or '',
            'front': p.get('front_name') or '',
            'front_label': p.get('front_name_localized') or p.get('front_name') or '',
            'prime_time': p.get('prime_time') or '',
            'turns_owned': p.get('turns_owned'),
            'planned_time': None, 'enemy': '', 'stage': '',
        }
        rows.append(row)
        byKey[key] = row
    for b in planned or []:
        if not isinstance(b, dict):
            continue
        key = _gmNormProvince(b.get('province_id'))
        if not key:
            continue
        row = byKey.get(key)
        if row is None:
            row = {
                'key': key, 'province_id': key, 'alias': key,
                'name': b.get('province') or key,
                'map': b.get('map') or '',
                'front': b.get('front') or '',
                'front_label': b.get('front_label') or b.get('front') or '',
                'prime_time': '',
                'turns_owned': None,
                'planned_time': None, 'enemy': '', 'stage': '',
            }
            rows.append(row)
            byKey[key] = row
        t = b.get('time')
        cur = row.get('planned_time')
        if cur is None or (t is not None and t < cur):
            row['planned_time'] = t
            row['enemy'] = b.get('enemy') or ''
            row['stage'] = b.get('stage') or ''
    for row in rows:
        letter = _gmCleanLetter(provStore.get(row.get('key'), ''))
        row['rota'] = letter
        row['rota_name'] = _gmLetterName(letter)
        row['rota_commander'] = commanders.get(letter, '') if letter else ''
    return rows


def _gmCollectCandidates(gm, commanders, rounds):
    seen = {}

    def add(nick):
        if nick is None or not isinstance(nick, basestring):
            return
        try:
            s = unicode(nick).strip()
        except Exception:
            return
        if s and len(s) <= 64:
            seen[s] = True

    nickByAcc = {}
    for pl in _DATA.get('players') or []:
        if isinstance(pl, dict) and pl.get('spa_id') and pl.get('nickname'):
            nickByAcc[pl['spa_id']] = pl['nickname']
    for m in gm.get('roster') or []:
        if isinstance(m, dict):
            add(m.get('nickname') or nickByAcc.get(m.get('account_id')))
    for pl in _DATA.get('players') or []:
        if isinstance(pl, dict):
            add(pl.get('nickname'))
    for nick in (commanders or {}).values():
        add(nick)
    for r in (rounds or {}).values():
        if isinstance(r, dict):
            add(r.get('battle_commander') or r.get('commander'))
    return sorted(seen.keys(), key=lambda x: x.lower())


def _gmRebuildBattles():
    """Пересобрать бои/роты/сетку из lesta-стора, раундов WGSH и локальных
    привязок (буква -> командир, провинция -> буква)."""
    try:
        gm = _DATA.setdefault('gm', {})
        commanders = {}
        for k, v in (_GM_ROTAS_STORE.get('commanders') or {}).items():
            letter = _gmCleanLetter(k)
            if letter and v:
                commanders[letter] = v
        provStore = {}
        for k, v in (_GM_ROTAS_STORE.get('provinces') or {}).items():
            key = _gmNormProvince(k)
            letter = _gmCleanLetter(v)
            if key and letter:
                provStore[key] = letter
        rounds = _GM_JOURNAL.get('rounds') or {}
        cmdLetter = {}
        for lt, nm in commanders.items():
            if not nm:
                continue
            try:
                cmdLetter[unicode(nm).strip().lower()] = lt
            except Exception:
                cmdLetter[str(nm).strip().lower()] = lt

        # --- запланированные/текущие бои ---
        if _GM_LESTA.get('battles_loaded'):
            planned = [dict(x) for x in (_GM_LESTA.get('planned') or [])]
        else:
            planned = [dict(x) for x in (gm.get('planned_battles') or []) if isinstance(x, dict)]
        for b in planned:
            _gmEnrichBattleRow(b, commanders, provStore, completed=False)
        planned.sort(key=lambda b: (b.get('time') is None, b.get('time') or 0))

        # --- завершённые бои ---
        if _GM_LESTA.get('log_loaded'):
            completed = _gmMergeRounds(list(_GM_LESTA.get('log_battles') or []), rounds)
        elif rounds:
            base = []
            for x in gm.get('battles') or []:
                if isinstance(x, dict) and not str(x.get('source') or '').startswith('wgsh_round'):
                    base.append(dict(x))
            completed = _gmMergeRounds(base, rounds)
        else:
            completed = [dict(x) for x in (gm.get('battles') or []) if isinstance(x, dict)]
        for b in completed:
            _gmEnrichBattleRow(b, commanders, provStore, completed=True, cmdLetter=cmdLetter)
        completed.sort(key=lambda b: -(b.get('time') or 0))
        totalCompleted = len(completed)

        # --- провинции: добавляем букву/командира для UI ---
        provinces = gm.get('provinces') or []
        for p in provinces:
            if not isinstance(p, dict):
                continue
            key = _gmNormProvince(p.get('province_id'))
            letter = _gmCleanLetter(provStore.get(key, ''))
            p['rota'] = letter
            p['rota_name'] = _gmLetterName(letter)
            p['rota_commander'] = commanders.get(letter, '') if letter else ''

        gridRows = _gmBuildGridRows(provinces, planned, commanders, provStore)

        # --- статистика рот ---
        rotaStats = {}
        perLineup = {}
        for b in completed:
            res = b.get('result')
            letter = b.get('rota') or ''
            if letter:
                st = rotaStats.setdefault(letter, {'battles': 0, 'wins': 0, 'losses': 0})
                st['battles'] += 1
                if res == 'win':
                    st['wins'] += 1
                elif res == 'loss':
                    st['losses'] += 1
                gkey = 'rota:' + letter
                cmdName = b.get('rota_commander') or b.get('battle_commander') or ''
            else:
                cmdName = b.get('battle_commander') or b.get('commander') or ''
                if not cmdName:
                    continue
                gkey = 'cmd:' + cmdName
            gname = (letter + ' · ' + cmdName) if (letter and cmdName) else (letter or cmdName)
            g = perLineup.setdefault(gkey, {'name': gname, 'battles': 0, 'wins': 0, 'losses': 0})
            g['name'] = gname
            g['battles'] += 1
            if res == 'win':
                g['wins'] += 1
            elif res == 'loss':
                g['losses'] += 1
        lineupStats = sorted(perLineup.values(), key=lambda g: -g['battles'])
        for g in lineupStats:
            g['winrate'] = ('%.1f' % (100.0 * g['wins'] / g['battles'])) if g['battles'] else '-'

        provByRota = {}
        for gr in gridRows:
            letter = gr.get('rota') or ''
            if letter:
                provByRota.setdefault(letter, []).append(gr.get('name') or gr.get('province_id'))
        rotas = []
        for idx, letter in enumerate(_GM_LETTERS):
            st = rotaStats.get(letter) or {'battles': 0, 'wins': 0, 'losses': 0}
            cnt = st['battles']
            rotas.append({
                'letter': letter,
                'name': _GM_DIVISION_NAMES[idx],
                'commander': commanders.get(letter, ''),
                'battles': cnt,
                'wins': st['wins'],
                'losses': st['losses'],
                'winrate': ('%.1f' % (100.0 * st['wins'] / cnt)) if cnt else '-',
                'provinces': provByRota.get(letter) or [],
            })

        gm['planned_battles'] = planned
        gm['battles'] = completed[:300]
        gm['battles_total'] = totalCompleted
        gm['lineup_stats'] = lineupStats
        gm['rotas'] = rotas
        gm['grid_rows'] = gridRows
        gm['commanders'] = dict(commanders)
        gm['grid'] = dict(provStore)
        gm['candidates'] = _gmCollectCandidates(gm, commanders, rounds)

        if _GM_LESTA.get('attempted'):
            err = _GM_LESTA.get('error')
            if err:
                gm['battles_note'] = 'Бои ГК: ' + err
            elif not planned and not completed:
                gm['battles_note'] = 'Бои ГК не найдены (lesta.ru вернул пустые списки).'
            else:
                gm['battles_note'] = None
        else:
            gm.setdefault('battles_note', None)
        _log('gm rebuild: planned=%d completed=%d (log=%d rounds=%d) rotas=%d grid=%d'
             % (len(planned), totalCompleted, len(_GM_LESTA.get('log_battles') or []),
                len(rounds), len(rotas), len(gridRows)))
    except Exception:
        _log('gm rebuild error: %s' % traceback.format_exc()[-400:])


def _gmLoadRotas():
    """Загрузка локальных привязок ГК (wgsh_points_gm_rotas.json)."""
    _GM_ROTAS_STORE['commanders'] = {}
    _GM_ROTAS_STORE['provinces'] = {}
    data = _loadJSON(_gamePath(_GM_ROTAS_FILE))
    if isinstance(data, dict):
        cmds = data.get('commanders')
        if isinstance(cmds, dict):
            for k, v in cmds.items():
                letter = _gmCleanLetter(k)
                if letter and isinstance(v, basestring) and v.strip():
                    _GM_ROTAS_STORE['commanders'][letter] = v.strip()
        provs = data.get('provinces')
        if isinstance(provs, dict):
            for k, v in provs.items():
                key = _gmNormProvince(k)
                letter = _gmCleanLetter(v)
                if key and letter:
                    _GM_ROTAS_STORE['provinces'][key] = letter
    # миграция старой «сетки» (0.22.x): если вдруг там уже буквы A-T
    if not _GM_ROTAS_STORE['commanders'] and not _GM_ROTAS_STORE['provinces']:
        old = _loadJSON(_gamePath(_OLD_GRID_FILE))
        if isinstance(old, dict):
            migrated = {}
            for k, v in old.items():
                key = _gmNormProvince(k)
                letter = _gmCleanLetter(v)
                if key and letter:
                    migrated[key] = letter
            if migrated:
                _GM_ROTAS_STORE['provinces'] = migrated
                _gmSaveRotas()
                _log('gm rotas migrated from legacy grid: %d provinces' % len(migrated))


def _gmSaveRotas():
    _saveJSON(_gamePath(_GM_ROTAS_FILE), {
        'commanders': dict(_GM_ROTAS_STORE.get('commanders') or {}),
        'provinces': dict(_GM_ROTAS_STORE.get('provinces') or {}),
    })


def _gmFetchLesta(cid=0, light=False):
    """Публичные бои/лог ГК с lesta.ru (без авторизации)."""
    try:
        cid = int(cid or _GM_STATE.get('cid') or _GM_LESTA.get('cid') or 0)
    except Exception:
        cid = 0
    if not cid:
        return
    _GM_LESTA['attempted'] = True
    _GM_LESTA['cid'] = cid
    state = {'status': {}, 'errors': []}
    headers = {
        'Referer': 'https://lesta.ru/globalmap/',
        'Origin': 'https://lesta.ru',
        'Accept-Language': 'ru-RU,ru;q=0.9',
    }

    def commitLog(acc):
        seen = {}
        out = []
        for r in acc:
            k = r.get('id')
            if k is None:
                k = '%s|%s|%s' % (r.get('time'), r.get('province_id'), r.get('enemy_id'))
            if k in seen:
                continue
            seen[k] = 1
            out.append(r)
        if light:
            # light тянет только первую страницу лога: сохраняем более старые
            # записи прошлого полного сбора, чтобы история не укорачивалась
            for r in (_GM_LESTA.get('log_battles') or []):
                if not isinstance(r, dict):
                    continue
                k = r.get('id')
                if k is None:
                    k = '%s|%s|%s' % (r.get('time'), r.get('province_id'), r.get('enemy_id'))
                if k in seen:
                    continue
                seen[k] = 1
                out.append(r)
        out.sort(key=lambda x: -(x.get('time') or 0))
        _GM_LESTA['log_battles'] = out[:500]
        _GM_LESTA['log_loaded'] = True

    def finish():
        _GM_LESTA['status'] = dict(state['status'])
        _GM_LESTA['updated_at'] = int(time.time())
        if state['errors']:
            _GM_LESTA['error'] = 'ошибка lesta.ru: ' + ', '.join(state['errors'])
        else:
            _GM_LESTA['error'] = None
        _gmRebuildBattles()
        _gmPushGm()
        if not light and _DATA.get('status') != 'loading':
            try:
                _saveJSON(_gamePath(_CACHE_FILE), {'v': 3, 'generated_at': _DATA.get('generated_at'),
                                                   'data': _DATA,
                                                   'sprints': {str(k): v for k, v in _SPRINT_DATA.items()}})
            except Exception:
                pass
        _log('gm lesta done: status=%s planned=%d log=%d err=%s'
             % (_GM_LESTA.get('status'), len(_GM_LESTA.get('planned') or []),
                len(_GM_LESTA.get('log_battles') or []), _GM_LESTA.get('error')))

    def fetchLog(page, acc):
        url = '%s/clan/%d/log?category=battles&page_size=100&page_number=%d' % (_GM_LESTA_BASE, cid, page)

        def after(res):
            st = res.get('status')
            data = res.get('data')
            ok = (st == 200 and isinstance(data, dict))
            if page == 1:
                state['status']['log'] = st
            if ok:
                entries = data.get('data') or []
                meta = data.get('meta') or {}
                for e in entries:
                    row = _gmNormalizeLogEntry(e, cid)
                    if row is not None:
                        acc.append(row)
                total = 0
                ps = 100
                try:
                    total = int(meta.get('total_count') or 0)
                    ps = int(meta.get('page_size') or 100)
                except Exception:
                    pass
                if page == 1 and total > ps and not light:
                    fetchLog(2, acc)
                    return
                commitLog(acc)
            else:
                state['errors'].append('log HTTP %s' % st)
                if page > 1 and acc:
                    commitLog(acc)
            finish()

        _fetch(url, headers=headers, timeout=20.0, callback=after)

    def fetchBattles():
        url = '%s/clan/%d/battles' % (_GM_LESTA_BASE, cid)

        def after(res):
            st = res.get('status')
            data = res.get('data')
            state['status']['battles'] = st
            if st == 200 and isinstance(data, dict):
                seen = {}
                planned = []
                for src, stage in ((data.get('battles') or [], 'today'),
                                   (data.get('planned_battles') or [], 'planned')):
                    for b in src:
                        row = _gmNormalizeLestaBattle(b, stage)
                        if not row:
                            continue
                        key = '%s|%s' % (row.get('province_id'), row.get('time'))
                        if key in seen:
                            continue
                        seen[key] = 1
                        planned.append(row)
                _GM_LESTA['planned'] = planned
                _GM_LESTA['battles_loaded'] = True
            else:
                state['errors'].append('battles HTTP %s' % st)
            fetchLog(1, [])

        _fetch(url, headers=headers, timeout=20.0, callback=after)

    try:
        fetchBattles()
    except Exception:
        _GM_LESTA['error'] = 'ошибка запроса lesta.ru: %s' % traceback.format_exc()[-200:]
        finish()


def _gmDiffProvinces(provinces):
    """Дифф текущих провинций с прошлым опросом -> лента изменений в
    _DATA['gm']['events'] (захваты/потери/изменение ходов удержания)."""
    prev = _GM_PREV['provinces']
    _GM_PREV['provinces'] = provinces
    if prev is None or not isinstance(provinces, list):
        return
    prevById = {}
    for p in prev:
        if isinstance(p, dict) and p.get('province_id'):
            prevById[p['province_id']] = p
    curById = {}
    for p in provinces:
        if isinstance(p, dict) and p.get('province_id'):
            curById[p['province_id']] = p
    ev = []
    for pid, p in curById.items():
        pname = p.get('province_id_localized') or pid
        if pid not in prevById:
            ev.append('Захвачена провинция %s (%s)' % (pname, p.get('front_name_localized') or '-'))
        else:
            po = prevById[pid]
            if po.get('turns_owned') != p.get('turns_owned'):
                ev.append('%s: ходов удержания %s -> %s' % (pname, po.get('turns_owned'), p.get('turns_owned')))
    for pid, p in prevById.items():
        if pid not in curById:
            ev.append('Потеряна провинция %s' % (p.get('province_id_localized') or pid))
    if ev:
        lst = _DATA.setdefault('gm', {}).setdefault('events', [])
        now = int(time.time())
        for t in ev:
            lst.insert(0, {'ts': now, 'text': t})
        del lst[30:]
        _log('gm provinces diff: %s' % '; '.join(ev))


def _gmPushGm(*args):
    """Пуш данных панели после лёгкого опроса ГК. Как и _pushAll, не трогает
    панель, если пользователь смотрит прошлый спринт (иначе выкинет его
    в текущий спринт посреди просмотра)."""
    try:
        if _SWF_VIEW[0] is not None and (_VIEW_SPRINT[0] is None or _VIEW_SPRINT[0] == _CURRENT_SPRINT.get('number')):
            _SWF_VIEW[0].as_setDataS(_buildSwfPayload())
    except Exception:
        pass


def _gmLightPoll():
    """Раз в минуту, пока открыта панель в режиме ГК: лёгкий опрос ГК
    (статистика/провинции/фронты/рейтинг) - живая лента изменений провинций."""
    if _SWF_VIEW[0] is None or _LOADING[0]:
        return
    if _UI_STATE.get('mode') != 'gm':
        return  # 0.23.2 (Б7): не опрашиваем, если пользователь не в ГК
    if time.time() - _GM_POLL['last'] < 60.0:
        return
    _GM_POLL['last'] = time.time()
    try:
        _identity()
        loader = _Loader(lambda ld: _gmPushGm())
        loader.steps.append(('wgsh_auth', loader.wgshAuth))
        loader.steps.append(('gm_light', lambda done: loader.loadGmProbes(done, light=True)))
        loader.run()
    except Exception:
        _log('gm light poll error: %s' % traceback.format_exc()[-300:])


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
    """Session-night key: battles 00:00-11:59 belong to the previous evening's
    prime, so one prime night = one key (date of start).
    Время боя combat_log отдаёт в московской зоне, «замороженной» в epoch
    (tzone=3), поэтому MSK-стена = UTC-поля значения. Ключ от gmtime(t - 3ч):
    на машине в МСК это байт-в-байт старое localtime(t - 6ч) (без перехода на
    летнее время), а на любом другом поясе (+8 и т.д.) ключи больше не плывут."""
    try:
        lt = time.gmtime(finishedAtLocal - 3 * 3600)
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
                                   'fame': 0, 'fame_by_key': {}, 'by_key': {}, 'members': []})
        if nick not in e['members']:
            e['members'].append(nick)
        for m in groups.get(gname) or []:
            if m not in e['members']:
                e['members'].append(m)
        e['battles'] += 1
        if r['result'] == 'win':
            e['wins'] += 1
        elif r['result'] == 'loss':
            pass
        else:
            e['draws'] += 1
        e['fame'] += r['fame'] or 0
        key = _primeKey(r['time'])
        keysSet.add(key)
        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        # дневной разрез состава: бои/победы/поражения/очки по прайм-дню
        # (ничья входит в бои, но не в победы и не в поражения)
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
    target['battles'] = rows[:_BATTLES_LIMIT[0]]
    target['raw_battles'] = raw[:2000]  # 0.23.2: sane-лимит на payload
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
            elif jl.get('result') != 'defeat':
                entry['draws'] += 1
            battleRows.append({
                # журнал отдаёт истинный UTC; приводим к фрейму combat_log
                # (московское время в epoch, сдвиг ~10755с), чтобы отображение
                # и дневные ключи считались одним правилом для всех спринтов
                'time': jf + _TIME_SHIFT,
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
            # 0.23.1: ключи праймов и для journal-only спринтов - без этого
            # у прошлых спринтов пустые keys: нет Матрицы и дневных списков
            keysSet.add(_primeKey(jf + _TIME_SHIFT))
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
    target['battles'] = battleRows[:_BATTLES_LIMIT[0]]
    target['matches_count'] = len(matches)
    target['raw_battles'] = [{'time': r['time'], 'commander': r['commander'],
                              'nick': r.get('nick'),
                              'fame': r['fame'], 'result': r['result'],
                              'enemy': r['enemy'], 'map': r['map'],
                              'dur': r['dur'], 'enemy_id': r['enemy_id']} for r in battleRows[:2000]]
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
        # полный ростер: члены клана без очков (не играли в спринте);
        # ник знаем для совпавших по account_id==spa_id, остальные - 'аккаунт N'
        accNick = {}
        for pl in players:
            if pl.get('spa_id') and pl.get('nickname'):
                accNick[pl['spa_id']] = pl.get('nickname')
        for m in getattr(loader, 'roster', None) or []:
            acc = m.get('account_id')
            if acc and acc in accNick:
                continue
            players.append({'nickname': None, 'spa_id': acc, 'fame': None,
                            'place': None, 'crystal': None})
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
    # 0.23.2 (Б1): миграция legacy-снапшотов прошлых спринтов - до 0.20.1 их
    # время было журнальным UTC, отображалось на 3ч раньше. Сдвигаем один раз,
    # маркер tframe='msk' защищает от повторного сдвига.
    curNum = _CURRENT_SPRINT.get('number')
    for num, payload in _SPRINT_DATA.items():
        try:
            if num == curNum or payload.get('tframe') == 'msk':
                continue
            shifted = 0
            for r in payload.get('raw_battles') or []:
                if isinstance(r, dict) and r.get('time'):
                    r['time'] = int(r['time']) + _TIME_SHIFT
                    shifted += 1
            for r in payload.get('battles') or []:
                if isinstance(r, dict) and r.get('time'):
                    r['time'] = int(r['time']) + _TIME_SHIFT
            if shifted:
                payload['tframe'] = 'msk'
                _log('legacy sprint %s: %d times shifted to MSK frame' % (num, shifted))
        except Exception:
            _log('legacy shift error: %s' % traceback.format_exc()[-200:])
    # нормализация старого кэша: by_key/лимит боёв пересчитываются из raw_battles
    try:
        _regroup(_DATA)
    except Exception:
        _log('cache regroup error: %s' % traceback.format_exc()[-300:])
    for num in list(_SPRINT_DATA.keys()):
        try:
            _regroup(_SPRINT_DATA[num])
        except Exception:
            pass
    return True


# ============================ elo background (stage B) =======================

_ELO_CACHE_FILE = 'wgsh_points_elo.json'
_ELO_TTL = 3600          # секунды жизни кэша ELO клана
_ELO_PUSH_EVERY = 50     # промежуточный push каждые N докачанных кланов
_ELO_GEN = [0]


def _loadEloBackground(loader, store=None, push=None):
    """Догрузка ELO соперников фоном: кэш первым, push каждые _ELO_PUSH_EVERY.
    store/push - куда писать elo_by_clan и чем пушить (по умолчанию _DATA/_pushAll;
    0.23.2: прошлые спринты пишут в свой payload и пушат _pushSprintPayload)."""
    storeData = store if store is not None else _DATA
    doPush = push if push is not None else _pushAll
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
        storeData['elo_loading'] = False
        doPush()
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
    storeData['elo_by_clan'] = elo
    storeData['elo_loading'] = bool(pending)
    _log('elo bg: %d from cache, %d to fetch' % (len(ids) - len(pending), len(pending)))
    doPush()
    if not pending:
        return

    def nextOne():
        if gen != _ELO_GEN[0]:
            return  # начался новый refresh — этот цикл отменяется
        if state['i'] >= len(pending):
            storeData['elo_loading'] = False
            _saveJSON(_gamePath(_ELO_CACHE_FILE), cache)
            _log('elo bg done: +%d clans (%.1fs)' % (len(pending), time.time() - t0))
            doPush()
            return
        cid = pending[state['i']]

        def after(res):
            try:
                if gen == _ELO_GEN[0] and res.get('status') == 200 and isinstance(res.get('data'), dict):
                    for e in res['data'].get('elo_leaderboards') or []:
                        if e.get('vehicle_level') == 10:
                            storeData.setdefault('elo_by_clan', {})[str(cid)] = e.get('elo')
                            cache[str(cid)] = {'elo': e.get('elo'), 'ts': int(time.time())}
                            break
            except Exception:
                pass
            state['i'] += 1
            if state['i'] % _ELO_PUSH_EVERY == 0:
                doPush()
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

    def onBindCommander(self, letter, nick):
        self._printOverrideError('onBindCommander')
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
            _saveState()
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
                _saveState()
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
                _saveState()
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

    def onSetBattlesLimit(self, limit):
        """SWF-поле «Показать боёв»: сколько последних боёв держать в payload."""
        try:
            try:
                limit = int(float(limit))
            except Exception:
                limit = _BATTLES_LIMIT[0]
            limit = max(1, min(5000, limit))
            _BATTLES_LIMIT[0] = limit
            _STATE['battles_limit'] = limit
            _saveState()
            _log('battles limit set: %d' % limit)
            self._afterGroupsChanged()
        except Exception:
            _log('battles limit error: %s' % traceback.format_exc()[-300:])
        return

    def onUiState(self, mode, tab):
        """SWF сообщает режим панели (sprints/gm) и вкладку ГК - чтобы
        минутный опрос ГК не работал зря в режиме спринтов."""
        try:
            _UI_STATE['mode'] = str(mode)
            _UI_STATE['gm_tab'] = str(tab)
        except Exception:
            pass
        return

    def onAssignGrid(self, provinceId, lineup):
        """«Сетка»: закрепить букву роты A-T за провинцией ГК.
        lineup == '' - снять назначение. Хранится локально (в игру не пишется)."""
        try:
            key = _gmNormProvince(provinceId)
            letter = _gmCleanLetter(lineup)
            provs = _GM_ROTAS_STORE.setdefault('provinces', {})
            if key and letter:
                provs[key] = letter
            elif key:
                provs.pop(key, None)
            _gmSaveRotas()
            _gmRebuildBattles()
            _log('gm rota assign: %s -> %r' % (key, letter))
            _pushAll()
        except Exception:
            _log('grid assign error: %s' % traceback.format_exc()[-300:])
        return

    def onBindCommander(self, letter, nick):
        """Роты ГК: привязать командира (ник из поиска) к букве A-T.
        nick == '' - снять привязку. Хранится локально."""
        try:
            lt = _gmCleanLetter(letter)
            if not lt:
                _log('gm bind ignored: bad letter %r' % (letter,))
                return
            cmds = _GM_ROTAS_STORE.setdefault('commanders', {})
            name = ''
            if nick is not None:
                try:
                    name = unicode(nick).strip()
                except Exception:
                    name = str(nick).strip()
            if name:
                if len(name) > 64:
                    name = name[:64]
                cmds[lt] = name
            else:
                cmds.pop(lt, None)
            _gmSaveRotas()
            _gmRebuildBattles()
            _log('gm commander bind: %s -> %r' % (lt, cmds.get(lt, '')))
            _pushAll()
        except Exception:
            _log('gm bind error: %s' % traceback.format_exc()[-300:])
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
            _saveState()
            _log('my commander auto-detected: %s' % name)
            _pushAll()
    except Exception:
        pass


# ============================ refresh flow ==================================

_LOADING = [False]
_SPRINT_DATA = {}
_LOADING_SPRINTS = set()  # 0.23.2: прошлые спринты, загрузка которых уже идёт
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
    payload['battles_limit'] = _BATTLES_LIMIT[0]
    return payload


KNOWN_SPRINTS = {1: {'start': 1788778800, 'end': 1789333200, 'name': 'Закатное безмолвие'}, 2: {'start': 1791802800, 'end': 1792357200, 'name': 'Сумерки мира'}}

def _historyWindow(number):
    """Окно прошлого спринта из снапшота истории - точные даты и название
    вместо ручного KNOWN_SPRINTS."""
    for fn in ('sprint_%s.json' % number, 'sprint_%s_current.json' % number):
        snap = _loadJSON(_historyPath(fn))
        if isinstance(snap, dict):
            s = snap.get('sprint') or {}
            if s.get('sprint_start_date') and s.get('sprint_end_date'):
                return {'sprint_start_date': int(s['sprint_start_date']),
                        'sprint_end_date': int(s['sprint_end_date']),
                        'sprint_number': number,
                        'sprint_type': s.get('sprint_type') or _CURRENT_SPRINT.get('type'),
                        'name': s.get('name')}
    return None


def _sprintWindow(number):
    """Past sprint window: history snapshot first, official calendar second,
    weekly fallback third."""
    win = _historyWindow(number)
    if win is not None:
        return win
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
    if number in _LOADING_SPRINTS:
        _log('sprint %d already loading, skip' % number)
        return
    _LOADING_SPRINTS.add(number)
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
            _LOADING_SPRINTS.discard(number)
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
    _LOADING_SPRINTS.discard(number)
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
    # 0.23.2 (Б10): ЭЛО соперников и для прошлого спринта - фон, кэш первым
    if number in _SPRINT_DATA:
        _loadEloBackground(loader, store=_SPRINT_DATA[number],
                           push=lambda: _pushSprintPayload(number))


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

        # ---- фаза 3: combat, journal, ростер параллельно ----
        def phase3():
            pj = {'n': 0}

            def partDone(res=None):
                pj['n'] += 1
                if pj['n'] >= 3:
                    BigWorld.callback(0.2, finish)

            loader.combatPages(partDone)
            loader.journalPages(partDone)
            loader.loadClanRoster(partDone)
            # GM-зонды fire-and-forget: не задерживают быструю фазу,
            # по завершении сами пушат _DATA['gm'] в панель
            def gmDone(_res=None):
                try:
                    if _SWF_VIEW[0] is not None:
                        _SWF_VIEW[0].as_setDataS(_buildSwfPayload())
                except Exception:
                    pass

            BigWorld.callback(0.3, lambda: loader.loadGmProbes(gmDone))

        # ---- фаза 4: агрегат + пуш (быстрые данные в панели) ----
        def finish():
            try:
                _log('refresh fast phase: %.1fs (combat %d, journal %d)'
                     % (time.time() - t0, len(loader.combat), len(loader.journal)))
                _aggregate(loader)
                # 0.23.3: раунды ГК из WGSH-журнала -> бои/статистика ГК
                try:
                    _gmCollectJournalRounds(loader.journal)
                    _gmRebuildBattles()
                except Exception:
                    _log('gm journal rounds merge error: %s' % traceback.format_exc()[-300:])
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
        _saveState()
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
                    _saveState()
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
    _gmLightPoll()
    # автообновление по возрасту данных убрано (0.17.1): только кнопка «Обновить»
    _AUTO_REFRESH[0] = BigWorld.callback(5.0, _autoRefreshLoop)


def _onAccountBecomePlayer(*args):
    _REG_ATTEMPTS[0] = 0
    _IDENT['jwt'] = None
    _COOKIES.clear()
    _applyCache()
    try:
        _gmRebuildBattles()
    except Exception:
        pass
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
    if isinstance(save, dict) and isinstance(save.get('battles_limit'), int):
        _STATE['battles_limit'] = max(1, min(5000, save['battles_limit']))
        _BATTLES_LIMIT[0] = _STATE['battles_limit']
    _gmLoadRotas()
    _gmLoadJournalRounds()
    _applyCache()
    try:
        _gmRebuildBattles()
    except Exception:
        pass
    _rebuildHistory()
    _startPanelServer()
    _log('initialized v0.23.3')
    if BigWorld.player() is not None:
        _log('already in lobby')
        BigWorld.callback(5.0, _tryRegister)


BigWorld.callback(10.0, _initialize)
