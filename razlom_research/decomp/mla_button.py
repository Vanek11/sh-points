# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/views/buttonView.py
# Compiled at: 2025-01-03 16:39:43
from gui.Scaleform.framework.entities.View import View
from ..controller import g_controller
from ..data import g_dataProvider
from ..events import g_eventsManager

class ModsListButtonViewMeta(View):

    def onButtonClick(self, isInLobby):
        self._printOverrideError('onButtonClick')
        return

    def as_buttonBlinkingS(self):
        if self._isDAAPIInited():
            return self.flashObject.as_buttonBlinking()
        return

    def as_setStaticDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setStaticData(data)
        return


class ModsListButtonView(ModsListButtonViewMeta):

    def _populate(self):
        super(ModsListButtonView, self)._populate()
        g_eventsManager.onButtonBlinking += self.__onButtonBlinking
        self.as_setStaticDataS(g_dataProvider.staticData)
        return

    def _dispose(self):
        g_eventsManager.onButtonBlinking -= self.__onButtonBlinking
        super(ModsListButtonView, self)._dispose()
        return

    def onButtonClick(self, isInLobby):
        g_controller.isInLobby = isInLobby
        g_eventsManager.showPopover()
        return

    def __onButtonBlinking(self):
        self.as_buttonBlinkingS()
        return

    def onFocusIn(self, alias):
        if self._isDAAPIInited():
            return False
        return


return
