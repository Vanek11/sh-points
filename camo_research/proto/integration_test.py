# -*- coding: utf-8 -*-
"""Интеграционный тест ядра мода вне игры: стабы BigWorld/gui + реальный код.

Прогоняет полный путь: onImageStart/Chunk/End -> декод -> запек на реальном
камуфляже из пака -> патч дескриптора -> getCamo-обёртка -> save -> reset.
Запускать tools/py27/extracted/python.exe camo_research/proto/integration_test.py
"""
import sys
import os
import types

RATTE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RATTE, 'camo_editor', 'src'))

LOGGED = []

# ---- стабы модулей клиента ------------------------------------------------

# ---- стабы модулей клиента ------------------------------------------------

bw = types.ModuleType('BigWorld')
_callbacks = []


def _bw_callback(delay, fn):
    _callbacks.append(fn)
    return len(_callbacks)


def _bw_texture(rel):
    class _T(object):
        width = 1024
        height = 1024
    return _T()


bw.callback = _bw_callback
bw.PyTextureProvider = _bw_texture
sys.modules['BigWorld'] = bw

du = types.ModuleType('debug_utils')
du.LOG_NOTE = lambda msg: LOGGED.append(('NOTE', str(msg)))
du.LOG_CURRENT_EXCEPTION = lambda: LOGGED.append(('EXC', 'current'))
sys.modules['debug_utils'] = du

for name in ['gui', 'gui.Scaleform', 'gui.Scaleform.framework',
             'gui.Scaleform.framework.entities']:
    if name not in sys.modules:
        sys.modules[name] = types.ModuleType(name)

view_mod = types.ModuleType('gui.Scaleform.framework.entities.View')


class View(object):
    def _populate(self):
        pass

    def _dispose(self):
        pass

    def _printOverrideError(self, name):
        pass

    def _isDAAPIInited(self):
        return False

    def destroy(self):
        pass


view_mod.View = View
sys.modules['gui.Scaleform.framework.entities.View'] = view_mod

math_mod = types.ModuleType('Math')
math_mod.Vector4 = lambda *a: tuple(a)
sys.modules['Math'] = math_mod

vs = types.ModuleType('vehicle_systems')
camo_mod = types.ModuleType('vehicle_systems.camouflages')
from collections import namedtuple

_CamoParams = namedtuple('CamoParams', ('mask', 'excludeMap', 'exclusionImpact',
    'forceUv0', 'tiling', 'rotation', 'weights', 'c0', 'c1', 'c2', 'c3', 'gloss',
    'metallic', 'useGMTexture', 'glossMetallicMap', 'useEmission',
    'forwardEmissionBrightness', 'deferredEmissionBrightness', 'emissionMap',
    'emissionAnimationSpeed', 'emissionPatternMap', 'useNormalMap', 'normalMap',
    'normalMapFactor', 'normalMaxLod'))
_ORIG_CALLS = [0]


def _orig_getCamo(appearance, outfit, containerId, vDesc, descId, isDamaged, default=None):
    _ORIG_CALLS[0] += 1
    if outfit is None:
        return None
    return _CamoParams('orig.dds', '', 1.0, False, (2.0, 2.0, 0.0, 0.0), 0.7,
                       (0.5, 0.5, 0.5, 0.5), 0, 0, 0, 0, (0.5, 0.5, 0.5, 0.5),
                       (0.2, 0.2, 0.2, 0.2), False, 'gmm.dds', False, 1.0, 1.0,
                       'emm.dds', 1.0, '', False, 'n.dds', 1.0, 4)


camo_mod.getCamo = _orig_getCamo
camo_mod._ce_origGetCamo = None
sys.modules['vehicle_systems'] = vs
vs.camouflages = camo_mod
sys.modules['vehicle_systems.camouflages'] = camo_mod

personality = types.ModuleType('gui.shared.personality')
if 'gui.shared' not in sys.modules:
    sys.modules['gui.shared'] = types.ModuleType('gui.shared')
if 'gui.shared.personality' not in sys.modules:
    sys.modules['gui.shared.personality'] = personality


class _ServicesLocator(object):
    class itemsCache(object):
        class items(object):
            pass

    class hangarSpace(object):
        pass


personality.ServicesLocator = _ServicesLocator
sys.modules['gui.shared.personality'] = personality

cv = types.ModuleType('CurrentVehicle')


class _GV(object):
    item = None


