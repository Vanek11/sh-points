# -*- coding: utf-8 -*-
"""SH Points Net — FastAPI app. The whole sprint pipeline lives here:
auth against WGSH/WGCG with the user's game JWT, data collection, battle
matching, lineups, ELO, history. The client mtmod is a dumb display.

GET /api/payload  — full panel payload (same schema as mod 0.x as_setData)
GET /api/health   — liveness + storage mode
"""
import hashlib
import hmac
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from . import admin, config, pipeline, store
from .upstream import AuthError, Upstream, fetch_elo_batch

log = logging.getLogger('shnet')
logging.basicConfig(level=logging.INFO)

POOL = ThreadPoolExecutor(max_workers=12)

app = FastAPI(title='SH Points Net', version=config.VERSION, docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024)


def _err(text, code=403):
    return JSONResponse({'status': 'error', 'error': text}, status_code=code)


def _safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        log.warning('upstream step %s failed: %s', getattr(fn, '__name__', fn), e)
        return None


# ============================ session / jwt ctx ==============================

def resolve_session(jwt, periphery_id, spa_id):
    """Upstream session for this JWT. Uses cached wgsh cookies when possible.
    Returns (sess, ctx_key). Raises AuthError on bad JWT."""
    ctx_key = 'jwt:%s' % hashlib.sha256(jwt.encode('utf-8')).hexdigest()[:24]
    sess = Upstream(jwt, periphery_id, spa_id)
    ctx = store.get(ctx_key)
    if ctx and ctx.get('clan_id'):
        try:
            sess.restore_cookies(ctx)
            if sess.clan_id:
                return sess, ctx_key
        except Exception:
            pass
    sess = Upstream(jwt, periphery_id, spa_id)
    sess.wgsh_auth()
    if not sess.load_clan_id():
        raise AuthError('jwt valid but no clan membership')
    store.set(ctx_key, dict(clan_id=sess.clan_id, **sess.export_cookies()),
              ttl=config.JWT_CTX_TTL)
    return sess, ctx_key


# ============================ recompute (clan-wide) ==========================

def recompute(sess):
    """Full clan data collection (slow path, ~5-12s). Returns raw cache blob."""
    t0 = time.time()
    sprint = {}
    f_settings = POOL.submit(_safe, sess.get_settings)
    f_board = POOL.submit(_safe, sess.get_clan_leaderboard)
    f_players = POOL.submit(_safe, sess.get_players)
    f_season = POOL.submit(_safe, sess.get_season_leaderboard)
    f_boost = POOL.submit(_safe, sess.get_boosters)
    f_sh = POOL.submit(_safe, sess.get_stronghold_info)
    f_acc = POOL.submit(_safe, sess.get_account_info)
    if not sess.clan_id:
        sess.load_clan_id()
    sprint = f_settings.result() or {}
    sprint_start = int(sprint.get('sprint_start_date') or 0)
    board_self, board_total, clans_top = f_board.result() or (None, None, [])
    season_self, season_top = f_season.result() or (None, [])
    f_combat = POOL.submit(_safe, sess.get_combat_pages, sprint_start)
    f_journal = POOL.submit(_safe, sess.get_journal_pages, sprint_start)
    f_gm = POOL.submit(_safe, sess.get_gm_probes, sess.clan_id)
    data = {
        'sprint': sprint,
        'board_self': board_self,
        'board_total': board_total,
        'clans_top': clans_top,
        'season_self': season_self,
        'season_top': season_top,
        'boosters': f_boost.result(),
        'account_info': f_acc.result() or {},
        'stronghold_info': f_sh.result() or {},
        'players': f_players.result() or [],
        'combat': f_combat.result() or {},
        'journal': f_journal.result() or {},
        'gm': f_gm.result() or {},
    }
    if sprint_start and not data['combat'] and not data['journal']:
        log.warning('recompute: no combat/journal battles for sprint start %s', sprint_start)
    raw = pipeline.build_raw_cache(sess, data)
    log.info('recompute clan %s: %.1fs (combat %d, journal %d, matched %d, players %d)',
             sess.clan_id, time.time() - t0, len(data['combat']), len(data['journal']),
             raw['matches_count'], len(raw['players']))
    return raw


