# mod_wgsh_scout.py v0.3.5
# Scout for the lineup-points mod research. Trigger: onAccountBecomePlayer
# (hangar entry; onAvatarBecomePlayer only fires on battle entry). HTTP via
# the native async BigWorld.fetchURL (requests is NOT shipped with the game):
#   - clientgw-ru.tanki.su (WGCG): JWT login -> session cookie -> /wgshevents/*
#   - strongholds.tanki.su (WGSH): /oauth/verify/token -> Set-Cookie -> /game_api/*
# All dumps go to <game>/wgsh_scout_v2/ (files survive log rotation).
import BigWorld
import json
import os
import time
import zlib
import traceback

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass


def _log(msg):
    LOG_NOTE('WGSH_SCOUT2 %s' % msg)


_OUT_DIR = [None]


def _outdir():
    if _OUT_DIR[0] is None:
        _OUT_DIR[0] = os.path.join(os.getcwd(), 'wgsh_scout_v2')
        try:
            os.makedirs(_OUT_DIR[0])
        except OSError:
            pass
    return _OUT_DIR[0]


def _save(name, data):
    try:
        if isinstance(data, unicode):
            data = data.encode('utf-8')
        path = os.path.join(_outdir(), name)
        with open(path, 'wb') as f:
            f.write(data)
        _log('saved %s (%d bytes)' % (name, len(data)))
        return path
    except Exception:
        _log('save %s failed: %s' % (name, traceback.format_exc()[-400:]))
        return None


def _saveJSON(name, obj):
    try:
        dumped = json.dumps(obj, default=str, ensure_ascii=False, indent=1)
    except Exception:
        dumped = repr(obj)
    return _save(name, dumped)


# ============================ identity helpers ==============================

def _identity():
    """spa_id, periphery_id, JWT access token, clanDBID."""
    from helpers import dependency
    from skeletons.connection_mgr import IConnectionManager
    connectionMgr = dependency.instance(IConnectionManager)
    spa_id = connectionMgr.databaseID
    periphery_id = connectionMgr.peripheryID
    clanDBID = None
    try:
        from gui.clans.clan_cache import g_clanCache
        clanDBID = getattr(g_clanCache, 'clanDBID', None)
    except Exception:
        pass
    return {'spa_id': spa_id, 'periphery_id': periphery_id, 'clanDBID': clanDBID, 'jwt': None}


def _requesterToken():
    try:
        from gui.shared.utils.requesters import getTokenRequester
        from constants import TOKEN_TYPE
        tokenData = getTokenRequester(TOKEN_TYPE.WGNI_JWT).getToken()
        if tokenData is not None:
            return str(getattr(tokenData, 'accessToken', '') or '')
    except Exception:
        _log('token requester error: %s' % traceback.format_exc()[-500:])
    return None


