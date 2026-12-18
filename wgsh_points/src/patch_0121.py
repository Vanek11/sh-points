# -*- coding: utf-8 -*-
# patch_0121.py - real sprint dates, ident fix, refresh reset, buttons to info row
import io
from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))


def msk(y, mo, d, h, mi):
    return int(datetime(y, mo, d, h, mi, tzinfo=MSK).timestamp())


KNOWN = {
    1: {'start': msk(2026, 9, 7, 14, 0), 'end': msk(2026, 9, 14, 0, 0), 'name': 'Закатное безмолвие'},
    2: {'start': msk(2026, 10, 12, 14, 0), 'end': msk(2026, 10, 19, 0, 0), 'name': 'Сумерки мира'},
}
print('known sprints:', {k: (v['start'], v['end']) for k, v in KNOWN.items()})
known_literal = repr(KNOWN).replace("{", "{").replace("}", "}")

# ================= python mod =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) ident fix: sprint flow uses global _IDENT
old = """    _log('loading past sprint %d window %s..%s' % (number, win['sprint_start_date'], win['sprint_end_date']))
    ident = _identity()

    def tokenReady():
        _startHTTPWhenTokenSprint(ident, number)

    BigWorld.callback(0.3, tokenReady)"""
assert old in src, 'loadSprint ident'
new = """    _log('loading past sprint %d window %s..%s' % (number, win['sprint_start_date'], win['sprint_end_date']))
    _identity()

    def tokenReady():
        _startHTTPWhenTokenSprint(number)

    BigWorld.callback(0.3, tokenReady)"""
src = src.replace(old, new, 1)

old = """def _startHTTPWhenTokenSprint(ident, number):
    started = [False]

    def launch():
        if started[0]:
            return
        started[0] = True
        if not ident['jwt']:
            ident['jwt'] = _requesterToken()
        if not ident['jwt']:
            _log('sprint %d: no jwt' % number)
            return
        _runSprintFlow(ident, number)

    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                ident['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
            launch()

        _acquire()
    except Exception:
        _log('sprint token error: %s' % traceback.format_exc()[-300:])
    BigWorld.callback(20.0, launch)


def _runSprintFlow(ident, number):"""
assert old in src, 'sprint token fn'
new = """def _startHTTPWhenTokenSprint(number):
    started = [False]

    def launch():
        if started[0]:
            return
        started[0] = True
        if not _IDENT['jwt']:
            _IDENT['jwt'] = _requesterToken()
        if not _IDENT['jwt']:
            _log('sprint %d: no jwt' % number)
            return
        _runSprintFlow(number)

    try:
        from helpers import dependency
        from skeletons.gui.web import IWebController
        from adisp import adisp_process
        webCtrl = dependency.instance(IWebController)

        @adisp_process
        def _acquire():
            tokenData = yield webCtrl.getAccessTokenData(force=False)
            if tokenData is not None:
                _IDENT['jwt'] = str(getattr(tokenData, 'accessToken', '') or '')
            launch()

        _acquire()
    except Exception:
        _log('sprint token error: %s' % traceback.format_exc()[-300:])
    BigWorld.callback(20.0, launch)


def _runSprintFlow(number):"""
src = src.replace(old, new, 1)

old = """def _runSprintFlow(number):
    win = _sprintWindow(number)
    loader = _Loader(lambda ld: _onSprintLoaded(ld, number, win))"""
assert old in src, 'runSprintFlow'
new = """def _runSprintFlow(number):
    win = _sprintWindow(number)
    _identity()
    loader = _Loader(lambda ld: _onSprintLoaded(ld, number, win))"""
src = src.replace(old, new, 1)

# 2) real sprint dates table + _sprintWindow uses it
old = """def _sprintWindow(number):
    \"\"\"[start, end, sprint_number] for a past sprint (weekly heuristic).\"\"\"
    start = _CURRENT_SPRINT.get('start')
    num = _CURRENT_SPRINT.get('number')
    if not start or num is None:
        return None
    back = num - number
    if back < 1:
        return None
    wEnd = int(start) - (back - 1) * 7 * 86400
    wStart = wEnd - 7 * 86400
    return {'sprint_start_date': wStart, 'sprint_end_date': wEnd,
            'sprint_number': number, 'sprint_type': _CURRENT_SPRINT.get('type')}"""
assert old in src, 'sprintWindow'
new = """KNOWN_SPRINTS = __KNOWN__

def _sprintWindow(number):
    \"\"\"Past sprint window: official calendar first, weekly fallback second.\"\"\"
    if number in KNOWN_SPRINTS:
        k = KNOWN_SPRINTS[number]
        return {'sprint_start_date': k['start'], 'sprint_end_date': k['end'],
                'sprint_number': number, 'sprint_type': _CURRENT_SPRINT.get('type'),
                'name': k.get('name')}
    start = _CURRENT_SPRINT.get('start')
    num = _CURRENT_SPRINT.get('number')
    if not start or num is None:
        return None
    back = num - number
    if back < 1:
        return None
    wEnd = int(start) - (back - 1) * 7 * 86400
    wStart = wEnd - 7 * 86400
    return {'sprint_start_date': wStart, 'sprint_end_date': wEnd,
            'sprint_number': number, 'sprint_type': _CURRENT_SPRINT.get('type')}"""
