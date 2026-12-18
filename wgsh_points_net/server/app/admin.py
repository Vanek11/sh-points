# -*- coding: utf-8 -*-
"""Admin panel backend: ACL stored in KV (edits apply instantly, no redeploy),
visit log (who knocked, allowed/denied), nickname/clan-tag resolution.

ACL semantics (same for env lists and KV lists):
  empty lists            -> unrestricted (any valid JWT with MOD_KEY)
  on=True, lists filled  -> pass if spa_id in spa_ids OR clan_id in clans
"""
import time

from . import config, store
from .upstream import Upstream

ACL_KEY = 'admin:acl'
VISITS_KEY = 'admin:visits'
LASTCTX_KEY = 'admin:lastctx'
VISITS_MAX = 300


# ============================ ACL ============================

def get_acl():
    """KV ACL blob or None (None = use env lists)."""
    blob = store.get(ACL_KEY)
    if isinstance(blob, dict) and blob.get('set'):
        return {'set': True, 'on': bool(blob.get('on')),
                'clans': [str(x) for x in (blob.get('clans') or [])],
                'spa_ids': [str(x) for x in (blob.get('spa_ids') or [])],
                'deny_spa': [str(x) for x in (blob.get('deny_spa') or [])]}
    return None


def _from_env():
    return {'set': True, 'on': bool(config.ALLOWED_CLANS or config.ALLOWED_SPA_IDS),
            'clans': sorted(config.ALLOWED_CLANS),
            'spa_ids': sorted(config.ALLOWED_SPA_IDS),
            'deny_spa': []}


def save_acl(on, clans, spa_ids, deny_spa=None):
    blob = {'set': True, 'on': bool(on),
            'clans': sorted({str(x).strip() for x in clans if str(x).strip()}),
            'spa_ids': sorted({str(x).strip() for x in spa_ids if str(x).strip()}),
            'deny_spa': sorted({str(x).strip() for x in (deny_spa or []) if str(x).strip()})}
    store.set(ACL_KEY, blob, ttl=None)
    return blob


def apply_action(action, spa_id, clan_id):
    """кнопки админки: approve/deny по человеку, approve клана целиком."""
    spa_id = str(spa_id or '').strip()
    clan_id = str(clan_id or '').strip()
    acl = get_acl() or _from_env()
    spa_ids = list(acl.get('spa_ids') or [])
    deny = list(acl.get('deny_spa') or [])
    clans = list(acl.get('clans') or [])
    if action == 'approve':
        deny = [x for x in deny if x != spa_id]
        if spa_id and spa_id not in spa_ids:
            spa_ids.append(spa_id)
        acl['on'] = True
    elif action == 'deny':
        spa_ids = [x for x in spa_ids if x != spa_id]
        if spa_id and spa_id not in deny:
            deny.append(spa_id)
        acl['on'] = True
    elif action == 'approve_clan' and clan_id:
        if clan_id not in clans:
            clans.append(clan_id)
        acl['on'] = True
    return save_acl(acl['on'], clans, spa_ids, deny)


def allowed(spa_id, clan_id):
    """Effective check: KV ACL overrides env lists when present."""
    spa_id = str(spa_id)
    clan_id = str(clan_id)
    acl = get_acl()
    if acl is None:
        clans, spas = config.ALLOWED_CLANS, config.ALLOWED_SPA_IDS
        restricted = bool(clans or spas)
        if not restricted:
            return True, None
        ok = ((clans and clan_id in clans) or (spas and spa_id in spas))
        return ok, None if ok else 'whitelist (env)'
    if not acl['on']:
        return True, None
    if spa_id in (acl.get('deny_spa') or []):
        return False, 'acl: запрещён админом'
    if not acl['clans'] and not acl['spa_ids']:
        return False, 'acl: empty list'
    ok = ((acl['clans'] and clan_id in acl['clans'])
          or (acl['spa_ids'] and spa_id in acl['spa_ids']))
    return ok, None if ok else 'acl: not in list'


# ============================ visits ============================

def record_visit(spa_id, clan_id, ok, reason):
    try:
        visits = store.get(VISITS_KEY) or []
        if not isinstance(visits, list):
            visits = []
        visits.append({'ts': int(time.time()), 'spa_id': str(spa_id),
                       'clan_id': str(clan_id or ''), 'ok': bool(ok),
                       'reason': reason or ''})
        store.set(VISITS_KEY, visits[-VISITS_MAX:], ttl=60 * 86400)
    except Exception:
        pass


