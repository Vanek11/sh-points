# -*- coding: utf-8 -*-
# monitor_0160.py - follow game python.log, keep SH_POINTS/RZL_SHOP/errors in a monitor file.
import io
import os
import re
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

LOG = r'C:\Games\Tanki\python.log'
OUT = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\monitor_0160.log'

# interesting lines: our mods + everything that smells like an error
MARKS = ('SH_POINTS', 'RZL_SHOP', 'WGSH_UNFR', 'WGSH_SCOUT', 'wgsh_points',
         'shPointsPanel', 'RZL')
ERR = ('ERROR', 'Error', 'error', 'Exception', 'Traceback', 'CRITICAL', 'WARNING')
# noisy error lines we do not care about
NOISE = ('MMG_FX', 'voip', 'Voip', 'Sprawl', 'AvatarControl', 'bw_core',
         'XMLStruct', 'SoundManager', 'physics', 'resource', 'ResMgr')

pos = 0
last_size = -1
f_out = io.open(OUT, 'a', encoding='utf-8')
f_out.write(u'=== monitor start %s ===\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
f_out.flush()

while True:
    try:
        size = os.path.getsize(LOG)
    except OSError:
        time.sleep(2)
        continue
    if size < last_size:
        # rotation/truncate
        pos = 0
    last_size = size
    if size == pos:
        time.sleep(2)
        continue
    try:
        with io.open(LOG, 'rb') as f:
            if pos:
                f.seek(pos)
            chunk = f.read()
        pos = size
    except (OSError, IOError):
        time.sleep(2)
        continue
    if not chunk:
        continue
    ts = time.strftime('[%H:%M:%S]')
    out_lines = []
    for raw in chunk.splitlines():
        line = raw.decode('utf-8', 'replace').rstrip()
        if not line:
            continue
        hit = any(m in line for m in MARKS)
        err_hit = any(e in line for e in ERR) and not any(n in line for n in NOISE)
        if hit or err_hit:
            out_lines.append(line)
    if out_lines:
        f_out.write(u'%s pylog +%d\n' % (ts, len(out_lines)))
        for l in out_lines:
            f_out.write(l + u'\n')
        f_out.flush()
    time.sleep(2)
