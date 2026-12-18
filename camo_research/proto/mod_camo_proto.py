# -*- coding: utf-8 -*-
"""CAMO_PROTO — прототип мода «Свой камуфляж».

Проверяет в живом клиенте (кнопка «Моды» -> «CAMO: prototype»):
 1. генерация DDS в res_mods НА ЛЕТУ + видимость resource-системе (PyTextureProvider);
 2. GDI+ (ctypes) декод PNG внутри игры;
 3. патч дескрипторов камуфляжей (texture -> наш файл);
 4. monkey-patch camouflages.getCamo (tiling 1:1 stretch, rotation 0, weights neutral);
 5. живое обновление танка в ангаре без перезагрузки модели.

Все шаги логируются меткой CAMO_PROTO в python.log.
"""
import os
import struct
import time
import traceback

import BigWorld
from debug_utils import LOG_NOTE, LOG_CURRENT_EXCEPTION

import ce_img

_MARKER = 'CAMO_PROTO'
_PROTO_DIR = 'camo_editor'
_PROTO_FILE = 'proto_000.dds'
_PROTO_REL = _PROTO_DIR + '/' + _PROTO_FILE
# игра сама знает свой res_mods; найти корень: через paths.xml относительный './res_mods/1.46.0.0'
# прототип: вычисляем от расположения мода нельзя — берём из BigWorld.gameVersion? проще:
# использовать BD = BigWorld.currentUserDir? Нет. Для прототипа — пробуем несколько путей.
_CANDIDATE_ROOTS = [
    r'C:\Games\Tanki\res_mods\1.46.0.0',
]

_origGetCamo = None
_patchedItems = []


def _log(msg):
    LOG_NOTE('%s: %s' % (_MARKER, msg))


def _err(what):
    _log('ERROR in %s:\n%s' % (what, traceback.format_exc()))


def _resModsRoot():
    for r in _CANDIDATE_ROOTS:
        if os.path.isdir(r):
            return r
    return None


def _makeTestTexture():
    """Генерирует проверочную DDS 1024x1024 прямо в res_mods + GDI+ round-trip тест."""
    root = _resModsRoot()
    if not root:
        _err('res_mods root not found')
        return False
    t0 = time.time()
    w = h = 1024
    rgba = bytearray(w * h * 4)
    # шахматка 64px + оранжевые диагональные полосы — хорошо видно на танке
    for y in xrange(h):
        for x in xrange(w):
            p = (y * w + x) * 4
            checker = ((x / 64) + (y / 64)) % 2
            if checker:
                rgba[p] = 70
                rgba[p + 1] = 75
                rgba[p + 2] = 85
                rgba[p + 3] = 255
            else:
                rgba[p] = 110
                rgba[p + 1] = 115
                rgba[p + 2] = 125
                rgba[p + 3] = 255
            if (x + y) % 128 < 24:
                rgba[p] = 240
                rgba[p + 1] = 140
                rgba[p + 2] = 30
    dds = ce_img.encodeDdsDxt5(rgba, w, h)
    ddir = os.path.join(root, _PROTO_DIR)
    if not os.path.isdir(ddir):
        os.makedirs(ddir)
    path = os.path.join(ddir, _PROTO_FILE)
    f = open(path, 'wb')
    f.write(bytes(dds))
    f.close()
    _log('test DDS written: %s (%d bytes) in %.2fs' % (path, len(dds), time.time() - t0))

    # GDI+ round-trip внутри игры
    t0 = time.time()
    small = rgba[:256 * 256 * 4]
    png_path = os.path.join(ddir, 'proto_test.png')
    f = open(png_path, 'wb')
    f.write(bytes(ce_img.encodePng(small, 256, 256)))
    f.close()
    dw, dh, dpx = ce_img.decodeImage(png_path)
    _log('GDI+ decode OK: %dx%d in %.2fs' % (dw, dh, time.time() - t0))
    os.remove(png_path)

    # главный тест: видит ли resource-система файл, созданный на лету
    try:
        tex = BigWorld.PyTextureProvider(_PROTO_REL)
        _log('PyTextureProvider OK: %dx%d' % (tex.width, tex.height))
    except Exception:
        _err('PyTextureProvider FAILED (динамические файлы не видны — нужен пул заглушек)')
        return False
    return True


