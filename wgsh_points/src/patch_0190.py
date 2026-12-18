# -*- coding: utf-8 -*-
# patch_0190.py - 0.19.0: дневная статистика составов (by_key + дропдаун дня),
# фильтр соперников по дням + ср. ЭЛО в итоговой строке, колонка "ЭЛО клана"
# в последних боях, настраиваемый лимит боёв журнала (ввод в панели,
# DAAPI onSetBattlesLimit, сохранение в wgsh_points_save.json).
# Попутно исправлены латентные поломки SWF-исходника (правились после сборки
# 0.18.9 без пересборки): лишняя "}" в конце renderGmContent (класс закрывался
# раньше времени) и отсутствие import flash.display.DisplayObject.
#
# Python (src/mod_wgsh_points.py):
#
# 1) глобальные:
#    _BATTLES_LIMIT = [60]  # сколько последних боёв показывать (меняется из панели)
#    _STATE = {'battles_limit': 60}
#
# 2) _saveState() рядом с _gamePath(): пишет {'my_commander', 'battles_limit'}
#    в wgsh_points_save.json; все 6 мест, где сохранялся только my_commander
#    (onSelectLineup, onSplitLineup, onRenameLineup, _detectMyCommander,
#    WS set_commander, HTTP set_commander), заменены на _saveState().
#
# 3) _regroup(): в entry составов добавлен 'by_key': {} и в цикле по raw_battles
#    (после fame_by_key) дневной разрез:
#        bk = e['by_key'].setdefault(key, {'battles': 0, 'wins': 0, 'losses': 0,
#                                          'draws': 0, 'fame': 0})
#        bk['battles'] += 1; win -> wins; loss -> losses; иначе draws;
#        bk['fame'] += r['fame'] or 0
#    (ничья входит в бои, но не в победы и не в поражения).
#    rows.append() дополнен 'enemy_id': r.get('enemy_id') - для колонки ЭЛО в боях.
#    Срез target['battles'] = rows[:_BATTLES_LIMIT[0]] (было :60).
#
# 4) _aggregate(): target['battles'] = battleRows[:_BATTLES_LIMIT[0]] (было :60).
#
# 5) _applyCache(): после копирования кэша в _DATA - нормализация старых кэшей:
#    _regroup(_DATA) и _regroup(_SPRINT_DATA[num]) для всех загруженных спринтов
#    (by_key/лимит пересчитываются из raw_battles без первого «Обновить»).
#
# 6) _payloadWithTabs(): payload['battles_limit'] = _BATTLES_LIMIT[0]
#    (синхронизация поля ввода в SWF).
#
# 7) SHPointsPanelView.onSetBattlesLimit(limit): clamp 1..5000,
#    _BATTLES_LIMIT[0] = limit; _STATE['battles_limit']; _saveState();
#    _log('battles limit set: %d'); self._afterGroupsChanged() (перегруппировка
#    + пуш в панель).
#
# 8) _initialize(): чтение battles_limit из wgsh_points_save.json (clamp 1..5000);
#    лог 'initialized v0.19.0'.
#
# AS3 (swf/src/SHPointsPanel.as):
#
# 9) public var onSetBattlesLimit:Function = null; (биндится по имени, как
#    onRenameLineup/onSelectMerge - метu-заглушка не нужна).
#
# 10) состояние: _rivalDay (фильтр Соперников), _lineupDay (Составы),
#     _battleLimitText (буфер ввода лимита), _dSortKey/_dSortDir (дневные
#     сортировки Составов).
#
# 11) хэлперы: dayKeyOf(t) - зеркало python _primeKey ('MM-DD' по
#     localtime(t-6ч), та же таймзона машины); dayVal(ds, k); dayLabelText();
#     rivalRowMatch(row, data) - rivalMatch + фильтр дня; makeDayBtnHandler();
#     makeDaySortHandler(); applyBattleLimit(); showDayMenu(...) - выпадающий
#     список прайм-дней (menuBackdrop + menuItem, пер-итерационный захват
#     ключа через IIFE).
#
# 12) as_setData(): _battleLimitText синхронизируется из data.battles_limit,
#     пока пользователь не начал вводить своё значение.
#
# 13) Составы: кнопка «День: весь спринт v» на строке заголовков (x=1052,
#     w=186); в дневном режиме колонки Командир|Боёв|Побед|Поражений|%|Очки
#     из l.by_key[day], сортировки через _dSortKey/_dSortDir; «весь спринт» -
#     прежний вид.
#
# 14) Соперники: кнопка «День: все дни v» в ряду подвкладок (x=350); фильтр
#     rivalRowMatch применён к счётчику заголовка и агрегатам; итоговая строка:
#     «Всего: N боёв · X% · ср. ЭЛО: Y» - среднее взвешенное по боям
#     (eloSum/eloCnt по известным elo_by_clan[enemy_id]), '-' если ни одного.
#
# 15) Последние бои: колонка «ЭЛО клана» (x=1100) из elo_by_clan[b.enemy_id];
#     строка «Показать боёв: [input restrict 0-9][ОК] · в журнале: M ·
#     показано: K» - Enter/ОК -> applyBattleLimit() -> onSetBattlesLimit(n).
#
# 16) rawB/eloMap объявлены в начале renderSprintBody (в секции боёв eloMap
#     раньше читался до присвоения); убраны дубли в секции Соперников.
#
# 17) FIX: renderGmContent заканчивался на '}}' (лишняя скобка закрывала класс,
#     все функции ниже оказывались на уровне пакета) -> одинарная '}'.
#     FIX: добавлен import flash.display.DisplayObject (использовался в
#     onThumbDragEnd без импорта).
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) глобальные
old = """_TIME_SHIFT = 10755
_TIME_TOL = 8

_COOKIES = {}"""
assert old in src, 'globals'
new = """_TIME_SHIFT = 10755
_TIME_TOL = 8

_BATTLES_LIMIT = [60]  # сколько последних боёв показывать (меняется из панели)
_STATE = {'battles_limit': 60}

_COOKIES = {}"""
src = src.replace(old, new, 1)

