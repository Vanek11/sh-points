# -*- coding: utf-8 -*-
"""«Свой камуфляж» (camo.editor) — подмена текстуры любого камуфляжа своей картинкой.

Мод для Lesta «Мир танков» 1.46.0.0. Панель в ангаре (SWF), нативный диалог выбора
файла, растяжка по зонам (корпус/башня/орудие) слайдерами, прозрачность поверх
родного камуфляжа, сохранение пресетов. Видно в ангаре и в бою (локально).

Механика (проверено по декомпиляту, см. camo_research/ИТОГИ_фазы_A.md):
- дескриптор камуфляжа: items.vehicles.g_cache.customization20().itemTypes[
  CustomizationType.CAMOUFLAGE][compTypeId] — мутируемый CamouflageItem;
  патчим .texture (+глушим gloss/emission/normal карты);
- per-zone transform: monkey-patch vehicle_systems.camouflages.getCamo —
  подменяем tiling=(sx,sy,ox,oy) и rotation по descId ('hull'/'turret'/'gun');
- живое обновление: appearance.updateCustomization(_getActiveOutfit(...))
  -> __updateCamouflage -> c11nComponent.setPartCamo (без пересборки модели);
- бой: тот же дескриптор используется при спавне (CompoundAppearance).
"""
import base64
import json
import md5
import os
import struct
import time
import traceback
import zipfile

import BigWorld
from debug_utils import LOG_NOTE, LOG_CURRENT_EXCEPTION
from gui.Scaleform.framework.entities.View import View

import ce_img

_MARKER = 'CAMO_EDITOR'
_VERSION = '0.1.0'

# ------------------------------------------------------------------ пути

_GAME_ROOT_CANDIDATES = [
    r'C:\Games\Tanki',
]
_RES_MODS_REL = os.path.join('res_mods', '1.46.0.0')
_CEDIR_REL = os.path.join(_RES_MODS_REL, 'camo_editor')
_SAVE_FILE = 'camo_editor_save.json'

# паки, в которых ищем оригинальные DDS камуфляжей
_PKG_CANDIDATES = ['shared_content-part1.pkg', 'shared_content-part2.pkg',
                   'shared_content-part3.pkg', 'misc.pkg']
_VEHICLE_PKG_GLOB = 'vehicles_level'

_GUI_ITEM_TYPE_CAMO = 3  # GUI_ITEM_TYPE.CAMOUFLAGE (проверяется в рантайме)

_ZONES = ('hull', 'turret', 'gun')
_ZONE_LABELS = {'hull': 'Корпус', 'turret': 'Башня', 'gun': 'Орудие'}

_DEFAULT_PARAMS = {'scale_x': 1.0, 'scale_y': 1.0, 'offset_x': 0.0, 'offset_y': 0.0,
                   'rotation': 0.0}
_FACE_PARAMS = dict(_DEFAULT_PARAMS)
_FACE_IDS = ('hull_front', 'hull_left', 'hull_right', 'hull_rear',
             'turret_front', 'turret_left', 'turret_right', 'turret_rear')
_FACE_LABELS = {'hull_front': u'Корпус: перед', 'hull_left': u'Корпус: левый борт',
                'hull_right': u'Корпус: правый борт', 'hull_rear': u'Корпус: зад',
                'turret_front': u'Башня: перед', 'turret_left': u'Башня: левый борт',
                'turret_right': u'Башня: правый борт', 'turret_rear': u'Башня: зад'}
# раскрой текстуры: 4 колонки (перед/лево/право/зад) x 2 ряда (башня/корпус)
_FACE_COL = {'hull_front': 0, 'hull_left': 1, 'hull_right': 2, 'hull_rear': 3,
             'turret_front': 0, 'turret_left': 1, 'turret_right': 2, 'turret_rear': 3}
_FACE_ROW = {'hull_front': 1, 'hull_left': 1, 'hull_right': 1, 'hull_rear': 1,
             'turret_front': 0, 'turret_left': 0, 'turret_right': 0, 'turret_rear': 0}
_faceBakeToken = [0]
_DEFAULT_BAKE = {'opacity': 1.0, 'flip_h': False, 'flip_v': False}

# ------------------------------------------------------------------ состояние

_edits = {}         # compTypeId -> edit dict
_originals = {}     # compTypeId -> dict(texture, glossMetallicSettings, emissionSettings, normalSettings)
_origRgba = {}      # compTypeId -> (w, h, rgba) оригинальной текстуры камо
_userImgCache = {}  # imagePath -> (w, h, rgba) 1024x1024
_pkgIndex = None    # {relpath_lower: pkg_full_path}
_saveLoaded = False

_SWF_VIEW = [None]

# ------------------------------------------------------------------ лог/утилиты


def _log(msg):
    # логгер игры падает на не-UTF8 байтах (например, cp1251 в имени файла
    # исходника) — любое исключение из LOG_NOTE не должно ронять мод
    try:
        LOG_NOTE('%s: %s' % (_MARKER, msg))
    except Exception:
        try:
            LOG_NOTE('%s: %s' % (_MARKER, msg.encode('ascii', 'backslashreplace')))
        except Exception:
            pass


def _err(what):
    try:
        tb = traceback.format_exc()
        if isinstance(tb, unicode):
            tb = tb.encode('utf-8', 'replace')
        tb = tb.decode('utf-8', 'replace').encode('ascii', 'backslashreplace')
    except Exception:
        tb = '<traceback unavailable>'
    _log('ERROR in %s:\n%s' % (what, tb))


def _findGameRoot():
    for r in _GAME_ROOT_CANDIDATES:
        if os.path.isdir(os.path.join(r, _RES_MODS_REL)):
            return r
    cwd = os.getcwd()
    if os.path.isdir(os.path.join(cwd, _RES_MODS_REL)):
        return cwd
    return None


def _ceDir():
    root = _findGameRoot()
    if root is None:
        return None
    d = os.path.join(root, _CEDIR_REL)
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            _err('makedirs %s' % d)
            return None
    return d


# ------------------------------------------------------------------ паки (поиск оригинальных DDS)


