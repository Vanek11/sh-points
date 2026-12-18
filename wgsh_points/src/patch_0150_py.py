# -*- coding: utf-8 -*-
# patch_0150_py.py - rivals data: duration/enemy_id in raw battles + elo-by-clan loading
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) loadElo chain in _Loader (before loadAccountInfo)
old = """    def loadAccountInfo(self, done):"""
assert old in src, 'loadAccountInfo anchor'
new = """    def loadElo(self, done):
        \"\"\"Fetch level-10 ELO for every enemy clan seen in journal/combat.\"\"\"
        self.eloByClan = {}
        ids = []
        seen = {}
        for cb in self.combat.values():
            ec = cb.get('enemy_clan') or {}
            if ec.get('id') and not seen.get(ec['id']):
                seen[ec['id']] = 1
                ids.append(ec['id'])
        for jb in self.journal.values():
            ec = jb.get('enemy_clan') or {}
            if ec.get('id') and not seen.get(ec['id']):
                seen[ec['id']] = 1
                ids.append(ec['id'])
        if not ids:
            done(None)
            return
        state = {'i': 0}

        def nextOne():
            if state['i'] >= len(ids):
                _log('elo loaded for %d clans' % len(self.eloByClan))
                done(None)
                return
            cid = ids[state['i']]

            def after(res):
                try:
                    if res['status'] == 200 and isinstance(res['data'], dict):
                        for e in res['data'].get('elo_leaderboards') or []:
                            if e.get('vehicle_level') == 10:
                                self.eloByClan[str(cid)] = e.get('elo')
                                break
                except Exception:
                    pass
                state['i'] += 1
                BigWorld.callback(0.15, nextOne)

            self._wgshGet('/game_api/stronghold_info/clan/%d' % cid, after)

        nextOne()

    def loadAccountInfo(self, done):"""
src = src.replace(old, new, 1)

# 2) register elo step after journal in both flows
old = """    loader.steps.append(('journal', loader.journalPages))

    BigWorld.callback(0, mainThread)"""
# main refresh flow: find the actual step registration block instead
old2 = """        loader.steps.append(('wgsh_game_api_account_info', loader.loadAccountInfo))
        loader.steps.append(('wgsh_game_api_stronghold_info', loader.loadStrongholdInfo))"""
assert old2 in src, 'main steps'
new2 = """        loader.steps.append(('elo', loader.loadElo))
        loader.steps.append(('wgsh_game_api_account_info', loader.loadAccountInfo))
        loader.steps.append(('wgsh_game_api_stronghold_info', loader.loadStrongholdInfo))"""
src = src.replace(old2, new2, 1)

# past sprint flow: after journal step
old = """    loader.journalUntil = win['sprint_end_date'] - _TIME_SHIFT
    loader.steps.append(('journal', loader.journalPages))"""
assert old in src, 'past flow'
new = """    loader.journalUntil = win['sprint_end_date'] - _TIME_SHIFT
    loader.steps.append(('journal', loader.journalPages))
    loader.steps.append(('elo', loader.loadElo))"""
src = src.replace(old, new, 1)

# 3) raw battles: duration + enemy_id (matched branch)
old = """            battleRows.append({
                'time': cb.get('finished_at'),
                'commander': _groupFor(cmd),
                'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
                'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
                'fame': fame,
                'map': ((jb.get('arena') or {}).get('name')) or '',
                'ir': jb.get('industrial_resource'),
            })"""
assert old in src, 'matched raw'
new = """            battleRows.append({
                'time': cb.get('finished_at'),
                'commander': _groupFor(cmd),
                'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
                'enemy_id': str((cb.get('enemy_clan') or {}).get('id') or ''),
                'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
                'fame': fame,
                'map': ((jb.get('arena') or {}).get('name')) or '',
                'ir': jb.get('industrial_resource'),
                'dur': int(cb.get('duration') or 0),
            })"""
src = src.replace(old, new, 1)

# journal-only branch raw battles
old = """            battleRows.append({
                'time': jf,
                'commander': _groupFor(cmd),
                'enemy': ((jl.get('enemy_clan') or {}).get('tag')) or '?',
                'result': 'win' if jl.get('result') == 'victory' else ('loss' if jl.get('result') == 'defeat' else 'draw'),
                'fame': None,
                'map': ((jl.get('arena') or {}).get('name')) or '',
                'ir': jl.get('industrial_resource'),
            })"""
assert old in src, 'journal raw'
new = """            battleRows.append({
                'time': jf,
                'commander': _groupFor(cmd),
                'enemy': ((jl.get('enemy_clan') or {}).get('tag')) or '?',
                'enemy_id': str((jl.get('enemy_clan') or {}).get('id') or ''),
                'result': 'win' if jl.get('result') == 'victory' else ('loss' if jl.get('result') == 'defeat' else 'draw'),
                'fame': None,
                'map': ((jl.get('arena') or {}).get('name')) or '',
                'ir': jl.get('industrial_resource'),
                'dur': int(jl.get('duration') or 0),
            })"""
src = src.replace(old, new, 1)

# 4) elo_by_clan into payload (current)
old = """    if not isPast:
        _DATA['clan_card'] = clanCard"""
assert old in src, 'card'
new = """    target['elo_by_clan'] = getattr(loader, 'eloByClan', None) or {}
    if not isPast:
        _DATA['clan_card'] = clanCard"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0150 ok')
