# -*- coding: utf-8 -*-
# mod_wgsh_unfreeze.py v0.5.3
# Frozen vehicles panel for your stronghold unit - native SWF (DAAPI), same
# architecture as wgsh.points: python View + mxmlc panel, no HTML/WS/browser.
#
# Data (verified against client scripts):
#   room:   prb dispatcher entity, PREBATTLE_TYPE.STRONGHOLD
#   players: unit.getPlayers() -> {dbID: {...}}; nickname key is 'nickName'
#            (UnitPlayerDataKey.NICKNAME - old 0.4.x read 'name' and showed #id)
#   frozen: entity.getEventFrozenVehicles(dbID)
#           -> None (clean) | 'ALL_VEHICLES_FROZEN' | set of vehicle cds
#   names:  itemsCache.items.getItemByCD(cd).userName
# Unfreeze: Lesta clan gateway POST /wgshevents/frozen_vehicle/unfreeze
#           {spa_id, vehicle_cds:[..] | all_vehicles:true} with session cookie;
#           endpoint not in client scripts (only push events) -> 3 variants,
#           first 200/201/204 locks _STATE['endpoint'].
# Price: unfreeze cost is NOT fixed (per sprint it differs) -> fetched live:
#   WGCG https://clientgw-ru.tanki.su /wgshevents/settings (X-Access-Token JWT)
#   WGSH https://strongholds.tanki.su /oauth/verify/token -> wgsh_ssid cookie,
#        then /game_api/account_info (clan id), /game_api/stronghold_info/clan,
#        /wgsh/clans (industrial_resource = clan repair resource).
#        Full responses dumped to ./wgsh_unfreeze_dump/*.json; cost-like keys
#        are surfaced in the panel footer (price_lines).
# UI: SWF panel (SHUnfreezePanel.swf), ModsList button -> SFViewLoadParams.
#     Auto-refresh: 2.5s poll while open, push only on payload change.
import BigWorld
import json
import os
import zlib
import base64
import traceback

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass

from gui.Scaleform.framework.entities.View import View

ALL_FROZEN = 'ALL_VEHICLES_FROZEN'
_POLL_INTERVAL = 2.5

_WGCG = 'https://clientgw-ru.tanki.su'
_WGSH = 'https://strongholds.tanki.su'
_DUMP_DIR = 'wgsh_unfreeze_dump'
_PRICE_KEYWORDS = ('cost', 'price', 'unfreeze', 'frozen', 'freeze', 'repair')

_SWF_VIEW = [None]
_SWF_ALIAS = 'SHUnfreezePanel'
_PUSH_RETRY = [0]
_POLL_ID = [0]

_STATE = {'endpoint': None, 'session': None, 'host': None}
_COOKIES = {}
_IDENT = {'spa_id': 0, 'periphery_id': 0, 'jwt': None, 'clan_id': 0}
_PRICE = {'lines': [], 'ir': None, 'updated': None}
_VEH_NAMES = {}
_LAST_PAYLOAD = [None]
_LAST_ROWS = {}   # spa_id -> {'frozen': set(cds), 'all_frozen': bool}; защита от кликов по устаревшим строкам


def _log(msg):
    LOG_NOTE('WGSH_UNFR %s' % msg)


# ============================ data collection ===============================

def _getEntity():
    try:
        from gui.prb_control.dispatcher import g_prbLoader
        from constants import PREBATTLE_TYPE
        dispatcher = g_prbLoader.getDispatcher()
        entity = dispatcher.getEntity() if dispatcher else None
        if entity is None or entity.getEntityType() != PREBATTLE_TYPE.STRONGHOLD:
            return None
        return entity
    except Exception:
        return None


def _vehicleName(cd):
    cd = int(cd)
    if cd in _VEH_NAMES:
        return _VEH_NAMES[cd]
    name = None
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        itemsCache = dependency.instance(IItemsCache)
        item = itemsCache.items.getItemByCD(cd)
        if item is not None:
            name = item.userName
    except Exception:
        name = None
    if not name:
        name = u'техника #%s' % cd
    _VEH_NAMES[cd] = name
    return name


def _myDbID():
    try:
        from helpers import dependency
        from skeletons.connection_mgr import IConnectionManager
        return int(dependency.instance(IConnectionManager).databaseID)
    except Exception:
        return 0