def _buildPkgIndex():
    global _pkgIndex
    if _pkgIndex is not None:
        return _pkgIndex
    _pkgIndex = {}
    root = _findGameRoot()
    if root is None:
        return _pkgIndex
    pkgs_dir = os.path.join(root, 'res', 'packages')
    if not os.path.isdir(pkgs_dir):
        return _pkgIndex
    names = [n for n in _PKG_CANDIDATES]
    try:
        for fn in os.listdir(pkgs_dir):
            if fn.startswith(_VEHICLE_PKG_GLOB) and fn.endswith('.pkg'):
                names.append(fn)
    except OSError:
        pass
    for fn in names:
        path = os.path.join(pkgs_dir, fn)
        if not os.path.isfile(path):
            continue
        try:
            zf = zipfile.ZipFile(path)
            for entry in zf.namelist():
                # индексируем только камуфляжные текстуры (экономия ~сотен МБ строк)
                el = entry.lower()
                if '/camouflage/' in el and el.endswith('.dds'):
                    _pkgIndex[el] = path
            zf.close()
        except Exception:
            _err('pkgindex %s' % fn)
    _log('pkg index: %d camo entries from %d pkgs' % (len(_pkgIndex), len(names)))
    return _pkgIndex


def _readPkgFile(relpath):
    idx = _buildPkgIndex()
    pkg = idx.get(relpath.lower())
    if pkg is None:
        return None
    zf = zipfile.ZipFile(pkg)
    try:
        return zf.read(relpath)
    except KeyError:
        for entry in zf.namelist():
            if entry.lower() == relpath.lower():
                return zf.read(entry)
        return None
    finally:
        zf.close()


def _loadOrigCamoRgba(texturePath):
    """Оригинальная текстура камо -> (w, h, rgba). Кэш последних 4."""
    if texturePath in _origRgba:
        return _origRgba[texturePath]
    raw = _readPkgFile(texturePath)
    if raw is None:
        _log('orig texture not found in pkgs: %s' % texturePath)
        return None
    try:
        wh = ce_img.decodeDds(raw)
    except Exception:
        _err('decodeDds %s' % texturePath)
        return None
    if len(_origRgba) > 4:
        _origRgba.pop(_origRgba.keys()[0])
    _origRgba[texturePath] = wh
    return wh


# ------------------------------------------------------------------ пайплайн картинки
# ВАЖНО: в питоне клиента НЕТ ctypes — нативный диалог и GDI+-декод недоступны.
# Картинку выбирают из папки res_mods/.../camo_editor/images (или через
# FileReference в SWF, если Scaleform поддерживает); декодирует JPG/PNG сам
# Flash (PNGEncoder) и шлёт пиксели обратно кусочками base64 (см. AS3).


def _imagesDir():
    cedir = _ceDir()
    if cedir is None:
        return None
    d = os.path.join(cedir, 'images')
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            return None
    return d


_IMG_EXT = ('.png', '.jpg', '.jpeg', '.bmp')


def _listImages():
    d = _imagesDir()
    if d is None:
        return []
    try:
        names = [n for n in os.listdir(d) if n.lower().endswith(_IMG_EXT)]
    except OSError:
        return []
    names.sort()
    return names


def _loadUserImage(name):
    """Декодированная картинка (1024x1024 RGBA) из кэша, полученная от SWF."""
    if name is None:
        return None
    return _userImgCache.get(name)


def _bakeFaces(edit, base, bw, bh, opacity):
    """Режим 'по сторонам': раскрой текстуры 4 колонки x 2 ряда.
    Каждая сторона получает свою картинку (региональный композит с
    собственным масштабом/сдвигом/поворотом). Стороны без картинки
    сохраняют родные пиксели камуфляжа."""
    faces = edit.get('faces', {})
    for fid in _FACE_IDS:
        f = faces.get(fid)
        if not f:
            continue
        img = _loadUserImage(f.get('image'))
        if img is None:
            continue
        iw, ih, irgba = img
        irgba = bytearray(irgba)
        if f.get('flip_h') or f.get('flip_v'):
            irgba = _flipRgba(irgba, iw, ih, f.get('flip_h'), f.get('flip_v'))
        col = _FACE_COL[fid]
        row = _FACE_ROW[fid]
        x0 = int(col * bw / 4.0)
        x1 = int((col + 1) * bw / 4.0)
        y0 = int(row * bh / 2.0)
        y1 = int((row + 1) * bh / 2.0)
        rw = x1 - x0
        rh = y1 - y0
        if rw <= 0 or rh <= 0:
            continue
        # вырезаем регион базы
        region = bytearray(rw * rh * 4)
        for y in xrange(rh):
            src = ((y0 + y) * bw + x0) * 4
            dst = y * rw * 4
            region[dst:dst + rw * 4] = base[src:src + rw * 4]
        # картинка стороны -> размер региона, композит с её параметрами
        fw, fh, frgba = ce_img.resizeRgba(irgba, iw, ih, rw, rh)
        params = {'scale_x': float(f.get('scale_x', 1.0)), 'scale_y': float(f.get('scale_y', 1.0)),
                  'offset_x': float(f.get('offset_x', 0.0)), 'offset_y': float(f.get('offset_y', 0.0)),
                  'rotation_deg': float(f.get('rotation', 0.0)), 'flip_h': False, 'flip_v': False,
                  'opacity': opacity}
        ce_img.compositeOver(region, rw, rh, frgba, rw, rh, params)
        # пишем регион обратно в базу
        for y in xrange(rh):
            dst = ((y0 + y) * bw + x0) * 4
            src = y * rw * 4
            base[dst:dst + rw * 4] = region[src:src + rw * 4]


