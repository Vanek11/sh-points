# -*- coding: utf-8 -*-
"""Сборка мода «Свой камуфляж» (camo.editor) — py2.7-компиляция + mtmod.

Запуск: python -I scripts/build_camo.py [--install]
Флаги:
  --install     скопировать собранный mtmod в C:\\Games\\Tanki\\mods\\1.46.0.0\\
  --skip-swf    не вызывать mxmlc (использовать уже собранный swf)
"""
import os
import shutil
import subprocess
import sys
import zipfile

RATTE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMO = os.path.join(RATTE, 'camo_editor')
PY27 = os.path.join(RATTE, 'tools', 'py27', 'extracted', 'python.exe')
MXMLC = os.path.join(RATTE, 'tools', 'flex', 'apache-flex-sdk-4.16.1-bin', 'bin', 'mxmlc.bat')
LIB_SRC = os.path.join(RATTE, 'razlom_research', 'lib_src', 'scripts')
STAGE = os.path.join(CAMO, 'build', 'stage')
MODS_DIR = r'C:\Games\Tanki\mods\1.46.0.0'
VERSION = '0.1.0'


def py_compile(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # ВАЖНО: co_filename в pyc должен быть ASCII (относительный путь), иначе
    # логгер игры падает с UnicodeDecodeError на не-ASCII пути (в py2 аргументы
    # subprocess приходят в cp1251). Компилируем с cwd=RATTE и путём ASCII.
    rel = os.path.relpath(src, RATTE).replace(os.sep, '/')
    rel_dst = os.path.relpath(dst, RATTE).replace(os.sep, '/')
    r = subprocess.call([PY27, '-c',
        'import py_compile, sys; py_compile.compile(sys.argv[1], sys.argv[2])',
        rel, rel_dst], cwd=RATTE)
    if r != 0:
        raise SystemExit('py_compile FAILED: %s' % src)
    print('compiled', os.path.relpath(dst, STAGE))


def build_swf():
    out = os.path.join(CAMO, 'swf', 'build', 'camoEditorPanel.swf')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [MXMLC,
           '-load-config=' + os.path.join(CAMO, 'swf', 'camo-config.xml'),
           '-source-path=' + LIB_SRC + ',' + os.path.join(CAMO, 'swf', 'src'),
           os.path.join(CAMO, 'swf', 'src', 'CamoEditorPanel.as'),
           '-output=' + out]
    print('mxmlc...')
    r = subprocess.call(cmd)
    if r != 0:
        raise SystemExit('mxmlc FAILED (%d)' % r)
    if not os.path.isfile(out):
        raise SystemExit('mxmlc produced no output')
    print('swf ok:', out)
    return out


def main():
    skip_swf = '--skip-swf' in sys.argv
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    mods = os.path.join(STAGE, 'res', 'scripts', 'client', 'gui', 'mods')
    flash = os.path.join(STAGE, 'res', 'gui', 'flash')
    py_compile(os.path.join(CAMO, 'src', 'mod_camo_editor.py'),
               os.path.join(mods, 'mod_camo_editor.pyc'))
    py_compile(os.path.join(CAMO, 'src', 'ce_img.py'),
               os.path.join(mods, 'ce_img.pyc'))
    if not skip_swf:
        build_swf()
    os.makedirs(flash, exist_ok=True)
    shutil.copy2(os.path.join(CAMO, 'swf', 'build', 'camoEditorPanel.swf'),
                 os.path.join(flash, 'camoEditorPanel.swf'))
    shutil.copy2(os.path.join(CAMO, 'src', 'meta.xml'),
                 os.path.join(STAGE, 'meta.xml'))

    out = os.path.join(CAMO, 'build', 'camo.editor_%s.mtmod' % VERSION)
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
