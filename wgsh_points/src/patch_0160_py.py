# -*- coding: utf-8 -*-
# patch_0160_py.py - remove past sprint tabs; players: crystal reward column
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

# 1) loadPlayers: add crystal from rewards
old = """    def loadPlayers(self, done):
        self.players = []
        self.my_place = None

        def after(res):
            try:
                if res['status'] == 200 and isinstance(res['data'], dict):
                    self.players = res['data'].get('participants') or []
                    me = res['data'].get('self') or {}
                    if me:
                        self.players.append(me)
            except Exception:
                _log('players parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgshevents/account/leaderboard?page_number=1&page_size=30&search_term=&only_my_clan=1', after)"""
assert old in src, 'loadPlayers'
new = """    def loadPlayers(self, done):
        self.players = []
        self.my_place = None

        def after(res):
            try:
                if res['status'] == 200 and isinstance(res['data'], dict):
                    for pl in res['data'].get('participants') or []:
                        rewards = pl.get('rewards') or {}
                        self.players.append({'nickname': pl.get('nickname'),
                                             'fame': pl.get('fame_points'),
                                             'place': pl.get('place'),
                                             'spa_id': pl.get('spa_id'),
                                             'crystal': rewards.get('crystal')})
                    me = res['data'].get('self') or {}
                    if me and me not in self.players:
                        rewards = me.get('rewards') or {}
                        self.players.append({'nickname': me.get('nickname'),
                                             'fame': me.get('fame_points'),
                                             'place': me.get('place'),
                                             'spa_id': me.get('spa_id'),
                                             'crystal': rewards.get('crystal')})
            except Exception:
                _log('players parse error: %s' % traceback.format_exc()[-300:])
            done(res)
        self._wgcgGet('/wgshevents/account/leaderboard?page_number=1&page_size=30&search_term=&only_my_clan=1', after)"""
src = src.replace(old, new, 1)

# 2) payload players: crystal
old = """    players = []
    try:
        for pl in loader.players or []:
            players.append({'nickname': pl.get('nickname'), 'fame': pl.get('fame_points'),
                            'place': pl.get('place'), 'spa_id': pl.get('spa_id')})
        players.sort(key=lambda x: -(x['fame'] or 0))
    except Exception:
        pass"""
assert old in src, 'payload players'
new = """    players = []
    try:
        for pl in loader.players or []:
            players.append({'nickname': pl.get('nickname'), 'fame': pl.get('fame_points'),
                            'place': pl.get('place'), 'spa_id': pl.get('spa_id'),
                            'crystal': pl.get('crystal')})
        players.sort(key=lambda x: -(x['fame'] or 0))
    except Exception:
        pass"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('python 0160 ok')
