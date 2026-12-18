# -*- coding: utf-8 -*-
"""Upstream client for Lesta \"Мир танков\" sprint APIs (ported from the
client-side mod wgsh_points 0.21.0, python 2.7 -> 3).

WGSH  https://strongholds.tanki.su
      /oauth/verify/token?access_token&periphery_id&spa_id -> wgsh_ssid cookie
      /game_api/account_info, /game_api/stronghold_info[/clan/{id}],
      /game_api/clan_journal/battles?limit&until (true UTC)
WGCG  https://clientgw-ru.tanki.su   (X-Access-Token header)
      /login/access_token/, /wgshevents/settings, /wgshevents/account/stats,
      /wgshevents/clan/leaderboard, /wgshevents/clan/season_leaderboard,
      /wgshevents/account/leaderboard?only_my_clan=1,
      /wgshevents/clan/clan_boosters,
      /wgshevents/clan/combat_log?offset&limit&tzone=3 (MSK frozen in epoch),
      gateway: /global_map/wgapi/*, /clans/{id}/members/, /ratings/clans/,
      /accounts/names/, /strongholds/*, /game_api/challenges/, /game_api/schedule

Glue: combat.finished_at - journal.finished_at ~= 10755s (+-8s), monotone 1:1.
"""
import threading
import time

import requests

from . import config

WGCG = 'https://clientgw-ru.tanki.su'
WGSH = 'https://strongholds.tanki.su'
TIME_SHIFT = 10755   # combat time - journal time
TIME_TOL = 8
_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'


class AuthError(Exception):
    """Upstream rejected the user JWT (verify/login failed)."""