def archive_sprint_change(clan_id, prev_raw, new_raw):
    """Sprint switched: archive the previous sprint's battles for history."""
    try:
        if not prev_raw:
            return
        prev_n = prev_raw.get('sprint_number')
        new_n = new_raw.get('sprint_number')
        if prev_n is None or new_n is None or int(prev_n) == int(new_n):
            return
        if not prev_raw.get('raw_battles'):
            return
        s = prev_raw.get('sprint') or {}
        store.set('clan:%d:hist:%d' % (clan_id, int(prev_n)),
                  {'sprint': s, 'raw_battles': prev_raw['raw_battles']},
                  ttl=120 * 86400)
        idx = store.get('clan:%d:sprints' % clan_id) or {}
        idx[str(int(prev_n))] = {'start': s.get('sprint_start_date'),
                                 'end': s.get('sprint_end_date'),
                                 'name': s.get('name')}
        store.set('clan:%d:sprints' % clan_id, idx, ttl=120 * 86400)
        log.info('sprint archived: #%s (clan %s)', prev_n, clan_id)
    except Exception:
        log.exception('archive failed')


def load_history_archives(clan_id):
    idx = store.get('clan:%d:sprints' % clan_id) or {}
    futs = {int(n): POOL.submit(store.get, 'clan:%d:hist:%d' % (clan_id, int(n)))
            for n in idx.keys()}
    archives = {}
    for number, fut in futs.items():
        blob = fut.result()
        if isinstance(blob, dict):
            archives[number] = blob
    return archives


# ============================ endpoints ======================================

@app.get('/api/payload')
def api_payload(request: Request,
                spa_id: int = 0,
                periphery_id: int = 0,
                battles_limit: int = 60,
                my_commander: str = '',
                groups: str = '{}'):
    try:
        key = request.headers.get('x-mod-key', '')
        jwt = request.headers.get('x-wg-jwt', '')
        if not config.MOD_KEY or not hmac.compare_digest(key.encode('utf-8'),
                                                         config.MOD_KEY.encode('utf-8')):
            return _err('bad key')
        if not jwt:
            return _err('no jwt')
        if not store.rate_hit(spa_id):
            return _err('rate limited', code=429)
        try:
            battles_limit = max(1, min(5000, int(battles_limit)))
        except Exception:
            battles_limit = 60
        try:
            groups = json.loads(groups) if groups else {}
        except Exception:
            groups = {}
        if not isinstance(groups, dict):
            groups = {}
        my_commander = (my_commander or '').strip() or None

        sess, _ctx_key = resolve_session(jwt, periphery_id, spa_id)
        clan_id = sess.clan_id
        admin.note_lastctx(jwt)
        # белый список: clan_id из живого verify WGSH (jwt<->spa_id связаны
        # самим verify, подмена query не проходит); ACL из админки перекрывает
        # env-списки; каждый визит пишется в журнал админки
        ok, reason = admin.allowed(spa_id, clan_id)
        admin.record_visit(spa_id, clan_id, ok, reason)
        if not ok:
            log.info('denied: spa %s clan %s (%s)', spa_id, clan_id, reason)
            return _err('not allowed')
        raw_key = 'clan:%d:raw' % clan_id
        raw = store.get(raw_key)
        now = time.time()
        did_recompute = False
        if not raw or (now - raw.get('generated_at', 0)) >= config.REFETCH_TTL:
            if store.acquire_lock('raw:%d' % clan_id, 90):
                try:
                    prev = raw
                    raw = recompute(sess)
                    archive_sprint_change(clan_id, prev, raw)
                    store.set(raw_key, raw, ttl=config.RAW_TTL)
                    did_recompute = True
                except AuthError:
                    raise
                except Exception:
                    log.exception('recompute failed')
                    if raw is None:
                        return _err('recompute failed', code=502)
                finally:
                    store.release_lock('raw:%d' % clan_id)
            else:
                # another instance is computing; wait for a fresh blob
                for _ in range(15):
                    time.sleep(1.0)
                    raw = store.get(raw_key)
                    if raw and (time.time() - raw.get('generated_at', 0)) < config.REFETCH_TTL * 2:
                        break
                if raw is None:
                    return _err('busy, try again', code=503)

        # ---- ELO: cached first, then one batch per request (client polls) ----
        elo_state = store.get('clan:%d:elo' % clan_id) or {}
        ids = pipeline.needed_elo_ids(raw.get('raw_battles'))
        elo_by_clan, pending = pipeline.elo_split(elo_state, ids)
        if pending and not did_recompute and store.acquire_lock('elo:%d' % clan_id, 25):
            try:
                batch = pending[:config.ELO_BATCH]
                fetched = fetch_elo_batch(sess, batch)
                now = int(time.time())
                for cid in batch:
                    if cid in fetched:
                        elo_state[str(cid)] = [fetched[cid], now]
                    else:
                        elo_state[str(cid)] = [None, now]  # fail-mark: backoff
                store.set('clan:%d:elo' % clan_id, elo_state, ttl=7 * 86400)
                elo_by_clan, pending = pipeline.elo_split(elo_state, ids)
            except Exception:
                log.exception('elo batch failed')
            finally:
                store.release_lock('elo:%d' % clan_id)

        # ---- per-user stats (my_fame / my_clan_fame) ----
        stats = None
        try:
            r = sess._wgcg_get('/wgshevents/account/stats')
            if r.status_code == 200:
                stats = r.json()
        except Exception:
            pass
        if stats is None:
            try:
                sess.wgcg_auth()
                stats = sess.get_stats()
            except Exception:
                stats = None

        history = pipeline.build_history(raw, load_history_archives(clan_id), groups)
        payload = pipeline.build_payload(
            raw, elo_by_clan, bool(pending), groups, my_commander, battles_limit,
            my_fame=(stats or {}).get('account_fame_points'),
            my_clan_fame=(stats or {}).get('clan_fame_points'),
            spa_id=spa_id, history=history)
        return JSONResponse(payload)
    except AuthError as e:
        return _err(str(e))
    except Exception:
        log.exception('payload failed')
        return _err('internal error', code=500)


