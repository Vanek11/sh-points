# -*- coding: utf-8 -*-
# patch_0201.py - починка времени: мод больше не зависит от часового пояса ПК.
#
# Проблема: combat_log (tzone=3) отдаёт московское время боя, «замороженное»
# внутрь epoch (combat.finished_at = истинный UTC + 3ч). Панель показывала это
# значение ещё раз через часы машины -> у игрока в МСК сдвиг +3ч (катали
# 22:00-00:00 МСК, панель показывала 01:00-03:00), у дальневосточника (+8) был
# бы сдвиг +8ч. Оттуда же плыли дневные ключи праймов (_primeKey/dayKeyOf).
#
# Решение: МСК - каноническая зона мода (прайм-таймы и WGSH считаются в МСК),
# все отображения и ключи считаются от UTC-полей:
#   MSK-стена боя      = UTC-поля combat-времени (уже «заморожено» в значении)
#   дневной ключ       = UTC-поля (t - 3ч)   [равно старому localtime(t-6ч)
#                         на машине в МСК - ключи существующих снапшотов не
#                         меняются]
#   MSK-дата спринта   = UTC-поля (t + 3ч)   (границы спринтов - полуночи МСК)
#
# Python:
# 1) _primeKey: time.localtime(t - 6ч) -> time.gmtime(t - 3ч) (эквивалент на
#    МСК-машине, корректно на любой другой);
# 2) _tsDate: time.localtime(t) -> time.gmtime(t + 3ч);
# 3) journal-only строки боёв (прошлые спринты): 'time': jf -> jf + _TIME_SHIFT
#    (приводим к фрейму combat_log, чтобы дни/отображение считались одним
#    правилом);
# 4) версия 0.20.1.
#
# AS3:
# 5) fmtTimeMsk(t) - новое: DD.MM ЧЧ:ММ из UTC-полей (для боёв); fmtTime
#    остаётся localtime только для «данные: ЧЧ:ММ» в ГК (собственное время ПК);
# 6) колонка времени в «Последних боях» -> fmtTimeMsk;
# 7) fmtDate -> UTC-поля (t + 3ч) (даты спринта в шапке);
# 8) dayKeyOf -> UTC-поля (t - 3ч) (зеркало нового _primeKey).
#
# Не менялось (уже корректно): возраст данных («обновлено N сек назад»),
# epoch-сравнения (until/пагинация/окна спринтов), длительности боёв.
#
# История версий: 0.20.0 - батч фич: «Итого за день» в Составах, ср. ЭЛО
# соперников по составам (колонка «ЭЛО ср.» + сортировка), Матрица праймов в
# режимах Очки/Бои/Победы/% (setMatrixMode/_mMode), пресеты лимита боёв
# 100/200/500 (makeBattleLimitPresetHandler), вкладка «История» (сводка
# _rebuildHistory по снапшотам + секция history в SWF), окна прошлых спринтов
# из снапшотов (_historyWindow перед KNOWN_SPRINTS в _sprintWindow),
# позиционирование меню относительно видимой области (showDayMenu/showMenuList/
# showRenameBox: BODY_Y + clamp(sy - _scrollY)).
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """    try:
        lt = time.localtime(finishedAtLocal - 6 * 3600)
        return '%02d-%02d' % (lt.tm_mon, lt.tm_mday)"""
assert old in src, 'primeKey'
new = """    try:
        lt = time.gmtime(finishedAtLocal - 3 * 3600)
        return '%02d-%02d' % (lt.tm_mon, lt.tm_mday)"""
src = src.replace(old, new, 1)

old = """    try:
        lt = time.localtime(int(ts))
        return '%02d.%02d' % (lt.tm_mday, lt.tm_mon)"""
assert old in src, 'tsDate'
new = """    try:
        lt = time.gmtime(int(ts) + 3 * 3600)
        return '%02d.%02d' % (lt.tm_mday, lt.tm_mon)"""
src = src.replace(old, new, 1)

old = """            battleRows.append({
                'time': jf,"""
assert old in src, 'journalOnly time'
new = """            battleRows.append({
                # журнал отдаёт истинный UTC; приводим к фрейму combat_log
                # (московское время в epoch, сдвиг ~10755с), чтобы отображение
                # и дневные ключи считались одним правилом для всех спринтов
                'time': jf + _TIME_SHIFT,"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('patch_0201: python asserts passed (record of applied edits)')
