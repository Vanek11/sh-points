# -*- coding: utf-8 -*-
# patch_0220.py - ГК: бои с сортировками, стат. составов на ГК, реалтайм-лента.
#
# Python:
# 1) _gmParseJournal(data) - защитный разбор journal_full (/game_api/clan_journal/,
#    структура не известна до первых живых дампов): ищет список словарей боя
#    (обёртки battles/data/items/list или первый подходящий список), нормализует
#    записи {time(UTC+3ч=МСК), commander(группа), nick, enemy(+id), result,
#    duration, map, ir, fame, front, province, battle_type} -> _DATA['gm']
#    ['battles'] (cap 300, сортировка по времени) + lineup_stats (по ГК-боям,
#    т.е. записям с полем фронта; группировка _groupFor как на спринтах).
#    Вызывается в loadGmProbes.after() для journal_full (+ пуш панели).
# 2) loadGmProbes(done, light=False): light - только gm_stats_q/gm_provinces_q/
#    gm_fronts/ratings_clans; cid-фоллбек в _GM_STATE['cid'] (для опроса без
#    полного refresha).
# 3) _gmDiffProvinces(provinces) - дифф с прошлым опросом (_GM_PREV):
#    «Захвачена/Потеряна провинция», «ходов удержания A -> B» ->
#    _DATA['gm']['events'] (cap 30, новые сверху).
# 4) _gmLightPoll() в _autoRefreshLoop: раз в 60с при открытой SWF-панели
#    лёгкий опрос (wgsh_auth + light-зонды) -> пуш панели. При пересборке
#    _DATA['gm'] сохраняются events/battles/lineup_stats, а в light-режиме
#    прежние тяжёлые ответы (roster/acc_names/...) подтягиваются в raw.
# 5) Версия 0.22.0.
#
# AS3:
# 6) вкладка ГК «Бои»: таблица боёв с сортировками по всем колонкам
#    (Время/Состав/Противник/Карта/Результат/УБД/Очки/Фронт/Провинция;
#    _gmBSortKey/_gmBSortDir, makeGmBattleSortHandler/makeGmBattleComparator),
#    счётчик боёв + «Статистика составов на ГК» (Боёв/Побед/Поражений/%).
# 7) вкладка ГК «Провинции»: «Лента изменений» (events: время МСК + текст).
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = "    def loadGmProbes(self, done):"
assert old in src, 'signature'
new = "    def loadGmProbes(self, done, light=False):"
src = src.replace(old, new, 1)

old = """        if not cid:
            cid = _IDENT.get('clanDBID') or 0
        if cid:
            _GM_STATE['cid'] = cid"""
assert old in src, 'cid'
new = """        if not cid:
            cid = _GM_STATE.get('cid') or 0
        if not cid:
            cid = _IDENT.get('clanDBID') or 0
        if cid:
            _GM_STATE['cid'] = cid"""
src = src.replace(old, new, 1)

old = """                if name == 'journal_full':
                    try:
                        _gmParseJournal(res.get('data'))
                    except Exception:
                        _log('gm journal parse fail: %s' % traceback.format_exc()[-200:])
                    _gmPushGm()"""
assert old in src, 'after journal'
new = old
# (запись остаётся как есть - assert фиксирует наличие хука)
src = src.replace(old, new, 1)

old = """                    _DATA['gm'] = {'active': bool(stats or provinces or fronts),
                                   'raw': collected, 'stats': stats,
                                   'provinces': provinces, 'fronts': fronts,
                                   'roster': roster, 'updated_at': int(time.time())}"""
assert old in src, 'gm rebuild'
new = """                    prevGm = _DATA.get('gm') or {}
                    if light:
                        # лёгкий опрос: тянет за собой прежние тяжёлые ответы,
                        # чтобы «Игроки»/ростер не пустели между полными сборами
                        prevRaw = prevGm.get('raw') or {}
                        for k in ('roster_members', 'clans_info', 'acc_names',
                                  'acc_info', 'gm_favorites'):
                            if not collected.get(k) and prevRaw.get(k) is not None:
                                collected[k] = prevRaw[k]
                    _gmDiffProvinces(provinces)
                    _DATA['gm'] = {'active': bool(stats or provinces or fronts),
                                   'raw': collected, 'stats': stats,
                                   'provinces': provinces, 'fronts': fronts,
                                   'roster': roster, 'updated_at': int(time.time()),
                                   'events': prevGm.get('events') or [],
                                   'battles': prevGm.get('battles') or [],
                                   'lineup_stats': prevGm.get('lineup_stats') or [],
                                   'battles_total': prevGm.get('battles_total'),
                                   'battles_note': prevGm.get('battles_note')}"""
src = src.replace(old, new, 1)

old = """    _removeLegacyBoardWidget()
    # автообновление по возрасту данных убрано (0.17.1): только кнопка «Обновить»"""
assert old in src, 'poll hook'
new = """    _removeLegacyBoardWidget()
    _gmLightPoll()
    # автообновление по возрасту данных убрано (0.17.1): только кнопка «Обновить»"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('patch_0220: python asserts passed (record of applied edits)')
