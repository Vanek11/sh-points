# -*- coding: utf-8 -*-
"""ce_img — работа с картинками для мода «Свой камуфляж».

py2.7, без внешних зависимостей: struct/zlib (+ опционально ctypes для
локального теста — В КЛИЕНТЕ ctypes НЕТ, импорт только внутри decodeImage).
Формат пикселей везде: bytearray RGBA (по 4 байта на пиксель, top-down).

Публичный API:
    decodeImage(path)              -> (w, h, rgba)   [только локальный тест, ctypes]
    decodePng(data)                -> (w, h, rgba)   pure python — PNG от AS3 (PNGEncoder)
    encodeDdsDxt5(rgba, w, h)      -> bytes (DDS c полным mip-цепочком)
    decodeDds(dds_bytes)           -> (w, h, rgba)          [mip0, DXT1/DXT3/DXT5]
    resizeRgba(rgba, w, h, nw, nh) -> (nw, nh, rgba)        билинейный
    compositeOver(dst, w, h, src, sw, sh, params) -> None    рисует src поверх dst
        params: dict(scale_x, scale_y, offset_x, offset_y, rotation_deg, flip_h, flip_v, opacity)
        offset/rotation — в координатах текстуры (доли 0..1), scale — доля ширины/высоты текстуры.
    encodePng(rgba, w, h)          -> bytes                 превью для UI
"""
import math
import struct
import zlib

# ---------------------------------------------------------------- GDI+ decode
# (локальный тест вне игры; в клиенте ctypes НЕТ — импорт/классы ленивые)

_PixelFormat32bppARGB = 0x26200A
_ImageLockModeRead = 1


def decodeImage(path):
    """Декодирует PNG/JPG/BMP/TIFF/GIF через GDI+ -> (w, h, rgba bytearray).

    ВАЖНО: ctypes отсутствует в питоне клиента 1.46 — использовать только
    для локальных тестов вне игры (в игре картинку декодирует AS3/SWF)."""
    import ctypes

    class _GdiplusStartupInput(ctypes.Structure):
        _fields_ = [('GdiplusVersion', ctypes.c_uint32),
                    ('DebugEventCallback', ctypes.c_void_p),
                    ('SuppressBackgroundThread', ctypes.c_int),
                    ('SuppressExternalCodecs', ctypes.c_int)]

    class _GdiRect(ctypes.Structure):
        _fields_ = [('X', ctypes.c_int), ('Y', ctypes.c_int),
                    ('Width', ctypes.c_int), ('Height', ctypes.c_int)]

    class _BitmapData(ctypes.Structure):
        _fields_ = [('Width', ctypes.c_uint), ('Height', ctypes.c_uint),
                    ('Stride', ctypes.c_int), ('PixelFormat', ctypes.c_int),
                    ('Scan0', ctypes.c_void_p), ('Reserved', ctypes.c_void_p)]

    g = ctypes.windll.gdiplus
    token = ctypes.c_ulong()
    si = _GdiplusStartupInput()
    si.GdiplusVersion = 1
    status = g.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None)
    if status != 0:
        raise RuntimeError('GdiplusStartup failed: %d' % status)
    bitmap = ctypes.c_void_p()
    try:
        status = g.GdipCreateBitmapFromFile(ctypes.c_wchar_p(path), ctypes.byref(bitmap))
        if status != 0 or not bitmap.value:
            raise RuntimeError('GdipCreateBitmapFromFile failed: %d (%s)' % (status, path))
        w = ctypes.c_uint()
        h = ctypes.c_uint()
        g.GdipGetImageWidth(bitmap, ctypes.byref(w))
        g.GdipGetImageHeight(bitmap, ctypes.byref(h))
        w, h = w.value, h.value
        if w <= 0 or h <= 0:
            raise RuntimeError('bad image size %dx%d' % (w, h))
        rect = _GdiRect(0, 0, w, h)
        bd = _BitmapData()
        status = g.GdipBitmapLockBits(bitmap, ctypes.byref(rect), _ImageLockModeRead,
                                      _PixelFormat32bppARGB, ctypes.byref(bd))
        if status != 0:
            raise RuntimeError('GdipBitmapLockBits failed: %d' % status)
        try:
            stride = bd.Stride
            raw = ctypes.string_at(bd.Scan0, stride * h)
        finally:
            g.GdipBitmapUnlockBits(bitmap, ctypes.byref(bd))
    finally:
        if bitmap.value:
            g.GdipDisposeImage(bitmap)
        g.GdiplusShutdown(token)
    # BGRA -> RGBA (top-down, stride == w*4 для ARGB-запроса)
    out = bytearray(w * h * 4)
    i4 = 0
    o4 = 0
    for _y in xrange(h):
        row = raw[i4:i4 + w * 4]
        for x4 in xrange(0, w * 4, 4):
            out[o4] = row[x4 + 2]       # R
            out[o4 + 1] = row[x4 + 1]   # G
            out[o4 + 2] = row[x4]       # B
            out[o4 + 3] = row[x4 + 3]   # A
            o4 += 4
        i4 += stride
    return w, h, out


