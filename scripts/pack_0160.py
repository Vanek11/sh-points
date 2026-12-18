# pack_0160.py - stage wgsh_points 0.23.3 and pack mtmod (stored zip, forward slashes)
import shutil
import zipfile
import os

ROOT = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points'
STAGE = os.path.join(ROOT, 'build', 'stage')

# refresh stage artifacts
shutil.copy(os.path.join(ROOT, 'src', 'meta.xml'), os.path.join(STAGE, 'meta.xml'))
shutil.copy(os.path.join(ROOT, 'swf', 'build', 'shPointsPanel.swf'),
            os.path.join(STAGE, 'res', 'gui', 'flash', 'shPointsPanel.swf'))

out = os.path.join(ROOT, 'build', 'wgsh.points_0.23.3.mtmod')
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
print('built:', out, os.path.getsize(out))