def _collect():
    """Payload for as_setData: dict, json-safe (flashObject serializes it)."""
    payload = {'in_room': False, 'note': None, 'updated_at': None, 'players': [],
               'price_lines': list(_PRICE['lines'] or []), 'clan_ir': _PRICE['ir']}
    entity = _getEntity()
    if entity is None:
        payload['note'] = u'Зайди в комнату состава вылазки (Укрепрайон), панель обновится сама.'
        return payload
    try:
        unitInfo = entity.getUnit()
        unit = unitInfo[1] if isinstance(unitInfo, tuple) else unitInfo
        playersData = unit.getPlayers() if unit is not None else {}
        # только те, кто стоит в слотах состава; кто в очереди - не в _playerSlots
        slots = {}
        try:
            slots = unit.getPlayerSlots() or {}
        except Exception:
            slots = {}
        myDbID = _myDbID()
        rows = []
        for dbID, pdata in playersData.iteritems():
            dbID = int(dbID)
            if slots and dbID not in slots:
                continue
            if isinstance(pdata, dict):
                name = pdata.get('nickName') or pdata.get('name') or ('#' + str(dbID))
            else:
                name = '#' + str(dbID)
            frozenList = []
            allFrozen = False
            try:
                frozen = entity.getEventFrozenVehicles(dbID)
            except Exception:
                frozen = None
            if frozen is not None:
                if frozen == ALL_FROZEN:
                    allFrozen = True
                else:
                    try:
                        cds = sorted(frozen)
                    except Exception:
                        cds = list(frozen)
                    frozenList = [{'cd': int(cd), 'name': _vehicleName(cd)} for cd in cds]
            rows.append({'spa_id': dbID, 'name': name, 'is_me': dbID == myDbID,
                         'all_frozen': allFrozen, 'frozen': frozenList,
                         'count': len(frozenList)})
        # я сверху, дальше по числу замороженных, потом по имени
        rows.sort(key=lambda r: (not r['is_me'], -r['count'] - (999 if r['all_frozen'] else 0), r['name']))
        payload['in_room'] = True
        payload['players'] = rows
        import time
        payload['updated_at'] = time.strftime('%H:%M:%S')
    except Exception:
        _log('collect error: %s' % traceback.format_exc()[-600:])
        payload['note'] = u'Ошибка сбора данных, смотри python.log'
    return payload


def _pushToSwf(force=False):
    view = _SWF_VIEW[0]
    if view is None:
        return
    try:
        # DAAPI ещё не привязан - не считаем пуш выполненным, повторит poll
        try:
            if not view._isDAAPIInited():
                return
        except Exception:
            pass
        payload = _collect()
        # updated_at тикает каждую секунду - в ключ сравнения не включаем
        diffPart = dict(payload)
        diffPart.pop('updated_at', None)
        key = json.dumps(diffPart, sort_keys=True, default=str)
        if not force and key == _LAST_PAYLOAD[0]:
            return
        _LAST_PAYLOAD[0] = key
        _LAST_ROWS.clear()
        for row in payload.get('players') or []:
            _LAST_ROWS[int(row['spa_id'])] = row
        view.as_setDataS(payload)
    except Exception:
        _log('push error: %s' % traceback.format_exc()[-300:])


def _pollLoop():
    if _SWF_VIEW[0] is None:
        _POLL_ID[0] = 0
        return
    _pushToSwf()
    _POLL_ID[0] = BigWorld.callback(_POLL_INTERVAL, _pollLoop)


def _startPoll():
    if _POLL_ID[0]:
        BigWorld.cancelCallback(_POLL_ID[0])
    _POLL_ID[0] = BigWorld.callback(0.5, _pollLoop)


# ============================ gateway engine ================================

