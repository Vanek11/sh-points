# -*- coding: utf-8 -*-
# patch_0141b.py - journal-only aggregation for past sprints (exact anchors)
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) past sprint flow: journal only (no combat step)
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

# 2) aggregate: journal-only branch
old = """def _aggregate(loader, target=None, sprintOverride=None):
    isPast = sprintOverride is not None
    if target is None:
        target = _DATA
    matches = _matchBattles(loader.journal, loader.combat)
    _log('matched %d battles (combat %d, journal %d)' % (len(matches), len(loader.combat), len(loader.journal)))
    perCmd = {}
    keysSet = set()
    battleRows = []
    for cb, jb in matches:"""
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
        _log('matched %d battles (combat %d, journal %d)' % (len(matches), len(loader.combat), len(loader.journal)))
    perCmd = {}
    keysSet = set()
    battleRows = []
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
                'result': 'win' if jl.get('result') == 'victory' else ('loss' if jl.get('result') == 'defeat' else 'draw'),
                'fame': None,
                'map': ((jl.get('arena') or {}).get('name')) or '',
                'ir': jl.get('industrial_resource'),
            })
    for cb, jb in matches:"""
src = src.replace(old, new, 1)

# 3) battleRows fame: None-safe display handled in AS3 (fmt null -> '-')
src = src  # no change needed: fame None -> fmt(None)='-' via as3? fmt handles null -> '-'. ok.

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0141b ok')
