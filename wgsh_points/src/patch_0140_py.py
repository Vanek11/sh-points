# -*- coding: utf-8 -*-
# patch_0140_py.py - dynamic lineup groups (merge/split from panel, persisted)
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) groups storage + loader (replace MERGE_LINEUPS block)
old = """# Группы составов: несколько аккаунтов/командиров одной роты объединяются
# в одну строку таблицы. Ключ = имя группы, значение = список ников командиров.
MERGE_LINEUPS = {
    'ШОК ТИМ': ['FyT6oJlucT_KpacaB4uk', 'FyT6oJlucT_SHOCK_TEAM_'],
    'Скрим': ['ScreamMyNames', 'exCJIa6blu', 'xAqua'],
}


def _groupFor(name):
    for gname, members in MERGE_LINEUPS.items():
        if name in members:
            return gname
    return name"""
assert old in src, 'merge block'
new = """# Группы составов: несколько аккаунтов/командиров одной роты объединяются
# в одну строку. Задаются в панели (меню «...» у состава) и хранятся в файле.
_GROUPS_FILE = 'wgsh_points_groups.json'
_DEFAULT_GROUPS = {
    'ШОК ТИМ': ['FyT6oJlucT_KpacaB4uk', 'FyT6oJlucT_SHOCK_TEAM_'],
    'Скрим': ['ScreamMyNames', 'exCJIa6blu', 'xAqua'],
}
_GROUPS = [None]


def _loadGroups():
    if _GROUPS[0] is not None:
        return _GROUPS[0]
    data = _loadJSON(_gamePath(_GROUPS_FILE))
    if isinstance(data, dict) and data:
        _GROUPS[0] = data
    else:
        _GROUPS[0] = dict(_DEFAULT_GROUPS)
        _saveJSON(_gamePath(_GROUPS_FILE), _GROUPS[0])
    return _GROUPS[0]


def _saveGroups(groups):
    _GROUPS[0] = groups
    _saveJSON(_gamePath(_GROUPS_FILE), groups)


def _groupFor(name):
    groups = _loadGroups()
    for gname, members in groups.items():
        if name in members:
            return gname
    return name


def _groupMembers(gname):
    return _loadGroups().get(gname) or [gname]"""
src = src.replace(old, new, 1)

# 2) aggregate: merge via dynamic groups + raw_battles
old = """    merged = {}
    for cmd, entry in perCmd.items():
        gname = _groupFor(cmd)
        g = merged.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                      'fame': 0, 'fame_by_key': {}, 'members': []})
        g['battles'] += entry['battles']
        g['wins'] += entry['wins']
        g['draws'] += entry.get('draws', 0)
        g['fame'] += entry['fame']
        g['members'].append(cmd)
        for k, v in entry['fame_by_key'].items():
            g['fame_by_key'][k] = g['fame_by_key'].get(k, 0) + v
    perCmd = merged"""
assert old in src, 'merge in aggregate'
new = """    merged = {}
    for cmd, entry in perCmd.items():
        gname = _groupFor(cmd)
        g = merged.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                      'fame': 0, 'fame_by_key': {}, 'members': []})
        g['battles'] += entry['battles']
        g['wins'] += entry['wins']
        g['draws'] += entry.get('draws', 0)
        g['fame'] += entry['fame']
        if cmd not in g['members']:
            g['members'].append(cmd)
        for k, v in entry['fame_by_key'].items():
            g['fame_by_key'][k] = g['fame_by_key'].get(k, 0) + v
    perCmd = merged"""
src = src.replace(old, new, 1)

# 3) raw battles into target (for re-grouping without refetch)
old = """    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': _primeLabel(k)} for k in keys]
    target['battles'] = battleRows[:60]
    target['matches_count'] = len(matches)"""
assert old in src, 'raw battles'
new = """    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': _primeLabel(k)} for k in keys]
    target['battles'] = battleRows[:60]
    target['matches_count'] = len(matches)
    target['raw_battles'] = [{'time': r['time'], 'commander': r['commander'],
                              'fame': r['fame'], 'result': r['result'],
                              'enemy': r['enemy'], 'map': r['map']} for r in battleRows]"""
src = src.replace(old, new, 1)

# 4) battleRows: grouped commander for display
old = """        battleRows.append({
            'time': cb.get('finished_at'),
            'commander': cmd,"""
assert old in src, 'battleRows'
new = """        battleRows.append({
            'time': cb.get('finished_at'),
            'commander': _groupFor(cmd),"""
