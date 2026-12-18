# -*- coding: utf-8 -*-
"""Безопасная установка mtmod «Свой камуфляж».

Запуск: python -I scripts/install_camo.py
Ждёт, пока Tanki.exe не закроется (проверка ПРОЦЕССА, а не блокировки файла —
клиент открывает mtmod с write-share, поэтому блокировка ненадёжна),
копирует сборку и проверяет целостность.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time

RATTE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RATTE, 'camo_editor', 'build', 'camo.editor_0.1.0.mtmod')
DST_DIR = r'C:\Games\Tanki\mods\1.46.0.0'
DST = os.path.join(DST_DIR, os.path.basename(SRC))


def gameRunning():
    out = subprocess.check_output(['tasklist', '/FI', 'IMAGENAME eq Tanki.exe'])
    return 'Tanki.exe' in out.decode('mbcs', 'ignore')


def fileHash(p):
    h = hashlib.md5()
    f = open(p, 'rb')
    while True:
        b = f.read(1 << 20)
        if not b:
            break
        h.update(b)
    f.close()
    return h.hexdigest()


def main():
    if not os.path.isfile(SRC):
        raise SystemExit('no build: %s' % SRC)
    if os.path.isfile(DST) and fileHash(SRC) == fileHash(DST):
        print('already installed, same content')
        return
    print('waiting for Tanki.exe to close...')
    deadline = time.time() + 12 * 3600
    while time.time() < deadline:
        if not gameRunning():
            break
        time.sleep(5)
    else:
        raise SystemExit('TIMEOUT: game still running')
    time.sleep(3)
    if gameRunning():
        raise SystemExit('game respawned, abort')
    if not os.path.isdir(DST_DIR):
        os.makedirs(DST_DIR)
    shutil.copy2(SRC, DST)
    if fileHash(SRC) != fileHash(DST):
        raise SystemExit('copy verification FAILED')
    print('installed and verified:', DST, os.path.getsize(DST), 'bytes')


if __name__ == '__main__':
    main()
