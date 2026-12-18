# -*- coding: utf-8 -*-
# mod_wgsh_points_net.py v1.0.3
# "SH: Очки составов Net" - thin client for the server-side pipeline.
#
# All data logic (WGSH/WGCG endpoints, auth, battle matching, ELO, history)
# lives on the server (Vercel). This file only: extracts the game JWT,
# asks the server for a ready payload, feeds it to the SWF panel, and keeps
# local user state (lineup groups, star, battles limit) which it sends along
# with every request. Nothing here is worth reverse-engineering.
#
# Server contract: GET /api/payload  headers X-Mod-Key / X-WG-JWT
#   query: spa_id, periphery_id, battles_limit, my_commander, groups(json)
#   response: full payload in the same schema as mod 0.x as_setData.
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

from gui.Scaleform.framework.entities.View import View


def _log(msg):
    """Безопасный лог: игра ждёт utf-8-байты, трейсбеки Windows несут cp1251
    пути (C:\\Users\\ПК\\...); лог никогда не должен поднимать исключений."""
    try:
        if isinstance(msg, unicode):
            msg = msg.encode('utf-8')
        elif isinstance(msg, str):
            try:
                msg.decode('utf-8')
            except UnicodeDecodeError:
                msg = msg.decode('cp1251', 'replace').encode('utf-8')
        LOG_NOTE('SH_NET %s' % msg)
    except Exception:
        try:
            LOG_NOTE('SH_NET <log failure suppressed>')
        except Exception:
            pass


# ============================ config =========================================

_SERVER_DEFAULT = 'https://sh-points-net-server.vercel.app'
_MOD_KEY = 'bf3369c9f5c0988e5f4243ae763f4ba2'

_SAVE_FILE = 'wgsh_points_net_save.json'
_GROUPS_FILE = 'wgsh_points_net_groups.json'
_CFG_FILE = 'wgsh_points_net_cfg.json'
# молчаливая миграция из старого мода (только чтение)
_LEGACY_SAVE_FILE = 'wgsh_points_save.json'
_LEGACY_GROUPS_FILE = 'wgsh_points_groups.json'

_ELO_POLL_INTERVAL = 5.0
_ELO_POLL_MAX = 100
_BATTLES_LIMIT = [60]

_IDENT = {'spa_id': 0, 'periphery_id': 0, 'clanDBID': 0, 'jwt': None}
_DATA = {
    'status': 'idle',          # idle | loading | ready | error
    'error': None,
    'sprint': {},
    'my_clan_fame': None,
    'my_fame': None,
    'clan_place': None,
    'clans_total': None,
    'lineups': [],
    'keys': [],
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
    'gm': {'active': False, 'raw': {}, 'updated_at': None},
    'history': {'sprints': [], 'rows': []},
}

_PAYLOAD_KEYS = ('status', 'error', 'sprint', 'my_clan_fame', 'my_fame', 'clan_place',
                 'clans_total', 'lineups', 'keys', 'my_commander', 'generated_at',
                 'battles', 'players', 'my_spa_id', 'clans_top', 'season_top',
                 'my_season_place', 'clan_card', 'elo_by_clan', 'elo_loading',
                 'gm', 'history', 'battles_limit', 'matches_count', 'raw_battles')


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


def _serverURL():
    cfg = _loadJSON(_gamePath(_CFG_FILE))
    if isinstance(cfg, dict) and cfg.get('server'):
        return str(cfg['server']).rstrip('/')
    return _SERVER_DEFAULT.rstrip('/')


def _saveState():
    """wgsh_points_net_save.json: «мой состав» + лимит боёв."""
    _saveJSON(_gamePath(_SAVE_FILE), {'my_commander': _DATA.get('my_commander'),
                                      'battles_limit': _BATTLES_LIMIT[0]})


# ============================ groups (local user state) ======================

_GROUPS = [None]


def _loadGroups():
    if _GROUPS[0] is not None:
        return _GROUPS[0]
    data = _loadJSON(_gamePath(_GROUPS_FILE))
    if not (isinstance(data, dict) and data):
        # миграция из старого мода: один раз, только чтение его файла
        legacy = _loadJSON(_gamePath(_LEGACY_GROUPS_FILE))
        if isinstance(legacy, dict) and legacy:
            _log('groups migrated from legacy mod (%d groups)' % len(legacy))
            data = legacy
        else:
            data = {}
    if data:
        data = _sanitizeGroups(data)
    _GROUPS[0] = data
    _saveJSON(_gamePath(_GROUPS_FILE), data)
    return _GROUPS[0]


def _saveGroups(groups):
    _GROUPS[0] = groups
    _saveJSON(_gamePath(_GROUPS_FILE), groups)


def _sanitizeGroups(groups):
    """Имя группы не может быть членом группы (след старых битых объединений)."""
    for gname in list(groups.keys()):
        members = groups.get(gname) or []
        clean = [m for m in members if m != gname and m not in groups]
        if clean != members:
            groups[gname] = clean
    return groups


# ============================ http (GET, gzip, json) =========================

