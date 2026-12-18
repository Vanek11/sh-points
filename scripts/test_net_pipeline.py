# Offline test of the ported pipeline (no network): synthetic battles ->
# build_raw_cache -> regroup/groups -> build_payload. Verifies the server-side
# port produces the same shapes the 0.x client mod produced.
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', 'wgsh_points_net', 'server'))

from app import pipeline  # noqa: E402


class FakeSess:
    clan_id = 57776


def jbattle(ft, cmd, tag, cid, result, arena='Химмельсдорф'):
    return {'finished_at': ft, 'commander': {'name': cmd}, 'result': result,
            'enemy_clan': {'tag': tag, 'id': cid},
            'arena': {'name': arena}, 'duration': 420, 'industrial_resource': 150}


def cbattle(ft, cmd, tag, cid, fame, win, draw=False):
    return {'finished_at': ft, 'fame_points': fame, 'is_winner': win, 'is_draw': draw,
            'enemy_clan': {'tag': tag, 'id': cid}, 'duration': 420}


def main():
    # ---- matching: combat = journal + 10755 (+-8) ----
    journal = {1000 + i * 1000: jbattle(1000 + i * 1000, 'Cmd%d' % (i % 2), 'EN%d' % i, 900 + i,
                                        'victory' if i % 2 == 0 else 'defeat')
               for i in range(10)}
    combat = {1000 + i * 1000 + 10755 + (i % 3): cbattle(1000 + i * 1000 + 10755 + (i % 3),
                                                         'Cmd%d' % (i % 2), 'EN%d' % i, 900 + i,
                                                         100 + i, i % 2 == 0)
              for i in range(10)}
    matches = pipeline.match_battles(journal, combat)
    assert len(matches) == 10, 'match: %d' % len(matches)
    # noise battle must not match
    combat[999999 + 10755 + 100] = cbattle(999999 + 10755 + 100, 'X', 'NOPE', 1, 5, False)
    m2 = pipeline.match_battles(journal, combat)
    assert len(m2) == 10, 'noise matched: %d' % len(m2)

    # ---- raw cache ----
    data = {
        'sprint': {'sprint_number': 3, 'sprint_start_date': 1791802800,
                   'sprint_end_date': 1792357200, 'name': 'Сумерки мира'},
        'board_self': {'place': 42},
        'board_total': 5000,
        'clans_top': [{'place': 1, 'tag': 'TOP', 'name': 'Top clan', 'fame': 999999,
                       'gold': 5000, 'mult': 1.2}],
        'season_self': 17,
        'season_top': [{'place': 1, 'tag': 'S1', 'name': 'Season', 'points': 123,
                        'medal': 'gold', 'level': 3}],
        'boosters': {'boosters': []},
        'account_info': {'clan': {'id': 57776, 'tag': 'SHOCK', 'treasury': {'crystal': 100, 'gold': 20},
                                  'industrial_resource': 55}},
        'stronghold_info': {'elo_leaderboards': [{'vehicle_level': 10, 'elo': 1100, 'position': 5,
                                                  'battles_count': 30}]},
        'players': [{'nickname': 'Cmd0', 'fame_points': 500, 'place': 1, 'spa_id': 111,
                     'rewards': {'crystal': 300}},
                    {'nickname': 'Cmd1', 'fame_points': 400, 'place': 2, 'spa_id': 222,
                     'rewards': {'crystal': 200}}],
        'combat': combat,
        'journal': journal,
        'gm': {'gm_stats_q': {'battles_played': 10}, 'gm_provinces_q': [], 'gm_fronts': [],
               'roster_members': [{'account_id': 111, 'nickname': '', 'role_name': 'commander',
                                   'joined_at': 1700000000},
                                  {'account_id': 999, 'role_name': 'officer'}],
               'ratings_clans': [{'gm_elo_rating_10': 1200}],
               'acc_names': [{'id': 999, 'name': 'Nick999'}]},
    }
    raw = pipeline.build_raw_cache(FakeSess(), data, generated_at=123456)
    assert raw['matches_count'] == 10
    assert raw['clan_place'] == 42 and raw['clans_total'] == 5000
    assert raw['clan_card']['treasury'] == 120, raw['clan_card']
    assert raw['players'][0]['nickname'] == 'Cmd0'
    # roster: 999 joined via acc_names, 111 was already known
    spa_ids = [p['spa_id'] for p in raw['players']]
    assert 999 in spa_ids, spa_ids
    nick999 = [p for p in raw['players'] if p['spa_id'] == 999][0]['nickname']
    assert nick999 == 'Nick999', nick999
    assert raw['gm']['active'] is True
    assert raw['gm']['raw'].get('ratings_clans')

    # ---- regroup: merge Cmd0+Cmd1 into one group ----
    groups = {'Объединённый': ['Cmd0', 'Cmd1']}
    target = {'raw_battles': raw['raw_battles']}
    assert pipeline.regroup(target, groups, battles_limit=5, my_commander='Cmd1')
    assert target['my_commander'] == 'Объединённый'
    assert len(target['lineups']) == 1, target['lineups']
    lu = target['lineups'][0]
    assert lu['name'] == 'Объединённый'
    assert lu['battles'] == 10
    assert lu['fame'] == sum(100 + i for i in range(10)), lu['fame']
    assert lu['grouped'] is True
    assert set(lu['members']) == {'Cmd0', 'Cmd1'}
    assert lu['winrate'] == '50.0', lu['winrate']
    assert len(target['battles']) == 5  # slice by limit
    assert target['keys'], 'keys empty'
    # by_key fame sums == total fame
    total_by_key = sum(v['fame'] for v in lu['by_key'].values())
    assert total_by_key == lu['fame']
    # raw_battles commander remapped through current groups
    assert all(r['commander'] == 'Объединённый' for r in target['raw_battles'])

    # ---- solo commander stays alone ----
    groups2 = {'Объединённый': ['Cmd0']}
    t2 = {'raw_battles': raw['raw_battles']}
    pipeline.regroup(t2, groups2, 100, None)
    names = [l['name'] for l in t2['lineups']]
    assert 'Объединённый' in names and 'Cmd1' in names, names

    # ---- stale star heal ----
    t3 = {'raw_battles': raw['raw_battles']}
    pipeline.regroup(t3, groups2, 100, 'МёртвоеИмя')
    assert t3['my_commander'] is None

    # ---- sanitizer: group as its own member ----
    dirty = {'Группа': ['Группа', 'Ник']}
    pipeline.sanitize_groups(dirty)
    assert dirty['Группа'] == ['Ник'], dirty

    # ---- full payload ----
    history = pipeline.build_history(raw, {'2': {'sprint': {'sprint_number': 2,
                                                            'sprint_start_date': 1788778800,
                                                            'sprint_end_date': 1789333200,
                                                            'name': 'Закатное безмолвие'},
                                                 'raw_battles': raw['raw_battles'][:5]}}, groups)
    payload = pipeline.build_payload(raw, {'901': 1234}, elo_loading=False,
                                     groups=groups, my_commander='Объединённый',
                                     battles_limit=100, my_fame=777, my_clan_fame=99999,
                                     spa_id=111, history=history)
    need = {'status', 'error', 'sprint', 'my_clan_fame', 'my_fame', 'clan_place',
            'clans_total', 'lineups', 'keys', 'my_commander', 'generated_at', 'battles',
            'players', 'my_spa_id', 'clans_top', 'season_top', 'my_season_place',
            'clan_card', 'elo_by_clan', 'elo_loading', 'gm', 'history', 'battles_limit',
            'raw_battles'}
    missing = need - set(payload.keys())
    assert not missing, missing
    assert payload['status'] == 'ready'
    assert payload['my_fame'] == 777 and payload['my_spa_id'] == 111
    assert payload['elo_by_clan'] == {'901': 1234}
    assert payload['history']['sprints'][0]['number'] == 2
    assert payload['history']['sprints'][-1]['number'] == 3
    assert payload['history']['rows'], 'history rows empty'
    row0 = payload['history']['rows'][0]
    assert row0['name'] == 'Объединённый' and len(row0['cells']) == 2

    # ---- elo ids ----
    ids = pipeline.needed_elo_ids(raw['raw_battles'])
    assert set(ids) == {str(900 + i) for i in range(10)}, ids
    elo_state = {cid: [1000, 0] for cid in ids}  # all ancient -> all pending
    elo, pending = pipeline.elo_split(elo_state, ids, now=99999999999)
    assert not elo and len(pending) == 10
    fresh = {cid: [1000, 99999999999 - 60] for cid in ids}
    elo, pending = pipeline.elo_split(fresh, ids, now=99999999999)
    assert len(elo) == 10 and not pending
    # fail-mark backoff: recent None must not be pending
    fail = {ids[0]: [None, 99999999999]}
    elo, pending = pipeline.elo_split(fail, ids[:1], now=99999999999)
    assert not pending

    # ---- prime key canon: MSK midnight battle belongs to previous evening ----
    # 2026-06-14 21:30 UTC = 2026-06-15 00:30 МСК -> прайм предыдущего вечера
    t = 1781472600
    assert pipeline.prime_key(t) == '06-14', pipeline.prime_key(t)

    print('PIPELINE TESTS PASSED')


if __name__ == '__main__':
    main()