# ---------------------------------------------------------------- resize

def resizeRgba(rgba, w, h, nw, nh):
    """Билинейный ресайз RGBA -> (nw, nh, rgba)."""
    if w == nw and h == nh:
        return w, h, bytearray(rgba)
    out = bytearray(nw * nh * 4)
    sx = float(w) / nw
    sy = float(h) / nh
    for dy in xrange(nh):
        fy = (dy + 0.5) * sy - 0.5
        iy = int(fy)
        ty = fy - iy
        if iy < 0:
            iy = 0
        if iy > h - 1:
            iy = h - 1
        if ty < 0:
            ty = 0
        if ty > 1:
            ty = 1
        iy1 = iy + 1 if iy < h - 1 else iy
        row0 = iy * w * 4
        row1 = iy1 * w * 4
        orow = dy * nw * 4
        for dx in xrange(nw):
            fx = (dx + 0.5) * sx - 0.5
            ix = int(fx)
            tx = fx - ix
            if ix < 0:
                ix = 0
            if ix > w - 1:
                ix = w - 1
            if tx < 0:
                tx = 0
            if tx > 1:
                tx = 1
            ix1 = ix + 1 if ix < w - 1 else ix
            p00 = row0 + ix * 4
            p01 = row0 + ix1 * 4
            p10 = row1 + ix * 4
            p11 = row1 + ix1 * 4
            o = orow + dx * 4
            for c in xrange(4):
                v0 = rgba[p00 + c] * (1 - tx) + rgba[p01 + c] * tx
                v1 = rgba[p10 + c] * (1 - tx) + rgba[p11 + c] * tx
                out[o + c] = int(v0 * (1 - ty) + v1 * ty + 0.5)
    return nw, nh, out


# ---------------------------------------------------------------- composite