cv.g_currentVehicle = _GV()
sys.modules['CurrentVehicle'] = cv

# мод импортирует items.vehicles/items.components — стабим лениво через хук
import __builtin__
_real_import = __builtin__.__import__


def _fake_import(name, globals=None, locals=None, fromlist=(), level=-1):
    if name == 'items.vehicles':
        m = sys.modules.get('items.vehicles')
        if m is None:
            m = types.ModuleType('items.vehicles')

            class _GCache(object):
                @staticmethod
                def customization20():
                    raise AssertionError('customization20 не должен вызываться в тесте')

            class _IV(object):
                g_cache = _GCache()

            m.g_cache = _IV().g_cache
            m.getItemByCompactDescr = lambda cd: None
            m.parseIntCompactDescr = lambda cd: (3, 0, int(cd) & 0xFFFF)
            m.makeIntCompactDescrByID = lambda *a: a[2]
            sys.modules['items.vehicles'] = m
        return m
    if name == 'items.components.c11n_constants':
        m = sys.modules.get(name)
        if m is None:
            m = types.ModuleType(name)

            class _CT(object):
                CAMOUFLAGE = 'camouflage'

            m.CustomizationType = _CT()

            class _Season(object):
                SUMMER = 2
                WINTER = 1
                DESERT = 4
                EVENT = 8

            m.SeasonType = _Season()
            sys.modules[name] = m
        return m
    if name == 'vehicle_systems.tankStructure':
        m = types.ModuleType(name)
        m.TankPartNames = type('TPN', (), {'ALL': ('chassis', 'hull', 'turret', 'gun')})
        sys.modules[name] = m
        return m
    if name == 'gui.shared.gui_items':
        m = sys.modules.get(name)
        if m is None:
            m = types.ModuleType(name)

            class _GIT(object):
                CAMOUFLAGE = 'camouflage'

            m.GUI_ITEM_TYPE = _GIT()
            sys.modules[name] = m
        return m
    return _real_import(name, globals, locals, fromlist, level)

__builtin__.__import__ = _fake_import

# ---- импорт реального мода --------------------------------------------------

import mod_camo_editor as M  # noqa
import ce_img

# ---- подмена внешности/кэша на фейк -----------------------------------------

class FakeItem(object):
    def __init__(self, item_id, texture):
        self.id = item_id
        self.texture = texture
        self.glossMetallicSettings = {'glossMetallicMap': 'g.dds', 'gloss': (0.5, 0.5, 0.5, 0.5), 'metallic': (0.2, 0.2, 0.2, 0.2)}
        self.emissionSettings = {'emissionMap': 'e.dds', 'emissionPatternMap': '', 'forwardEmissionBrightness': 1.0, 'deferredEmissionBrightness': 1.0, 'emissionAnimationSpeed': 1.0}
        self.normalSettings = {'normalMap': 'n.dds', 'normalMapFactor': 1.0, 'normalMaxLod': 4}
        self.matchVehicleType = lambda t: True
        self.userString = 'ТестКамо'
        self.season = 2
        self.compactDescr = item_id * 1000 + 3


FAKE_ITEM = FakeItem(123, 'vehicles/russian/Camouflage/br_award_15.dds')
M._camoCache = lambda: {123: FAKE_ITEM}

REFRESHED = []


class FakeSlot(object):
    def __init__(self, intCD):
        self._intCD = intCD

    def getItemCD(self):
        return self._intCD


class FakeContainer(object):
    def __init__(self, intCD):
        self._intCD = intCD

    def slotFor(self, t):
        return FakeSlot(self._intCD)


class FakeOutfit(object):
    def __init__(self, intCD):
        self._intCD = intCD

    def getContainer(self, idx):
        return FakeContainer(self._intCD)


FAKE_OUTFIT = FakeOutfit(123)


class FakeApp(object):
    typeDescriptor = None

    def _getActiveOutfit(self, vDesc):
        return FAKE_OUTFIT

    def _HangarVehicleAppearance__updateCamouflage(self, outfit):
        REFRESHED.append(('camo-only', outfit))

    def updateCustomization(self, outfit):
        REFRESHED.append(('full', outfit))


M._hangarAppearance = lambda: (FakeApp(), 'FAKE_VDESC')

# ---- ТЕСТ 1: полный приём картинки ------------------------------------------