def recent_visits():
    visits = store.get(VISITS_KEY) or []
    return visits if isinstance(visits, list) else []


def note_lastctx(jwt):
    store.set(LASTCTX_KEY, {'jwt': jwt}, ttl=config.JWT_CTX_TTL)


def _pick_jwt():
    blob = store.get(LASTCTX_KEY) or {}
    return blob.get('jwt')


# ============================ ident resolution ============================

def _resolve(spa_ids, clan_ids):
    """nick per spa_id + tag per clan_id, via WG gateway with the most recent
    user's JWT. Cached long (idents rarely change)."""
    need_spa = [s for s in spa_ids if not store.get('admin:ident:spa:%s' % s)]
    need_clan = [c for c in clan_ids if c and not store.get('admin:ident:clan:%s' % c)]
    if not need_spa and not need_clan:
        return
    jwt = _pick_jwt()
    if not jwt:
        return
    sess = Upstream(jwt)
    try:
        if need_spa:
            r = sess._wgcg_get('/accounts/names/?id=%s' % ','.join(s[:12] for s in need_spa[:40]))
            if r.status_code == 200 and isinstance(r.json(), list):
                for nm in r.json():
                    if isinstance(nm, dict) and nm.get('id') is not None and nm.get('name'):
                        store.set('admin:ident:spa:%s' % nm['id'],
                                  {'nick': nm['name']}, ttl=90 * 86400)
        if need_clan:
            r = sess._wgcg_get('/clans/info/?clan_ids=%s' % ','.join(c for c in need_clan[:40]))
            data = r.json() if r.status_code == 200 else None
            items = data.get('clans') if isinstance(data, dict) else data
            if isinstance(items, list):
                for cl in items:
                    if isinstance(cl, dict) and cl.get('clan_id') and cl.get('tag'):
                        store.set('admin:ident:clan:%s' % cl['clan_id'],
                                  {'tag': cl['tag'], 'name': cl.get('name') or ''},
                                  ttl=90 * 86400)
    except Exception:
        pass


def enrich(visits):
    """Visits + resolved nicknames/tags (resolving missing ones on the fly)."""
    spa_ids = sorted({v.get('spa_id') for v in visits if v.get('spa_id')})[:40]
    clan_ids = sorted({v.get('clan_id') for v in visits if v.get('clan_id')})[:40]
    _resolve(spa_ids, clan_ids)
    acl = get_acl() or {'deny_spa': []}
    deny = set(acl.get('deny_spa') or [])
    out = []
    for v in visits[-VISITS_MAX:]:
        spa = store.get('admin:ident:spa:%s' % v.get('spa_id')) or {}
        cl = store.get('admin:ident:clan:%s' % v.get('clan_id')) or {}
        out.append({'ts': v.get('ts'), 'spa_id': v.get('spa_id'),
                    'nick': spa.get('nick'), 'clan_id': v.get('clan_id'),
                    'tag': cl.get('tag'), 'ok': v.get('ok'), 'reason': v.get('reason'),
                    'denied': v.get('spa_id') in deny})
    return out


# ============================ page ============================