def compositeOver(dst, w, h, src, sw, sh, params):
    """Рисует src поверх dst (оба RGBA) с трансформом из params (доли текстуры)."""
    scale_x = params.get('scale_x', 1.0)
    scale_y = params.get('scale_y', 1.0)
    offset_x = params.get('offset_x', 0.0)
    offset_y = params.get('offset_y', 0.0)
    rot = params.get('rotation_deg', 0.0)
    flip_h = bool(params.get('flip_h', False))
    flip_v = bool(params.get('flip_v', False))
    opacity = params.get('opacity', 1.0)
    if opacity >= 1.0 and scale_x == 1.0 and scale_y == 1.0 and offset_x == 0.0 and \
       offset_y == 0.0 and rot == 0.0 and not flip_h and not flip_v:
        # полный оверлей без трансформы — тупо скопировать (быстро)
        n = min(w * h * 4, sw * sh * 4)
        dst[0:n] = src[0:n]
        return
    cos_r = math.cos(_deg2rad(rot))
    sin_r = math.sin(_deg2rad(rot))
    cx = w * 0.5
    cy = h * 0.5
    scx = sw * 0.5
    scy = sh * 0.5
    inv_sx = 1.0 / max(scale_x, 1e-6)
    inv_sy = 1.0 / max(scale_y, 1e-6)
    dx0 = offset_x * w
    dy0 = offset_y * h
    for y in xrange(h):
        fy = y + 0.5 - cy - dy0
        rowbase = y * w * 4
        for x in xrange(w):
            fx = x + 0.5 - cx - dx0
            # обратное преобразование: dest -> src
            ux = (fx * cos_r + fy * sin_r) * inv_sx + scx
            uy = (-fx * sin_r + fy * cos_r) * inv_sy + scy
            if flip_h:
                ux = sw - ux
            if flip_v:
                uy = sh - uy
            if ux < 0 or uy < 0 or ux >= sw or uy >= sh:
                continue
            # билинейная интерполяция между ЦЕНТРАМИ пикселей:
            # пиксель s имеет центр s + 0.5, вес = ux - (ix + 0.5)
            ix = int(ux - 0.5)
            iy = int(uy - 0.5)
            # clamp + билинейная выборка src
            if ix < 0:
                ix = 0
            if ix > sw - 1:
                ix = sw - 1
            if iy < 0:
                iy = 0
            if iy > sh - 1:
                iy = sh - 1
            tx = ux - ix - 0.5
            ty = uy - iy - 0.5
            if tx < 0:
                tx = 0
            if tx > 1:
                tx = 1
            if ty < 0:
                ty = 0
            if ty > 1:
                ty = 1
            ix1 = ix + 1 if ix < sw - 1 else ix
            iy1 = iy + 1 if iy < sh - 1 else iy
            p00 = (iy * sw + ix) * 4
            p01 = (iy * sw + ix1) * 4
            p10 = (iy1 * sw + ix) * 4
            p11 = (iy1 * sw + ix1) * 4
            # RGBA-блендинг с альфой и opacity
            a0 = src[p00 + 3] * (1 - tx) + src[p01 + 3] * tx
            a1 = src[p10 + 3] * (1 - tx) + src[p11 + 3] * tx
            sa = (a0 * (1 - ty) + a1 * ty) * opacity
            if sa <= 0.5:
                continue
            da = dst[rowbase + x * 4 + 3]
            out_a = sa + da * (1.0 - sa / 255.0)
            k = sa / out_a if out_a > 0 else 0.0
            kb = 1.0 - k
            for c in xrange(3):
                s0 = src[p00 + c] * (1 - tx) + src[p01 + c] * tx
                s1 = src[p10 + c] * (1 - tx) + src[p11 + c] * tx
                sv = (s0 * (1 - ty) + s1 * ty)
                dv = dst[rowbase + x * 4 + c]
                dst[rowbase + x * 4 + c] = int(sv * k + dv * kb + 0.5)
            dst[rowbase + x * 4 + 3] = int(out_a + 0.5)


def _deg2rad(d):
    return d * 0.017453292519943295


# ---------------------------------------------------------------- DDS encode

def encodeDdsDxt5(rgba, w, h):
    """RGBA -> DDS bytes (DXT5, полный mip-цепочек)."""
    mips = []
    cw, ch, cur = w, h, rgba
    while True:
        mips.append(_encodeDxt5Mip(cur, cw, ch))
        if cw == 1 and ch == 1:
            break
        cw, ch, cur = _downsample(cur, cw, ch)
    header = _ddsHeader(w, h, len(mips), 'DXT5')
    return header + bytearray().join(mips)