W = 512
img = bytearray(W * W * 4)
for i in xrange(0, W * W * 4, 4):
    img[i] = (i / 4) % 256
    img[i + 1] = 90
    img[i + 2] = 130
    img[i + 3] = 255
png = ce_img.encodePng(img, W, W)
import base64
b64 = base64.b64encode(png)

M._stateStore['selected'] = 123
M._stateStore['activeZone'] = 'hull'

total = (len(b64) + M._CHUNK_B64 - 1) / M._CHUNK_B64
M._onImageStart('test.png', total)
for idx in xrange(total):
    M._onImageChunk(b64[idx * M._CHUNK_B64:(idx + 1) * M._CHUNK_B64])
M._onImageEnd()

# колбэки BigWorld — исполняем вручную
for fn in _callbacks:
    fn()
_callbacks[:] = []

edit = M._edits.get(123)
print('LOGS:', LOGGED[-14:])
assert edit is not None, 'edit не создан'
assert edit.get('applied') is True, 'патч дескриптора не применён'
assert FAKE_ITEM.texture.startswith('camo_editor/ce_'), FAKE_ITEM.texture
assert FAKE_ITEM.glossMetallicSettings['glossMetallicMap'] == ''
assert FAKE_ITEM.emissionSettings['emissionMap'] == ''
assert FAKE_ITEM.normalSettings['normalMap'] == ''
dds_path = os.path.join(r'C:\Games\Tanki\res_mods\1.46.0.0', edit['ddsFile'])
assert os.path.isfile(dds_path), 'DDS не записан: %s' % dds_path
print('TEST1 pipeline: OK (%d bytes dds, refreshed=%d)' % (os.path.getsize(dds_path), len(REFRESHED)))

# ---- ТЕСТ 2: getCamo-обёртка (per-zone tiling) -------------------------------

M._applyGetCamoPatch()
import vehicle_systems.camouflages as CM

camo = CM.getCamo(None, FAKE_OUTFIT, 1, None, 'hull', False)
assert camo.tiling[0] == 1.0 and camo.tiling[1] == 1.0, 'tiling не переопределён: %r' % (camo.tiling,)
assert camo.weights == (1.0, 1.0, 1.0, 1.0), camo.weights
assert camo.rotation == 0.0
camo2 = CM.getCamo(None, FAKE_OUTFIT, 1, None, 'hull', False)  # камо None → оригинал
print('TEST2 getCamo patch: OK (tiling=%r, orig_calls=%d)' % (camo.tiling, _ORIG_CALLS[0]))

# зона turret без camo (outfit None) → None
assert CM.getCamo(None, None, 1, None, 'hull', False) is None

# ---- ТЕСТ 3: параметры зоны -> обёртка ---------------------------------------

M._stateStore['selected'] = 123
M._opSetParam('scale_x', 2.5)
M._opSetParam('offset_y', 0.3)
M._opSetParam('rotation', 90)
camo = CM.getCamo(None, FAKE_OUTFIT, 1, None, 'hull', False)
assert abs(camo.tiling[0] - 2.5) < 1e-6, camo.tiling
assert abs(camo.tiling[3] - 0.3) < 1e-6, camo.tiling
assert abs(camo.rotation - 1.5707963) < 1e-4, camo.rotation
print('TEST3 zone params: OK (tiling=%r rot=%.3f)' % (camo.tiling, camo.rotation))

# ---- ТЕСТ 4: save/load round-trip --------------------------------------------

M._saveState()
save_path = M._savePath()
assert os.path.isfile(save_path)
import json
data = json.loads(open(save_path, 'rb').read())
assert '123' in data, data.keys()

# сброс и повторная загрузка
M._stateStore['selected'] = 123
M._opReset()
assert FAKE_ITEM.texture == 'vehicles/russian/Camouflage/br_award_15.dds'
assert 123 not in M._edits
assert json.loads(open(save_path, 'rb').read()).get('123') is None
M._loadSaves()  # сохранение пусто — n=0, без патча
print('TEST4 save/reset: OK')

# ---- ТЕСТ 5: getCamo без edit → оригинальные параметры ------------------------

camo = CM.getCamo(None, FAKE_OUTFIT, 1, None, 'turret', False)
assert camo.tiling == (2.0, 2.0, 0.0, 0.0) and camo.rotation == 0.7
print('TEST5 no-edit passthrough: OK')

print('ALL INTEGRATION TESTS OK (%d log lines)' % len(LOGGED))
