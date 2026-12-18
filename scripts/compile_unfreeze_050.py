# -*- coding: utf-8 -*-
# compile_unfreeze_050.py - py2.7: compile mod source to stage pyc + refresh stage
import py_compile
import os

ROOT = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_unfreeze'
STAGE = os.path.join(ROOT, 'build', 'stage')

for sub in (
    os.path.join(STAGE, 'res', 'scripts', 'client', 'gui', 'mods'),
    os.path.join(STAGE, 'res', 'gui', 'flash'),
):
    if not os.path.isdir(sub):
        os.makedirs(sub)

py_compile.compile(
    os.path.join(ROOT, 'src', 'mod_wgsh_unfreeze.py'),
    os.path.join(STAGE, 'res', 'scripts', 'client', 'gui', 'mods', 'mod_wgsh_unfreeze.pyc'))
print('pyc ok')