def _patchCamoDescriptors():
    from items.vehicles import g_cache
    from items.components.c11n_constants import CustomizationType
    camos = g_cache.customization20().itemTypes[CustomizationType.CAMOUFLAGE]
    n = 0
    for itemId, item in camos.iteritems():
        try:
            old = item.texture
            if not old:
                continue
            item.texture = _PROTO_REL
            item.glossMetallicSettings['glossMetallicMap'] = ''
            item.emissionSettings['emissionMap'] = ''
            item.emissionSettings['emissionPatternMap'] = ''
            item.normalSettings['normalMap'] = ''
            _patchedItems.append((itemId, old))
            n += 1
        except Exception:
            LOG_CURRENT_EXCEPTION()
    _log('patched %d/%d camo descriptors (sample id=%r old=%r)' % (
        n, len(camos), _patchedItems[0][0] if _patchedItems else None,
        _patchedItems[0][1] if _patchedItems else None))


def _patchGetCamo():
    global _origGetCamo
    import Math
    import vehicle_systems.camouflages as camo_mod
    _origGetCamo = camo_mod.getCamo

    def patched(appearance, outfit, containerId, vDesc, descId, isDamaged, default=None):
        result = _origGetCamo(appearance, outfit, containerId, vDesc, descId, isDamaged, default)
        if result is not None:
            try:
                result = result._replace(tiling=(1.0, 1.0, 0.0, 0.0), rotation=0.0,
                                         weights=Math.Vector4(1.0, 1.0, 1.0, 1.0))
            except Exception:
                LOG_CURRENT_EXCEPTION()
        return result

    camo_mod.getCamo = patched
    _log('camouflages.getCamo patched')


def _refreshHangar():
    try:
        from gui.shared.personality import ServicesLocator
        space = ServicesLocator.hangarSpace.space
        if space is None:
            _log('refresh: no hangar space')
            return
        entity = space.getVehicleEntity()
        if entity is None or not getattr(entity, 'isVehicleLoaded', False):
            _log('refresh: no vehicle entity')
            return
        app = entity.appearance
        outfit = app._getActiveOutfit(app.typeDescriptor)
        app.updateCustomization(outfit)
        _log('refresh: updateCustomization done (vehicle %s)' % app.typeDescriptor.name)
    except Exception:
        _err('refresh')


def _restore():
    from items.vehicles import g_cache
    from items.components.c11n_constants import CustomizationType
    camos = g_cache.customization20().itemTypes[CustomizationType.CAMOUFLAGE]
    for itemId, old in _patchedItems:
        item = camos.get(itemId)
        if item is not None:
            item.texture = old
    _log('restored %d descriptors' % len(_patchedItems))
    del _patchedItems[:]


def _doAll():
    t0 = time.time()
    _log('=== RUN START ===')
    if _makeTestTexture():
        _patchCamoDescriptors()
        _patchGetCamo()
        _refreshHangar()
    _log('=== RUN DONE in %.2fs — смотри на танк в ангаре (шахматка с оранжевыми полосами) ===' % (time.time() - t0))


def _openProto():
    try:
        _doAll()
    except Exception:
        _err('runAll')


def _register():
    try:
        from gui.modsListApi import g_modsListApi
        g_modsListApi.addModification(id='camo_proto', name='CAMO: prototype',
            description='Прототип мода «Свой камуфляж» — тест подмены текстуры',
            icon='../maps/icons/buttons/portal.png', enabled=True, login=False,
            lobby=True, callback=_openProto)
        _log('registered in modsListApi')
        return True
    except Exception:
        return False


def _tryRegister():
    ok = _register()
    if not ok:
        BigWorld.callback(5.0, _tryRegister)


def _initialize():
    _log('initialized (proto)')
    BigWorld.callback(10.0, _tryRegister)


BigWorld.callback(10.0, _initialize)