def _fetch(url, headers=None, timeout=45.0, callback=None):
    hdrs = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept': 'application/json', 'Accept-Encoding': 'compress, gzip'}
    if headers:
        hdrs.update(headers)
    header_tuples = tuple('%s: %s' % (k, v) for k, v in hdrs.iteritems() if v)

    def onResponse(response):
        result = {'status': -1, 'data': None, 'body': ''}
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
            result['data'] = json.loads(body)
        except Exception:
            result['data'] = None
        callback(result)

    try:
        BigWorld.fetchURL(url, onResponse, header_tuples, float(timeout), 'GET')
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-400:])
        BigWorld.callback(0.0, lambda: callback({'status': -1, 'data': None, 'body': ''}))


# ============================ auth (game jwt) ================================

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


# ============================ server request =================================

def _buildRequest():
    base = _serverURL()
    if not base:
        return None, None
    _identity()
    import urllib
    groups_json = json.dumps(_loadGroups(), ensure_ascii=False, separators=(',', ':'))
    query = ('spa_id=%d&periphery_id=%d&battles_limit=%d&my_commander=%s&groups=%s'
             % (_IDENT.get('spa_id') or 0, _IDENT.get('periphery_id') or 0,
                _BATTLES_LIMIT[0],
                urllib.quote_plus((_DATA.get('my_commander') or '').encode('utf-8')),
                urllib.quote_plus(groups_json.encode('utf-8'))))
    headers = {}
    if _MOD_KEY:
        headers['X-Mod-Key'] = _MOD_KEY
    if _IDENT.get('jwt'):
        headers['X-WG-JWT'] = _IDENT['jwt']
    return base + '/api/payload?' + query, headers


def _applyServerResponse(res):
    """Merge server payload into _DATA. Returns True on success."""
    data = res.get('data')
    if res.get('status') != 200 or not isinstance(data, dict):
        srv = data.get('error') if isinstance(data, dict) else None
        msg = u'сервер: HTTP %s' % res.get('status')
        if srv:
            msg += u' (%s)' % srv
        _DATA['status'] = 'error'
        _DATA['error'] = msg
        _log('server error: %s' % msg)
        return False
    for key in _PAYLOAD_KEYS:
        if key in data:
            _DATA[key] = data[key]
    _DATA['status'] = data.get('status') or 'ready'
    # звезда могла пройти heal на сервере (устаревшее имя) — сохранить
    _saveState()
    _log('payload applied: %s lineups, %d battles, elo_loading=%s'
         % (len(_DATA.get('lineups') or []), len(_DATA.get('battles') or []),
            _DATA.get('elo_loading')))
    return True


# ============================ swf panel ======================================

_SWF_VIEW = [None]
_SWF_ALIAS = 'ShPointsNetPanel'
_PUSH_RETRY = [0]


def _buildSwfPayload():
    return _DATA


class SHPointsNetPanelViewMeta(View):
    """DAAPI meta: python methods onRefresh/... are bound into the movie's
    Function vars by name; as_setDataS pushes data."""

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


class SHPointsNetPanelView(SHPointsNetPanelViewMeta):

    def _populate(self):
        super(SHPointsNetPanelView, self)._populate()
        _SWF_VIEW[0] = self
        _PUSH_RETRY[0] = 0
        _identity()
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
        super(SHPointsNetPanelView, self)._dispose()
        return

    def onRefresh(self):
        _refresh()
        return

    def _lineupExists(self, name):
        """Имя должно быть реальной строкой панели: имя группы, ник в группе
        или имя состава с боями (защита от кликов по устаревшим строкам)."""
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
            _DATA['my_commander'] = name
            _saveState()
            _log('commander set via swf: %s' % name)
            _afterGroupsChanged()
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
            popped = None
            for gname, members in groups.items():
                if name == gname or name in members:
                    popped = list(members)
                    groups.pop(gname, None)
                    break
            if popped is not None and _DATA.get('my_commander') == name:
                # звезда переезжает на СОБСТВЕННЫЙ состав игрока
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

    def onSelectSprint(self, number):
        # вкладки прошлых спринтов удалены из UI; остался для совместимости DAAPI
        _log('sprint select ignored (UI removed): %s' % number)
        return

    def onSetBattlesLimit(self, limit):
        try:
            try:
                limit = int(float(limit))
            except Exception:
                limit = _BATTLES_LIMIT[0]
            limit = max(1, min(5000, limit))
            _BATTLES_LIMIT[0] = limit
            _saveState()
            _log('battles limit set: %d' % limit)
            self._afterGroupsChanged()
        except Exception:
            _log('battles limit error: %s' % traceback.format_exc()[-300:])
        return


def _registerSwfView():
    try:
        from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, ScopeTemplates
        from frameworks.wulf import WindowLayer
        settings = ViewSettings(_SWF_ALIAS, SHPointsNetPanelView, 'shPointsNetPanel.swf',
                                WindowLayer.WINDOW, None, ScopeTemplates.DEFAULT_SCOPE)
        g_entitiesFactories.addSettings(settings)
        _log('swf view registered')
        return True
    except Exception as e:
        _log('swf view registration failed: %r | %s' % (e, traceback.format_exc()[-400:]))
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