def _findGatewayHost():
    from helpers import dependency
    from skeletons.gui.lobby_context import ILobbyContext
    lobbyCtx = dependency.instance(ILobbyContext)
    serverSettings = lobbyCtx.getServerSettings()
    if serverSettings is None:
        return None
    clansConfig = serverSettings.getClansConfig() or {}
    candidates = []

    def walk(obj):
        if len(candidates) > 40:
            return
        if isinstance(obj, basestring):
            if obj.startswith('http'):
                candidates.append(obj)
        elif isinstance(obj, dict):
            for value in obj.itervalues():
                walk(value)
        elif isinstance(obj, (list, tuple)):
            for value in obj:
                walk(value)

    walk(clansConfig)
    for url in candidates:
        for marker in ('wgshevents', 'wgsh', 'clans'):
            if marker in url:
                return '/'.join(url.split('/')[:3])
    if candidates:
        return '/'.join(candidates[0].split('/')[:3])
    return None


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


def _fetchJSON(url, method, headers, post_data, callback):
    hdrs = dict(headers or {})
    jar = _COOKIES.get(_hostOf(url))
    if jar:
        hdrs['COOKIE'] = '; '.join('%s=%s' % (k, v) for k, v in jar.iteritems())

    def onResponse(response):
        data = None
        body = ''
        try:
            body = response.body or ''
            try:
                body = zlib.decompress(body, 16 + zlib.MAX_WBITS)
            except zlib.error:
                pass
            data = json.loads(body)
        except Exception:
            data = None
        try:
            status = response.responseCode
        except Exception:
            status = -1
        try:
            rawHeaders = response.headers()
            items = rawHeaders.items() if hasattr(rawHeaders, 'items') else rawHeaders
            for pair in items or []:
                if pair and str(pair[0]).lower() == 'set-cookie':
                    values = pair[1] if isinstance(pair[1], (list, tuple)) else [pair[1]]
                    _storeCookies(_hostOf(url), values)
        except Exception:
            pass
        callback(data, status)

    header_tuples = tuple('%s: %s' % (k, v) for k, v in hdrs.iteritems() if v)
    args = [header_tuples, 30.0, method]
    if post_data is not None:
        args.append(json.dumps(post_data))
    try:
        BigWorld.fetchURL(url, onResponse, *args)
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-500:])
        callback(None, -1)


def _getToken(onDone):
    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                onDone(tokenData)
            else:
                _tokenByRequester(onDone)

        _acquire()
        return
    except Exception:
        _log('token adisp error: %s' % traceback.format_exc()[-500:])
    _tokenByRequester(onDone)


def _tokenByRequester(onDone):
    try:
        from gui.shared.utils.requesters import getTokenRequester
        from constants import TOKEN_TYPE
        tokenData = getTokenRequester(TOKEN_TYPE.WGNI_JWT).getToken()
        onDone(tokenData)
    except Exception:
        _log('token requester error: %s' % traceback.format_exc()[-500:])
        onDone(None)


def _ensureSession(onReady):
    if _STATE['session']:
        onReady(_STATE['session'])
        return
    from helpers import dependency
    from skeletons.connection_mgr import IConnectionManager
    connectionMgr = dependency.instance(IConnectionManager)
    spa_id = connectionMgr.databaseID
    host = _findGatewayHost()
    if host is None:
        _log('gateway host not found')
        onReady(None)
        return
    _STATE['host'] = host

    def onToken(tokenData):
        if tokenData is None:
            onReady(None)
            return
        token = str(getattr(tokenData, 'accessToken', '') or '')
        auth = 'JWT %s' % token if token else 'Basic %s' % base64.b64encode('%s:%s' % (spa_id, token))

        def onLogin(data, status_code):
            _log('login status=%s' % status_code)
            session = data.get('session') if isinstance(data, dict) else None
            _STATE['session'] = session
            onReady(session)

        _fetchJSON(host.rstrip('/') + '/login/', 'GET',
                   {'AUTHORIZATION': auth, 'Accept-Encoding': 'compress, gzip'}, None, onLogin)

    _getToken(onToken)


