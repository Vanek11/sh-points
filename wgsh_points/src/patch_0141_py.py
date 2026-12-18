# -*- coding: utf-8 -*-
# patch_0141.py - past sprints from journal, menu/label/fresh fixes
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) past sprint flow: journal only (combat_log has offset cap ~500 and no until)
old = """    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}
    loader.combatUntil = win['sprint_end_date'] + 120
    loader.steps.append(('combat', loader.combatPages))
    loader.steps.append(('journal', loader.journalPages))"""
assert old in src, 'sprint flow'
new = """    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}
    loader.journalUntil = win['sprint_end_date'] - _TIME_SHIFT
    loader.steps.append(('journal', loader.journalPages))"""
src = src.replace(old, new, 1)

# 2) _aggregate: journal-only path for past sprints
old = """def _aggregate(loader, target=None, sprintOverride=None):
    isPast = sprintOverride is not None
    if target is None:
        target = _DATA
    matches = _matchBattles(loader.journal, loader.combat)
    _log('matched %d battles (combat %d, journal %d)' % (len(matches), len(loader.combat), len(loader.journal)))"""
assert old in src, 'aggregate head'
new = """def _aggregate(loader, target=None, sprintOverride=None):
    isPast = sprintOverride is not None
    if target is None:
        target = _DATA
    journalOnly = isPast and len(loader.combat) == 0 and len(loader.journal) > 0
    if journalOnly:
        matches = []
        _log('past sprint: journal-only aggregation (%d journal battles)' % len(loader.journal))
    else:
        matches = _matchBattles(loader.journal, loader.combat)
        _log('matched %d battles (combat %d, journal %d)' % (len(matches), len(loader.combat), len(loader.journal)))"""
src = src.replace(old, new, 1)

# perCmd build: in journalOnly mode build from journal directly
old = """    perCmd = {}
    battleRows = []
    keysSet = set()
    for cb in combat:
        if cb.get('finished_at') is None:
            continue
        target = target
        jl = jb.get(int(cb['finished_at']) - SHIFT)
        if jl is None:
            best = min(jb.keys(), key=lambda t: abs(t - int(cb['finished_at']) - SHIFT), default=None)
            if best is not None and abs(best - int(cb['finished_at']) - SHIFT) <= TOL:
                jl = jb[best]
        if jl is None:
            continue
        target = target
        cmd = (jl.get('commander') or {}).get('name') or '?'
        fame = cb.get('fame_points') or 0
        won = 1 if cb.get('is_winner') else 0
        entry = perCmd.setdefault(cmd, {'name': cmd, 'battles': 0, 'wins': 0, 'draws': 0,
                                        'fame': 0, 'fame_by_key': {}})
        entry['battles'] += 1
        if cb.get('is_draw'):
            entry['draws'] += 1
        entry['wins'] += won
        entry['fame'] += fame
        key = _primeKey(cb['finished_at'])
        keysSet.add(key)
        entry['fame_by_key'][key] = entry['fame_by_key'].get(key, 0) + fame
        battleRows.append({
            'time': cb.get('finished_at'),
            'commander': _groupFor(cmd),
            'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
            'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
            'fame': fame,
            'map': ((jb[best].get('arena') or {}).get('name')) or '',
            'ir': jb[best].get('industrial_resource'),
        })"""
# find the actual current perCmd loop first
import re
m = re.search(r"    perCmd = \{\}.*?entry\['fame_by_key'\]\[key\] = entry\['fame_by_key'\]\.get\(key, 0\) \+ fame\n", src, re.S)
assert m, 'perCmd loop not found'
block = m.group(0)
new_block = """    perCmd = {}
    battleRows = []
    keysSet = set()
    if journalOnly:
        for jf, jl in jb.items():
            cmd = (jl.get('commander') or {}).get('name') or '?'
            entry = perCmd.setdefault(cmd, {'name': cmd, 'battles': 0, 'wins': 0, 'draws': 0,
                                            'fame': 0, 'fame_by_key': {}})
            entry['battles'] += 1
            if jl.get('result') == 'victory':
                entry['wins'] += 1
            key = _primeKey(jf)
            keysSet.add(key)
            battleRows.append({
                'time': jf,
                'commander': _groupFor(cmd),
                'enemy': ((jl.get('enemy_clan') or {}).get('tag')) or '?',
                'result': 'victory' if jl.get('result') == 'victory' else ('defeat' if jl.get('result') == 'defeat' else 'draw'),
                'fame': None,
                'map': ((jl.get('arena') or {}).get('name')) or '',
                'ir': jl.get('industrial_resource'),
            })
    else:
        for cb in combat:
            if cb.get('finished_at') is None:
                continue
            jl = jb.get(int(cb['finished_at']) - SHIFT)
            if jl is None:
                best = min(jb.keys(), key=lambda t: abs(t - int(cb['finished_at']) - SHIFT), default=None)
                if best is not None and abs(best - int(cb['finished_at']) - SHIFT) <= TOL:
                    jl = jb[best]
            if jl is None:
                continue
            cmd = (jl.get('commander') or {}).get('name') or '?'
            fame = cb.get('fame_points') or 0
            won = 1 if cb.get('is_winner') else 0
            entry = perCmd.setdefault(cmd, {'name': cmd, 'battles': 0, 'wins': 0, 'draws': 0,
                                            'fame': 0, 'fame_by_key': {}})
            entry['battles'] += 1
            if cb.get('is_draw'):
                entry['draws'] += 1
            entry['wins'] += won
            entry['fame'] += fame
            key = _primeKey(cb['finished_at'])
            keysSet.add(key)
            entry['fame_by_key'][key] = entry['fame_by_key'].get(key, 0) + fame
            battleRows.append({
                'time': cb.get('finished_at'),
                'commander': _groupFor(cmd),
                'enemy': ((cb.get('enemy_clan') or {}).get('tag')) or '?',
                'result': 'draw' if cb.get('is_draw') else ('win' if cb.get('is_winner') else 'loss'),
                'fame': fame,
                'map': ((jb[best].get('arena') or {}).get('name')) or '',
                'ir': jb[best].get('industrial_resource'),
            })"""
src = src.replace(block, new_block, 1)

# result values in journal mode: victory/defeat from journal 'result' field
io.open(p, 'w', encoding='utf-8').write(src)
print('python 0141 ok')
