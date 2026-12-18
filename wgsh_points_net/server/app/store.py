# -*- coding: utf-8 -*-
"""Storage layer: Vercel KV / Upstash REST with in-memory L1.

Values are python objects serialized as gzip+base64 blobs (cyrillic-safe,
compact, fits Upstash REST bodies). L1 makes warm serverless instances and
local dev fast; KV is the source of truth across instances.
"""
import base64
import gzip
import json
import threading
import time
import uuid

import requests

from . import config

_lock = threading.Lock()
_L1 = {}  # key -> (expires_at, value)

_kv_url = (config.KV_REST_API_URL or '').rstrip('/')
_kv_token = config.KV_REST_API_TOKEN or ''
kv_enabled = bool(_kv_url and _kv_token)


def _encode(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return base64.b64encode(gzip.compress(raw, 6)).decode('ascii')


def _decode(blob):
    return json.loads(gzip.decompress(base64.b64decode(blob)).decode('utf-8'))


def _kv_get(key):
    r = requests.get('%s/get/%s' % (_kv_url, key),
                     headers={'Authorization': 'Bearer %s' % _kv_token},
                     timeout=10)
    if r.status_code != 200:
        return None
    result = r.json().get('result')
    return None if result is None else result


def _kv_set(key, blob, ex=None, nx=False):
    params = {}
    if ex:
        params['ex'] = int(ex)
    if nx:
        params['nx'] = 'true'
    r = requests.post('%s/set/%s' % (_kv_url, key), params=params, data=blob.encode('ascii'),
                      headers={'Authorization': 'Bearer %s' % _kv_token}, timeout=10)
    return r.status_code == 200


def _kv_del(key):
    try:
        requests.get('%s/del/%s' % (_kv_url, key),
                     headers={'Authorization': 'Bearer %s' % _kv_token}, timeout=10)
    except Exception:
        pass


def _kv_incr(key, ex=None):
    r = requests.get('%s/incr/%s' % (_kv_url, key),
                     headers={'Authorization': 'Bearer %s' % _kv_token}, timeout=10)
    if r.status_code != 200:
        return 0
    value = int(r.json().get('result') or 0)
    if ex and value == 1:
        requests.get('%s/expire/%s/%d' % (_kv_url, key, int(ex)),
                     headers={'Authorization': 'Bearer %s' % _kv_token}, timeout=10)
    return value


def get(key):
    """Cached object or None."""
    now = time.time()
    with _lock:
        hit = _L1.get(key)
        if hit and hit[0] > now:
            return hit[1]
        if hit:
            del _L1[key]
    if not kv_enabled:
        return None
    blob = _kv_get(key)
    if blob is None:
        return None
    try:
        value = _decode(blob)
    except Exception:
        return None
    with _lock:
        _L1[key] = (now + 30, value)  # short L1 ttl: KV entry has its own lifetime
    return value


def set(key, value, ttl=None):
    """Store object (KV with ex=ttl seconds, plus L1)."""
    blob = _encode(value)
    if kv_enabled:
        try:
            _kv_set(key, blob, ex=ttl)
        except Exception:
            pass
    with _lock:
        _L1[key] = (time.time() + (ttl or 30), value)


def delete(key):
    with _lock:
        _L1.pop(key, None)
    if kv_enabled:
        _kv_del(key)


def acquire_lock(key, ttl):
    """SET NX EX. Returns True if we own the lock."""
    if not kv_enabled:
        # memory fallback (single-process local dev)
        with _lock:
            hit = _L1.get('lock:' + key)
            if hit and hit[0] > time.time():
                return False
            _L1['lock:' + key] = (time.time() + ttl, uuid.uuid4().hex)
        return True
    try:
        return _kv_set('lock:%s' % key, uuid.uuid4().hex[:12], ex=ttl, nx=True)
    except Exception:
        return False


def release_lock(key):
    delete('lock:' + key)


def rate_hit(spa_id, limit=None, window=60):
    """Rolling fixed-window counter. Returns True if the request is allowed."""
    limit = limit or config.RATE_LIMIT_PER_MIN
    bucket = int(time.time() // window)
    key = 'rl:%s:%d' % (spa_id, bucket)
    if not kv_enabled:
        with _lock:
            hit = _L1.get(key)
            count = (hit[1] if hit and hit[0] > time.time() else 0) + 1
            _L1[key] = (time.time() + window, count)
        return count <= limit
    try:
        count = _kv_incr(key, ex=window)
        return 0 < count <= limit
    except Exception:
        return True  # KV hiccup must not lock users out


def health():
    if not kv_enabled:
        return 'memory'
    try:
        r = requests.get('%s/get/__health__probe__' % _kv_url,
                         headers={'Authorization': 'Bearer %s' % _kv_token}, timeout=5)
        return 'kv' if r.status_code == 200 else 'kv-error-%s' % r.status_code
    except Exception:
        return 'kv-unreachable'