def _startHTTPWhenToken(ident):
    """Acquire JWT without blocking the main thread, then run http flow."""
    started = [False]

    def launch():
        if started[0]:
            return
        started[0] = True
        if not ident['jwt']:
            ident['jwt'] = _requesterToken()
        _log('jwt acquired: %s' % bool(ident['jwt']))
        _httpFlow(ident)

    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                ident['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
            launch()

        _acquire()
    except Exception:
        _log('token adisp error: %s' % traceback.format_exc()[-500:])
    # fallback if adisp chain died silently
    BigWorld.callback(20.0, launch)


# ============================ http engine (native fetchURL) =================

_WGCG = 'https://clientgw-ru.tanki.su'
_WGSH = 'https://strongholds.tanki.su'
_COOKIES = {}


def _hostOf(url):
    try:
        return url.split('/', 3)[2]
    except Exception:
        return url


def _storeCookies(host, setCookieList):
    jar = _COOKIES.setdefault(host, {})
    for raw in setCookieList:
        try:
            first = raw.split(';', 1)[0].strip()
            if '=' in first:
                name, value = first.split('=', 1)
                jar[name.strip()] = value.strip()
        except Exception:
            pass


def _cookieHeader(url):
    jar = _COOKIES.get(_hostOf(url))
    if not jar:
        return None
    return '; '.join('%s=%s' % (k, v) for k, v in jar.iteritems())


def _fetch(url, method='GET', headers=None, post_data=None, timeout=30.0, callback=None):
    hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept': 'application/json', 'Accept-Encoding': 'compress, gzip'}
    if headers:
        hdrs.update(headers)
    cookie = _cookieHeader(url)
    if cookie:
        hdrs['COOKIE'] = cookie
    header_tuples = tuple('%s: %s' % (k, v) for k, v in hdrs.iteritems() if v)
    args = [header_tuples, float(timeout), method]
    if post_data is not None:
        args.append(post_data if isinstance(post_data, str) else json.dumps(post_data))

    def onResponse(response):
        result = {'url': url, 'method': method, 'status': -1, 'data': None, 'body': '',
                  'set_cookie': [], 'headers': {}}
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
                key = str(pair[0]).lower()
                value = pair[1]
                if key == 'set-cookie':
                    values = value if isinstance(value, (list, tuple)) else [value]
                    result['set_cookie'].extend(str(v) for v in values)
                else:
                    result['headers'][key] = str(value)
        except Exception:
            pass
        if result['set_cookie']:
            _storeCookies(_hostOf(url), result['set_cookie'])
        try:
            result['data'] = json.loads(body)
        except Exception:
            result['data'] = None
        _log('%s %s -> %s (%s bytes) set-cookie:%s' % (
            method, url, result['status'], len(body), len(result['set_cookie'])))
        if callback is not None:
            callback(result)

    try:
        BigWorld.fetchURL(url, onResponse, *args)
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-400:])
        if callback is not None:
            BigWorld.callback(0.0, lambda: callback({'url': url, 'method': method, 'status': -1,
                                                     'data': None, 'body': '', 'set_cookie': [],
                                                     'headers': {}}))


# ============================ probe flows ===================================

def _fmtName(path):
    return path.split('?')[0].strip('/').replace('/', '_')


def _chain(steps, doneAll):
    """steps: list of (name, stepFn(done)); each result saved to <name>.json."""
    def run(index):
        if index >= len(steps):
            doneAll()
            return
        name, step = steps[index]

        def done(res):
            _saveJSON('%s.json' % name, res)
            BigWorld.callback(0.3, lambda: run(index + 1))

        try:
            step(done)
        except Exception:
            _log('step %s error: %s' % (name, traceback.format_exc()[-400:]))
            BigWorld.callback(0.3, lambda: run(index + 1))

    run(0)


def _runWgcgFlow(ident, onDone):
    steps = []

    def loginGateway(done):
        # client gateway login: GET /login/ with AUTHORIZATION (native gateway style)
        auth = 'JWT %s' % ident['jwt']

        def after(res):
            session = res['data'].get('session') if isinstance(res['data'], dict) else None
            _log('wgcg gateway login session: %s' % (str(session)[:24] if session else None))
            if session:
                _storeCookies(_WGCG, ['session=%s' % session])
            done(res)

        _fetch(_WGCG + '/login/', headers={'AUTHORIZATION': auth}, callback=after)

    def loginAccessToken(done):
        # shevents SPA login: GET /login/access_token/ with X-Access-Token header
        def after(res):
            _log('wgcg access_token login cookies: %s' % _COOKIES.get(_hostOf(_WGCG)))
            done(res)

        _fetch(_WGCG + '/login/access_token/',
               headers={'X-Access-Token': ident['jwt']}, callback=after)

    steps.append(('wgcg_login', loginGateway))
    steps.append(('wgcg_login_access_token', loginAccessToken))

    wgcg_paths = ['/wgshevents/settings',
                  '/wgshevents/account/stats',
                  '/wgshevents/account/info',
                  '/wgshevents/clan/info',
                  '/wgshevents/clan/primetime',
                  '/wgshevents/clan/combat_log?offset=0&limit=30&tzone=3',
                  '/wgshevents/clan/leaderboard?page_number=1&page_size=30&search_term=',
                  '/wgshevents/clan/season_leaderboard?page_number=1&page_size=30&search_term=',
                  '/wgshevents/account/leaderboard?page_number=1&page_size=30&search_term=&only_my_clan=0',
                  '/wgshevents/personal_progress/quests']
    for path in wgcg_paths:
        def makeStep(p):
            def step(done):
                headers = {'X-Access-Token': ident['jwt']}
                _fetch(_WGCG + p, headers=headers, callback=lambda res, d=done: d(res))
            return step
        steps.append(('wgcg_%s' % _fmtName(path), makeStep(path)))

    _chain(steps, onDone)


