# -*- coding: utf-8 -*-
# patch_0151.py - raw projection keeps dur/enemy_id, gold conditional, fresh pos, elo diagnostics
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) raw_battles projection: keep dur + enemy_id
old = """    target['raw_battles'] = [{'time': r['time'], 'commander': r['commander'],
                              'fame': r['fame'], 'result': r['result'],
                              'enemy': r['enemy'], 'map': r['map']} for r in battleRows]"""
assert old in src, 'raw projection'
new = """    target['raw_battles'] = [{'time': r['time'], 'commander': r['commander'],
                              'fame': r['fame'], 'result': r['result'],
                              'enemy': r['enemy'], 'map': r['map'],
                              'dur': r['dur'], 'enemy_id': r['enemy_id']} for r in battleRows]"""
src = src.replace(old, new, 1)

# 2) elo diagnostics: log first response
old = """            def after(res):
                try:
                    if res['status'] == 200 and isinstance(res['data'], dict):
                        for e in res['data'].get('elo_leaderboards') or []:
                            if e.get('vehicle_level') == 10:
                                self.eloByClan[str(cid)] = e.get('elo')
                                break
                except Exception:
                    pass
                state['i'] += 1
                BigWorld.callback(0.15, nextOne)"""
assert old in src, 'elo after'
new = """            def after(res):
                try
                :
                    pass
                except Exception:
                    pass
                if state['i'] == 0:
                    body = res.get('body')
                    head = ''
                    try:
                        head = (body or b'')[:200].decode('utf-8', 'replace') if isinstance(body, (str, bytes)) else str(res.get('data'))[:200]
                    except Exception:
                        head = '?'
                    _log('elo probe %s -> %s %s' % (cid, res.get('status'), head))
                try:
                    if res['status'] == 200 and isinstance(res['data'], dict):
                        for e in res['data'].get('elo_leaderboards') or []:
                            if e.get('vehicle_level') == 10:
                                self.eloByClan[str(cid)] = e.get('elo')
                                break
                except Exception:
                    pass
                state['i'] += 1
                BigWorld.callback(0.15, nextOne)"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0151 ok')

# ================= AS3 =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# name color conditional
old = """               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, 0xFFD700).htmlText = l.name;"""
assert old in src, 'name gold'
new = """               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, isMe ? 0xFFD700 : COL_TEXT).htmlText = l.name;"""
src = src.replace(old, new, 1)

# fresh position
old = "         this._fresh = this.mkText(this._header, 1020, 10, 300, 12, COL_DIM);"
assert old in src, 'fresh'
new = "         this._fresh = this.mkText(this._header, 990, 10, 180, 12, COL_DIM);"
src = src.replace(old, new, 1)

# rivals filter keeps scroll
old = """      private function setRivalFilter(filter:String) : void
      {
         _rivalFilter = filter;
         if(_lastData != null)
         {
            _keepScroll = false;
            renderAll(_lastData);
         }
      }"""
assert old in src, 'setRivalFilter'
new = """      private function setRivalFilter(filter:String) : void
      {
         _rivalFilter = filter;
         if(_lastData != null)
         {
            _keepScroll = true;
            renderAll(_lastData);
         }
      }"""
src = src.replace(old, new, 1)

# % formatting: ensure 1 decimal everywhere in rivals (already) + elo by clan markers ok
io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0151 ok')
