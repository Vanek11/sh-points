# -*- coding: utf-8 -*-
# validate_and_pull.py - validate the memory-found JWT against ingameshop/WGCG
# and pull black market data. Tokens stay on disk, never printed.
import io
import json
import re
import ssl
import urllib.request
import gzip

OUT = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research'
TOKENS_FILE = OUT + r'\tokens_found.txt'

ssl_ctx = ssl.create_default_context()
HDRS_BASE = {
    'Accept': 'application/json',
    'Accept-Language': 'ru',
    'Accept-Encoding': 'identity',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
}


def request(url, method='GET', headers=None, body=None):
    hdrs = dict(HDRS_BASE)
    if headers:
        hdrs.update(headers)
    data = body.encode('utf-8') if body is not None else None
    if data is not None:
        hdrs.setdefault('Content-Type', 'application/json')
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=20, context=ssl_ctx)
        raw = resp.read()
        if resp.headers.get('Content-Encoding') == 'gzip':
            raw = gzip.decompress(raw)
        cookies = resp.headers.get_all('Set-Cookie') or []
        return resp.status, raw, cookies
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            if e.headers.get('Content-Encoding') == 'gzip':
                raw = gzip.decompress(raw)
        except Exception:
            pass
        return e.code, raw, e.headers.get_all('Set-Cookie') or []
    except Exception as e:
        return -1, str(e).encode('utf-8'), []


def load_tokens():
    raw = io.open(TOKENS_FILE, encoding='utf-8').read()
    toks = []
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith('len='):
            continue
        if line.startswith('eyJ'):
            toks.append(line)
    return toks


def main():
    toks = load_tokens()
    print('candidates:', len(toks))
    shop_token = None
    for i, tok in enumerate(toks):
        st, raw, cookies = request('https://ingameshop.tanki.su/auth/login', 'POST',
                                   {'Authorization': 'Basic ' + tok}, '{"csrftoken":null}')
        print('ingameshop auth candidate %d: %s' % (i, st))
        if st in (200, 201):
            shop_token = tok
            break
    if not shop_token:
        print('no ingameshop-valid token')
        return

    hdrs = {'Authorization': 'Basic ' + shop_token}
    # cookie jar from auth login would be in cookies of previous response; replay via Cookie header
    st, raw, _ = request('https://ingameshop.tanki.su/api/settings', 'GET', hdrs)
    print('settings:', st, len(raw))
    if st == 200:
        io.open(OUT + r'\live_settings.json', 'wb').write(raw)

    for cat in ('auction', 'event_market_landing'):
        st, raw, _ = request('https://ingameshop.tanki.su/api/products/' + cat, 'GET', hdrs)
        print('products/%s: %s (%d bytes)' % (cat, st, len(raw)))
        if st == 200:
            io.open(OUT + r'\live_products_%s.json' % cat, 'wb').write(raw)

    # WGCG blackmarket chain
    st, raw, cookies = request('https://clientgw-ru.tanki.su/login/access_token/', 'GET',
                               {'X-Access-Token': shop_token})
    print('wgcg login: %s (%d bytes)' % (st, len(raw)))
    cookie_line = '; '.join(c.split(';')[0] for c in cookies)
    st, raw, _ = request('https://clientgw-ru.tanki.su/login/jwt/access_token/?service_scope=blackmarket',
                         'GET', {'X-Access-Token': shop_token, 'Cookie': cookie_line})
    print('wgcg jwt blackmarket: %s (%d bytes)' % (st, len(raw)))
    bm_jwt = None
    if st == 200:
        try:
            data = json.loads(raw.decode('utf-8'))
            bm_jwt = data.get('jwt') or data.get('access_token') or (data.get('data') or {}).get('jwt')
        except Exception:
            bm_jwt = None
    if bm_jwt:
        bhdrs = {'Authorization': 'Bearer ' + bm_jwt}
        if cookie_line:
            bhdrs['Cookie'] = cookie_line
        for path in ('blackmarket/api/black-key/products', 'blackmarket/api/black-key/access-info'):
            st, raw, _ = request('https://clientgw-ru.tanki.su/' + path, 'GET', bhdrs)
            name = path.replace('/', '_')
            print('%s: %s (%d bytes)' % (path, st, len(raw)))
            if st == 200:
                io.open(OUT + r'\live_%s.json' % name, 'wb').write(raw)


if __name__ == '__main__':
    main()
