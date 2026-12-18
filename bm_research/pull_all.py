# -*- coding: utf-8 -*-
# pull_all.py - runs when jwt_watch captures a WGNI JWT:
#   ingameshop: /api/products/auction (all 7 days incl. future lots)
#   wgcg: blackmarket black-key products (personal garage pool) + menu
import io
import json
import os
import subprocess
import sys
import time

OUT = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research'
HIT_FILE = OUT + r'\jwt_captured.txt'


def curl(url, headers=None, method='GET', body=None, cookies=None):
    cmd = ['curl', '-s', '-m', '20', '-X', method, '-w', '\n%{http_code}']
    for k, v in (headers or {}).items():
        cmd += ['-H', '%s: %s' % (k, v)]
    if cookies:
        cmd += ['-H', 'Cookie: ' + cookies]
    if body is not None:
        cmd += ['-d', body]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if '\n' not in r.stdout:
        return -1, '', ''
    raw, code = r.stdout.rsplit('\n', 1)
    return int(code or -1), raw, r.stderr


def main():
    raw = io.open(HIT_FILE, encoding='utf-8').read().strip()
    toks = []
    for line in raw.splitlines():
        if '\t' in line:
            tag, tok = line.split('\t', 1)
            toks.append((tag, tok.strip()))
    if not toks:
        print('no tokens in file')
        return
    print('candidates:', len(toks))
    shop_tok = None
    for tag, tok in toks:
        st, body, _ = curl('https://ingameshop.tanki.su/auth/login',
                           {'Authorization': 'Basic ' + tok,
                            'Content-Type': 'application/json',
                            'Accept-Language': 'ru',
                            'Origin': 'https://shop-ru-cdn.lesta.ru'},
                           'POST', '{"csrftoken":null}')
        print('auth via %s: %s %s' % (tag, st, body[:120]))
        if st in (200, 201):
            shop_tok = tok
            break
    if not shop_tok:
        print('no valid ingameshop token')
        return
    hdrs = {'Authorization': 'Basic ' + shop_tok, 'Accept-Language': 'ru'}
    # auction collection: all lots with future windows
    for cat in ('auction', 'event_market_landing'):
        st, body, _ = curl('https://ingameshop.tanki.su/api/products/' + cat, hdrs)
        print('products/%s: %s (%db)' % (cat, st, len(body)))
        if st == 200:
            io.open(OUT + r'\live_products_%s.json' % cat, 'w', encoding='utf-8').write(body)
    # wgcg chain: session cookie then blackmarket jwt then garage products
    st, body, _ = curl('https://clientgw-ru.tanki.su/login/access_token/',
                       {'X-Access-Token': shop_tok})
    print('wgcg login: %s' % st)
    # collect set-cookie via -D would be needed; use headers dump
    r = subprocess.run(['curl', '-s', '-m', '20', '-D', '-',
                        '-H', 'X-Access-Token: ' + shop_tok,
                        'https://clientgw-ru.tanki.su/login/access_token/'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    cookies = []
    for line in (r.stdout or '').splitlines():
        if line.lower().startswith('set-cookie:'):
            cookies.append(line.split(':', 1)[1].split(';')[0].strip())
    cookie_line = '; '.join(cookies)
    print('cookies:', [c.split('=')[0] for c in cookies])
    st, body, _ = curl('https://clientgw-ru.tanki.su/login/jwt/access_token/?service_scope=blackmarket',
                       {'X-Access-Token': shop_tok}, cookies=cookie_line)
    print('bm jwt: %s (%db)' % (st, len(body)))
    bm_jwt = None
    if st == 200:
        try:
            d = json.loads(body)
            bm_jwt = d.get('jwt') or d.get('access_token') or (d.get('data') or {}).get('jwt')
        except Exception:
            pass
    if bm_jwt:
        bh = {'Authorization': 'Bearer ' + bm_jwt, 'Accept-Language': 'ru'}
        for path, name in (('blackmarket/api/black-key/products', 'garage_products'),
                           ('blackmarket/api/black-key/access-info', 'garage_access_info'),
                           ('blackmarket/api/menu', 'menu_authed')):
            st, body, _ = curl('https://clientgw-ru.tanki.su/' + path, bh, cookies=cookie_line)
            print('%s: %s (%db)' % (path, st, len(body)))
            if st == 200:
                io.open(OUT + r'\live_%s.json' % name, 'w', encoding='utf-8').write(body)
    print('done')


if __name__ == '__main__':
    main()