# 3) _regroup: by_key
old = """        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        rows.append({'time': r['time'], 'commander': gname, 'enemy': r['enemy'],
                     'result': r['result'], 'fame': r['fame'], 'map': r['map'],
                     'ir': None})"""
assert old in src, 'regroup by_key'
new = """        e['fame_by_key'][key] = e['fame_by_key'].get(key, 0) + (r['fame'] or 0)
        # дневной разрез состава: бои/победы/поражения/очки по прайм-дню
        # (ничья входит в бои, но не в победы и не в поражения)
        bk = e['by_key'].setdefault(key, {'battles': 0, 'wins': 0, 'losses': 0,
                                          'draws': 0, 'fame': 0})
        bk['battles'] += 1
        if r['result'] == 'win':
            bk['wins'] += 1
        elif r['result'] == 'loss':
            bk['losses'] += 1
        else:
            bk['draws'] += 1
        bk['fame'] += r['fame'] or 0
        rows.append({'time': r['time'], 'commander': gname, 'enemy': r['enemy'],
                     'result': r['result'], 'fame': r['fame'], 'map': r['map'],
                     'enemy_id': r.get('enemy_id'), 'ir': None})"""
src = src.replace(old, new, 1)

# 7) DAAPI onSetBattlesLimit
old = """    def onSelectSprint(self, number):
        try:
            number = int(number)
            _VIEW_SPRINT[0] = number
            _log('sprint tab selected: %d' % number)
            _pushSprintPayload(number)
            if number != _CURRENT_SPRINT.get('number') and number not in _SPRINT_DATA:
                _loadSprint(number)
        except Exception:
            _log('sprint select error: %s' % traceback.format_exc()[-300:])
        return"""
assert old in src, 'onSetBattlesLimit'
new = old + """

    def onSetBattlesLimit(self, limit):
        \"\"\"SWF-поле «Показать боёв»: сколько последних боёв держать в payload.\"\"\"
        try:
            try:
                limit = int(float(limit))
            except Exception:
                limit = _BATTLES_LIMIT[0]
            limit = max(1, min(5000, limit))
            _BATTLES_LIMIT[0] = limit
            _STATE['battles_limit'] = limit
            _saveState()
            _log('battles limit set: %d' % limit)
            self._afterGroupsChanged()
        except Exception:
            _log('battles limit error: %s' % traceback.format_exc()[-300:])
        return"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('patch_0190: python asserts passed (record of applied edits)')