def _encodeDxt5Mip(rgba, w, h):
    bw = (w + 3) / 4
    bh = (h + 3) / 4
    out = bytearray(bw * bh * 16)
    # RGBA -> плоские списки для скорости
    for by in xrange(bh):
        for bx in xrange(bw):
            px = bytearray(16 * 4)
            for yy in xrange(4):
                sy = by * 4 + yy
                if sy >= h:
                    sy = h - 1
                for xx in xrange(4):
                    sx = bx * 4 + xx
                    if sx >= w:
                        sx = w - 1
                    p = (sy * w + sx) * 4
                    d = (yy * 4 + xx) * 4
                    px[d] = rgba[p]
                    px[d + 1] = rgba[p + 1]
                    px[d + 2] = rgba[p + 2]
                    px[d + 3] = rgba[p + 3]
            blk = _encodeDxt5Block(px)
            o = (by * bw + bx) * 16
            out[o:o + 16] = blk
    return bytes(out)


def _encodeDxt5Block(px):
    # --- alpha (8-уровневая интерполяция) ---
    alphas = [px[i * 4 + 3] for i in xrange(16)]
    a0 = max(alphas)
    a1 = min(alphas)
    if a0 > a1:
        lut = [a0, a1]
        for i in xrange(1, 7):
            lut.append((a0 * (7 - i) + a1 * i + 3) / 7)
        lut.append(0)
        # lut[0]=a0, lut[1]=a1, lut[2..7]=interp, lut[7]=0 (не используется, т.к. a0>a1)
        pal = [a0, a1,
               (6 * a0 + a1) / 7, (5 * a0 + 2 * a1) / 7, (4 * a0 + 3 * a1) / 7,
               (3 * a0 + 4 * a1) / 7, (2 * a0 + 5 * a1) / 7, (a0 + 6 * a1) / 7]
    else:
        pal = [a0] * 8
    abits = 0
    shift = 0
    for i in xrange(16):
        a = alphas[i]
        best, bestd = 0, 1000
        for idx in xrange(8):
            d = pal[idx] - a
            if d < 0:
                d = -d
            if d < bestd:
                bestd = d
                best = idx
        abits |= best << shift
        shift += 3
    # --- color (RGB565, 4 цвета) ---
    rmin = gmin = bmin = 255
    rmax = gmax = bmax = 0
    for i in xrange(16):
        r = px[i * 4]
        gg = px[i * 4 + 1]
        b = px[i * 4 + 2]
        if r < rmin:
            rmin = r
        if r > rmax:
            rmax = r
        if gg < gmin:
            gmin = gg
        if gg > gmax:
            gmax = gg
        if b < bmin:
            bmin = b
        if b > bmax:
            bmax = b
    c0 = _rgbTo565(rmax, gmax, bmax)
    c1 = _rgbTo565(rmin, gmin, bmin)
    if c0 == c1:
        cbits = 0
    else:
        pal = [_decode565(c0), _decode565(c1),
               ((2 * _decode565(c0)[0] + _decode565(c1)[0]) / 3,
                (2 * _decode565(c0)[1] + _decode565(c1)[1]) / 3,
                (2 * _decode565(c0)[2] + _decode565(c1)[2]) / 3),
               ((_decode565(c0)[0] + 2 * _decode565(c1)[0]) / 3,
                (_decode565(c0)[1] + 2 * _decode565(c1)[1]) / 3,
                (_decode565(c0)[2] + 2 * _decode565(c1)[2]) / 3)]
        cbits = 0
        shift = 0
        for i in xrange(16):
            r = px[i * 4]
            gg = px[i * 4 + 1]
            b = px[i * 4 + 2]
            best, bestd = 0, 1000000
            for idx in xrange(4):
                pr, pg, pb = pal[idx]
                d = (pr - r) * (pr - r) + (pg - gg) * (pg - gg) + (pb - b) * (pb - b)
                if d < bestd:
                    bestd = d
                    best = idx
            cbits |= best << shift
            shift += 2
    blk = bytearray(16)
    struct.pack_into('<BB', blk, 0, a0, a1)
    blk[2:8] = struct.pack('<Q', abits)[:6]
    struct.pack_into('<HH', blk, 8, c0, c1)
    blk[12:16] = struct.pack('<I', cbits)
    return blk