def _doUnfreeze(spa_id, vehicle_cds, unfreeze_all, doneCallback):
    """Per-vehicle (vehicle_cds list) or whole-player (unfreeze_all) unfreeze."""
    if not vehicle_cds and not unfreeze_all:
        doneCallback(True)
        return

    def buildBody():
        body = {'spa_id': spa_id}
        if unfreeze_all:
            body['all_vehicles'] = True
        else:
            body['vehicle_cds'] = vehicle_cds
        return body

    builders = {
        '/wgshevents/frozen_vehicle/unfreeze': buildBody,
        '/wgshevents/frozen_vehicle': lambda: dict(buildBody(), action='unfreeze'),
        '/wgshevents/clan/frozen_vehicle/unfreeze': buildBody,
    }
    known = _STATE['endpoint'] if _STATE['endpoint'] in builders else None
    order = ([known] if known else []) + [p for p in builders if p != known]
    variants = [(path, builders[path]) for path in order]

    def tryVariant(index):
        if index >= len(variants):
            doneCallback(False)
            return
        path, bodyBuilder = variants[index]
        url = _STATE['host'].rstrip('/') + path
        body = bodyBuilder()

        def onResponse(data, status_code):
            _log('unfreeze spa_id=%s cds=%s all=%s via %s -> %s %s' % (
                spa_id, vehicle_cds, unfreeze_all, path, status_code, str(data)[:250]))
            if status_code in (200, 201, 204):
                _STATE['endpoint'] = path
                doneCallback(True)
            else:
                BigWorld.callback(0.3, lambda: tryVariant(index + 1))

        _fetchJSON(url, 'POST',
                   {'COOKIE': 'session=%s' % _STATE['session'], 'Content-Type': 'application/json',
                    'Accept-Encoding': 'compress, gzip'}, body, onResponse)

    tryVariant(0)


def _requestUnfreeze(spa_id, cds=None, unfreeze_all=False):
    spa_id = int(spa_id)

    def afterSession(session):
        if not session:
            _log('no session for unfreeze spa_id=%s' % spa_id)
            _pushToSwf(force=True)
            return

        def onDone(success):
            if success:
                _log('unfroze spa_id=%s -> refreshing' % spa_id)
                BigWorld.callback(0.5, _refreshPriceData)
            _pushToSwf(force=True)

        _doUnfreeze(spa_id, [int(c) for c in (cds or [])], unfreeze_all, onDone)

    _ensureSession(afterSession)


# ============================ price data (live) =============================

def _dumpJSON(name, obj):
    try:
        path = os.path.join(os.getcwd(), _DUMP_DIR)
        if not os.path.isdir(path):
            os.makedirs(path)
        with open(os.path.join(path, name), 'wb') as f:
            f.write(json.dumps(obj, default=str, ensure_ascii=False, indent=1).encode('utf-8'))
    except Exception:
        _log('dump %s failed: %s' % (name, traceback.format_exc()[-300:]))


def _walkPriceLines(obj, path, out):
    if len(out) >= 20 or obj is None:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            sub = path + '.' + str(k)
            if isinstance(v, (int, float, str, unicode, bool)) and any(s in kl for s in _PRICE_KEYWORDS):
                out.append(u'%s = %s' % (sub, v))
            _walkPriceLines(v, sub, out)
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj[:4]):
            _walkPriceLines(v, '%s[%d]' % (path, i), out)


def _wgcgGet(path, done):
    jwt = _IDENT['jwt']

    def after(data, status):
        _log('wgcg %s -> %s' % (path, status))
        done(data, status)
    _fetchJSON(_WGCG + path, 'GET', {'X-Access-Token': jwt or ''}, None, after)


def _wgshVerify(onDone):
    def after(data, status):
        _log('wgsh verify -> %s' % status)
        onDone(status == 200)
    _fetchJSON(_WGSH + '/oauth/verify/token?access_token=%s&periphery_id=%s&spa_id=%s' % (
        _IDENT['jwt'], _IDENT['periphery_id'], _IDENT['spa_id']), 'GET',
        {'X-Access-Token': _IDENT['jwt'] or ''}, None, after)


def _wgshGet(path, done):
    headers = {'Accept': 'application/json'}
    jar = _COOKIES.get(_hostOf(_WGSH)) or {}
    if 'wgsh_csrf_token' in jar:
        headers['X-CSRF-Token'] = jar['wgsh_csrf_token']

    def after(data, status):
        _log('wgsh %s -> %s' % (path, status))
        done(data, status)
    _fetchJSON(_WGSH + path, 'GET', headers, None, after)