_PAGE = u"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>SH Points Net — админка</title><style>
html,body{background:#14161c;color:#dfe6f0;font-family:Arial,sans-serif;margin:0;padding:16px}
h2{color:#5ad1ff;margin:0 0 10px}
h3{color:#8b95a7;font-size:13px;margin:18px 0 6px;text-transform:uppercase}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:5px 9px;text-align:left;border-bottom:1px solid #262c38;white-space:nowrap}
th{color:#8b95a7;font-weight:normal;font-size:11px;text-transform:uppercase}
.ok{color:#9fd894}.denied{color:#ff8a80}
textarea{width:320px;height:70px;background:#1c2029;color:#dfe6f0;border:1px solid #2c3342;border-radius:6px;padding:6px;font-size:13px}
button{background:#173247;border:1px solid #2f6a94;color:#bfe3ff;border-radius:6px;padding:6px 14px;cursor:pointer}
button:hover{background:#1e4b6b}
button.mini{padding:2px 8px;font-size:11px;margin-right:4px;border-radius:4px}
.wrap{display:flex;gap:40px;flex-wrap:wrap}
label{font-size:13px;color:#dfe6f0}
#msg{color:#9fd894;font-size:12px;margin-left:10px}
.stale{color:#8b95a7;font-size:11px}
</style></head><body>
<h2>SH Points Net — админка</h2>
<div class="wrap">
 <div>
  <h3>Доступ</h3>
  <label><input type="checkbox" id="on"> Ограничение включено</label><br><br>
  <label>Кланы (clan.id, через запятую/строку):</label><br>
  <textarea id="clans"></textarea><br>
  <label>Аккаунты (spa_id, через запятую/строку):</label><br>
  <textarea id="spas"></textarea><br>
  <label>Запрещённые (кнопка «не аппрув» ведёт сюда):</label><br>
  <textarea id="deny"></textarea><br><br>
  <button onclick="save()">Сохранить</button><span id="msg"></span>
  <p class="stale">Пустой список = не ограничивать. Изменения применяются
  сразу, передеплой не нужен. Выключенный чекбокс = доступ всем с модом.</p>
 </div>
 <div style="flex:1;min-width:420px">
  <h3>Кто стучался (последние 300)</h3>
  <table id="t"><thead><tr><th>Время МСК</th><th>Ник</th><th>Клан</th>
  <th>spa_id</th><th>Статус</th><th>Причина</th></tr></thead><tbody></tbody></table>
 </div>
</div>
<script>
var KEY = new URLSearchParams(location.search).get('key') || '';
function fmtTs(ts){var d=new Date((ts+10800)*1000);
 return ('0'+d.getUTCHours()).slice(-2)+':'+('0'+d.getUTCMinutes()).slice(-2)+' '+
 ('0'+d.getUTCDate()).slice(-2)+'.'+('0'+(d.getUTCMonth()+1)).slice(-2);}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){
 return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function load(){
 fetch('/api/admin/state?key='+encodeURIComponent(KEY))
 .then(function(r){return r.ok?r.json():Promise.reject(r.status);})
 .then(function(st){
  document.getElementById('on').checked = st.on;
  document.getElementById('clans').value = (st.clans||[]).join(', ');
  document.getElementById('spas').value = (st.spa_ids||[]).join(', ');
  document.getElementById('deny').value = (st.deny_spa||[]).join(', ');
  var tb = document.querySelector('#t tbody');
  var rows = (st.visits||[]).slice().reverse().map(function(v){
   var cls = v.ok ? 'ok' : 'denied';
   var stat = v.ok ? 'допущен' : 'отказ';
   if (v.denied) stat += ' · ЗАПРЕЩЁН';
   var who = v.nick ? esc(v.nick) : '?';
   var tag = v.tag ? ('['+esc(v.tag)+']') : (v.clan_id ? ('id '+esc(v.clan_id)) : '-');
   var btns = '<button class="mini" onclick="act(\'approve\',\''+esc(v.spa_id)+'\')">аппрув</button>'+
    '<button class="mini" onclick="act(\'deny\',\''+esc(v.spa_id)+'\')">не аппрув</button>'+
    (v.clan_id ? '<button class="mini" onclick="act(\'approve_clan\',\'\',\''+esc(v.clan_id)+'\')">+клан</button>' : '');
   return '<tr><td>'+fmtTs(v.ts)+'</td><td>'+who+'</td><td>'+tag+'</td>'+
    '<td>'+esc(v.spa_id)+'</td><td class="'+cls+'">'+stat+'</td>'+
    '<td>'+esc(v.reason||'')+'</td><td>'+btns+'</td></tr>';});
  tb.innerHTML = rows.join('') || '<tr><td colspan=7>пока никто не стучался</td></tr>';
 })
 .catch(function(e){document.getElementById('msg').textContent='ошибка: '+e;});
}
function act(action, spa, clan){
 fetch('/api/admin/acl?key='+encodeURIComponent(KEY),{method:'POST',
  headers:{'Content-Type':'application/json'},
  body:JSON.stringify({action:action, spa_id:spa, clan_id:clan})})
 .then(function(r){return r.json();})
 .then(function(r){document.getElementById('msg').textContent =
  r.ok ? 'готово: '+action : ('ошибка: '+(r.error||'?')); load();});
}
function save(){
 var body = {on: document.getElementById('on').checked,
  clans: document.getElementById('clans').value,
  spa_ids: document.getElementById('spas').value};
 fetch('/api/admin/acl?key='+encodeURIComponent(KEY),{method:'POST',
  headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
 .then(function(r){return r.json();})
 .then(function(r){document.getElementById('msg').textContent =
  r.ok ? 'сохранено, действует сразу' : ('ошибка: '+(r.error||'?')); load();});
}
load(); setInterval(load, 10000);
</script></body></html>"""


def check_key(key):
    return bool(config.ADMIN_KEY) and key == config.ADMIN_KEY
