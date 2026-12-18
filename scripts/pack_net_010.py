# pack_net_010.py - assemble wgsh_points_net stage and pack mtmod (stored zip).
# Does everything: py2 pyc compile, stage refresh, zip. Version - edit VERSION.
import os
import shutil
import subprocess
import zipfile

ROOT = r'C:\Users\ПК\Desktop\Project\Ratte'
PROJ = os.path.join(ROOT, 'wgsh_points_net')
STAGE = os.path.join(PROJ, 'build', 'stage')
PY27 = os.path.join(ROOT, 'tools', 'py27', 'extracted', 'python.exe')

VERSION = '1.0.3'
PYC_DST = os.path.join(STAGE, 'res', 'scripts', 'client', 'gui', 'mods', 'mod_wgsh_points_net.pyc')

# 1. pyc (python 2.7 of the game).
# ВАЖНО: компилируем с cwd=PROJ и ОТНОСИТЕЛЬНЫМ путём исходника — абсолютный
# путь (C:\Users\ПК\...) попадает в co_filename pyc, и форматтер лога игры
# падает на cp1251-байтах при каждой LOG_NOTE из мода (логи молча пропадают).
os.makedirs(os.path.dirname(PYC_DST), exist_ok=True)
subprocess.check_call([PY27, '-c',
    'import py_compile; py_compile.compile(r"src\\mod_wgsh_points_net.py", r"%s")' % PYC_DST],
    cwd=PROJ)

# 2. stage refresh
os.makedirs(os.path.join(STAGE, 'res', 'gui', 'flash'), exist_ok=True)
meta_src = os.path.join(PROJ, 'src', 'meta.xml')
shutil.copy(meta_src, os.path.join(STAGE, 'meta.xml'))
shutil.copy(os.path.join(PROJ, 'swf', 'build', 'shPointsNetPanel.swf'),
            os.path.join(STAGE, 'res', 'gui', 'flash', 'shPointsNetPanel.swf'))

# 3. pack (stored zip, forward slashes)
out = os.path.join(PROJ, 'build', 'wgsh.points_net_%s.mtmod' % VERSION)
zf = zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED)
for root, dirs, files in os.walk(STAGE):
    for f in files:
        p = os.path.join(root, f)
        arc = os.path.relpath(p, STAGE).replace(os.sep, '/')
        zf.write(p, arc)
zf.close()

z = zipfile.ZipFile(out)
for n in z.namelist():
    print(n, z.getinfo(n).file_size)
assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())
print('built:', out, os.path.getsize(out))