def _bakeDds(edit):
    """Композит фото поверх оригинала -> DDS в res_mods -> относительный путь."""
    camoItem = _camoItem(edit['camoId'])
    if camoItem is None:
        return None
    _rememberOriginal(edit['camoId'], camoItem)
    orig = _loadOrigCamoRgba(_originals[edit['camoId']]['texture'])
    mode = edit.get('mode', 'whole')
    bake = edit.get('bake', {})
    opacity = float(bake.get('opacity', 1.0))
    if orig is None:
        # нет оригинала — нейтральная база (регионы/фото видны на ней)
        bw = bh = 1024
        base = bytearray(bw * bh * 4)
        for i in xrange(0, bw * bh * 4, 4):
            base[i] = 90
            base[i + 1] = 95
            base[i + 2] = 105
            base[i + 3] = 255
    else:
        bw, bh, orgba = orig
        base = bytearray(orgba)
    if mode == 'faces':
        _bakeFaces(edit, base, bw, bh, opacity)
    else:
        img = _loadUserImage(edit.get('imagePath'))
        if img is None:
            return None
        iw, ih, irgba = img
        if (iw, ih) != (bw, bh):
            iw, ih, irgba = ce_img.resizeRgba(irgba, iw, ih, bw, bh)
        if bake.get('flip_h') or bake.get('flip_v'):
            irgba = _flipRgba(irgba, bw, bh, bake.get('flip_h'), bake.get('flip_v'))
        params = {'scale_x': 1.0, 'scale_y': 1.0, 'offset_x': 0.0, 'offset_y': 0.0,
                  'rotation_deg': 0.0, 'flip_h': False, 'flip_v': False,
                  'opacity': opacity}
        ce_img.compositeOver(base, bw, bh, irgba, bw, bh, params)
    t0 = time.time()
    dds = ce_img.encodeDdsDxt5(base, bw, bh)
    cedir = _ceDir()
    if cedir is None:
        return None
    key = '%s|%s|%s' % (edit['camoId'], edit['imagePath'],
                        json.dumps([bake.get('opacity'), bake.get('flip_h'), bake.get('flip_v')]))
    h = md5.new(repr(key)).hexdigest()[:12]
    fname = 'ce_%s.dds' % h
    path = os.path.join(cedir, fname)
    f = open(path, 'wb')
    f.write(bytes(dds))
    f.close()
    rel = 'camo_editor/' + fname
    _log('baked %s in %.2fs (%d bytes)' % (fname, time.time() - t0, len(dds)))
    try:
        tex = BigWorld.PyTextureProvider(rel)
        _log('texture provider OK: %dx%d' % (tex.width, tex.height))
    except Exception:
        _log('PyTextureProvider FAILED for %s (файл не виден ресурсной системе?)' % rel)
    return rel


def _bakePreview(edit):
    """PNG-превью (base64) результата композита для панели."""
    camoItem = _camoItem(edit['camoId'])
    if camoItem is None:
        return None
    _rememberOriginal(edit['camoId'], camoItem)
    orig = _loadOrigCamoRgba(_originals[edit['camoId']]['texture'])
    img = _loadUserImage(edit['imagePath'])
    if img is None:
        return None
    iw, ih, irgba = img
    if orig is None:
        base = bytearray(irgba)
        bw, bh = iw, ih
    else:
        ow, oh, orrgba = orig
        if (iw, ih) != (ow, oh):
            iw, ih, irgba = ce_img.resizeRgba(irgba, iw, ih, ow, oh)
        base = bytearray(orrgba)
        bw, bh = ow, oh
    bake = edit['bake']
    if bake.get('flip_h') or bake.get('flip_v'):
        irgba = _flipRgba(irgba, bw, bh, bake.get('flip_h'), bake.get('flip_v'))
    params = {'opacity': float(bake.get('opacity', 1.0))}
    ce_img.compositeOver(base, bw, bh, irgba, bw, bh, params)
    pw, ph, prgba = ce_img.resizeRgba(base, bw, bh, 256, 256)
    png = ce_img.encodePng(prgba, pw, ph)
    return base64.b64encode(png)


def _flipRgba(rgba, w, h, fh, fv):
    out = bytearray(rgba)
    n = w * h * 4
    for i in xrange(w * h):
        x = i % w
        y = i / w
        sx = (w - 1 - x) if fh else x
        sy = (h - 1 - y) if fv else y
        si = (sy * w + sx) * 4
        di = i * 4
        out[di] = rgba[si]
        out[di + 1] = rgba[si + 1]
        out[di + 2] = rgba[si + 2]
        out[di + 3] = rgba[si + 3]
    return out


# ------------------------------------------------------------------ дескрипторы камо


def _camoCache():
    from items.vehicles import g_cache
    from items.components.c11n_constants import CustomizationType
    return g_cache.customization20().itemTypes[CustomizationType.CAMOUFLAGE]


def _camoItem(compTypeId):
    cache = _camoCache()
    item = cache.get(compTypeId)
    if item is None:
        _log('camo item %r not found in cache' % compTypeId)
    return item


def _rememberOriginal(compTypeId, item):
    if compTypeId in _originals:
        return
    from copy import deepcopy
    _originals[compTypeId] = {
        'texture': item.texture,
        'glossMetallicSettings': deepcopy(item.glossMetallicSettings),
        'emissionSettings': deepcopy(item.emissionSettings),
        'normalSettings': deepcopy(item.normalSettings),
    }


def _applyDescriptorPatch(edit):
    item = _camoItem(edit['camoId'])
    if item is None:
        return False
    _rememberOriginal(edit['camoId'], item)
    item.texture = edit['ddsFile']
    item.glossMetallicSettings['glossMetallicMap'] = ''
    item.glossMetallicSettings['gloss'] = _mathVec4(0.509, 0.509, 0.509, 0.509)
    item.glossMetallicSettings['metallic'] = _mathVec4(0.23, 0.23, 0.23, 0.23)
    item.emissionSettings['emissionMap'] = ''
    item.emissionSettings['emissionPatternMap'] = ''
    item.normalSettings['normalMap'] = ''
    return True


def _resetDescriptor(compTypeId):
    item = _camoItem(compTypeId)
    if item is None or compTypeId not in _originals:
        return False
    o = _originals[compTypeId]
    item.texture = o['texture']
    item.glossMetallicSettings.clear()
    item.glossMetallicSettings.update(o['glossMetallicSettings'])
    item.emissionSettings.clear()
    item.emissionSettings.update(o['emissionSettings'])
    item.normalSettings.clear()
    item.normalSettings.update(o['normalSettings'])
    del _originals[compTypeId]
    return True


def _mathVec4(x, y, z, w):
    import Math
    return Math.Vector4(x, y, z, w)


