# -*- coding: utf-8 -*-
# scan_token2.py - scan multiple processes for WGNI RS256 JWTs (ascii + utf-16le)
import ctypes
import io
import os
import re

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


# full JWT: header starts eyJh (eyJhbGci...), 3+ dot segments, RS256 sig is long
JWT_RE = re.compile(rb'eyJhbGciOi[A-Za-z0-9_-]{4,40}\.[A-Za-z0-9_-]{20,2048}\.[A-Za-z0-9_-]{40,512}')
# fallback: any long eyJ..eyJ..sig
JWT_RE2 = re.compile(rb'eyJ[A-Za-z0-9_-]{16,80}\.eyJ[A-Za-z0-9_-]{20,2048}\.[A-Za-z0-9_-]{40,512}')

OUT = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research'
TOKENS_FILE = OUT + r'\tokens_wgni.txt'


def scan_pid(h, tag, found):
    addr = 0
    mbi_size = ctypes.sizeof(MBI)
    scanned = 0
    while addr < 0x7FFFFFFFFFFF:
        mbi = MBI()
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), mbi_size):
            break
        base = mbi.BaseAddress or addr
        size = mbi.RegionSize
        if mbi.State == MEM_COMMIT and mbi.Protect in READABLE and size < 64 * 1024 * 1024:
            buf = (ctypes.c_char * size)()
            got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)) and got.value:
                data = bytes(buf)[:got.value]
                scanned += got.value
                for rx in (JWT_RE, JWT_RE2):
                    for m in rx.finditer(data):
                        key = m.group(0)[:80]
                        if key not in found:
                            found[key] = (tag, m.group(0))
                # utf-16le: interleave nulls
                u16 = data[::2] if b'e\x00y\x00J\x00' in data else None
                if u16:
                    for rx in (JWT_RE, JWT_RE2):
                        for m in rx.finditer(u16):
                            key = 'u16:' + m.group(0)[:80].decode('ascii', 'ignore')
                            if key not in found:
                                found[key] = (tag, m.group(0))
        nxt = base + size
        if nxt <= addr:
            break
        addr = nxt
    return scanned


def main():
    pids = []
    out = os.popen('tasklist /FO CSV /NH').read()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) < 2:
            continue
        name, pid = parts[0], parts[1]
        if name.lower().startswith(('tanki', 'cef_')) or 'wotstat' in name.lower():
            try:
                pids.append((name, int(pid)))
            except ValueError:
                pass
    print('targets:', pids)
    found = {}
    with open(TOKENS_FILE, 'w') as f:
        for name, pid in pids:
            h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
            if not h:
                print('%s pid=%d: open failed' % (name, pid))
                continue
            scanned = scan_pid(h, '%s/%d' % (name, pid), found)
            print('%s pid=%d scanned %.0f MB' % (name, pid, scanned / 1048576.0))
            k32.CloseHandle(h)
        for key, (tag, tok) in found.items():
            f.write('%s\t%s\n' % (tag, tok.decode('ascii', 'replace')))
    print('unique candidates:', len(found), '->', TOKENS_FILE)


if __name__ == '__main__':
    main()
