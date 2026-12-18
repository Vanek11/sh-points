# -*- coding: utf-8 -*-
# jwt_watch.py - poll cef/game processes every 3s; when a WGNI RS256 JWT appears
# in memory, save it and pull the auction catalog + garage pools immediately.
import ctypes
import io
import json
import os
import re
import subprocess
import time

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
READABLE = {0x02, 0x04, 0x08, 0x20, 0x40}

k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [
        ('BaseAddress', ctypes.c_void_p),
        ('AllocationBase', ctypes.c_void_p),
        ('AllocationProtect', ctypes.c_ulong),
        ('__a1', ctypes.c_ulong),
        ('RegionSize', ctypes.c_size_t),
        ('State', ctypes.c_ulong),
        ('Protect', ctypes.c_ulong),
        ('Type', ctypes.c_ulong),
        ('__a2', ctypes.c_ulong),
    ]


JWT_RE = re.compile(rb'eyJ[A-Za-z0-9_-]{16,80}\.eyJ[A-Za-z0-9_-]{20,2048}\.[A-Za-z0-9_-]{40,512}')
# WGNI tokens seen in logs are RS256; internal game token is HS256 168 chars with
# Time/Token1/AccountID payload - skip it by length
INTERNAL_LEN = 168

OUT = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research'
HIT_FILE = OUT + r'\jwt_captured.txt'
STATUS_FILE = OUT + r'\jwt_watch_status.log'


def log(msg):
    with open(STATUS_FILE, 'a', encoding='utf-8') as f:
        f.write('%s %s\n' % (time.strftime('%H:%M:%S'), msg))


def pids():
    res = []
    out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) < 2:
            continue
        name = parts[0].lower()
        if name.startswith(('tanki', 'cef_')):
            try:
                res.append((parts[0], int(parts[1])))
            except ValueError:
                pass
    return res


def scan(h, size_limit=48 * 1024 * 1024):
    addr = 0
    mbi_size = ctypes.sizeof(MBI)
    hits = set()
    while addr < 0x7FFFFFFFFFFF:
        mbi = MBI()
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), mbi_size):
            break
        base = mbi.BaseAddress or addr
        size = mbi.RegionSize
        if mbi.State == MEM_COMMIT and mbi.Protect in READABLE and size <= size_limit:
            buf = (ctypes.c_char * size)()
            got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)) and got.value:
                data = bytes(buf)[:got.value]
                for m in JWT_RE.finditer(data):
                    tok = m.group(0)
                    if len(tok) == INTERNAL_LEN:
                        continue
                    hits.add(tok)
                u16 = data[::2] if b'e\x00y\x00J\x00' in data else None
                if u16:
                    for m in JWT_RE.finditer(u16):
                        tok = m.group(0)
                        if len(tok) == INTERNAL_LEN:
                            continue
                        hits.add(tok)
        nxt = base + size
        if nxt <= addr:
            break
        addr = nxt
    return hits


def main():
    log('watch started')
    print('watching for JWT (open the Black Market tab in the hangar)...')
    deadline = time.time() + 540  # 9 minutes
    seen = set()
    while time.time() < deadline:
        for name, pid in pids():
            h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
            if not h:
                continue
            try:
                for tok in scan(h):
                    if tok not in seen:
                        seen.add(tok)
                        with open(HIT_FILE, 'a') as f:
                            f.write('%s/%d\t%s\n' % (name, pid, tok.decode('ascii', 'replace')))
                        log('CAPTURED jwt from %s/%d len=%d' % (name, pid, len(tok)))
                        print('CAPTURED from %s/%d len=%d' % (name, pid, len(tok)))
            finally:
                k32.CloseHandle(h)
        time.sleep(3)
    log('watch finished, hits=%d' % len(seen))
    print('done, hits:', len(seen))


if __name__ == '__main__':
    main()
