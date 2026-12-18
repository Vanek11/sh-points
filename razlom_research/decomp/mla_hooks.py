# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/hooks.py
# Compiled at: 2025-01-03 16:39:49
from gui.shared.personality import ServicesLocator
from gui.app_loader.settings import APP_NAME_SPACE
from gui.Scaleform.framework.managers.containers import POP_UP_CRITERIA
from gui.Scaleform.framework.managers.loaders import SFViewLoadParams
from gui.shared import events, EVENT_BUS_SCOPE, g_eventBus
from frameworks.wulf import WindowLayer
from ._constants import MODS_LIST_API_BUTTON_ALIAS, MODS_LIST_API_POPOVER_ALIAS
from .controller import g_controller
from .events import g_eventsManager
from .utils import getParentWindow
__all__ = ()

def showPopover():
    """fire load popover view on button click"""
    app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
    if not app:
        return
    app.loadView(SFViewLoadParams(MODS_LIST_API_POPOVER_ALIAS, parent=getParentWindow()))
    return


g_eventsManager.showPopover += showPopover

def showButton():
    """fire load button view on application initialized"""
    app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
    if not app:
        return
    app.loadView(SFViewLoadParams(MODS_LIST_API_BUTTON_ALIAS, parent=getParentWindow()))
    return


def onAppInitialized(event):
    if event.ns != APP_NAME_SPACE.SF_LOBBY:
        return
    showButton()
    return


g_eventBus.addListener(events.AppLifeCycleEvent.INITIALIZED, onAppInitialized, scope=EVENT_BUS_SCOPE.GLOBAL)

def onListUpdated():
    app = ServicesLocator.appLoader.getApp(APP_NAME_SPACE.SF_LOBBY)
    if not app:
        return
    if not app.containerManager:
        return
    container = app.containerManager.getContainer(WindowLayer.WINDOW)
    if not container:
        return
    view = container.getView(criteria={(POP_UP_CRITERIA.VIEW_ALIAS): MODS_LIST_API_BUTTON_ALIAS})
    if g_controller.isModsExist and not view:
        return showButton()
    return


g_eventsManager.onListUpdated += onListUpdated
return