def _rgbTo565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def _decode565(c):
    r = ((c >> 11) & 0x1F) << 3
    g = ((c >> 5) & 0x3F) << 2
    b = (c & 0x1F) << 3
    return (r | (r >> 5), g | (g >> 6), b | (b >> 5))


def _downsample(rgba, w, h):
    nw = max(1, w / 2)
    nh = max(1, h / 2)
    out = bytearray(nw * nh * 4)
    for y in xrange(nh):
        y0 = min(2 * y, h - 1)
        y1 = min(2 * y + 1, h - 1)
        for x in xrange(nw):
            x0 = min(2 * x, w - 1)
            x1 = min(2 * x + 1, w - 1)
            o = (y * nw + x) * 4
            for c in xrange(4):
                s = rgba[(y0 * w + x0) * 4 + c] + rgba[(y0 * w + x1) * 4 + c] + \
                    rgba[(y1 * w + x0) * 4 + c] + rgba[(y1 * w + x1) * 4 + c]
                out[o + c] = s / 4
    return nw, nh, out


def _ddsHeader(w, h, mipCount, fourCC):
    linear = max(1, (w + 3) / 4) * max(1, (h + 3) / 4) * (16 if fourCC == 'DXT5' else 8)
    hdr = bytearray(128)
    hdr[0:4] = 'DDS '
    struct.pack_into('<I', hdr, 4, 124)
    struct.pack_into('<I', hdr, 8, 0x000A1007)          # flags
    struct.pack_into('<I', hdr, 12, h)
    struct.pack_into('<I', hdr, 16, w)
    struct.pack_into('<I', hdr, 20, linear)
    struct.pack_into('<I', hdr, 28, mipCount)
    struct.pack_into('<I', hdr, 76, 32)                  # pixelformat size
    struct.pack_into('<I', hdr, 80, 0x4)                 # DDPF_FOURCC
    hdr[84:88] = fourCC
    struct.pack_into('<I', hdr, 108, 0x401008)           # caps
    return bytes(hdr)


# ---------------------------------------------------------------- DDS decode

def decodeDds(data):
    """DDS (DXT1/DXT3/DXT5) -> (w, h, rgba) mip0."""
    data = bytearray(data)
    if data[0:4] != b'DDS ':
        raise ValueError('not a DDS file')
    h, w = struct.unpack_from('<II', data, 12)
    fourCC = data[84:88]
    if fourCC not in ('DXT1', 'DXT3', 'DXT5'):
        raise ValueError('unsupported DDS format: %r' % fourCC)
    rgba = bytearray(w * h * 4)
    bw = (w + 3) / 4
    bh = (h + 3) / 4
    block_size = 8 if fourCC == 'DXT1' else 16
    off = 128
    for by in xrange(bh):
        for bx in xrange(bw):
            blk = data[off:off + block_size]
            off += block_size
            if fourCC == 'DXT5':
                _decodeDxt5Block(blk, bx, by, bw, w, rgba)
            elif fourCC == 'DXT3':
                _decodeDxt3Block(blk, bx, by, bw, w, rgba)
            else:
                _decodeDxt1Block(blk, bx, by, bw, w, rgba)
    return w, h, rgba


