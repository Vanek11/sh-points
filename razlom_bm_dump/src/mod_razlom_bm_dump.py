# -*- coding: utf-8 -*-
# mod_razlom_bm_dump.py
# Black Market read-only dumper (research). No purchases, no UI.
#  1) black_market_config from server settings (schedule: offerLaunchSchedule,
#     specialPhaseSchedule, startTime/finishTime, isEnabled/isPaused);
#  2) ingameshop.tanki.su: /api/settings + all event_market* collections
#     (+ random_goods / vehicles_container / unified_trade_in if present)
#     with the same client-token auth as razlom.shop.counter;
#  3) /api/account_balance.
# Dumps to <game>/bm_dump/, log tag RZL_BM in python.log.
import os
import json
import zlib
import traceback
import BigWorld

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass

TAG = 'RZL_BM'
API_URL = 'https://ingameshop.tanki.su'
DUMP_DIR = r'C:\Games\Tanki\bm_dump'
EXTRA_TECHNAMES = ('random_goods', 'vehicles_container', 'unified_trade_in')
VEHICLE_TYPE_PREFIX = 'vehicle/'

_STATE = {
    'token': None,
    'session': {},
    'cookies': {},
    'settings': None,
    'config_dumped': False,
    'shop_done': False,
}


def _log(message):
    LOG_NOTE('%s: %s' % (TAG, message))


# ============================== http transport ==============================

def _responseHeaders(response):
    try:
        return response.getHeaders()
    except Exception:
        pass
    try:
        return response.headers()
    except Exception:
        return {}


def _fetchJSON(url, method, headers, post_data, callback):
    def onResponse(response):
        data = None
        try:
            body = response.body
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
            respHeaders = dict(_responseHeaders(response) or {})
        except Exception:
            respHeaders = {}
        callback(data, status, respHeaders)

    header_tuples = tuple('%s: %s' % (k, v) for k, v in headers.iteritems() if v)
    args = [header_tuples, 30.0, method]
    if post_data is not None:
        args.append(json.dumps(post_data))
    try:
        BigWorld.fetchURL(url, onResponse, *args)
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-500:])
        callback(None, -1, {})


def _apiHeaders(withAuth=True):
    headers = {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Accept-Language': 'ru',
        'Origin': 'https://shop-ru-cdn.lesta.ru',
        'Referer': 'https://shop-ru-cdn.lesta.ru/portal_category',
    }
    if withAuth and _STATE['token']:
        headers['Authorization'] = 'Basic %s' % _STATE['token']
    for key, value in _STATE['session'].iteritems():
        if value:
            headers[key] = value
    if _STATE['cookies']:
        headers['Cookie'] = '; '.join('%s=%s' % (k, v) for k, v in _STATE['cookies'].iteritems())
    return headers


def _absorbCookies(respHeaders):
    import re as _re
    raw = respHeaders.get('Set-Cookie') or respHeaders.get('set-cookie')
    if not raw:
        return
    items = raw if isinstance(raw, (list, tuple)) else [raw]
    for chunk in items:
        chunk = str(chunk)
        if 'Set-Cookie' in chunk and chunk.count('Set-Cookie') > 1:
            chunk = _re.sub(r'[Ss]et-[Cc]ookie:\s*', '\n', chunk)
        parts = _re.split(r',\s*(?=[A-Za-z][A-Za-z0-9_-]{1,40}=)', chunk)
        for part in parts:
            part = part.strip()
            if not part or '=' not in part:
                continue
            first = part.split(';')[0].strip()
            if '=' not in first:
                continue
            name, value = first.split('=', 1)
            name = name.strip()
            if name.lower() in ('path', 'domain', 'expires', 'max-age', 'secure',
                                'httponly', 'samesite', 'comment', 'version'):
                continue
            if name and value:
                _STATE['cookies'][name] = value
    if _STATE['cookies']:
        _log('cookies: %s' % ', '.join(_STATE['cookies'].keys()))


# ================================= token ====================================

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
                onDone(str(tokenData.accessToken))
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
        token = str(getattr(tokenData, 'accessToken', '') or tokenData or '')
        if token:
            onDone(token)
        else:
            _log('token requester returned empty token')
            onDone(None)
    except Exception:
        _log('token requester error: %s' % traceback.format_exc()[-500:])
        onDone(None)