def _runWgshFlow(ident, onDone):
    steps = []

    def verify(done):
        url = (_WGSH + '/oauth/verify/token?access_token=%s&periphery_id=%s&spa_id=%s'
               % (ident['jwt'], ident['periphery_id'], ident['spa_id']))

        def after(res):
            _log('wgsh cookies after verify: %s' % _COOKIES.get(_hostOf(_WGSH)))
            done(res)

        _fetch(url, callback=after)

    steps.append(('wgsh_verify_token', verify))

    until = int(time.time()) + 86400
    for path in ['/game_api/account_info',
                 '/game_api/clan_journal/battles?limit=30&until=%d' % until,
                 '/game_api/elo_leaderboards?vehicle_level=10&limit=30',
                 '/game_api/stronghold_info',
                 '/game_api/settings']:
        def makeStep(p):
            def step(done):
                headers = {}
                jar = _COOKIES.get(_hostOf(_WGSH)) or {}
                if 'wgsh_csrf_token' in jar:
                    headers['X-CSRF-Token'] = jar['wgsh_csrf_token']
                _fetch(_WGSH + p, headers=headers, callback=lambda res, d=done: d(res))
            return step
        steps.append(('wgsh_%s' % _fmtName(path), makeStep(path)))

    # journal pages for the sprint period (backward pagination by until)
    # sprint 3: 1793156400 .. 1793761200 (from /wgshevents/settings sprint_config)
    sprint_end = 1793761200
    state = {'until': sprint_end, 'page': 0}

    def journalPage(done):
        page = state['page']
        url = '/game_api/clan_journal/battles?limit=30&until=%d' % state['until']
        headers = {}
        jar = _COOKIES.get(_hostOf(_WGSH)) or {}
        if 'wgsh_csrf_token' in jar:
            headers['X-CSRF-Token'] = jar['wgsh_csrf_token']

        def after(res):
            battles = []
            try:
                battles = res['data']['data']
            except Exception:
                pass
            if battles:
                oldest = min(b.get('finished_at', 0) for b in battles)
                state['until'] = int(oldest) - 1
            _log('journal page %d: %s battles, next until=%s' % (page, len(battles), state['until']))
            done(res)

        _fetch(_WGSH + url, headers=headers, callback=after)

    for i in range(4):
        steps.append(('wgsh_journal_page%d' % i, journalPage))
        state['page'] += 1

    _chain(steps, onDone)


def _runWgshLoginFlow(ident, onDone):
    until = int(time.time()) + 86400

    def login(done):
        auth = 'JWT %s' % ident['jwt']

        def after(res):
            session = res['data'].get('session') if isinstance(res['data'], dict) else None
            if session:
                _storeCookies(_WGSH, ['session=%s' % session])
            done(res)

        _fetch(_WGSH + '/login/', method='POST',
               headers={'AUTHORIZATION': auth, 'Content-Type': 'application/json'},
               post_data={}, callback=after)

    steps = [('wgsh_login', login)]

    def makeStep(p):
        def step(done):
            _fetch(_WGSH + p, callback=lambda res, d=done: d(res))
        return step

    for path in ['/wgshevents/account/stats',
                 '/game_api/account_info',
                 '/game_api/clan_journal/battles?limit=30&until=%d' % until]:
        steps.append(('wgsh_via_login_%s' % _fmtName(path), makeStep(path)))

    _chain(steps, onDone)


