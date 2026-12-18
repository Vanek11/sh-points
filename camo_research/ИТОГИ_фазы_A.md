# Фаза A — механика камуфляжа в клиенте 1.46.0.0 (проверено по декомпиляту)

Декомпилят: `camo_research/decomp/` (uncompyle6, из `camo_research/scripts_unpack/` —
распакованный `res/packages/scripts.pkg`).

## Точка подмены (главная находка)

`getItemByCompactDescr(intCD)` (items/vehicles.py:3034) для камуфляжа возвращает
**общий мутируемый дескриптор**:
`items.vehicles.g_cache.customization20().itemTypes['camouflage'][compTypeID]`
— класс `CamouflageItem` (scripts/common/items/components/c11n_components.py:220),
наследует `BaseCustomizationItem` (поля `texture`, `filter`, `tags`, `season`...).

Патчим прямо его поля:
- `texture` — путь DDS (`vehicles/<nat>/Camouflage/<id>.dds`); читается `getCamo`,
  `getCamoPrereqs` и иконками UI (`camoIconTemplate(texture=...)`) — подмена
  глобальна по id камуфляжа (ангар+бой+иконки).
- `glossMetallicSettings` = dict {'glossMetallicMap', 'gloss' Vector4, 'metallic' Vector4}
  → для фото: `glossMetallicMap=''`, gloss/metallic = DEFAULT_GLOSS 0.509 / DEFAULT_METALLIC 0.23.
- `emissionSettings` / `normalSettings` — dict'ы, зануляем карты.
- `rotation` = dict {'hull': f, 'turret': f, 'gun': f} — поворот по зонам.
- `tiling` = dict {vehicleCompactDescr: (t0*scale, t1*scale, t2, t3)} (LEGACY-путь);
  `tilingSettings` = (type, (fx,fy), (ox,oy)); `scales` = (1.2,1.0,0.7) по component.patternSize.

Пути к текстурам камо в оригинале: `shared_content-part1/2/3.pkg` →
`vehicles/<нация>/Camouflage/*.dds`; формат: **DXT5, 1024×1024 (11 mips) или 512×512 (10 mips)**.

## Путь данных при рендере

`hangar_vehicle_appearance.py`:
- `__updateCamouflage(outfit)` (строка ~885): для каждой части `TankPartNames.ALL`
  = ('chassis','hull','turret','gun') вызывает
  `camouflages.getCamo(appearance, outfit, fashionIdx, vDesc, descId, damaged)` →
  `self.c11nComponent.setPartCamo(fashionIdx, camo)` — **лёгкое обновление без
  перезагрузки модели** (вызывается из `updateCustomization` когда `recreateRequired` False).
- `updateCustomization(outfit=None, cb)` (строка ~800): если outfit совпадает —
  лёгкий путь `__applyCustomization`; иначе `refresh()` = полная перезагрузка.
- `_getActiveOutfit(vDesc)` (строка ~514) — текущий outfit (надетое, вкл. стиль).
- `getCamo` → `CamoParams(mask=camouflage.texture, excludeMap, exclusionImpact, forceUv0,
  tiling=(tx,ty,ox,oy), rotation=camouflage.rotation[descId], weights, c0..c3, gloss,
  metallic, useGMTexture, glossMetallicMap, ...)` (camouflages.py:365-412).
- `camouflages.getCamo` и `camouflages.getCamoPrereqs` — МОДУЛЬНЫЕ функции,
  вызываются через `camouflages.xxx(...)` → **monkey-patch работает**.
- `processTiling/computeTiling` (camouflages.py:415-474): tiling считается из
  tilingSettings+тек.размера текстуры+aoTextureSize зоны; нам не нужен — свою
  (tx,ty,ox,oy) подставляем в обёртке getCamo напрямую.
- `__getTextureSize(texture)` = `BigWorld.PyTextureProvider(textureName)` — engine
  грузит текстуру по пути из res-оверлея (наш файл в res_mods виден как обычный ресурс).

## Доступ к танку в ангаре

- IHangarSpace → `gui/ClientHangarSpace.py`: `space.getVehicleEntity()`;
  `space.updateVehicleCustomization(outfit)` / `recreateVehicle(...)`.
- Entity — `HangarVehicle` (ClientSelectableCameraVehicle): `entity.appearance`
  (property → HangarVehicleAppearance), `entity.updateVehicleCustomization(outfit)`.
- Live-обновление камо из мода:
  `appearance.updateCustomization(appearance._getActiveOutfit(appearance.typeDescriptor))`.
- Fallback: `appearance.refresh()` (полная перезагрузка танка, как применяет
  сам клиент при смене набора кастомизации).

## Бой

`vehicle_systems/CompoundAppearance.py:555` — тот же `camouflages.updateFashions(self)`
при спавне → дескриптор-патч (п.«Точка подмены») автоматически действует в бою.
Ограничение: тот же id камуфляжа на ЧУЖИХ танках тоже заменится (глобальность по id).

## Формат CamoParams (для обёртки getCamo)

namedtuple: ('mask','excludeMap','exclusionImpact','forceUv0','tiling','rotation',
'weights','c0','c1','c2','c3','gloss','metallic','useGMTexture','glossMetallicMap',
'useEmission','forwardEmissionBrightness','deferredEmissionBrightness','emissionMap',
'emissionAnimationSpeed','emissionPatternMap','useNormalMap','normalMap',
'normalMapFactor','normalMaxLod') — `_replace(tiling=..., rotation=..., weights=...)`.

- `weights` = Vector4 из палитры (RGB-камо подкрашивает) — для фото форсим (1,1,1,1).
- `tiling` = (tx, ty, ox, oy) — наш слайдер масштаба/сдвига; (1,1,0,0) = растянуть 1:1.
- `rotation` — угол по зоне (единицы калибруем в прототипе).

## Иконки камо в UI

`c11n_items.Camouflage.icon` строит `img://camouflage,w,h,options,"texture","bg",colors,weights`
— после патча texture иконки в магазине/кастомизации тоже покажут наш DDS (движок
умеет рендерить DDS в UI через camo://-протокол) — побочный эффект, не проблема.

## Константы

- CamouflageTilingType: NONE=0, LEGACY=1, RELATIVE=2, RELATIVEWITHFACTOR=3, ABSOLUTE=4.
- DEFAULT_GLOSS=0.509, DEFAULT_METALLIC=0.23 (c11n_constants.py:34).
- ApplyArea: HULL=16, TURRET=256, GUN=4096 (+регионы _1.._3).

## Что осталось проверить в живом клиенте (прототип)

1. Динамические файлы в `res_mods/1.46.0.0/camo_editor/` видны resource-системе
   (если нет — пул предсозданных заглушек при установке).
2. Light-path `updateCustomization` реально перекрашивает танк без пересборки модели.
3. Наш DXT5-DDS принимается движком (1024×1024, 11 mips).
4. ctypes+WIC (IWICImagingFactory) работает в py2.7 клиента (декод JPEG/PNG).
5. Единицы `rotation` (радианы/градусы) и поведение weights на RGB-камо.