def _applyGetCamoPatch():
    """Monkey-patch camouflages.getCamo: per-zone tiling/rotation + нейтральные weights.

    Работает и в ангаре, и в бою: камуфляж берётся прямо из outfit'а,
    который передан в getCamo (никакой зависимости от hangarSpace)."""
    import Math
    import vehicle_systems.camouflages as camo_mod
    if getattr(camo_mod, '_ce_origGetCamo', None) is not None:
        return
    orig = camo_mod.getCamo
    camo_mod._ce_origGetCamo = orig

    def patched(appearance, outfit, containerId, vDesc, descId, isDamaged, default=None):
        result = orig(appearance, outfit, containerId, vDesc, descId, isDamaged, default)
        if result is None or outfit is None or not descId or descId not in _ZONES:
            return result
        try:
            compTypeId = _outfitCamoCompTypeId(outfit, containerId)
            if compTypeId is None:
                return result
            edit = _edits.get(compTypeId)
            if edit is None or not edit.get('applied'):
                return result
            p = edit['zones'].get(descId, {})
            rot = float(p.get('rotation', 0.0)) * 0.017453292519943295  # град -> рад
            result = result._replace(
                tiling=(float(p.get('scale_x', 1.0)), float(p.get('scale_y', 1.0)),
                        float(p.get('offset_x', 0.0)), float(p.get('offset_y', 0.0))),
                rotation=rot,
                weights=Math.Vector4(1.0, 1.0, 1.0, 1.0))
        except Exception:
            LOG_CURRENT_EXCEPTION()
        return result

    camo_mod.getCamo = patched
    _log('camouflages.getCamo patched')


def _outfitCamoCompTypeId(outfit, containerId):
    """compTypeId камуфляжа, надетого в контейнер containerId данного outfit'а."""
    from gui.shared.gui_items import GUI_ITEM_TYPE
    container = outfit.getContainer(containerId)
    slot = container.slotFor(GUI_ITEM_TYPE.CAMOUFLAGE)
    if slot is None:
        return None
    intCD = slot.getItemCD()
    if not intCD:
        return None
    from items.vehicles import parseIntCompactDescr
    itemTypeID, nationID, compTypeID = parseIntCompactDescr(intCD)
    return compTypeID


# ------------------------------------------------------------------ ангар/танк


def _hangarAppearance():
    try:
        from gui.shared.personality import ServicesLocator
        space = ServicesLocator.hangarSpace.space
        if space is None:
            return None, None
        entity = space.getVehicleEntity()
        if entity is None or not getattr(entity, 'isVehicleLoaded', False):
            return None, None
        app = entity.appearance
        # typeDescriptor живёт НА СУЩНОСТИ (hangar_vehicle_appearance.py назначает
        # vEntity.typeDescriptor при загрузке), а не на объекте внешности
        vDesc = getattr(entity, 'typeDescriptor', None)
        if app is None or vDesc is None:
            return None, None
        return app, vDesc
    except Exception:
        _err('hangarAppearance')
        return None, None


def _refreshHangar():
    app, vDesc = _hangarAppearance()
    if app is None:
        _log('refresh: no vehicle in hangar')
        return False
    try:
        outfit = app._getActiveOutfit(vDesc)
        # быстрый путь: только камуфляж (setPartCamo), без переклейки декалей/
        # краски/проекций — updateCustomization на каждый тик ползунка вешает игру
        upd = getattr(app, '_HangarVehicleAppearance__updateCamouflage', None)
        if upd is not None:
            upd(outfit)
            _log('refresh (camo-only) OK (%s)' % vDesc.name)
            return True
        app.updateCustomization(outfit)
        _log('refresh OK (%s)' % vDesc.name)
        return True
    except Exception:
        _err('refresh')
        return False


def _equippedCamoIds():
    """{'hull': compTypeId, ...} — камуфляжи, надетые на текущий танк."""
    res = {}
    app, vDesc = _hangarAppearance()
    if app is None:
        return res
    try:
        outfit = app._getActiveOutfit(vDesc)
        from vehicle_systems.tankStructure import TankPartNames
        from gui.shared.gui_items import GUI_ITEM_TYPE
        for partIdx, descId in enumerate(TankPartNames.ALL):
            if descId not in _ZONES:
                continue
            container = outfit.getContainer(partIdx)
            slot = container.slotFor(GUI_ITEM_TYPE.CAMOUFLAGE)
            if slot is None:
                continue
            intCD = slot.getItemCD()
            if not intCD:
                continue
            from items.vehicles import getItemByCompactDescr
            item = getItemByCompactDescr(intCD)
            if item is not None:
                res[descId] = _compTypeIdOf(item)
    except Exception:
        _err('equippedCamoIds')
    return res


def _compTypeIdOf(item):
    return item.id


_camosCache = {'key': None, 'list': [], 'ver': 0}


def _camosForVehicle():
    """Список камуфляжей текущего танка ТОЛЬКО со своих аккаунтов:
    в инвентаре/привязанные/установленные (+ надетые всегда).

    Результат кэшируется: пересборка (сотни getItemByCD) — только когда
    сменился танк / надетые / применённые edit'ы, а не на каждый пуш."""
    app, vDesc = _hangarAppearance()
    if app is None:
        return []
    equipped = _equippedCamoIds()
    equippedIds = set(equipped.values())
    itemsManager = None
    vehicleIntCD = None
    try:
        from gui.shared.personality import ServicesLocator
        itemsManager = ServicesLocator.itemsCache.items
    except Exception:
        itemsManager = None
    try:
        from CurrentVehicle import g_currentVehicle
        if g_currentVehicle.item is not None:
            vehicleIntCD = g_currentVehicle.item.intCD
    except Exception:
        vehicleIntCD = None

    def _owned(item):
        if itemsManager is None:
            return True  # не смогли проверить — показываем всех (безопасно)
        try:
            guiItem = itemsManager.getItemByCD(item.compactDescr)
        except Exception:
            return False
        if guiItem is None:
            return False
        try:
            total = int(guiItem.fullInventoryCount() or 0) + int(guiItem.installedCount() or 0)
            return total > 0
        except Exception:
            return False

    res = []
    try:
        cache = _camoCache()
        editedIds = set(ct for ct, e in _edits.iteritems() if e.get('applied'))
        cacheKey = (vDesc.name, tuple(sorted(equippedIds)), tuple(sorted(editedIds)))
        if _camosCache['key'] == cacheKey:
            return _camosCache['list']
        for compTypeId, item in cache.iteritems():
            try:
                if not item.matchVehicleType(vDesc.type):
                    continue
                if not item.texture:
                    continue
                if compTypeId not in equippedIds and not _owned(item):
                    continue
                res.append({'id': compTypeId,
                            'name': item.userString or ('id %s' % compTypeId),
                            'season': _seasonName(item.season),
                            'equipped': compTypeId in equippedIds,
                            'edited': compTypeId in _edits and _edits[compTypeId].get('applied')})
            except Exception:
                continue
        _camosCache['key'] = cacheKey
        _camosCache['list'] = res
        _camosCache['ver'] += 1
    except Exception:
        _err('camosForVehicle')
    res.sort(key=lambda c: (not c['equipped'], not c['edited'], c['name']))
    return res


