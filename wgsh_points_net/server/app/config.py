# -*- coding: utf-8 -*-
"""Config from environment variables. All tunables in one place."""
import os

# Access key embedded in the client mtmod (X-Mod-Key header). Required.
MOD_KEY = os.environ.get('MOD_KEY', '')

# Admin panel key (?key=... on /api/admin). Unset -> panel disabled.
ADMIN_KEY = os.environ.get('ADMIN_KEY', '')

# Vercel KV / Upstash REST credentials. Without them the server runs
# memory-only (fine for local dev, useless for multi-instance prod).
# Два набора имён: старый first-party Vercel KV и новый marketplace-
# интегратор "Upstash for Redis" — подхватываем любой.
KV_REST_API_URL = (os.environ.get('KV_REST_API_URL')
                   or os.environ.get('UPSTASH_REDIS_REST_URL') or '')
KV_REST_API_TOKEN = (os.environ.get('KV_REST_API_TOKEN')
                     or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')

# Freshness window: raw clan data older than this is recomputed on request.
REFETCH_TTL = int(os.environ.get('REFETCH_TTL', '120'))

# KV blob lifetime for the raw clan cache (recompute also refreshes it).
RAW_TTL = int(os.environ.get('RAW_TTL', str(6 * 3600)))

# ELO cache entry lifetime, seconds (same as client mod 0.x: 1 hour).
ELO_TTL = int(os.environ.get('ELO_TTL', '3600'))

# Failed ELO fetch retry backoff, seconds.
ELO_FAIL_BACKOFF = int(os.environ.get('ELO_FAIL_BACKOFF', '300'))

# Max ELO clans fetched per payload request (client polls for the rest).
ELO_BATCH = int(os.environ.get('ELO_BATCH', '30'))

# Per-spa_id request budget, per rolling minute.
RATE_LIMIT_PER_MIN = int(os.environ.get('RATE_LIMIT_PER_MIN', '20'))

# Upstream (WGSH/WGCG) request timeout, seconds.
UPSTREAM_TIMEOUT = float(os.environ.get('UPSTREAM_TIMEOUT', '20'))

# Pacing between upstream requests within pagination/probe loops, seconds.
UPSTREAM_PACE = float(os.environ.get('UPSTREAM_PACE', '0.15'))

# JWT context cache lifetime (clan id + wgsh cookies per jwt), seconds.
JWT_CTX_TTL = int(os.environ.get('JWT_CTX_TTL', '600'))

VERSION = '1.0.3'


def _csv_set(name):
    """env '57776, 12345' -> {'57776','12345'}; пусто -> пустое множество."""
    raw = os.environ.get(name, '')
    return set(x.strip() for x in raw.split(',') if x.strip())


# Белые списки доступа. Пустое множество = не ограничивать (любой валидный
# JWT с ключом мода). Заполнить в Vercel env, например:
#   ALLOWED_CLANS=57776,194984
#   ALLOWED_SPA_IDS=63280344,122826176
# Изменение env -> Project -> Deployments -> Redeploy (один клик).
ALLOWED_CLANS = _csv_set('ALLOWED_CLANS')
ALLOWED_SPA_IDS = _csv_set('ALLOWED_SPA_IDS')
