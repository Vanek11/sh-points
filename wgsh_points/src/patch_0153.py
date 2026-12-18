# -*- coding: utf-8 -*-
# patch_0153.py - merge in aggregate via regroup, fresh left, scroll keep, toFixed
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) aggregate tail: regroup with groups (fixes merge lost after refresh)
old = """    target['generated_at'] = int(time.time())
    target['status'] = 'ready'
    target['error'] = None
    if not isPast:
        _saveJSON(_gamePath(_CACHE_FILE), {'v': 3, 'generated_at': target['generated_at'],
                                           'data': target,
                                           'sprints': {str(k): v for k, v in _SPRINT_DATA.items()}})"""
assert old in src, 'aggregate tail'
new = """    target['generated_at'] = int(time.time())
    target['status'] = 'ready'
    target['error'] = None
    _regroup(target)
    if not isPast:
        _saveJSON(_gamePath(_CACHE_FILE), {'v': 3, 'generated_at': target['generated_at'],
                                           'data': target,
                                           'sprints': {str(k): v for k, v in _SPRINT_DATA.items()}})"""
src = src.replace(old, new, 1)

# 2) regroup: keep fame_by_key of members summed already; ensure members dedup + preserve
old = """    for r in raw:
        gname = _groupFor(r['commander'])
        e = per.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                   'fame': 0, 'fame_by_key': {}, 'members': []})
        if r['commander'] not in e['members']:
            e['members'].append(r['commander'])"""
assert old in src, 'regroup members'
new = """    for r in raw:
        gname = _groupFor(r['commander'])
        e = per.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                   'fame': 0, 'fame_by_key': {}, 'members': []})
        if r['commander'] not in e['members']:
            e['members'].append(r['commander'])
        for m in groups.get(gname) or []:
            if m not in e['members']:
                e['members'].append(m)"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0153 ok')

# ================= AS3 =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 3) fresh text to the left (after title)
old = "         this._fresh = this.mkText(this._header, 990, 10, 180, 12, COL_DIM);"
assert old in src, 'fresh'
new = "         this._fresh = this.mkText(this._header, 230, 10, 320, 12, COL_DIM);"
src = src.replace(old, new, 1)

# 4) as_setData: preserve scroll on data updates
old = """      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         this._keepScroll = false;
         this.renderAll(data);
         this.renderSprintTabs(data);
      }"""
assert old in src, 'as_setData'
new = """      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         this._keepScroll = true;
         this.renderAll(data);
         this.renderSprintTabs(data);
      }"""
src = src.replace(old, new, 1)

# 5) rivals percents via toFixed(1)
old = """               this.mkText(this._body, 620, y, 100, 12, cwr >= 50 ? COL_POS : COL_NEG).htmlText = (Math.round(cwr * 10) / 10) + "%";"""
assert old in src, 'clan wr'
new = """               this.mkText(this._body, 620, y, 100, 12, cwr >= 50 ? COL_POS : COL_NEG).htmlText = cwr.toFixed(1) + "%";"""
src = src.replace(old, new, 1)
old = """               this.mkText(this._body, 620, y, 100, 12, ewr >= 50 ? COL_POS : COL_NEG).htmlText = (Math.round(ewr * 10) / 10) + "%";"""
assert old in src, 'elo wr'
new = """               this.mkText(this._body, 620, y, 100, 12, ewr >= 50 ? COL_POS : COL_NEG).htmlText = ewr.toFixed(1) + "%";"""
src = src.replace(old, new, 1)
old = """            totRow.htmlText = "Всего: " + totB + " боёв · " + (Math.round(1000.0 * totW / Math.max(1, totB)) / 10) + "% · ср. время " + this.fmtDur(totB > 0 ? Math.round(totD / totB) : 0);"""
assert old in src, 'total row'
new = """            totRow.htmlText = "Всего: " + totB + " боёв · " + (100.0 * totW / Math.max(1, totB)).toFixed(1) + "% · ср. время " + this.fmtDur(totB > 0 ? Math.round(totD / totB) : 0);"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0153 ok')