def _seasonName(season):
    try:
        from items.components.c11n_constants import SeasonType
        names = []
        if season & SeasonType.SUMMER:
            names.append('лето')
        if season & SeasonType.WINTER:
            names.append('зима')
        if season & SeasonType.DESERT:
            names.append('пустыня')
        if season & SeasonType.EVENT:
            names.append('событие')
        if names:
            return ', '.join(names)
    except Exception:
        pass
    return ''


# ------------------------------------------------------------------ сохранения


def _savePath():
    root = _findGameRoot()
    return os.path.join(root, _SAVE_FILE) if root else None


def _saveState():
    path = _savePath()
    if path is None:
        return
    try:
        data = {}
        for compTypeId, e in _edits.iteritems():
            if not e.get('applied'):
                continue
            data[str(compTypeId)] = {'imagePath': e['imagePath'],
                                     'bake': e['bake'],
                                     'zones': e['zones'],
                                     'mode': e.get('mode', 'whole'),
                                     'faces': e.get('faces', {}),
                                     'ddsFile': e['ddsFile']}
        f = open(path, 'wb')
        f.write(json.dumps(data))
        f.close()
        _log('saved %d edits -> %s' % (len(data), path))
    except Exception:
        _err('saveState')


def _loadSaves():
    global _saveLoaded
    if _saveLoaded:
        return
    _saveLoaded = True
    path = _savePath()
    if path is None or not os.path.isfile(path):
        return
    try:
        f = open(path, 'rb')
        data = json.loads(f.read())
        f.close()
    except Exception:
        _err('loadSaves')
        return
    n = 0
    for key, d in data.iteritems():
        try:
            compTypeId = int(key)
            edit = {'camoId': compTypeId, 'imagePath': d.get('imagePath'),
                    'bake': d.get('bake', dict(_DEFAULT_BAKE)), 'zones': d.get('zones', _defaultZones()),
                    'mode': d.get('mode', 'whole'), 'faces': d.get('faces', _defaultFaces()),
                    'ddsFile': d.get('ddsFile'), 'applied': False}
            if not os.path.isfile(os.path.join(_findGameRoot(), _RES_MODS_REL, d['ddsFile'])):
                # файла нет — перезапечь
                dds = _bakeDds(edit)
                if dds is None:
                    continue
                edit['ddsFile'] = dds
            if _applyDescriptorPatch(edit):
                edit['applied'] = True
                _edits[compTypeId] = edit
                n += 1
        except Exception:
            _err('loadSaves item %r' % key)
    if n:
        _applyGetCamoPatch()
        # танк в ангаре уже построен со старыми текстурами — переобновляем
        # внешность с ретраями (refresh идемпотентен и сам ждёт готовности)
        for delay in (1.0, 6.0, 11.0):
            BigWorld.callback(delay, _refreshHangar)
    _log('restored %d saved edits' % n)


# ------------------------------------------------------------------ операции (DAAPI)

_CHUNK_B64 = 256 * 1024          # размер base64-куска DAAPI-передачи
_imgXfer = {}                    # буфер приёма PNG от SWF: {name, total, parts[]}


def _opPickImage():
    """Запрос списка картинок из папки images — панель показывает их список."""
    _log('opPickImage: %d картинок в папке' % len(_listImages()))
    _pushState()
    _pushStatus('Выбери картинку из списка в центре')


def _opRequestImageFile(fileName):
    """Отдаёт файл из папки images в SWF кусочками base64 (AS3 декодирует сам)."""
    try:
        _log('opRequestImageFile: %r' % fileName)
        d = _imagesDir()
        if d is None:
            _pushStatus('Нет папки camo_editor\\images — создай её и положи картинки')
            return
        path = os.path.join(d, fileName)
        if not os.path.isfile(path):
            _pushStatus('Файл не найден: %s' % fileName)
            _log('file not found: %r' % path)
            return
        f = open(path, 'rb')
        raw = f.read()
        f.close()
        b64 = base64.b64encode(raw)
        total = max(1, (len(b64) + _CHUNK_B64 - 1) / _CHUNK_B64)
        view = _SWF_VIEW[0]
        if view is None:
            _log('no SWF view — некому отправлять файл')
            return
        for idx in xrange(total):
            part = b64[idx * _CHUNK_B64:(idx + 1) * _CHUNK_B64]
            view.as_imageFileChunkS(fileName, idx, total, part)
        _log('sent file %s (%d bytes, %d chunks) to SWF' % (fileName, len(raw), total))
    except Exception:
        _err('opRequestImageFile')


def _onImageStart(name, total):
    _log('onImageStart %r total=%s' % (name, total))
    _imgXfer['name'] = name
    _imgXfer['total'] = int(total)
    _imgXfer['parts'] = []
    _pushBusy(True, 'Получение картинки (%s)...' % name)


def _onImageChunk(b64part):
    if 'parts' not in _imgXfer:
        _log('onImageChunk без onImageStart — пропуск')
        return
    _imgXfer['parts'].append(b64part)
    if len(_imgXfer['parts']) == 1:
        _log('onImageChunk: первый кусок (%d байт)' % len(b64part))


