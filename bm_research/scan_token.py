# -*- coding: utf-8 -*-
# scan_token.py - find JWT-ish tokens in the running Tanki.exe process memory
# (own machine, own game, own token - read-only). Prints lengths/prefixes only.
import ctypes
import ctypes.wintypes as wt
import os
import re
import sys

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_READWRITE = 0x04
PAGE_READONLY = 0x02
PAGE_WRITECOPY = 0x08
PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40

k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ('BaseAddress', ctypes.c_void_p),
        ('AllocationBase', ctypes.c_void_p),
        ('AllocationProtect', ctypes.c_ulong),
        ('__alignment1', ctypes.c_ulong),
        ('RegionSize', ctypes.c_size_t),
        ('State', ctypes.c_ulong),
        ('Protect', ctypes.c_ulong),
        ('Type', ctypes.c_ulong),
        ('__alignment2', ctypes.c_ulong),
    ]


# JWT/JWE-ish: eyJ...(.eyJ...)? signature parts; allow up to 5 dot segments
JWT_RE = re.compile(rb'eyJ[A-Za-z0-9_=-]{8,256}(?:\.[A-Za-z0-9_=-]{8,4096}){2,4}\.?[A-Za-z0-9_=-]{0,256}')


def find_pid(name='Tanki.exe'):
    out = os.popen('tasklist /FI "IMAGENAME eq %s" /FO CSV /NH' % name).read()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if parts and parts[0].lower() == name.lower():
            return int(parts[1])
    return None


def main():
    pid = find_pid()
    if not pid:
        print('Tanki.exe not found')
        return
    print('scanning PID', pid)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print('OpenProcess failed err=%d' % ctypes.get_last_error())
        return

    addr = 0
    mbi_size = ctypes.sizeof(MEMORY_BASIC_INFORMATION)
    found = {}
    scanned = 0
    CHUNK = 4 * 1024 * 1024
    OVERLAP = 4096
    while addr < 0x7FFFFFFFFFFF:
        mbi = MEMORY_BASIC_INFORMATION()
        res = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), mbi_size)
        if not res:
            break
        size = mbi.RegionSize
        base = mbi.BaseAddress or addr
        protect = mbi.Protect
        if mbi.State == MEM_COMMIT and protect in (PAGE_READWRITE, PAGE_READONLY, PAGE_WRITECOPY,
                                                   PAGE_EXECUTE_READ, PAGE_EXECUTE_READWRITE):
            buf = (ctypes.c_char * size)()
            got = ctypes.c_size_t(0)
            ok = k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got))
            if ok and got.value:
                data = bytes(buf)[:got.value]
                scanned += got.value
                for m in JWT_RE.finditer(data):
                    tok = m.group(0)
                    key = tok[:64]
                    if key not in found:
                        found[key] = tok
                # utf-16le variant: eyJ encoded as e\x00y\x00J\x00
                u16 = data.decode('utf-16-le', 'ignore')
                for m in JWT_RE.finditer(u16.encode('utf-8', 'ignore')):
                    tok = m.group(0)
                    key = ('u16:' + tok[:48].decode('utf-8', 'ignore'))
                    if key not in found:
                        found[key] = tok
        nxt = base + size
        if nxt <= addr:
            break
        addr = nxt

    print('scanned %.1f MB, unique candidates: %d' % (scanned / 1048576.0, len(found)))
    out_path = r'C:\Users\ПК\Desktop\Project\Ratte\bm_research\tokens_found.txt'
    with open(out_path, 'w', encoding='utf-8') as f:
        for key, tok in found.items():
            try:
                s = tok.decode('utf-8', 'replace')
            except Exception:
                s = repr(tok)
            f.write('len=%d %s\n%s\n\n' % (len(s), s[:40], s))
    print('saved to', out_path)
    k32.CloseHandle(h)


if __name__ == '__main__':
    main()
