# -*- coding: utf-8 -*-
# patch_0232.py - ревизия sprint-части: пакет фиксов Б1-Б10.
#
# Б1: legacy-снапшоты прошлых спринтов (до 0.20.1) несли журнальные (UTC) времена
#     - в «Боях» показывались на 3ч раньше. Миграция в _applyCache по маркеру
#     tframe: raw_battles/battles +_TIME_SHIFT один раз; _makeSnapshot пишет
#     tframe='msk'.
# Б2: _gmParseJournal - строгая детекция боёв (looksBattle: время + commander/
#     enemy_clan/arena/result/is_winner) - fallback больше не схватит списки
#     резервов/истории ресурсов.
# Б3: сдвиг +10800 для времён journal_full обоснован в комментарии (журнал =
#     истинный UTC по склейке combat-journal ~ +10755с).
# Б4: удалены диагностические onSelectLineup("__diag_...") из startThumbDrag и
#     setGmTab - python.log больше не забивается 'stale name' при каждом драге.
# Б5: _LOADING_SPRINTS - защита от повторной загрузки прошлого спринта
#     (_loadSprint skip, discard в _onSprintLoaded и при отсутствии jwt).
# Б6: raw_battles ограничен 2000 записями (_aggregate и _regroup) - sane-лимит
#     на payload; rivals/дневные разрезы по реальным объёмам не страдают.
# Б7: SWF сообщает режим панели через новый DAAPI onUiState(mode, tab)
#     (setMode/setGmTab -> reportUiState); _gmLightPoll работает только в
#     режиме ГК - не тратит запросы в спринтах.
# Б8: дампы gm_probe: body декодируется в utf-8 текст (было "b'...'").
# Б9: ничьи считаются в draws: journalOnly (не victory и не defeat) и _regroup
#     (не win и не loss) - поле больше не мёртвое.
# Б10: ЭЛО соперников теперь догружается и для прошлых спринтов:
#     _loadEloBackground(loader, store=, push=) - store/push вместо жёсткого
#     _DATA/_pushAll; _onSprintLoaded запускает его с store=_SPRINT_DATA[n].
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()
checks = [
    ("def loadGmProbes(self, done, light=False):", 'signature'),
    ("_LOADING_SPRINTS = set()", 'loading set'),
    ("def onUiState(self, mode, tab):", 'ui state handler'),
    ("def _loadEloBackground(loader, store=None, push=None):", 'elo store'),
    ("_LOADING_SPRINTS.discard(number)", 'discard'),
    ("keysSet.add(_primeKey(jf + _TIME_SHIFT))", 'journal keys'),
    ("payload.get('tframe') == 'msk'", 'tframe'),
    ("for r in battleRows[:2000]", 'raw cap'),
]
for needle, tag in checks:
    assert needle in src, tag
io.open(p, 'w', encoding='utf-8').write(src)
print('patch_0232: python asserts passed (record of applied edits)')