def _onImageEnd():
    name = _imgXfer.get('name')
    if not name:
        return
    try:
        b64 = ''.join(_imgXfer['parts'])
        _imgXfer.clear()
        png = base64.b64decode(b64)
        _log('received PNG %s: %d bytes' % (name, len(png)))
        w, h, rgba = ce_img.decodePng(png)
        _log('decoded %dx%d' % (w, h))
        if (w, h) != (1024, 1024):
            w, h, rgba = ce_img.resizeRgba(rgba, w, h, 1024, 1024)
        if len(_userImgCache) > 3:
            _userImgCache.pop(_userImgCache.keys()[0])
        _userImgCache[name] = (w, h, bytearray(rgba))
        sel = _stateGet('selected')
        if sel is None:
            _pushBusy(False, '')
            _pushStatus('Сначала выбери камуфляж в списке')
            return
        edit = _ensureEdit(sel)
        if edit.get('mode') == 'faces':
            fid = _stateGet('activeFace')
            face = edit['faces'].get(fid) if fid else None
            if face is not None:
                face['image'] = name
                edit['imagePath'] = name
                _pushBusy(True, 'Сборка сторон (до ~8 с)...')
                BigWorld.callback(0.05, lambda: _opBake(sel))
                return
        edit['imagePath'] = name
        _pushBusy(True, 'Сборка текстуры (до ~8 с)...')
        BigWorld.callback(0.05, lambda: _opBake(sel))
    except Exception:
        _err('onImageEnd')
        _pushBusy(False, '')
        _pushStatus('Ошибка обработки картинки (см. python.log)')


def _opBake(compTypeId):
    try:
        edit = _edits.get(compTypeId)
        if edit is None:
            return
        dds = _bakeDds(edit)
        if dds is None:
            _pushBusy(False, '')
            if _loadUserImage(edit.get('imagePath')) is None:
                _pushStatus('Картинка не загружена в этой сессии — выбери её из списка заново')
            else:
                _pushStatus('Не удалось обработать картинку (см. python.log)')
            return
        edit['ddsFile'] = dds
        if _applyDescriptorPatch(edit):
            edit['applied'] = True
            _applyGetCamoPatch()
            _refreshHangar()
            _saveState()
        try:
            preview = _bakePreview(edit)
            edit['preview'] = preview
        except Exception:
            _err('opBake.preview')
            preview = None
        _pushBusy(False, '')
        _pushStateWithPreview(preview, 'Готово — камуфляж заменён')
    except Exception:
        _err('opBake')
        _pushBusy(False, '')


def _ensureEdit(compTypeId):
    if compTypeId in _edits:
        e = _edits[compTypeId]
        if 'zones' not in e:
            e['zones'] = _defaultZones()
        if 'bake' not in e:
            e['bake'] = dict(_DEFAULT_BAKE)
        if 'mode' not in e:
            e['mode'] = 'whole'
        if 'faces' not in e:
            e['faces'] = _defaultFaces()
        return e
    edit = {'camoId': compTypeId, 'imagePath': None,
            'bake': dict(_DEFAULT_BAKE), 'zones': _defaultZones(),
            'mode': 'whole', 'faces': _defaultFaces(),
            'ddsFile': None, 'applied': False}
    _edits[compTypeId] = edit
    return edit


def _defaultZones():
    return dict((z, dict(_DEFAULT_PARAMS)) for z in _ZONES)


def _defaultFaces():
    faces = {}
    for fid in _FACE_IDS:
        f = dict(_FACE_PARAMS)
        f['image'] = None
        f['flip_h'] = False
        f['flip_v'] = False
        faces[fid] = f
    return faces


def _opSelectCamo(compTypeId):
    _stateSet('selected', compTypeId)
    edit = _edits.get(compTypeId)
    preview = edit.get('preview') if edit else None
    _pushStateWithPreview(preview)


def _opSelectZone(zone):
    if zone in ('hull', 'turret', 'gun'):
        _stateSet('activeZone', zone)
        _pushState()


def _scheduleFaceBake(sel):
    _faceBakeToken[0] += 1
    tok = _faceBakeToken[0]
    BigWorld.callback(0.6, lambda: _flushFaceBake(tok, sel))


def _flushFaceBake(tok, sel):
    if _faceBakeToken[0] != tok:
        return
    if sel in _edits and _edits[sel].get('applied'):
        _pushBusy(True, 'Пересборка сторон (до ~8 с)...')
        BigWorld.callback(0.05, lambda: _opBake(sel))


def _opSetParam(key, value):
    sel = _stateGet('selected')
    if sel is None or sel not in _edits:
        return
    edit = _edits[sel]
    _ensureEdit(sel)
    if edit.get('mode') == 'faces':
        fid = _stateGet('activeFace')
        face = edit['faces'].get(fid) if fid else None
        if face is not None:
            if key in ('scale_x', 'scale_y', 'offset_x', 'offset_y', 'rotation'):
                face[key] = float(value)
                _scheduleFaceBake(sel)
            _pushState()
            return
    zone = _stateGet('activeZone', 'hull')
    if zone not in edit['zones']:
        edit['zones'][zone] = dict(_DEFAULT_PARAMS)
    edit['zones'][zone][key] = float(value)
    _refreshHangar()
    _pushState()


def _opCopyToAllZones():
    sel = _stateGet('selected')
    if sel is None or sel not in _edits:
        return
    edit = _edits[sel]
    zone = _stateGet('activeZone', 'hull')
    src = edit['zones'].get(zone, dict(_DEFAULT_PARAMS))
    for z in _ZONES:
        edit['zones'][z] = dict(src)
    _refreshHangar()
    _pushStatus('Параметры зоны «%s» скопированы на все зоны' % _ZONE_LABELS.get(zone, zone))
    _pushState()


def _opSetBake(key, value):
    sel = _stateGet('selected')
    if sel is None or sel not in _edits:
        return
    edit = _edits[sel]
    _ensureEdit(sel)
    if edit.get('mode') == 'faces':
        if key == 'opacity':
            edit['bake']['opacity'] = float(value)
            _scheduleFaceBake(sel)
            _pushState()
            return
        fid = _stateGet('activeFace')
        face = edit['faces'].get(fid) if fid else None
        if face is not None and key in ('flip_h', 'flip_v'):
            face[key] = bool(value)
            _scheduleFaceBake(sel)
            _pushState()
            return
        _pushState()
        return
    if key == 'opacity':
        edit['bake']['opacity'] = float(value)
    elif key == 'flip_h':
        edit['bake']['flip_h'] = bool(value)
    elif key == 'flip_v':
        edit['bake']['flip_v'] = bool(value)
    if not edit.get('imagePath'):
        _pushState()
        return
    _pushBusy(True, 'Пересборка текстуры...')
    BigWorld.callback(0.05, lambda: _opBake(sel))