src = src.replace(old, new, 1)
src = src.replace('__KNOWN__', known_literal, 1)

# 3) refresh resets view to current sprint
old = """def _refresh(onDone=None):
    if _LOADING[0]:
        return
    _LOADING[0] = True
    _DATA['status'] = 'loading'"""
assert old in src, 'refresh head'
new = """def _refresh(onDone=None):
    if _LOADING[0]:
        return
    _LOADING[0] = True
    _VIEW_SPRINT[0] = None
    _DATA['status'] = 'loading'"""
src = src.replace(old, new, 1)

# 4) sprint names in override + tabs labels
old = """    win = _sprintWindow(number)
    _identity()
    loader = _Loader(lambda ld: _onSprintLoaded(ld, number, win))
    loader.steps.append(('wgsh_auth', loader.wgshAuth))
    loader.steps.append(('wgcg_auth', loader.wgcgAuth))
    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date']}"""
assert old in src, 'flow sprint'
new = """    win = _sprintWindow(number)
    _identity()
    loader = _Loader(lambda ld: _onSprintLoaded(ld, number, win))
    loader.steps.append(('wgsh_auth', loader.wgshAuth))
    loader.steps.append(('wgcg_auth', loader.wgcgAuth))
    loader.sprint = {'sprint_start_date': win['sprint_start_date'],
                     'sprint_end_date': win['sprint_end_date'],
                     'sprint_number': number,
                     'sprint_type': _CURRENT_SPRINT.get('type')}"""
src = src.replace(old, new, 1)

old = """        _aggregate(loader, target, sprintOverride={
            'sprint_number': number, 'sprint_start_date': win['sprint_start_date'],
            'sprint_end_date': win['sprint_end_date'], 'sprint_type': _CURRENT_SPRINT.get('type')})"""
assert old in src, 'override'
new = """        _aggregate(loader, target, sprintOverride={
            'sprint_number': number, 'sprint_start_date': win['sprint_start_date'],
            'sprint_end_date': win['sprint_end_date'], 'sprint_type': _CURRENT_SPRINT.get('type'),
            'name': win.get('name')})"""
src = src.replace(old, new, 1)

# 5) tabs labels include names
old = """def _buildSprintTabs():
    tabs = []
    num = _CURRENT_SPRINT.get('number')
    if num is None:
        return tabs
    for k in range(0, _SPRINT_HISTORY + 1):
        n = num - k
        if n < 1:
            break
        tabs.append({'number': n, 'label': ('#' + str(n) + (' тек.' if k == 0 else '')),
                     'current': k == 0})
    return tabs"""
assert old in src, 'tabs builder'
new = """def _buildSprintTabs():
    tabs = []
    num = _CURRENT_SPRINT.get('number')
    if num is None:
        return tabs
    for k in range(0, _SPRINT_HISTORY + 1):
        n = num - k
        if n < 1:
            break
        label = '#' + str(n) + (' тек.' if k == 0 else '')
        win = _sprintWindow(n)
        if win is not None and win.get('name'):
            label = '#' + str(n) + ' ' + win['name'] if k > 0 else '#' + str(n) + ' тек.'
        tabs.append({'number': n, 'label': label, 'current': k == 0})
    return tabs"""
src = src.replace(old, new, 1)

src = src.replace('# mod_wgsh_points.py v0.12.0', '# mod_wgsh_points.py v0.12.1')
io.open(p, 'w', encoding='utf-8').write(src)
print('python 0121 ok')

# ================= AS3: move sprint buttons to info row =================
p = r'wgsh_points/swf/src/SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

old = """         this._sprintTabs = new Sprite();
         this._sprintTabs.y = 34;
         this._rootBox.addChild(this._sprintTabs);

         this._tabs = new Sprite();"""
assert old in src, 'sprint tabs create'
new = """         this._sprintTabs = new Sprite();
         this._sprintTabs.y = 60;
         this._sprintTabs.x = 870;
         this._rootBox.addChild(this._sprintTabs);

         this._tabs = new Sprite();"""
src = src.replace(old, new, 1)

old = """         var info:TextField = this.mkText(this._rootBox, 14, 62, 1100, 13, COL_DIM);
         this._info.htmlText = "Данные загружаются...";"""
# actual creation is via mkText into rootBox named _info: find it
m = src.find('this._info = this.mkText(this._rootBox')
assert m >= 0, 'info field'
line_end = src.find('\n', m)
line = src[m:line_end]
src = src.replace(line, line.replace('1100, 13', '850, 13'), 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0121 ok')