def _httpFlow(ident):
    _saveJSON('identity.json', ident)
    if not ident['jwt']:
        _log('no JWT, http flow aborted')
        return

    def afterWgsh():
        _log('ALL FLOWS DONE')

    def afterWgcg():
        BigWorld.callback(0.5, lambda: _runWgshFlow(ident, afterWgsh))

    _runWgcgFlow(ident, afterWgcg)


# ============================ sprint settings ===============================

def _dumpSprintSettings(tag):
    try:
        from gui.clans.clan_cache import g_clanCache
        provider = getattr(g_clanCache, 'strongholdEventProvider', None)
        if provider is None:
            return False
        settings = provider.getSettings()
        if settings is None:
            return False
        data = {'event_config': getattr(settings, 'event_config', None),
                'prime_time': repr(provider.getClanPrimeTime())[:2000]}
        _saveJSON('sprint_settings_%s.json' % tag, data)
        _log('event_config dumped (%s)' % tag)
        return True
    except Exception:
        _log('sprint settings error: %s' % traceback.format_exc()[-400:])
        return False


# ============================ orchestration =================================

def _refreshIdentity(ident):
    """Каждые 60с обновляет JWT и clanDBID в identity.json, пока открыт ангар.

    Токен живёт недолго (умер за ~45 мин) — внешний prime_scanner читает файл,
    поэтому он должен оставаться свежим, пока игра запущена.
    """
    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        def reschedule():
            BigWorld.callback(60.0, lambda: _refreshIdentity(ident))

        @adisp_process
        def _acquire():
            try:
                tokenData = yield webCtrl.getAccessTokenData(force=False)
                tok = str(getattr(tokenData, 'accessToken', '') or '') if tokenData is not None else None
            except Exception:
                tok = None
            if not tok:
                tok = _requesterToken()
            if tok:
                changed = tok != ident.get('jwt')
                fresh = _identity()
                ident['jwt'] = tok
                ident['periphery_id'] = fresh['periphery_id']
                clan = fresh.get('clanDBID')
                if clan:
                    ident['clanDBID'] = clan
                if changed or not os.path.exists(os.path.join(_outdir(), 'identity.json')):
                    _saveJSON('identity.json', ident)
                    _log('identity.json refreshed (jwt changed: %s, clan=%s)' % (changed, ident['clanDBID']))
            reschedule()

        _acquire()
    except Exception:
        _log('token refresher error: %s' % traceback.format_exc()[-400:])
        try:
            BigWorld.callback(60.0, lambda: _refreshIdentity(ident))
        except Exception:
            pass


def _startDump():
    ident = _identity()
    _log('identity: spa_id=%s periphery=%s clan=%s' % (ident['spa_id'], ident['periphery_id'], ident['clanDBID']))

    def tokenReady():
        _startHTTPWhenToken(ident)
        BigWorld.callback(5.0, lambda: _refreshIdentity(ident))

    BigWorld.callback(0.5, tokenReady)
    BigWorld.callback(10.0, lambda: _dumpSprintSettings('t10'))
    BigWorld.callback(40.0, lambda: _dumpSprintSettings('t40'))


_RUNNING = [False]


def _onAccountBecomePlayer(*args):
    if _RUNNING[0]:
        _log('already ran this session, skip')
        return
    _RUNNING[0] = True
    _log('account become player -> dump in 8s')
    BigWorld.callback(8.0, _startDump)


def _initialize():
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
    _log('initialized v0.3.5 (dumps -> %s)' % _outdir())
    if BigWorld.player() is not None:
        _log('already in lobby, dumping now')
        BigWorld.callback(5.0, _startDump)


BigWorld.callback(10.0, _initialize)
