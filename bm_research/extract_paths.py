# -*- coding: utf-8 -*-
# extract_paths.py - pull API path literals out of the blackmarket SPA bundle
import io
import re

BUNDLE = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research\bm_spa_bundle.js'
b = io.open(BUNDLE, encoding='utf-8', errors='replace').read()

print('=== template literals with ${var}/path ===')
pats = set()
for m in re.finditer(r'`[^`]{0,80}`', b):
    s = m.group(0)
    if '/blackmarket' in s or '${' in s and '/' in s:
        pats.add(s)
for p in sorted(pats)[:80]:
    print(p)

print()
print('=== fragments after /blackmarket/api ===')
frags = set()
for m in re.finditer(r'blackmarket/api/?[a-zA-Z0-9_/${}.-]{0,50}', b):
    frags.add(m.group(0))
for f in sorted(frags)[:60]:
    print(f)
