# -*- coding: utf-8 -*-
"""Сборка прототипа CAMO_PROTO в .mtmod (запускать системным python3)."""
import os
import shutil
import subprocess
import sys
import zipfile

RATTE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROTO = os.path.join(RATTE, 'camo_research', 'proto')
PY27 = os.path.join(RATTE, 'tools', 'py27', 'extracted', 'python.exe')
STAGE = os.path.join(PROTO, 'stage')
MODS_DIR = r'C:\Games\Tanki\mods\1.46.0.0'


def py_compile(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = subprocess.call([PY27, '-c',
        'import py_compile, sys; py_compile.compile(sys.argv[1], sys.argv[2])',
        src, dst])
    if r != 0:
        raise SystemExit('py_compile FAILED: %s' % src)
    print('compiled', os.path.relpath(dst, STAGE))


def main():
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    mods = os.path.join(STAGE, 'res', 'scripts', 'client', 'gui', 'mods')
    py_compile(os.path.join(PROTO, 'mod_camo_proto.py'), os.path.join(mods, 'mod_camo_proto.pyc'))
    py_compile(os.path.join(RATTE, 'camo_editor', 'src', 'ce_img.py'), os.path.join(mods, 'ce_img.pyc'))

    meta = (u'<root>\n    <id>camo.proto</id>\n    <version>0.1.0</version>\n'
            u'    <name>CAMO: prototype</name>\n'
            u'    <description>Прототип подмены текстуры камуфляжа</description>\n</root>\n')
    f = open(os.path.join(STAGE, 'meta.xml'), 'wb')
    f.write(meta.encode('utf-8'))
    f.close()

    out = os.path.join(PROTO, 'camo.proto_0.1.0.mtmod')
    zf = zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED)
    for root, dirs, files in os.walk(STAGE):
        for fn in files:
            p = os.path.join(root, fn)
            arc = os.path.relpath(p, STAGE).replace(os.sep, '/')
            zf.write(p, arc)
    zf.close()
    print('packed', out)
    return out


if __name__ == '__main__':
    out = main()
    if '--install' in sys.argv:
        dst = os.path.join(MODS_DIR, os.path.basename(out))
        shutil.copy2(out, dst)
        print('installed ->', dst)