# ================================= dumps ====================================

def _dump(name, data):
    try:
        if not os.path.isdir(DUMP_DIR):
            os.makedirs(DUMP_DIR)
        with open(os.path.join(DUMP_DIR, name), 'wb') as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8'))
        _log('dumped %s' % name)
    except Exception:
        _log('dump error: %s' % traceback.format_exc()[-300:])


def _toJson(value):
    try:
        def conv(v):
            if v is None or isinstance(v, (bool, int, float, basestring)):
                return v
            if isinstance(v, dict):
                return dict((str(k), conv(x)) for k, x in v.iteritems())
            if isinstance(v, (list, tuple)):
                return [conv(x) for x in v]
            if hasattr(v, '_asdict'):
                return dict((str(k), conv(x)) for k, x in v._asdict().iteritems())
            val = getattr(v, 'value', None)
            if isinstance(val, basestring):
                return val
            return repr(v)
        return conv(value)
    except Exception:
        return repr(value)


# ========================= black market config (server settings) =============

def _dumpBMConfig(attempt=0):
    if _STATE['config_dumped']:
        return
    try:
        from helpers import dependency
        from skeletons.gui.lobby_context import ILobbyContext
        ss = dependency.instance(ILobbyContext).getServerSettings()
        if ss is None:
            raise Exception('server settings not ready')
        cfg = getattr(ss, 'blackMarketConfig', None)
        if cfg is None:
            raise Exception('blackMarketConfig property missing')
        data = _toJson(cfg)
        _dump('black_market_config.json', data)
        _log('bm config: enabled=%s paused=%s start=%s finish=%s offers=%s phases=%s' % (
            data.get('isEnabled'), data.get('isPaused'), data.get('startTime'),
            data.get('finishTime'),
            (data.get('offerLaunchSchedule') or [])[:6] if isinstance(data.get('offerLaunchSchedule'), list) else data.get('offerLaunchSchedule'),
            (data.get('specialPhaseSchedule') or {}).keys() if isinstance(data.get('specialPhaseSchedule'), dict) else data.get('specialPhaseSchedule')))
        _STATE['config_dumped'] = True
        return
    except Exception:
        _log('bm config attempt %d: %s' % (attempt, traceback.format_exc()[-200:]))
    if attempt < 6:
        BigWorld.callback(15.0, lambda: _dumpBMConfig(attempt + 1))


# ============================== shop data ====================================

def _authLogin(onDone):
    _fetchJSON(API_URL + '/auth/login', 'POST', _apiHeaders(), {'csrftoken': None},
               lambda data, status, hdrs: _onAuth(data, status, hdrs, onDone))


def _onAuth(data, status, respHeaders, onDone):
    _log('auth status=%s' % status)
    _absorbCookies(respHeaders or {})
    onDone()


def _refreshSettings(onDone):
    _fetchJSON(API_URL + '/api/settings', 'GET', _apiHeaders(), None,
               lambda data, status, hdrs: _onSettings(data, status, hdrs, onDone))


def _onSettings(data, status, respHeaders, onDone):
    _log('settings status=%s' % status)
    _absorbCookies(respHeaders or {})
    if data is not None:
        _STATE['settings'] = data
        _dump('settings.json', data)
    onDone()


def _bmCollectionTechnames():
    names = []
    settings = _STATE['settings']
    try:
        cats = (((settings or {}).get('data') or {}).get('extension') or {}).get('categories') or []
        for c in cats:
            cat_tn = c.get('techname') or ''
            for pc in c.get('product_categories') or []:
                tn = pc.get('techname') or ''
                hit = (cat_tn.startswith('event_market') or tn.startswith('event_market') or
                       cat_tn in EXTRA_TECHNAMES or tn in EXTRA_TECHNAMES)
                if hit and tn and tn not in names:
                    names.append(tn)
    except Exception:
        _log('categories parse error: %s' % traceback.format_exc()[-300:])
    return names