src = src.replace(old, new, 1)

# 5) regroup helper (after _primeLabel)
old = """def _aggregate(loader, target=None, sprintOverride=None):"""
assert old in src, 'regroup anchor'
new = """def _regroup(target):
    \"\"\"Rebuild lineups/battles of a sprint payload from its raw battles
    using the current lineup groups. Returns True if raw data existed.\"\"\"
    raw = target.get('raw_battles')
    if not raw:
        return False
    groups = _loadGroups()
    per = {}
    rows = []
    my = target.get('my_commander')
    for gname, members in groups.items():
        if my in members:
            my = gname
    target['my_commander'] = my
    keysSet = set()
    for r in raw:
        gname = _groupFor(r['commander'])
        e = per.setdefault(gname, {'name': gname, 'battles': 0, 'wins': 0, 'draws': 0,
                                   'fame': 0, 'fame_by_key': {}, 'members': []})
        if r['commander'] not in e['members']:
            e['members'].append(r['commander'])
        e['battles'] += 1
        if r['result'] == 'win':
            e['wins'] += 1
        e['fame'] += r['fame'] or 0
        key = _primeKey(r['time'])
        keysSet.add(key)
        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        rows.append({'time': r['time'], 'commander': gname, 'enemy': r['enemy'],
                     'result': r['result'], 'fame': r['fame'], 'map': r['map'],
                     'ir': None})
    keys = sorted(keysSet)
    totalFame = sum(e['fame'] for e in per.values())
    lineups = sorted(per.values(), key=lambda e: -e['fame'])
    for e in lineups:
        e['winrate'] = ('%.1f' % (100.0 * e['wins'] / e['battles'])) if e['battles'] else '-'
        e['avg'] = int(round(float(e['fame']) / e['battles'])) if e['battles'] else 0
        e['share'] = ('%.1f' % (100.0 * e['fame'] / totalFame)) if totalFame else '-'
        e['last_key'] = None
        e['last_fame'] = None
        for k in reversed(keys):
            if k in e['fame_by_key']:
                e['last_key'] = k
                e['last_fame'] = e['fame_by_key'][k]
                break
    target['lineups'] = lineups
    target['keys'] = [{'key': k, 'label': _primeLabel(k)} for k in keys]
    rows.sort(key=lambda r: -(r['time'] or 0))
    target['battles'] = rows[:60]
    target['raw_battles'] = raw
    return True


def _aggregate(loader, target=None, sprintOverride=None):"""
src = src.replace(old, new, 1)

# 6) merge/split/sel-sprint DAAPI handlers in the view
old = """    def onSelectSprint(self, number):"""
assert old in src, 'view handlers'
new = """    def onSelectMerge(self, a, b):
        try:
            groups = _loadGroups()
            ga = None
            gb = None
            for gname, members in groups.items():
                if a in members:
                    ga = gname
                if b in members:
                    gb = gname
            mergedName = a if ga is None else ga
            members = set()
            for gname in (ga, gb):
                if gname is not None:
                    members.update(groups.get(gname) or [])
            members.add(a)
            members.add(b)
            for gname in (ga, gb):
                if gname is not None and gname != mergedName:
                    groups.pop(gname, None)
            if ga is not None:
                groups.pop(ga, None)
            if gb is not None:
                groups.pop(gb, None)
            groups[mergedName] = sorted(members)
            _saveGroups(groups)
            _log('lineups merged into [%s]: %s' % (mergedName, sorted(members)))
            self._afterGroupsChanged()
        except Exception:
            _log('merge error: %s' % traceback.format_exc()[-300:])
        return

    def onSplitLineup(self, name):
        try:
            groups = _loadGroups()
            for gname, members in groups.items():
                if name in members:
                    groups.pop(gname, None)
                    break
            _saveGroups(groups)
            _log('lineup split: %s' % name)
            self._afterGroupsChanged()
        except Exception:
            _log('split error: %s' % traceback.format_exc()[-300:])
        return

    def _afterGroupsChanged(self):
        number = _VIEW_SPRINT[0]
        if number is not None and number != _CURRENT_SPRINT.get('number') and number in _SPRINT_DATA:
            _regroup(_SPRINT_DATA[number])
            _pushSprintPayload(number)
        else:
            _regroup(_DATA)
            _pushAll()
        return

    def onSelectSprint(self, number):"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0140 ok')