def _decodeDxt5Block(blk, bx, by, bw, w, rgba):
    a0, a1 = blk[0], blk[1]
    abits = struct.unpack_from('<Q', blk, 0)[0] >> 16
    if a0 > a1:
        pal = [a0, a1,
               (6 * a0 + a1) / 7, (5 * a0 + 2 * a1) / 7, (4 * a0 + 3 * a1) / 7,
               (3 * a0 + 4 * a1) / 7, (2 * a0 + 5 * a1) / 7, (a0 + 6 * a1) / 7]
    else:
        pal = [a0, a1, 0, 0, 0, 0, 0, 255]
    c0, c1 = struct.unpack_from('<HH', blk, 8)
    cbits = struct.unpack_from('<I', blk, 12)[0]
    for yy in xrange(4):
        sy = by * 4 + yy
        if sy < 0:
            continue
        for xx in xrange(4):
            sx = bx * 4 + xx
            if sx < 0:
                continue
            ai = (abits >> ((yy * 4 + xx) * 3)) & 7
            ci = (cbits >> ((yy * 4 + xx) * 2)) & 3
            r, g, b = _colorBlockLookup(c0, c1, ci)
            p = (sy * w + sx) * 4
            if p + 3 < len(rgba):
                rgba[p] = r
                rgba[p + 1] = g
                rgba[p + 2] = b
                rgba[p + 3] = pal[ai]


def _decodeDxt3Block(blk, bx, by, bw, w, rgba):
    c0, c1 = struct.unpack_from('<HH', blk, 8)
    cbits = struct.unpack_from('<I', blk, 12)[0]
    for yy in xrange(4):
        sy = by * 4 + yy
        for xx in xrange(4):
            sx = bx * 4 + xx
            ai = (blk[(yy * 4 + xx) / 2] >> (4 * ((yy * 4 + xx) % 2))) & 0xF
            ai = ai | (ai << 4)
            ci = (cbits >> ((yy * 4 + xx) * 2)) & 3
            r, g, b = _colorBlockLookup(c0, c1, ci)
            p = (sy * w + sx) * 4
            if p + 3 < len(rgba):
                rgba[p] = r
                rgba[p + 1] = g
                rgba[p + 2] = b
                rgba[p + 3] = ai


def _decodeDxt1Block(blk, bx, by, bw, w, rgba):
    c0, c1 = struct.unpack_from('<HH', blk, 0)
    cbits = struct.unpack_from('<I', blk, 4)[0]
    for yy in xrange(4):
        sy = by * 4 + yy
        for xx in xrange(4):
            sx = bx * 4 + xx
            ci = (cbits >> ((yy * 4 + xx) * 2)) & 3
            a = 255
            if c0 <= c1 and ci == 3:
                a = 0
            r, g, b = _colorBlockLookup(c0, c1, ci)
            p = (sy * w + sx) * 4
            if p + 3 < len(rgba):
                rgba[p] = r
                rgba[p + 1] = g
                rgba[p + 2] = b
                rgba[p + 3] = a


def _colorBlockLookup(c0, c1, ci):
    if ci == 0:
        return _decode565(c0)
    if ci == 1:
        return _decode565(c1)
    r0, g0, b0 = _decode565(c0)
    r1, g1, b1 = _decode565(c1)
    if ci == 2:
        return ((2 * r0 + r1) / 3, (2 * g0 + g1) / 3, (2 * b0 + b1) / 3)
    return ((r0 + 2 * r1) / 3, (g0 + 2 * g1) / 3, (b0 + 2 * b1) / 3)


# ---------------------------------------------------------------- PNG encode

def encodePng(rgba, w, h):
    """RGBA -> PNG bytes (для превью в UI)."""
    def chunk(tag, body):
        c = struct.pack('>I', len(body)) + tag + body
        c += struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    rows = bytearray()
    for y in xrange(h):
        rows.append(0)
        rows += rgba[y * w * 4:(y + 1) * w * 4]
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(bytes(rows), 6)) + chunk(b'IEND', ''))


# ---------------------------------------------------------------- PNG decode
# (в игре картинку декодирует AS3 через PNGEncoder — сюда приходит готовый PNG)

