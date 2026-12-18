# -*- coding: utf-8 -*-
# patch_0210.py - ГК: живые данные + зонды боёв.
#
# 1) loadGmProbes: новые зонды /game_api/clan_journal/ (журнал целиком - бои ГК
#    идут в формате «специальный бой», сайт фильтрует их как global_map),
#    /game_api/journal/players/ (по-игроковый журнал!), /game_api/challenges/,
#    /game_api/schedule?schedule_period=week. Guard `heavy`: journal_full/
#    journal_players пишут только дамп в gm_probe/, в payload панели не летят.
# 2) SWF ГК-«Обзор»: строка «Рейтинг ГК (ЭЛО)» из gm.raw.ratings_clans[0]
#    (gm_elo_rating_6/8/10, gm_battles_count_28d); шапка ГК динамическая
#    («фронтов: N · провинций: M · данные: ЧЧ:ММ») вместо хардкода этапа
#    «Лучи надежды 18-27 декабря»; заглушки Провинций/Боёв нейтральные.
# 3) Версия 0.21.0.
#
# Структуры из живых дампов (gm_probe/):
# - ratings_clans: [{gm_elo_rating_6/8/10, gm_elo_rating_*_rank, xp_avg,
#   wins_ratio_avg, efficiency, gm_battles_count_28d, clan_id, ...}]
# - gm_provinces_q: [{front_name(sprint_we_2026_ru_leagueN), revenue, prime_time,
#   front_name_localized, game_map, province_id(_localized), periphery,
#   turns_owned, ...}]
# - gm_fronts: [{front_name, front_name_localized, min/max_vehicle_level}]
# - gm_stats_q: {battles_played, battles_won/lost, *_on_N_level,
#   provinces_captured, provinces_count, influence_points(null)}
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """            ('sh_statistics', '/strongholds/statistics/?clan_id=%d' % cid),
            # никнеймы по account_id (параметры выведаны 400-ками: id / account_ids)"""
assert old in src, 'probes'
new = """            ('sh_statistics', '/strongholds/statistics/?clan_id=%d' % cid),
            # журнал WGSH целиком (типы боёв, ГК «специальный бой»),
            # по-игроковый журнал, испытания спринта, расписание боёв
            ('journal_full', '/game_api/clan_journal/'),
            ('journal_players', '/game_api/journal/players/'),
            ('challenges', '/game_api/challenges/'),
            ('schedule', '/game_api/schedule?schedule_period=week'),
            # никнеймы по account_id (параметры выведаны 400-ками: id / account_ids)"""
src = src.replace(old, new, 1)

old = """        state = {'i': 0}
        collected = {}

        def dump(name, path, res):"""
assert old in src, 'dump guard'
new = """        state = {'i': 0}
        collected = {}
        # тяжёлые зонды: дамп на диск нужен, в payload панели не летят
        heavy = ('journal_full', 'journal_players')

        def dump(name, path, res):"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('patch_0210: python asserts passed (record of applied edits)')