@app.get('/api/health')
def api_health():
    return {'ok': True, 'version': config.VERSION, 'store': store.health()}


# ============================ admin panel ====================================

def _admin_guard(key):
    if not admin.check_key(key or ''):
        return JSONResponse({'error': 'not found'}, status_code=404)
    return None


@app.get('/api/admin')
def admin_page(key: str = ''):
    guard = _admin_guard(key)
    if guard:
        return guard
    return HTMLResponse(admin._PAGE)


@app.get('/api/admin/state')
def admin_state(key: str = ''):
    guard = _admin_guard(key)
    if guard:
        return guard
    acl = admin.get_acl()
    if acl is None:
        on = bool(config.ALLOWED_CLANS or config.ALLOWED_SPA_IDS)
        clans, spa_ids = sorted(config.ALLOWED_CLANS), sorted(config.ALLOWED_SPA_IDS)
        deny = []
    else:
        on, clans, spa_ids = acl['on'], acl['clans'], acl['spa_ids']
        deny = acl.get('deny_spa') or []
    return JSONResponse({'on': on, 'clans': clans, 'spa_ids': spa_ids,
                         'deny_spa': deny,
                         'visits': admin.enrich(admin.recent_visits()),
                         'version': config.VERSION})


@app.post('/api/admin/acl')
async def admin_acl(request: Request, key: str = ''):
    guard = _admin_guard(key)
    if guard:
        return guard
    try:
        body = await request.json()
    except Exception:
        body = {}

    def parse_list(v):
        items = v if isinstance(v, list) else str(v or '').replace(';', ',') \
            .replace('\n', ',').replace(' ', ',').split(',')
        return [str(x).strip() for x in items if str(x).strip()]

    if body.get('action'):
        action = str(body.get('action'))
        if action not in ('approve', 'deny', 'approve_clan'):
            return JSONResponse({'ok': False, 'error': 'bad action'}, status_code=400)
        blob = admin.apply_action(action, body.get('spa_id'), body.get('clan_id'))
        log.info('acl action %s: spa=%s clan=%s -> clans=%s spa_ids=%s deny=%s',
                 action, body.get('spa_id'), body.get('clan_id'),
                 blob['clans'], blob['spa_ids'], blob['deny_spa'])
    else:
        blob = admin.save_acl(bool(body.get('on')),
                              parse_list(body.get('clans')),
                              parse_list(body.get('spa_ids')),
                              parse_list(body.get('deny_spa')))
        log.info('acl updated: on=%s clans=%s spa_ids=%s deny=%s',
                 blob['on'], blob['clans'], blob['spa_ids'], blob['deny_spa'])
    return JSONResponse({'ok': True, 'on': blob['on'], 'clans': blob['clans'],
                         'spa_ids': blob['spa_ids'], 'deny_spa': blob['deny_spa']})


@app.get('/')
def root():
    return {'service': 'sh-points-net', 'version': config.VERSION,
            'endpoints': ['/api/payload', '/api/health']}
