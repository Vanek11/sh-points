# -*- coding: utf-8 -*-
# extract_endpoints.py - full endpoint map from blackmarket SPA bundle
import io
import re

BUNDLE = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research\bm_spa_bundle.js'
b = io.open(BUNDLE, encoding='utf-8', errors='replace').read()

print('=== ALL template literal API paths (${var}/...) ===')
pats = set()
for m in re.finditer(r'`\$\{[a-zA-Z_][a-zA-Z0-9_]*\}[^`]{0,120}`', b):
    pats.add(m.group(0))
for p in sorted(pats):
    print(p)

print()
print('=== auth_type value ===')
m = re.search(r'"auth_type"\s*:\s*"[^"]*"', b)
print(m.group(0) if m else '(in JSON, not bundle)')

print()
print('=== websocket / webbrg usage ===')
for m in re.finditer(r'.{80}webbrg.{120}', b):
    print(m.group(0))
    print('---')

print()
print('=== query param names in URLs ===')
for m in sorted(set(re.findall(r'\?[a-z_]+=', b)))[:30]:
    print(m)