def _opReset():
    sel = _stateGet('selected')
    if sel is None:
        return
    if sel in _edits:
        _resetDescriptor(sel)
        del _edits[sel]
        _refreshHangar()
        _saveState()
    _pushStateWithPreview(None, 'Сброшено — родной камуфляж')


def _opSave():
    _saveState()
    _pushStatus('Сохранено — будет применяться при каждом запуске')


def _opSetMode(mode):
    sel = _stateGet('selected')
    if sel is None or sel not in _edits:
        _pushStatus('Сначала выбери камуфляж в списке')
        return
    edit = _edits[sel]
    _ensureEdit(sel)
    if mode not in ('whole', 'faces') or edit.get('mode') == mode:
        _pushState()
        return
    edit['mode'] = mode
    _stateSet('activeFace', 'hull_left' if mode == 'faces' else None)
    _pushStatus('Режим: %s' % (u'по сторонам (раскрой 4x2)' if mode == 'faces' else u'целиком'))
    if edit.get('applied'):
        _scheduleFaceBake(sel)
    _pushState()


def _opSelectFace(fid):
    if fid not in _FACE_IDS:
        return
    _stateSet('activeFace', fid)
    _pushState()


def _opAssignImage(name):
    sel = _stateGet('selected')
    if sel is None or sel not in _edits:
        return
    edit = _edits[sel]
    _ensureEdit(sel)
    if edit.get('mode') != 'faces':
        return
    fid = _stateGet('activeFace')
    face = edit['faces'].get(fid) if fid else None
    if face is None:
        _pushStatus('Кликни сторону на макете, затем выбери картинку')
        return
    face['image'] = name
    _scheduleFaceBake(sel)
    _pushState()


# ------------------------------------------------------------------ DAAPI панель

_stateStore = {}


def _stateGet(key, default=None):
    return _stateStore.get(key, default)


def _stateSet(key, value):
    _stateStore[key] = value


def _pushStatus(text):
    _stateStore['status'] = text
    _pushState()


def _pushBusy(busy, text):
    view = _SWF_VIEW[0]
    if view is not None:
        try:
            view.as_setBusyS(busy, text)
        except Exception:
            LOG_CURRENT_EXCEPTION()


def _pushStateWithPreview(preview, status=None):
    if status is not None:
        _stateStore['status'] = status
    _stateStore['preview'] = preview
    _pushState()


def _pushState():
    view = _SWF_VIEW[0]
    if view is None:
        return
    try:
        view.as_setStateS(_buildState())
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _buildState():
    app, vDesc = _hangarAppearance()
    tankName = '—'
    if vDesc is not None:
        try:
            tankName = vDesc.type.userString or vDesc.name
        except Exception:
            tankName = getattr(vDesc, 'name', '—')
    sel = _stateGet('selected')
    edit = _edits.get(sel) if sel is not None else None
    _ensureEdit(sel) if sel is not None else None
    mode = edit.get('mode', 'whole') if edit else 'whole'
    zone = _stateGet('activeZone', 'hull')
    fid = _stateGet('activeFace')
    facesOut = {}
    if edit and edit.get('mode') == 'faces':
        for fkey, fval in edit['faces'].iteritems():
            facesOut[fkey] = {'image': fval.get('image') or ''}
        if fid and fid in edit['faces']:
            fp = edit['faces'][fid]
            params = {'scale_x': fp.get('scale_x', 1.0), 'scale_y': fp.get('scale_y', 1.0),
                      'offset_x': fp.get('offset_x', 0.0), 'offset_y': fp.get('offset_y', 0.0),
                      'rotation': fp.get('rotation', 0.0)}
    state = {
        'tank': tankName,
        'camos': _camosForVehicle(),
        'camosVer': _camosCache.get('ver', 0),
        'selected': sel,
        'activeZone': zone,
        'mode': mode,
        'activeFace': fid if (edit and edit.get('mode') == 'faces') else None,
        'faces': facesOut,
        'zones': list(_ZONES),
        'images': _listImages(),
        'params': params if (edit and edit.get('mode') == 'faces' and fid and fid in edit.get('faces', {})) else dict(edit['zones'].get(zone, _DEFAULT_PARAMS)) if edit else dict(_DEFAULT_PARAMS),
        'bake': dict(edit['bake']) if edit else dict(_DEFAULT_BAKE),
        'hasImage': bool(edit and edit.get('imagePath')),
        'imageName': os.path.basename(edit['imagePath']) if (edit and edit.get('imagePath')) else '',
        'preview': _stateGet('preview'),
        'status': _stateGet('status', ''),
    }
    return state


class CamoEditorPanelViewMeta(View):
    """DAAPI meta — python-методы биндятся к Function-переменным SWF по имени."""
    def onPickImage(self):
        self._printOverrideError('onPickImage')

    def onRequestImageFile(self, fileName):
        self._printOverrideError('onRequestImageFile')

    def onImageStart(self, name, total):
        self._printOverrideError('onImageStart')

    def onImageChunk(self, b64part):
        self._printOverrideError('onImageChunk')

    def onImageEnd(self):
        self._printOverrideError('onImageEnd')

    def onSelectCamo(self, compTypeId):
        self._printOverrideError('onSelectCamo')

    def onSelectZone(self, zone):
        self._printOverrideError('onSelectZone')

    def onSetParam(self, key, value):
        self._printOverrideError('onSetParam')

    def onSetBake(self, key, value):
        self._printOverrideError('onSetBake')

    def onCopyToAllZones(self):
        self._printOverrideError('onCopyToAllZones')

    def onApply(self):
        self._printOverrideError('onApply')

    def onSave(self):
        self._printOverrideError('onSave')

    def onReset(self):
        self._printOverrideError('onReset')

    def onSetMode(self, mode):
        self._printOverrideError('onSetMode')

    def onSelectFace(self, faceId):
        self._printOverrideError('onSelectFace')

    def onAssignImage(self, name):
        self._printOverrideError('onAssignImage')

    def onClosePanel(self):
        self._printOverrideError('onClosePanel')

    def as_setStateS(self, state):
        if self._isDAAPIInited():
            return self.flashObject.as_setState(state)

    def as_setBusyS(self, busy, text):
        if self._isDAAPIInited():
            return self.flashObject.as_setBusy(busy, text)

    def as_imageFileChunkS(self, name, idx, total, b64part):
        if self._isDAAPIInited():
            return self.flashObject.as_imageFileChunk(name, idx, total, b64part)