def decodePng(data):
    """PNG bytes -> (w, h, rgba bytearray). Pure python (zlib).

    Поддержка: 8/16 бит, colortype 0/2/3/4/6, без interlace.
    PNGEncoder (flash.display) выдаёт 8-bit RGBA non-interlaced — основной случай."""
    data = bytearray(data)
    if data[0:8] != bytearray(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('not a PNG')
    off = 8
    w = h = None
    depth = ctype = interlace = None
    idat = bytearray()
    palette = []
    trns = None
    while off + 8 <= len(data):
        ln = struct.unpack_from('>I', data, off)[0]
        tag = bytes(data[off + 4:off + 8])
        body = data[off + 8:off + 8 + ln]
        off += 12 + ln
        if tag == 'IHDR':
            w, h, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', bytes(body))
        elif tag == 'PLTE':
            palette = [bytes(body[i:i + 3]) for i in xrange(0, len(body), 3)]
        elif tag == 'tRNS':
            trns = bytearray(body)
        elif tag == 'IDAT':
            idat += body
        elif tag == 'IEND':
            break
    if w is None or h is None:
        raise ValueError('PNG: no IHDR')
    if interlace != 0:
        raise ValueError('PNG: interlaced not supported')
    if depth != 8 and depth != 16:
        raise ValueError('PNG: bitdepth %d not supported' % depth)
    raw = bytearray(zlib.decompress(bytes(idat)))
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None:
        raise ValueError('PNG: colortype %d not supported' % ctype)
    bpl = w * channels * (depth / 8)
    stride = bpl + 1
    out = bytearray(w * h * 4)
    prev = bytearray(bpl)
    pos = 0
    for y in xrange(h):
        if pos + stride > len(raw):
            raise ValueError('PNG: truncated data')
        ftype = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + bpl])
        pos += stride
        _pngUnfilter(ftype, line, prev, channels, depth)
        prev = line
        for x in xrange(w):
            o = (y * w + x) * 4
            i = x * channels * (depth / 8)
            if ctype == 6:
                out[o] = line[i]
                out[o + 1] = line[i + 1]
                out[o + 2] = line[i + 2]
                out[o + 3] = line[i + 3]
            elif ctype == 2:
                out[o] = line[i]
                out[o + 1] = line[i + 1]
                out[o + 2] = line[i + 2]
                out[o + 3] = 255
            elif ctype == 0:
                g = line[i]
                out[o] = out[o + 1] = out[o + 2] = g
                out[o + 3] = 255
            elif ctype == 4:
                g = line[i]
                out[o] = out[o + 1] = out[o + 2] = g
                out[o + 3] = line[i + 1]
            elif ctype == 3:
                idx = line[i]
                if idx < len(palette):
                    rgb = palette[idx]
                    out[o] = rgb[0]
                    out[o + 1] = rgb[1]
                    out[o + 2] = rgb[2]
                if trns is not None and idx < len(trns):
                    out[o + 3] = trns[idx]
                else:
                    out[o + 3] = 255
    return w, h, out


def _pngUnfilter(ftype, line, prev, channels, depth):
    bpp = channels * (depth / 8)
    n = len(line)
    if ftype == 0:
        return
    if ftype == 1:      # Sub
        for i in xrange(bpp, n):
            line[i] = (line[i] + line[i - bpp]) & 0xFF
    elif ftype == 2:    # Up
        for i in xrange(n):
            line[i] = (line[i] + prev[i]) & 0xFF
    elif ftype == 3:    # Average
        for i in xrange(n):
            a = line[i - bpp] if i >= bpp else 0
            line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
    elif ftype == 4:    # Paeth
        for i in xrange(n):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            p = a + b - c
            pa = abs(p - a)
            pb = abs(p - b)
            pc = abs(p - c)
            if pa <= pb and pa <= pc:
                pr = a
            elif pb <= pc:
                pr = b
            else:
                pr = c
            line[i] = (line[i] + pr) & 0xFF
    else:
        raise ValueError('PNG: bad filter type %d' % ftype)
