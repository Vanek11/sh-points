# pack.py - build mtmod (stored zip, forward slashes)
import zipfile, os, sys
out = r'C:\Users\ПК\Desktop\Project\Ratte\razlom_shop_counter\build\razlom.shop.counter_0.6.1.mtmod'
stage = r'C:\Users\ПК\Desktop\Project\Ratte\razlom_shop_counter\build\stage'
zf = zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED)
for root, dirs, files in os.walk(stage):
    for f in files:
        p = os.path.join(root, f)
        arc = os.path.relpath(p, stage).replace(os.sep, '/')
        zf.write(p, arc)
zf.close()
z = zipfile.ZipFile(out)
for n in z.namelist():
    print(n, z.getinfo(n).file_size)
print('built:', out, os.path.getsize(out))