def _registerSwfView():
    from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, ScopeTemplates
    from frameworks.wulf import WindowLayer

    class CamoEditorPanelView(CamoEditorPanelViewMeta):
        def _populate(self):
            super(CamoEditorPanelView, self)._populate()
            _SWF_VIEW[0] = self
            _stateStore.setdefault('activeZone', 'hull')
            _stateStore.setdefault('selected', None)
            _stateStore.setdefault('status', '')
            _stateStore.setdefault('preview', None)
            BigWorld.callback(0.6, self._initialPush)

        def _initialPush(self):
            if _SWF_VIEW[0] is self:
                _pushState()

        def _dispose(self):
            if _SWF_VIEW[0] is self:
                _SWF_VIEW[0] = None
            super(CamoEditorPanelView, self)._dispose()

        def onPickImage(self):
            _opPickImage()

        def onRequestImageFile(self, fileName):
            _opRequestImageFile(fileName)

        def onImageStart(self, name, total):
            _onImageStart(name, total)

        def onImageChunk(self, b64part):
            _onImageChunk(b64part)

        def onImageEnd(self):
            _onImageEnd()

        def onSelectCamo(self, compTypeId):
            _opSelectCamo(int(compTypeId))

        def onSelectZone(self, zone):
            _opSelectZone(zone)

        def onSetParam(self, key, value):
            _opSetParam(key, float(value))

        def onSetBake(self, key, value):
            _opSetBake(key, value)

        def onCopyToAllZones(self):
            _opCopyToAllZones()

        def onApply(self):
            sel = _stateGet('selected')
            if sel is not None and sel in _edits and _edits[sel].get('imagePath'):
                _pushBusy(True, 'Пересборка...')
                BigWorld.callback(0.05, lambda: _opBake(sel))
            else:
                _pushStatus('Сначала выбери камуфляж и загрузи фото')

        def onSave(self):
            _opSave()

        def onReset(self):
            _opReset()

        def onSetMode(self, mode):
            _opSetMode(str(mode))

        def onSelectFace(self, faceId):
            _opSelectFace(str(faceId))

        def onAssignImage(self, name):
            _opAssignImage(str(name))

        def onClosePanel(self):
            try:
                self.destroy()
            except Exception:
                _log('swf close error: %s' % traceback.format_exc()[-300:])

    settings = ViewSettings(_SWF_ALIAS, CamoEditorPanelView, _SWF_FILE,
                            WindowLayer.WINDOW, None, ScopeTemplates.DEFAULT_SCOPE)
    g_entitiesFactories.addSettings(settings)


def _openPanel():
    try:
        if _SWF_VIEW[0] is not None:
            # панель уже открыта — не создаём второй экземпляр, просто обновляем
            _refreshHangar()
            _pushState()
            return
        from gui.shared.personality import ServicesLocator
        from gui.app_loader.settings import APP_NAME_SPACE
        from gui.Scaleform.framework.managers.loaders import SFViewLoadParams
        _loadSaves()
        app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
        if app is None:
            _log('no lobby app')
            return
        app.loadView(SFViewLoadParams(_SWF_ALIAS))
        BigWorld.callback(1.0, lambda: (_refreshHangar(), _pushState()))
    except Exception:
        _err('openPanel')


# ------------------------------------------------------------------ modslist


def _registerModsList():
    from gui.modsListApi import g_modsListApi
    g_modsListApi.addModification(id='camo.editor', name='Свой камуфляж',
        description='Замена камуфляжа своей картинкой: фото, растяжка по зонам, прозрачность',
        icon='../maps/icons/buttons/portal.png', enabled=True, login=False,
        lobby=True, callback=_openPanel)
    _log('registered in modsListApi')


def _tryRegister(attempt=0):
    try:
        _registerModsList()
    except Exception:
        if attempt < 40:
            BigWorld.callback(5.0, lambda: _tryRegister(attempt + 1))
        else:
            _err('modslist registration failed after retries')


# ------------------------------------------------------------------ init


def _onVehicleChanged(*args):
    """Смена танка в ангаре — панель показывает камуфляжи нового танка."""
    if _SWF_VIEW[0] is None:
        return
    try:
        _stateStore['selected'] = None
        _stateStore['preview'] = None
        _pushState()
    except Exception:
        _err('onVehicleChanged')


def _subscribeVehicleChanged():
    try:
        from gui.shared.personality import ServicesLocator
        hs = ServicesLocator.hangarSpace
        if not getattr(hs, '_ce_subscribed', False):
            hs._ce_subscribed = True
            hs.onVehicleChanged += _onVehicleChanged
            _log('onVehicleChanged subscribed')
    except Exception:
        _err('subscribeVehicleChanged')


def _onAccountBecomePlayer(*args):
    _log('account become player')
    BigWorld.callback(15.0, _loadSaves)
    BigWorld.callback(12.0, _tryRegister)
    BigWorld.callback(20.0, _subscribeVehicleChanged)


def _onAvatarBecomeNonPlayer(*args):
    _log('avatar become non-player')


_SWF_ALIAS = 'CamoEditorPanel'
_SWF_FILE = 'camoEditorPanel.swf'


def _initialize():
    try:
        from PlayerEvents import g_playerEvents
        g_playerEvents.onAccountBecomePlayer += _onAccountBecomePlayer
        g_playerEvents.onAvatarBecomeNonPlayer += _onAvatarBecomeNonPlayer
        _registerSwfView()
        _log('initialized v%s' % _VERSION)
    except Exception:
        _err('initialize')


BigWorld.callback(10.0, _initialize)