def _loadCollections(names, index=0):
    if index >= len(names):
        _log('collections done')
        _STATE['shop_done'] = True
        return
    tn = names[index]
    _log('collection %d/%d: %s' % (index + 1, len(names), tn))
    _fetchJSON(API_URL + '/api/products/' + tn, 'GET', _apiHeaders(), None,
               lambda data, status, hdrs: _onCollection(tn, names, index, data, status, hdrs))


def _onCollection(tn, names, index, data, status, respHeaders):
    _log('collection %s status=%s' % (tn, status))
    _absorbCookies(respHeaders or {})
    if data is not None:
        _dump('products_%s.json' % tn, data)
        found = _extractVehicles(data)
        if found:
            _dump('bm_products_%s.json' % tn, found)
            _log('collection %s: %d vehicle products' % (tn, len(found)))
    BigWorld.callback(0.3, lambda: _loadCollections(names, index + 1))


def _walkProducts(node, out):
    if isinstance(node, dict):
        price = node.get('price')
        if price is not None and isinstance(price, dict) and ('links' in node or 'productCode' in node or 'code' in node):
            out.append(node)
        for value in node.itervalues():
            _walkProducts(value, out)
    elif isinstance(node, (list, tuple)):
        for value in node:
            _walkProducts(value, out)


def _productName(node):
    for key in ('name', 'title', 'localizedName'):
        value = node.get(key)
        if isinstance(value, basestring) and value:
            return value
        if isinstance(value, dict):
            for sub in ('ru', 'RU', 'default'):
                if value.get(sub):
                    return value[sub]
    descriptions = node.get('descriptions')
    if isinstance(descriptions, list) and descriptions:
        first = descriptions[0]
        if isinstance(first, dict) and isinstance(first.get('value'), basestring):
            return first['value']
    return str(node.get('productCode') or node.get('code') or node.get('id') or '?')


def _extractVehicles(data):
    found = []
    nodes = []
    _walkProducts(data, nodes)
    for node in nodes:
        items = node.get('items') or []
        is_vehicle = False
        for item in items:
            if isinstance(item, dict):
                itype = str(item.get('type') or '')
                if itype.startswith(VEHICLE_TYPE_PREFIX) or 'vehCD' in item or 'vehicleCD' in item:
                    is_vehicle = True
        if not is_vehicle:
            for key in ('vehicleCD', 'vehCD', 'vehicleCd'):
                if key in node:
                    is_vehicle = True
        if not is_vehicle:
            continue
        price = node.get('price') or {}
        links = node.get('links') or {}
        found.append({
            'code': node.get('productCode') or node.get('code') or node.get('id'),
            'name': _productName(node),
            'currency': price.get('currency') or price.get('code'),
            'price': price.get('value') or price.get('amount'),
            'raw_price': price,
            'items': items,
            'limited_quantity': node.get('limited_quantity'),
            'isVariable': node.get('isVariable'),
            'variableAmount': node.get('variableAmount'),
            'links': links,
        })
    return found


def _refreshBalance():
    _fetchJSON(API_URL + '/api/account_balance', 'GET', _apiHeaders(), None,
               lambda data, status, hdrs: _onBalance(data, status, hdrs))


def _onBalance(data, status, respHeaders):
    _log('balance status=%s' % status)
    _absorbCookies(respHeaders or {})
    if data is not None:
        _dump('account_balance.json', data)


# =============================== bootstrap ===================================

def _bootstrap(*args):
    _log('bootstrap: dump bm config + shop catalog')
    _dumpBMConfig()
    if _STATE['token'] is None:
        _getToken(_onToken)
        return
    _authLogin(lambda: _refreshSettings(_afterSettings))


def _afterSettings():
    names = _bmCollectionTechnames()
    _log('bm collections: %s' % ', '.join(names))
    _loadCollections(names)


def _afterCatalog():
    _refreshBalance()
    _log('catalog ready')


def _onToken(token):
    if not token:
        _log('no token, retry in 10s')
        BigWorld.callback(10.0, _bootstrap)
        return
    _STATE['token'] = token
    _log('token acquired (len=%d)' % len(token))
    _authLogin(lambda: _refreshSettings(_afterSettings))


def _kick(*args):
    _bootstrap()
    _log('loaded v0.1.0')


def _onAccountBecomePlayer(*args):
    BigWorld.callback(8.0, _kick)


try:
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
except Exception:
    pass