def _refreshPriceData():
    """Live unfreeze price sources -> dumps + price_lines for the panel."""
    import time
    try:
        if not _IDENT['jwt']:
            def onToken(tokenData):
                if tokenData is None:
                    _log('price: no token')
                    return
                try:
                    _IDENT['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
                except Exception:
                    _IDENT['jwt'] = str(tokenData)
                try:
                    from helpers import dependency
                    from skeletons.connection_mgr import IConnectionManager
                    conn = dependency.instance(IConnectionManager)
                    _IDENT['spa_id'] = int(conn.databaseID)
                    _IDENT['periphery_id'] = int(getattr(conn, 'peripheryID', 0) or 0)
                except Exception:
                    pass
                BigWorld.callback(0.1, _refreshPriceData)
            _getToken(onToken)
            return

        lines = []
        stage = {'done': 0}

        def onStage():
            stage['done'] += 1
            if stage['done'] >= 4:
                _PRICE['lines'] = lines
                import time as t
                _PRICE['updated'] = t.strftime('%H:%M:%S')
                _log('price lines (%d): %s' % (len(lines), u'; '.join(lines[:6])))
                _pushToSwf(force=True)

        # 1) настройки события (WGCG, работает без cookie); тело ответа - сам объект
        def onSettings(data, status):
            try:
                if isinstance(data, dict):
                    _dumpJSON('settings.json', data)
                    _walkPriceLines(data, 'settings', lines)
            except Exception:
                _log('settings parse error: %s' % traceback.format_exc()[-300:])
            onStage()
        _wgcgGet('/wgshevents/settings', onSettings)

        # 2..4) WGSH: verify -> account_info (clan id) -> stronghold_info + clan card
        def onVerify(ok):
            if not ok:
                onStage()
                onStage()
                onStage()
                return

            def onAccount(data, status):
                clanID = 0
                try:
                    if isinstance(data, dict):
                        _dumpJSON('account_info.json', data)
                        clanID = int((((data or {}).get('clan')) or {}).get('id') or 0)
                except Exception:
                    pass
                _IDENT['clan_id'] = clanID
                if not clanID:
                    _log('price: no clan id in account_info')
                    onStage()
                    onStage()
                    return

                def onShInfo(sdata, sstatus):
                    try:
                        if isinstance(sdata, dict):
                            _dumpJSON('stronghold_info.json', sdata)
                            _walkPriceLines(sdata, 'stronghold_info', lines)
                    except Exception:
                        pass
                    onStage()

                def onClanCard(cdata, cstatus):
                    try:
                        if isinstance(cdata, dict):
                            _dumpJSON('clan_card.json', cdata)
                            _walkPriceLines(cdata, 'clan_card', lines)
                            ir = cdata.get('industrial_resource')
                            if ir is not None:
                                _PRICE['ir'] = ir
                                lines.insert(0, u'ремресурс клана = %s' % ir)
                    except Exception:
                        pass
                    onStage()
                _wgshGet('/game_api/stronghold_info/clan/%d' % clanID, onShInfo)
                _wgshGet('/wgsh/clans/%d' % clanID, onClanCard)
            _wgshGet('/game_api/account_info', onAccount)
        _wgshVerify(onVerify)
    except Exception:
        _log('price refresh error: %s' % traceback.format_exc()[-400:])


# ============================ swf panel (DAAPI) =============================

class SHUnfreezePanelViewMeta(View):
    """Python methods below are bound by name into the movie's Function vars;
    as_setDataS pushes the payload."""

    def onRefresh(self):
        self._printOverrideError('onRefresh')
        return

    def onDebugPing(self, tag):
        _log('as3 ping: %s' % tag)
        return

    def onUnfreezeOne(self, spa_id, vehicle_cd):
        self._printOverrideError('onUnfreezeOne')
        return

    def onUnfreezeAll(self, spa_id):
        self._printOverrideError('onUnfreezeAll')
        return

    def onClosePanel(self):
        self._printOverrideError('onClosePanel')
        return

    def as_setDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setData(data)
        return


class SHUnfreezePanelView(SHUnfreezePanelViewMeta):

    def _populate(self):
        super(SHUnfreezePanelView, self)._populate()
        _SWF_VIEW[0] = self
        _PUSH_RETRY[0] = 0
        _LAST_PAYLOAD[0] = None
        # первый пуш с ретраями: пока не прошёл первый as_setData, DAAPI-колбэки
        # в SWF не привязаны (тот же механизм, что в wgsh.points)
        BigWorld.callback(0.6, self._initialPush)
        _startPoll()
        BigWorld.callback(1.5, _refreshPriceData)
        return

    def _initialPush(self, attempt=0):
        if _SWF_VIEW[0] is not self:
            return
        try:
            if self._isDAAPIInited():
                _LAST_PAYLOAD[0] = None
                _pushToSwf(force=True)
                _log('swf initial push ok (attempt %d)' % (attempt + 1))
                return
        except Exception:
            _log('swf initial push attempt %d failed: %s' % (attempt + 1, traceback.format_exc()[-200:]))
        if attempt < 10:
            BigWorld.callback(0.6, lambda: self._initialPush(attempt + 1))

    def _dispose(self):
        if _SWF_VIEW[0] is self:
            _SWF_VIEW[0] = None
        if _POLL_ID[0]:
            BigWorld.cancelCallback(_POLL_ID[0])
            _POLL_ID[0] = 0
        super(SHUnfreezePanelView, self)._dispose()
        return

    def onRefresh(self):
        _pushToSwf(force=True)
        return

    def _spaIdExists(self, spa_id):
        try:
            return int(spa_id) in _LAST_ROWS
        except Exception:
            return False

    def _frozenCdExists(self, spa_id, vehicle_cd):
        row = _LAST_ROWS.get(int(spa_id)) if self._spaIdExists(spa_id) else None
        if row is None:
            return False
        if row.get('all_frozen'):
            return True
        for v in row.get('frozen') or []:
            if int(v.get('cd', -1)) == int(vehicle_cd):
                return True
        return False

    def onUnfreezeOne(self, spa_id, vehicle_cd):
        try:
            spa_id = int(spa_id)
            vehicle_cd = int(vehicle_cd)
            if not self._spaIdExists(spa_id):
                _log('unfreeze ignored (stale spa_id): %s' % spa_id)
                return
            if not self._frozenCdExists(spa_id, vehicle_cd):
                _log('unfreeze ignored (stale cd): spa_id=%s cd=%s' % (spa_id, vehicle_cd))
                return
            _log('unfreeze one: spa_id=%s cd=%s' % (spa_id, vehicle_cd))
            _requestUnfreeze(spa_id, cds=[vehicle_cd])
        except Exception:
            _log('unfreeze one error: %s' % traceback.format_exc()[-300:])
        return

    def onUnfreezeAll(self, spa_id):
        try:
            spa_id = int(spa_id)
            if not self._spaIdExists(spa_id):
                _log('unfreeze-all ignored (stale spa_id): %s' % spa_id)
                return
            _log('unfreeze all: spa_id=%s' % spa_id)
            _requestUnfreeze(spa_id, unfreeze_all=True)
        except Exception:
            _log('unfreeze all error: %s' % traceback.format_exc()[-300:])
        return

    def onClosePanel(self):
        try:
            self.destroy()
        except Exception:
            _log('swf close error: %s' % traceback.format_exc()[-300:])
        return


def _registerSwfView():
    try:
        from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, ScopeTemplates
        from frameworks.wulf import WindowLayer
        settings = ViewSettings(_SWF_ALIAS, SHUnfreezePanelView, 'shUnfreezePanel.swf',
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


# ============================ modslist entry ================================

def _openPanel():
    try:
        if _openSwfPanel():
            _log('swf panel opened')
            return
    except Exception:
        _log('swf open failed: %s' % traceback.format_exc()[-400:])
    _log('swf panel not available (view not registered?)')


def _registerModsList():
    try:
        from gui.modsListApi import g_modsListApi
        g_modsListApi.addModification(id='wgsh_unfreeze', name='WGSH: Разморозка техники',
            description='Панель разморозки техники состава (SWF, по танкам, со снежинками), обновляется сама',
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


def _onAccountBecomePlayer(*args):
    _REG_ATTEMPTS[0] = 0
    _STATE['session'] = None
    BigWorld.callback(10.0, _tryRegister)


def _initialize():
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
    _registerSwfView()
    _log('initialized v0.5.3 (roster slots only, live price fixed, scroll like points mod)')
    if BigWorld.player() is not None:
        BigWorld.callback(5.0, _tryRegister)


BigWorld.callback(10.0, _initialize)