# ============================ server flow ====================================

_LOADING = [False]
_POLL_GEN = [0]


def _pushSwf():
    def mainThread():
        if _SWF_VIEW[0] is not None:
            try:
                _SWF_VIEW[0].as_setDataS(_buildSwfPayload())
            except Exception:
                _log('swf push failed: %s' % traceback.format_exc()[-300:])
    BigWorld.callback(0, mainThread)


def _requestPayload(gen, onDone, timeout=45.0):
    url, headers = _buildRequest()
    if url is None:
        onDone(gen, {'status': -1, 'data': None, 'body': ''})
        return
    _log('server request: %s' % url.split('?')[0])
    _fetch(url, headers=headers, timeout=timeout,
           callback=lambda res: onDone(gen, res))


def _refresh():
    if _LOADING[0]:
        return
    _LOADING[0] = True
    _POLL_GEN[0] += 1
    gen = _POLL_GEN[0]
    _DATA['status'] = 'loading'
    _DATA['error'] = None
    _pushSwf()
    t0 = time.time()

    def start(token):
        if not token:
            _DATA['status'] = 'error'
            _DATA['error'] = u'нет токена'
            _LOADING[0] = False
            _pushSwf()
            return

        def done(g, res):
            _LOADING[0] = False
            _log('server refresh done: %.1fs' % (time.time() - t0))
            ok = _applyServerResponse(res)
            _pushSwf()
            if ok and _DATA.get('elo_loading'):
                BigWorld.callback(_ELO_POLL_INTERVAL, lambda: _pollElo(g, 1))

        _requestPayload(gen, done)

    _ensureToken(start)


def _pollElo(gen, attempt):
    if gen != _POLL_GEN[0]:
        return  # начался новый refresh — цикл опроса отменяется
    if attempt > _ELO_POLL_MAX:
        _DATA['elo_loading'] = False
        _pushSwf()
        _log('elo poll: give up after %d attempts' % _ELO_POLL_MAX)
        return

    def done(g, res):
        ok = _applyServerResponse(res)
        _pushSwf()
        if ok and _DATA.get('elo_loading'):
            BigWorld.callback(_ELO_POLL_INTERVAL, lambda: _pollElo(g, attempt + 1))
        elif ok:
            _log('elo poll done: attempt %d' % attempt)

    _requestPayload(gen, done, timeout=30.0)


def _afterGroupsChanged():
    """Группы/лимит/звезда изменились локально: тихий перезапрос payload
    (сервер пересобирает составы из кэша за доли секунды)."""
    if _IDENT.get('jwt'):
        _requestPayload(_POLL_GEN[0], _silentDone, timeout=30.0)
    else:
        _ensureToken(lambda token: _requestPayload(_POLL_GEN[0], _silentDone, timeout=30.0))


def _silentDone(g, res):
    _applyServerResponse(res)
    _pushSwf()


# ============================ my commander auto-detect =======================

def _detectMyCommander():
    """Когда игрок сидит в комнате Укрепрайона, командир взвода = командир
    состава — запоминаем как «мой состав»."""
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
            _afterGroupsChanged()
    except Exception:
        pass


# ============================ modslist entry =================================

def _openPanel():
    try:
        if _openSwfPanel():
            _log('swf panel opened')
            return
    except Exception:
        _log('swf open failed: %s' % traceback.format_exc()[-400:])
    _log('panel open failed (no fallbacks in net version)')


def _registerModsList():
    try:
        from gui.modsListApi import g_modsListApi
        g_modsListApi.addModification(id='wgsh_points_net', name='SH: Очки составов Net',
            description='Серверная версия: очки славы спринта по составам клана (данные считает сервер)',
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


# ============================ lifecycle ======================================

def _onAccountBecomePlayer(*args):
    _REG_ATTEMPTS[0] = 0
    _IDENT['jwt'] = None
    _pushSwf()
    BigWorld.callback(10.0, _tryRegister)
    BigWorld.callback(20.0, _detectMyCommander)


def _initialize():
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
    _registerSwfView()
    save = _loadJSON(_gamePath(_SAVE_FILE))
    if not (isinstance(save, dict) and (save.get('my_commander') or 'battles_limit' in save)):
        # миграция из старого мода: звезда + лимит боёв
        legacy = _loadJSON(_gamePath(_LEGACY_SAVE_FILE))
        if isinstance(legacy, dict) and (legacy.get('my_commander') or 'battles_limit' in legacy):
            _log('save state migrated from legacy mod')
            save = legacy
    if isinstance(save, dict):
        if save.get('my_commander'):
            _DATA['my_commander'] = save.get('my_commander')
        if isinstance(save.get('battles_limit'), int):
            _BATTLES_LIMIT[0] = max(1, min(5000, save['battles_limit']))
        _saveState()
    _loadGroups()
    _log('initialized v1.0.3 (server: %s)' % _serverURL())
    if BigWorld.player() is not None:
        _log('already in lobby')
        BigWorld.callback(5.0, _tryRegister)


BigWorld.callback(10.0, _initialize)
