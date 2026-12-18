# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/views/__init__.py
# Compiled at: 2025-01-03 16:39:42
from gui.Scaleform.framework import g_entitiesFactories, ViewSettings, GroupedViewSettings, ScopeTemplates
from frameworks.wulf import WindowLayer
from .._constants import MODS_LIST_API_BUTTON_ALIAS, MODS_LIST_API_POPOVER_ALIAS
from ..views.buttonView import ModsListButtonView
from ..views.popoverView import ModsListPopoverView

def getViewSettings():
    buttonSettings = ViewSettings(MODS_LIST_API_BUTTON_ALIAS, ModsListButtonView, 'modsListButton.swf', WindowLayer.WINDOW, None, ScopeTemplates.GLOBAL_SCOPE)
    popoverSettings = GroupedViewSettings(MODS_LIST_API_POPOVER_ALIAS, ModsListPopoverView, 'modsListPopover.swf', WindowLayer.WINDOW, MODS_LIST_API_POPOVER_ALIAS, MODS_LIST_API_POPOVER_ALIAS, ScopeTemplates.DEFAULT_SCOPE)
    return (buttonSettings, popoverSettings)


for item in getViewSettings():
    g_entitiesFactories.addSettings(item)

return
