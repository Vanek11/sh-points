# -*- coding: utf-8 -*-
"""Тест пайплайна ce_img под py2.7: GDI+-декод, DXT5-кодек, композит, реальные DDS."""
import os
import struct
import sys
import time
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'camo_editor', 'src'))
import ce_img

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))
PKG = r'C:\Games\Tanki\res\packages\shared_content-part1.pkg'


def makeTestImage(w, h):
    """Синтетическая картинка: градиент + красный круг с полупрозрачной альфой."""
    rgba = bytearray(w * h * 4)
    cx, cy, rad = w * 0.55, h * 0.5, w * 0.3
    for y in xrange(h):
        for x in xrange(w):
            p = (y * w + x) * 4
            rgba[p] = x * 255 / w
            rgba[p + 1] = y * 255 / h
            rgba[p + 2] = 128
            d2 = (x - cx) * (x - cx) + (y - cy) * (y - cy)
            if d2 < rad * rad:
                rgba[p] = 220
                rgba[p + 1] = 30
                rgba[p + 2] = 30
                rgba[p + 3] = 200
    return rgba


def main():
    w = h = 256
    print('[1] synthetic image 256x256')
    src = makeTestImage(w, h)

    print('[2] encodePng -> decodeImage (GDI+) round-trip')
    png = ce_img.encodePng(src, w, h)
    png_path = os.path.join(OUT, 'test_src.png')
    f = open(png_path, 'wb')
    f.write(png)
    f.close()
    dw, dh, dpx = ce_img.decodeImage(png_path)
    err = 0
    for i in xrange(0, w * h * 4, 97 * 4):
        for c in xrange(4):
            if abs(src[i + c] - dpx[i + c]) > 8:
                err += 1
    print('    decoded %dx%d, sampled errors(>8): %d' % (dw, dh, err))

    print('[3] resize 256->1024')
    t0 = time.time()
    rw, rh, rpx = ce_img.resizeRgba(dpx, dw, dh, 1024, 1024)
    print('    resize: %.2fs -> %dx%d' % (time.time() - t0, rw, rh))

    print('[4] DXT5 encode 1024x1024 + mips')
    t0 = time.time()
    dds = ce_img.encodeDdsDxt5(rpx, rw, rh)
    dt = time.time() - t0
    print('    encode: %.2fs, %d bytes' % (dt, len(dds)))
    magic, size, flags = struct.unpack_from('<4sII', dds, 0)
    mips = struct.unpack_from('<I', dds, 28)[0]
    four = dds[84:88]
    print('    magic=%r size=%d mips=%d fourcc=%r' % (magic, size, mips, four))

    print('[5] DXT5 decode back + diff')
    t0 = time.time()
    ow, oh, opx = ce_img.decodeDds(dds)
    print('    decode: %.2fs -> %dx%d' % (time.time() - t0, ow, oh))
    se = 0
    sn = 0
    for i in xrange(0, ow * oh * 4, 131 * 4):
        for c in xrange(3):
            se += abs(rpx[i + c] - opx[i + c])
            sn += 1
    print('    avg abs err RGB: %.1f' % (float(se) / sn))
    out_dds = os.path.join(OUT, 'test_out.dds')
    f = open(out_dds, 'wb')
    f.write(dds)
    f.close()

    print('[6] composite over real camo DDS from pkg')
    z = zipfile.ZipFile(PKG)
    names = [n for n in z.namelist() if '/Camouflage/' in n and n.lower().endswith('.dds')
             and '_GMM' not in n and '_EMM' not in n and '_Pattern' not in n]
    camo_name = names[0]
    camo_bytes = z.read(camo_name)
    print('    camo: %s (%d bytes)' % (camo_name, len(camo_bytes)))
    t0 = time.time()
    cw, ch, cpx = ce_img.decodeDds(camo_bytes)
    print('    decodeDds real: %.2fs -> %dx%d' % (time.time() - t0, cw, ch))
    # привести фото к размеру камо-текстуры
    if (rw, rh) != (cw, ch):
        rw, rh, rpx = ce_img.resizeRgba(rpx, rw, rh, cw, ch)
    t0 = time.time()
    ce_img.compositeOver(cpx, cw, ch, rpx, rw, rh, {
        'scale_x': 0.6, 'scale_y': 0.6, 'offset_x': -0.2, 'offset_y': -0.25,
        'rotation_deg': 15, 'flip_h': False, 'flip_v': False, 'opacity': 0.8})
    print('    composite: %.2fs' % (time.time() - t0))
    res_png = os.path.join(OUT, 'test_composite.png')
    f = open(res_png, 'wb')
    f.write(ce_img.encodePng(cpx, cw, ch))
    f.close()
    print('    -> test_composite.png')
    print('ALL OK')


if __name__ == '__main__':
    main()