class Upstream:
    """Per-request upstream session for one user JWT."""

    def __init__(self, jwt, periphery_id=0, spa_id=0):
        self.jwt = jwt
        self.periphery_id = periphery_id
        self.spa_id = spa_id
        self.http = requests.Session()
        self.http.headers.update({'User-Agent': _UA, 'Accept': 'application/json'})
        self.csrf = None
        self.clan_id = 0
        self.clan_tag = None
        self.auth_failed = False

    # ---------------- auth ----------------

    def restore_cookies(self, ctx):
        """Restore wgsh session from a cached jwt ctx (skip re-verify)."""
        jar = self.http.cookies
        jar.set('wgsh_ssid', ctx.get('wgsh_ssid', ''),
                domain='.tanki.su', path='/')
        if ctx.get('wgsh_csrf_token'):
            jar.set('wgsh_csrf_token', ctx['wgsh_csrf_token'],
                    domain='.tanki.su', path='/')
            self.csrf = ctx['wgsh_csrf_token']
        self.clan_id = int(ctx.get('clan_id') or 0)

    def export_cookies(self):
        jar = self.http.cookies
        return {'wgsh_ssid': jar.get('wgsh_ssid', ''),
                'wgsh_csrf_token': jar.get('wgsh_csrf_token', '') or None}

    def wgsh_auth(self):
        """verify/token: sets wgsh_ssid cookie; fills clan id from account_info."""
        url = (WGSH + '/oauth/verify/token?access_token=%s&periphery_id=%s&spa_id=%s'
               % (self.jwt, self.periphery_id, self.spa_id))
        try:
            r = self.http.get(url, timeout=config.UPSTREAM_TIMEOUT)
        except Exception as e:
            raise AuthError('wgsh verify failed: %s' % e)
        if r.status_code != 200:
            raise AuthError('wgsh verify: HTTP %s' % r.status_code)
        self.csrf = self.http.cookies.get('wgsh_csrf_token')
        return True

    def wgcg_auth(self):
        try:
            r = self.http.get(WGCG + '/login/access_token/',
                              headers={'X-Access-Token': self.jwt},
                              timeout=config.UPSTREAM_TIMEOUT)
        except Exception as e:
            raise AuthError('wgcg login failed: %s' % e)
        if r.status_code != 200:
            raise AuthError('wgcg login: HTTP %s' % r.status_code)
        return True

    def reauth(self):
        """Fresh verify (e.g. wgsh returned 401 after cookie restore)."""
        self.http.cookies.clear()
        self.csrf = None
        self.wgsh_auth()

    # ---------------- base gets ----------------

    def _wgsh_get(self, path):
        headers = {}
        if self.csrf:
            headers['X-CSRF-Token'] = self.csrf
        r = self.http.get(WGSH + path, headers=headers, timeout=config.UPSTREAM_TIMEOUT)
        if r.status_code in (401, 403) and self.csrf is not None:
            # stale restored cookie: one re-verify retry
            self.reauth()
            headers = {}
            if self.csrf:
                headers['X-CSRF-Token'] = self.csrf
            r = self.http.get(WGSH + path, headers=headers, timeout=config.UPSTREAM_TIMEOUT)
        return r

    def _wgcg_get(self, path):
        return self.http.get(WGCG + path, headers={'X-Access-Token': self.jwt},
                             timeout=config.UPSTREAM_TIMEOUT)

    # ---------------- identity ----------------

    def get_account_info(self):
        r = self._wgsh_get('/game_api/account_info')
        return r.json() if r.status_code == 200 else {}

    def load_clan_id(self):
        """account_info -> clan id (and tag)."""
        acc = self.get_account_info()
        clan = acc.get('clan') or {}
        self.clan_id = int(clan.get('id') or 0)
        self.clan_tag = clan.get('tag')
        return self.clan_id

    # ---------------- simple wgcg/wgsh endpoints (phase 2) ----------------

    def get_settings(self):
        r = self._wgcg_get('/wgshevents/settings')
        if r.status_code != 200:
            return None
        cfg = ((r.json() or {}).get('event_config')) or {}
        sprint = cfg.get('sprint_config') or {}
        sprint['primetimes'] = cfg.get('primetimes') or []
        sprint['name'] = cfg.get('name')
        return sprint

    def get_stats(self):
        r = self._wgcg_get('/wgshevents/account/stats')
        if r.status_code != 200:
            return None
        return r.json()

    def get_clan_leaderboard(self):
        """(self, clans_total, top30 rows)."""
        r = self._wgcg_get('/wgshevents/clan/leaderboard?page_number=1&page_size=30&search_term=')
        if r.status_code != 200:
            return None, None, []
        data = r.json() or {}
        top = []
        for idx, pl in enumerate(data.get('participants') or []):
            clan = pl.get('clan') or {}
            rewards = pl.get('rewards') or {}
            top.append({'place': pl.get('place') or (idx + 1),
                        'tag': clan.get('tag') or '?',
                        'name': clan.get('name') or '',
                        'fame': pl.get('fame_points'),
                        'gold': rewards.get('gold'),
                        'mult': rewards.get('multiplier')})
        meta = data.get('meta') or {}
        return data.get('self'), (meta.get('clans_total') or meta.get('total_count')), top

    def get_season_leaderboard(self):
        """(self_place, top rows)."""
        r = self._wgcg_get('/wgshevents/clan/season_leaderboard?page_number=1&page_size=30&search_term=')
        if r.status_code != 200:
            return None, []
        data = r.json() or {}
        top = []
        for idx, pl in enumerate(data.get('participants') or []):
            clan = pl.get('clan') or {}
            rewards = pl.get('rewards') or {}
            top.append({'place': pl.get('place') or (idx + 1),
                        'tag': clan.get('tag') or '?',
                        'name': clan.get('name') or '',
                        'points': pl.get('total_season_points'),
                        'medal': rewards.get('medal'),
                        'level': rewards.get('level')})
        me = data.get('self') or {}
        return me.get('place'), top

    def get_boosters(self):
        r = self._wgcg_get('/wgshevents/clan/clan_boosters')
        return r.json() if r.status_code == 200 else None

    def get_stronghold_info(self):
        r = self._wgsh_get('/game_api/stronghold_info')
        return r.json() if r.status_code == 200 else {}

    def get_players(self):
        """Personal leaderboard of the clan, paginated (up to 5x30)."""
        players = []
        state = {'page': 1, 'max': 5}
        while True:
            r = self._wgcg_get('/wgshevents/account/leaderboard?page_number=%d&page_size=30&search_term=&only_my_clan=1'
                               % state['page'])
            participants = []
            if r.status_code == 200 and isinstance(r.json(), dict):
                data = r.json() or {}
                participants = data.get('participants') or []
                known = [pl.get('spa_id') for pl in players]
                for pl in participants:
                    pl['crystal'] = (pl.get('rewards') or {}).get('crystal')
                    if pl.get('spa_id') not in known:
                        known.append(pl.get('spa_id'))
                        players.append(pl)
            if len(participants) >= 30 and state['page'] < state['max']:
                state['page'] += 1
                time.sleep(config.UPSTREAM_PACE)
                continue
            break
        return players

    def get_clan_elo(self, clan_id):
        """vehicle_level==10 ELO of one clan, or None."""
        r = self._wgsh_get('/game_api/stronghold_info/clan/%d' % int(clan_id))
        if r.status_code != 200:
            return None
        for e in (r.json() or {}).get('elo_leaderboards') or []:
            if e.get('vehicle_level') == 10:
                return e.get('elo')
        return None

    # ---------------- pagination (phase 3) ----------------

    def get_combat_pages(self, sprint_start, until=None, max_pages=20):
        """finished_at -> battle. combat_log fame points, tzone=3 (MSK epoch)."""
        if not sprint_start:
            return {}
        combat = {}
        offset = 0
        limit = 100
        pages = 0
        while pages < max_pages:
            path = '/wgshevents/clan/combat_log?offset=%d&limit=%d&tzone=3' % (offset, limit)
            if until is not None:
                path += '&until=%d' % int(until)
            r = self._wgcg_get(path)
            groups = []
            try:
                groups = r.json()['data']
            except Exception:
                pass
            oldest = None
            for group in groups or []:
                for battle in group.get('battles') or []:
                    ft = battle.get('finished_at')
                    if ft:
                        combat[int(ft)] = battle
                        if oldest is None or ft < oldest:
                            oldest = ft
            pages += 1
            offset += limit
            if oldest is not None and oldest <= sprint_start:
                break
            if not groups or pages >= max_pages:
                break
            time.sleep(config.UPSTREAM_PACE)
        return combat

    def get_journal_pages(self, sprint_start, until=None, max_pages=35):
        """finished_at -> battle. WGSH journal, true UTC (times ~3h behind combat)."""
        if not sprint_start:
            return {}
        if until is None:
            until = int(time.time()) + 86400
        journal = {}
        pages = 0
        sprint_start_local = sprint_start - TIME_SHIFT
        while pages < max_pages:
            r = self._wgsh_get('/game_api/clan_journal/battles?limit=100&until=%d' % int(until))
            battles = []
            try:
                battles = r.json()['data']
            except Exception:
                pass
            oldest = None
            for battle in battles or []:
                ft = battle.get('finished_at')
                if ft:
                    journal[int(ft)] = battle
                    if oldest is None or ft < oldest:
                        oldest = ft
            pages += 1
            if oldest is not None:
                until = int(oldest) - 1
            if oldest is not None and oldest <= sprint_start_local:
                break
            if not battles or pages >= max_pages:
                break
            time.sleep(config.UPSTREAM_PACE)
        return journal

    # ---------------- gateway probes (roster + GM light set) ----------------

    def get_gm_probes(self, clan_id):
        """Light gateway probes feeding the payload `gm` section.
        Heavy dumps (journal_full/journal_players) are intentionally absent."""
        collected = {}
        probes = [
            ('gm_stats_q', '/global_map/wgapi/clan_stats/?clan_id=%d' % clan_id),
            ('gm_provinces_q', '/global_map/wgapi/clan_provinces/?clan_id=%d' % clan_id),
            ('gm_fronts', '/global_map/wgapi/new_fronts/'),
            ('roster_members', '/clans/%d/members/' % clan_id),
            ('clans_info', '/clans/info/?clan_ids=%d' % clan_id),
            ('ratings_clans', '/ratings/clans/?clan_ids=%d' % clan_id),
            ('favorites', '/cwh/gm/clans/favorite_attributes?clan_id=%d' % clan_id),
            ('sh_info', '/strongholds/info/?clan_id=%d' % clan_id),
            ('sh_state', '/strongholds/state/?clan_id=%d' % clan_id),
            ('sh_statistics', '/strongholds/statistics/?clan_id=%d' % clan_id),
            ('challenges', '/game_api/challenges/'),
            ('schedule', '/game_api/schedule?schedule_period=week'),
        ]
        for name, path in probes:
            try:
                r = self._wgcg_get(path)
                data = r.json() if r.status_code == 200 else None
                if isinstance(data, dict) and data:
                    collected[name] = data
                elif isinstance(data, list) and data:
                    collected[name] = data
            except Exception:
                pass
            time.sleep(config.UPSTREAM_PACE)
        # nicknames by account_id (ids from roster probe)
        ids = [str(m.get('account_id')) for m in (collected.get('roster_members') or [])
               if isinstance(m, dict) and m.get('account_id')]
        if ids:
            try:
                r = self._wgcg_get('/accounts/names/?id=%s' % ','.join(ids))
                names = r.json() if r.status_code == 200 else None
                if isinstance(names, list) and names:
                    collected['acc_names'] = names
            except Exception:
                pass
        return collected


def fetch_elo_batch(sess, clan_ids):
    """ELO map {str(cid): elo} for a batch of clans (missing entries skipped)."""
    out = {}
    for cid in clan_ids:
        try:
            elo = sess.get_clan_elo(cid)
            if elo is not None:
                out[str(cid)] = elo
        except Exception:
            pass
        time.sleep(config.UPSTREAM_PACE)
    return out
