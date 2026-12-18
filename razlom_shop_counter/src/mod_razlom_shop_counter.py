# -*- coding: utf-8 -*-
# mod_razlom_shop_counter.py
# Razlom shop bulk-buy panel: talks to ingameshop.tanki.su the same way the
# official shop page does (Authorization: Basic <oauth token>, /api/settings,
# purchase POST {prices, amount, transaction_id}) and exposes a local HTML
# panel with a quantity stepper for every product priced in razlom_coin /
# razlomsupercoin. Purchases are real, user-triggered and server-validated.
# v0.2.0: direct API panel (page patch via web_cache proved ineffective).
import os
import json
import zlib
import uuid
import random
import traceback
import BigWorld
from gui.Scaleform.framework.entities.View import View

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass

TAG = 'RZL_SHOP'
API_URL = 'https://ingameshop.tanki.su'
PANEL_PORT = 38214
DUMP_DIR = r'C:\Games\Tanki\razlom_shop_dump'
RAZLOM_CURRENCIES = ('razlom_coin', 'razlomsupercoin')
MAX_BATCH = 20
SINGLE_DELAY = 1.2

_STATE = {
    'token': None,
    'session': {},
    'cookies': {},
    'settings': None,
    'products': [],
    'balance': None,
    'busy': False,
    'last_result': None,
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
        raw = None
        try:
            body = response.body
            raw = body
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
        callback(data, status, respHeaders, raw)

    header_tuples = tuple('%s: %s' % (k, v) for k, v in headers.iteritems() if v)
    args = [header_tuples, 30.0, method]
    if post_data is not None:
        args.append(json.dumps(post_data))
    try:
        BigWorld.fetchURL(url, onResponse, *args)
    except Exception:
        _log('fetchURL failed: %s' % traceback.format_exc()[-500:])
        callback(None, -1, {}, None)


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


# ============================== shop data ===================================

def _refreshSettings(onDone):
    _fetchJSON(API_URL + '/api/settings', 'GET', _apiHeaders(), None, _onSettings(onDone))


def _onSettings(onDone):
    def handler(data, status, respHeaders=None, raw=None):
        _log('settings status=%s' % status)
        _absorbCookies(respHeaders or {})
        if data is not None:
            _STATE['settings'] = data
            _dump('settings.json', data)
        else:
            _log('settings body is not JSON (status=%s)' % status)
        onDone()
    return handler


def _authLogin(onDone):
    _fetchJSON(API_URL + '/auth/login', 'POST', _apiHeaders(), {'csrftoken': None}, _onAuth(onDone))


def _onAuth(onDone):
    def handler(data, status, respHeaders=None, raw=None):
        _log('auth status=%s' % status)
        _dump('auth.json', data)
        _dump('auth_headers.json', respHeaders or {})
        _absorbCookies(respHeaders or {})
        onDone()
    return handler


def _razlomCollectionHrefs():
    hrefs = []
    settings = _STATE['settings']
    try:
        categories = (((settings or {}).get('data') or {}).get('extension') or {}).get('categories') or []
        for category in categories:
            raw = json.dumps(category, ensure_ascii=False).lower()
            if 'razlom' not in raw and 'portal_category' != category.get('techname'):
                continue
            for pc in category.get('product_categories') or []:
                href = ((pc.get('links') or {}).get('collection') or {}).get('href')
                if href and href not in hrefs:
                    hrefs.append((pc.get('techname') or 'cat', href))
            break
    except Exception:
        _log('categories parse error: %s' % traceback.format_exc()[-300:])
    return hrefs


def _loadCollections(onDone, index=0):
    hrefs = _STATE.get('collection_hrefs')
    if not hrefs:
        hrefs = _razlomCollectionHrefs()
        _STATE['collection_hrefs'] = hrefs
    if index >= len(hrefs):
        _log('collections done: %d products' % len(_STATE['products']))
        onDone()
        return
    techname, href = hrefs[index]
    _log('collection %d/%d: %s' % (index + 1, len(hrefs), href))
    _fetchJSON(API_URL + href, 'GET', _apiHeaders(), None, _onCollection(techname, onDone, index))


def _onCollection(techname, onDone, index):
    def handler(data, status, respHeaders=None, raw=None):
        _log('collection %s status=%s' % (techname, status))
        _absorbCookies(respHeaders or {})
        if data is not None:
            _dump('products_%s.json' % techname, data)
            found = _extractProducts(data)
            _log('collection %s: +%d razlom products' % (techname, len(found)))
            _STATE['products'] = _mergeProducts(_STATE['products'], found)
        _loadCollections(onDone, index + 1)
    return handler


def _mergeProducts(base, extra):
    seen = set(str(p['code']) for p in base)
    for p in extra:
        if str(p['code']) not in seen:
            base.append(p)
            seen.add(str(p['code']))
    return base


def _refreshBalance():
    _fetchJSON(API_URL + '/api/account_balance', 'GET', _apiHeaders(), None, _onBalance)


def _onBalance(data, status, respHeaders=None, raw=None):
    _log('balance status=%s' % status)
    _absorbCookies(respHeaders or {})
    if data is not None:
        _STATE['balance'] = data
        _dump('account_balance.json', data)


def _publicBalance():
    result = {}
    balance = _STATE['balance']
    if isinstance(balance, dict):
        payload = balance.get('data') if isinstance(balance.get('data'), dict) else balance
        for key, value in payload.iteritems():
            key_l = str(key).lower()
            if 'razlom' not in key_l:
                continue
            if isinstance(value, dict):
                for sub in ('count', 'amount', 'value'):
                    if sub in value:
                        value = value[sub]
                        break
            if isinstance(value, (int, float)):
                result[key] = value
    return result


def _dump(name, data):
    try:
        if not os.path.isdir(DUMP_DIR):
            os.makedirs(DUMP_DIR)
        with open(os.path.join(DUMP_DIR, name), 'wb') as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8'))
        _log('dumped %s' % name)
    except Exception:
        _log('dump error: %s' % traceback.format_exc()[-300:])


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


def _extractProducts(data):
    found = []
    _walkProducts(data, found)
    products = []
    seen = set()
    for node in found:
        code = node.get('productCode') or node.get('code') or node.get('id')
        price = node.get('price') or {}
        currency = price.get('currency') or price.get('code')
        if currency not in RAZLOM_CURRENCIES:
            continue
        key = str(code)
        if key in seen:
            continue
        seen.add(key)
        links = node.get('links') or {}
        buy = links.get('buy') or {}
        products.append({
            'code': code,
            'name': _productName(node),
            'currency': currency,
            'price': price.get('value') or price.get('amount'),
            'raw_price': price,
            'buy_href': buy.get('href') or '',
            'buy_method': (buy.get('method') or 'POST').upper(),
            'links': links,
            'limited_quantity': node.get('limited_quantity'),
            'isVariable': node.get('isVariable'),
            'variableAmount': node.get('variableAmount'),
        })
    return products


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


# ============================== purchase ====================================

def _txId():
    try:
        return str(uuid.uuid4())
    except Exception:
        return '%032x' % random.getrandbits(128)


def _doBuyQueued(code, count):
    BigWorld.callback(0, lambda: _buyPipeline(code, int(count)))


def _buyPipeline(code, count):
    if _STATE['busy']:
        _STATE['last_result'] = {'ok': False, 'message': 'Другая покупка ещё выполняется'}
        return
    product = None
    for p in _STATE['products']:
        if str(p['code']) == str(code):
            product = p
            break
    if product is None or not product['buy_href']:
        _STATE['last_result'] = {'ok': False, 'message': 'Товар не найден или нет ссылки покупки (обнови каталог)'}
        return
    count = max(1, min(MAX_BATCH, count))
    _STATE['busy'] = True
    _log('buy %s x%d via %s' % (code, count, product['buy_href']))
    if count > 1:
        # AGATE rejects batch orders for razlom products (HTTP 500) - buy one by one
        _STATE['last_result'] = {'ok': None, 'message': 'Покупка %s x%d (по одной)...' % (product['name'], count)}
        _pushSwf()
        _buySingles(product, count)
        return
    _STATE['last_result'] = {'ok': None, 'message': 'Покупка %s x1 ...' % product['name']}
    _pushSwf()
    payload = {
        'prices': [{
            'code': product['currency'],
            'amount': (product['price'] or 0) * count,
            'item_type': 'entitlement' if product['currency'] == 'razlomsupercoin' else 'currency',
        }],
        'amount': count,
        'transaction_id': _txId(),
        'csrftoken': _STATE['cookies'].get('mt_shop_csrftoken'),
    }
    _log('buy payload: %s' % json.dumps(payload))
    _fetchJSON(API_URL + product['buy_href'], product['buy_method'], _apiHeaders(), payload, _onBuyResponse(product, count))


def _onBuyResponse(product, count):
    def handler(data, status, respHeaders=None, raw=None):
        _absorbCookies(respHeaders or {})
        _log('buy status=%s body=%s' % (status, json.dumps(data, ensure_ascii=False)[:600] if data else data))
        ok = status in (200, 201) and (data is None or not _buyFailed(data))
        if ok:
            _STATE['last_result'] = {'ok': True, 'message': 'Куплено: %s x%d' % (product['name'], count)}
            _STATE['busy'] = False
            _refreshBalance()
            _pushSwf()
            return
        if status not in (200, 201, 400, 401):
            _dump('buy_debug.json', {'status': status, 'headers': respHeaders or {}, 'raw_repr': repr(raw)[:2000] if raw else None, 'data': data})
        # batch rejected -> sequential single purchases (as manual repeats)
        _log('batch failed (status=%s), falling back to single purchases' % status)
        _STATE['last_result'] = {'ok': None, 'message': 'Пачка отклонена (%s), покупаю по одной...' % status}
        _pushSwf()
        _buySingles(product, count)
    return handler


def _buyFailed(data):
    if isinstance(data, dict):
        err = data.get('error_code') or data.get('code') or data.get('agate_result_code')
        if err and err not in ('OK', 'NONE'):
            return True
        if data.get('success') is False:
            return True
    return False


def _buySingles(product, count):
    results = {'done': 0, 'failed': 0, 'last_status': None}

    def step(remaining):
        if remaining <= 0:
            _STATE['busy'] = False
            if results['failed']:
                _STATE['last_result'] = {'ok': results['done'] > 0,
                                         'message': 'Готово: %d куплено, %d неудачно (последний статус %s)' % (
                                             results['done'], results['failed'], results['last_status'])}
            else:
                _STATE['last_result'] = {'ok': True, 'message': 'Куплено по одному: %d шт' % results['done']}
            _refreshBalance()
            _pushSwf()
            return
        payload = {
            'prices': [{
                'code': product['currency'],
                'amount': product['price'] or 0,
                'item_type': 'entitlement' if product['currency'] == 'razlomsupercoin' else 'currency',
            }],
            'amount': 1,
            'transaction_id': _txId(),
            'csrftoken': _STATE['cookies'].get('mt_shop_csrftoken'),
        }

        def onResponse(data, status, respHeaders=None, raw=None):
            _absorbCookies(respHeaders or {})
            results['last_status'] = status
            ok = status in (200, 201) and (data is None or not _buyFailed(data))
            if ok:
                results['done'] += 1
                _log('single %d/%d OK' % (results['done'], count))
            else:
                results['failed'] += 1
                _log('single FAILED status=%s body=%s' % (status, json.dumps(data, ensure_ascii=False)[:400] if data else data))
                if status not in (200, 201, 400, 401):
                    _dump('buy_debug.json', {'status': status, 'headers': respHeaders or {}, 'raw_repr': repr(raw)[:2000] if raw else None, 'data': data})
                if results['failed'] >= 2 and results['done'] == 0:
                    _STATE['busy'] = False
                    _STATE['last_result'] = {'ok': False, 'message': 'Сервер отклонил покупку (статус %s), стоп' % status}
                    _pushSwf()
                    return
            BigWorld.callback(SINGLE_DELAY, lambda: step(remaining - 1))

        _fetchJSON(API_URL + product['buy_href'], product['buy_method'], _apiHeaders(), payload, onResponse)

    step(count)


# ================================ panel =====================================

_PANEL_HTML = u"""<!doctype html><html><head><meta charset="utf-8"><title>Razlom Shop Counter</title>
<style>
body{background:#171310;color:#e8ddc8;font-family:'Segoe UI',Arial,sans-serif;margin:0;padding:14px}
h2{margin:4px 0 10px;color:#ffb64f}
.hint{color:#9b8d70;font-size:12px;margin-bottom:10px}
.item{background:#221c15;border:1px solid #3a2f1e;border-radius:8px;padding:8px 12px;margin-bottom:8px;
display:flex;justify-content:space-between;align-items:center;gap:10px}
.name{font-size:14px;font-weight:bold}
.meta{font-size:12px;color:#9b8d70}
.price{color:#ffb64f;white-space:nowrap}
button{background:#5a3d1e;border:1px solid #7a5230;color:#ffd9a8;border-radius:6px;padding:6px 14px;
font-size:13px;cursor:pointer}
button:hover{background:#6f4c24}
button:disabled{opacity:.4;cursor:default}
input{width:52px;background:#171310;border:1px solid #3a2f1e;color:#e8ddc8;border-radius:6px;
padding:5px 6px;font-size:13px;text-align:center}
.status{padding:8px 4px;color:#9b8d70;font-size:12px;min-height:18px}
.status.err{color:#ff8f6b}
.status.ok{color:#9fd894}
#balance{float:right;color:#ffb64f;font-size:13px}
</style></head><body>
<h2>&#128683; Разлом: закупка с счётчиком <span id="balance"></span></h2>
<div class="hint">Количество &mdash; сколько купить за один заказ (до 20). Если сервер не берёт пачкой, мод сам купит по одной нужное число раз. <button onclick="refreshCatalog()">&#8635; Обновить каталог</button> <button onclick="runTests()">&#9889; Тест API</button></div>
<div id="list">Загрузка...</div>
<div class="status" id="status"></div>
<script>
var products=[];
function money(v){return (v===null||v===undefined)?'?':v;}
function render(){
 var el=document.getElementById('list');
 if(!products.length){el.innerHTML='<div class="hint">Нет товаров за монеты Разлома (или каталог ещё не загружен).</div>';return;}
 var h='';
 for(var i=0;i<products.length;i++){var p=products[i];
  h+='<div class="item"><div><div class="name">'+p.name+'</div>'+
     '<div class="meta">'+(p.code||'')+'</div></div>'+
     '<div class="price">'+money(p.price)+' '+p.currency+'</div>'+
     '<div><input id="n'+i+'" type="number" min="1" max="20" value="1">'+
     '<button onclick="buy('+i+')">Купить</button></div></div>';
 }
 el.innerHTML=h;
}
function buy(i){
 var p=products[i], n=parseInt(document.getElementById('n'+i).value)||1;
 if(n<1||n>20){setStatus('Количество от 1 до 20','err');return;}
 if(!confirm('Купить '+n+' x '+p.name+' по '+p.price+' '+p.currency+'?'))return;
 setStatus('Отправляю заказ...');
 fetch('/api/buy',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({code:p.code,count:n})}).then(function(){pollStatus();});
}
function refreshCatalog(){setStatus('Обновляю каталог...');fetch('/api/refresh',{method:'POST'}).then(function(){setTimeout(pollStatus,3000);});}
function runTests(){setStatus('Тесты API...');fetch('/api/test',{method:'POST'}).then(function(){setTimeout(pollStatus,1000);});}
function setStatus(t,cls){var s=document.getElementById('status');s.textContent=t||'';s.className='status '+(cls||'');}
function pollStatus(){
 fetch('/api/data').then(function(r){return r.json();}).then(function(d){
  var parts=[];
  for(var k in (d.balance||{})){parts.push(k.replace('razlom','')+' '+d.balance[k]);}
  document.getElementById('balance').textContent=parts.length?('Баланс: '+parts.join(' | ')):'';
  products=d.products||[];render();
  var msg='', cls='';
  if(d.last_result){msg=d.last_result.message;cls=d.last_result.ok===false?'err':(d.last_result.ok===true?'ok':'');}
  if(d.tests&&d.tests.length){
    var t=d.tests.map(function(x){return x.test+':'+x.status;}).join(', ');
    msg=(msg?msg+' | ':'')+'Тесты: '+t; if(!cls)cls='ok';
  }
  setStatus(msg,cls);
  if(d.busy|| (d.tests&&d.tests.length<6 && d.tests.length>0 && !d.testsDone)) setTimeout(pollStatus,1500);
 });
}
pollStatus();
</script></body></html>"""


def _startPanelServer():
    import threading
    from BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer

    if getattr(_startPanelServer, '_started', False):
        return
    _startPanelServer._started = True

    page = _PANEL_HTML.encode('utf-8')

    class Handler(BaseHTTPRequestHandler):

        def _send(self, code, body, ctype='application/json; charset=utf-8'):
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                if self.path.startswith('/api/data'):
                    payload = {
                        'ok': _STATE['settings'] is not None,
                        'products': _publicProducts(),
                        'balance': _publicBalance(),
                        'busy': _STATE['busy'],
                        'last_result': _STATE['last_result'],
                        'tests': _STATE.get('test_results'),
                    }
                    self._send(200, json.dumps(payload, ensure_ascii=False).encode('utf-8'))
                else:
                    self._send(200, page, 'text/html; charset=utf-8')
            except Exception:
                _log('panel GET error: %s' % traceback.format_exc()[-300:])

        def do_POST(self):
            try:
                length = int(self.headers.getheader('content-length') or 0)
                raw = self.rfile.read(length) if length else '{}'
                req = json.loads(raw)
                if self.path.startswith('/api/buy'):
                    _doBuyQueued(req.get('code'), req.get('count') or 1)
                    self._send(200, b'{"queued":true}')
                elif self.path.startswith('/api/test'):
                    BigWorld.callback(0, _runApiTests)
                    self._send(200, b'{"queued":true}')
                elif self.path.startswith('/api/refresh'):
                    BigWorld.callback(0, _bootstrap)
                    self._send(200, b'{"queued":true}')
                else:
                    self._send(404, b'{}')
            except Exception:
                _log('panel POST error: %s' % traceback.format_exc()[-300:])

        def log_message(self, *args):
            pass

    class ThreadedHTTPServer(HTTPServer):
        daemon_threads = True

    def httpLoop():
        try:
            server = ThreadedHTTPServer(('127.0.0.1', PANEL_PORT), Handler)
            _log('panel server listening on http://127.0.0.1:%d/' % PANEL_PORT)
            server.serve_forever()
        except Exception:
            _log('panel server error: %s' % traceback.format_exc()[-400:])

    thread = threading.Thread(target=httpLoop)
    thread.setDaemon(True)
    thread.start()


def _publicProducts():
    out = []
    for p in _STATE['products']:
        out.append({
            'code': p['code'],
            'name': p['name'],
            'price': p['price'],
            'currency': p['currency'],
        })
    return out


_API_TESTS = [
    ('auth_login_post', '/auth/login', 'POST', {'csrftoken': None}),
    ('buy_get', '/api/products/items/razlom26_ing_silver10k/buy', 'GET', None),
    ('buy_post_tiny', '/api/products/items/razlom26_ing_silver10k/buy', 'POST', {'amount': 1}),
    ('nonexistent_product_post', '/api/products/items/razlom26_nonexistent/buy', 'POST',
     {'prices': [{'code': 'razlom_coin', 'amount': 25.0, 'item_type': 'currency'}], 'amount': 1}),
    ('categories_get', '/api/products/items/razlom26_ing_silver10k/categories', 'GET', None),
]


def _runApiTests(*args):
    results = []
    _STATE['test_results'] = results

    def run(idx):
        if idx >= len(_API_TESTS):
            _dump('test_results.json', results)
            return
        name, path, method, body = _API_TESTS[idx]
        _log('TEST %s start' % name)

        def handler(data, status, respHeaders=None, raw=None):
            results.append({'test': name, 'status': status,
                            'data': str(data)[:150], 'raw': repr(raw)[:150],
                            'hdr_keys': ', '.join((respHeaders or {}).keys())[:120]})
            _log('TEST %s -> %s' % (name, status))
            BigWorld.callback(0.3, lambda: run(idx + 1))

        _fetchJSON(API_URL + path, method, _apiHeaders(), body, handler)

    run(0)


# =============================== bootstrap ==================================

def _openPanel(*args):
    if _openSwfPanel():
        return
    try:
        import os
        os.startfile('http://127.0.0.1:%d/' % PANEL_PORT)
        _log('panel opened in native browser (fallback)')
    except Exception:
        _log('startfile failed: %s' % traceback.format_exc()[-300:])


# ============================ swf panel (native, in-game) ===================

_SWF_VIEW = [None]
_SWF_ALIAS = 'RazlomShopPanel'
_BALANCE_LABELS = {'razlom_coin': 'Монеты', 'razlomsupercoin': 'Сердца'}


def _swfBalance():
    out = {}
    for key, value in _publicBalance().iteritems():
        out[_BALANCE_LABELS.get(key, key)] = value
    return out


def _buildPanelPayload():
    status = ''
    if _STATE['last_result']:
        status = _STATE['last_result'].get('message') or ''
    return {
        'products': _publicProducts(),
        'balance': _swfBalance(),
        'status': status,
        'busy': _STATE['busy'],
    }


def _pushSwf():
    view = _SWF_VIEW[0]
    if view is not None:
        try:
            view.as_setDataS(_buildPanelPayload())
        except Exception:
            pass
    return


class _RazlomShopPanelMeta(View):
    def onBuy(self, code, count):
        self._printOverrideError('onBuy')
        return

    def onRefreshCatalog(self):
        self._printOverrideError('onRefreshCatalog')
        return

    def onClosePanel(self):
        self._printOverrideError('onClosePanel')
        return

    def as_setDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setData(data)
        return


class RazlomShopPanelView(_RazlomShopPanelMeta):

    def _populate(self):
        super(RazlomShopPanelView, self)._populate()
        _SWF_VIEW[0] = self
        BigWorld.callback(2.0, self._initialPush)
        return

    def _initialPush(self, attempt=0):
        if _SWF_VIEW[0] is not self:
            return
        try:
            self.as_setDataS(_buildPanelPayload())
            _log('swf panel data push ok (attempt %d)' % (attempt + 1))
            return
        except Exception:
            _log('swf push attempt %d failed: %s' % (attempt + 1, traceback.format_exc()[-200:]))
        if attempt < 5:
            BigWorld.callback(2.0, lambda: self._initialPush(attempt + 1))
        return

    def _dispose(self):
        if _SWF_VIEW[0] is self:
            _SWF_VIEW[0] = None
        super(RazlomShopPanelView, self)._dispose()
        return

    def onBuy(self, code, count):
        _log('swf buy: %s x%s' % (code, count))
        _doBuyQueued(code, count)
        return

    def onRefreshCatalog(self):
        BigWorld.callback(0, _bootstrap)
        return

    def onClosePanel(self):
        try:
            self.destroy()
        except Exception:
            _log('swf close error: %s' % traceback.format_exc()[-300:])
        return


def _registerSwfView():
    if getattr(_registerSwfView, '_done', False):
        return True
    try:
        from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, ScopeTemplates
        from frameworks.wulf import WindowLayer
        settings = ViewSettings(_SWF_ALIAS, RazlomShopPanelView, 'razlomShopPanel.swf',
            WindowLayer.WINDOW, None, ScopeTemplates.DEFAULT_SCOPE)
        g_entitiesFactories.addSettings(settings)
        _registerSwfView._done = True
        _log('swf view registered')
        return True
    except Exception:
        if 'already added' in traceback.format_exc():
            _registerSwfView._done = True
            return True
        _log('swf view registration failed: %s' % traceback.format_exc()[-400:])
        return False


_SWF_REG_ATTEMPTS = [0]


def _tryRegisterSwf():
    if _registerSwfView():
        return
    if _SWF_REG_ATTEMPTS[0] < 40:
        _SWF_REG_ATTEMPTS[0] += 1
        BigWorld.callback(5.0, _tryRegisterSwf)


def _openSwfPanel(*args):
    try:
        from gui.shared.personality import ServicesLocator
        from gui.app_loader.settings import APP_NAME_SPACE
        from gui.Scaleform.framework.managers.loaders import SFViewLoadParams
        app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
        if app is None:
            _log('swf open failed: no lobby app')
            return False
        app.loadView(SFViewLoadParams(_SWF_ALIAS))
        _log('swf panel opened')
        return True
    except Exception:
        _log('swf open error: %s' % traceback.format_exc()[-300:])
        return False


def _registerModsList():
    try:
        from gui.modsListApi import g_modsListApi
        g_modsListApi.addModification(id='razlom_shop_counter', name='Разлом: закупка с счётчиком',
            description='Панель закупки товаров за монеты Разлома с счётчиком количества',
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


def _bootstrap(*args):
    _STATE['collection_hrefs'] = None
    if _STATE['token'] is None:
        _getToken(_onToken)
        return
    _authLogin(lambda: _refreshSettings(_afterSettings))


def _afterSettings():
    _loadCollections(_afterCatalog)


def _afterCatalog():
    _refreshBalance()
    _log('catalog ready: %d products' % len(_STATE['products']))
    _pushSwf()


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
    if not _STATE['products']:
        BigWorld.callback(30.0, _kick)
    _startPanelServer()
    _tryRegisterSwf()
    _REG_ATTEMPTS[0] = 0
    BigWorld.callback(8.0, _tryRegister)


def _onAccountBecomePlayer(*args):
    _kick()


try:
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
except Exception:
    pass

# Lobby fallback: the panel is used from the hangar.
BigWorld.callback(12.0, _kick)
