# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/views/popoverView.py
# Compiled at: 2025-01-03 16:39:40
from gui.Scaleform.framework.entities.abstract.AbstractPopOverView import AbstractPopOverView
from ..data import g_dataProvider
from ..events import g_eventsManager

class ModsListPopoverViewMeta(AbstractPopOverView):

    def getModsList(self):
        self._printOverrideError('getModsList')
        return

    def invokeMod(self, modificationID):
        self._printOverrideError('invokeMod')
        return

    def as_setModsDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setModsData(data)
        return

    def as_setStaticDataS(self, data):
        if self._isDAAPIInited():
            return self.flashObject.as_setStaticData(data)
        return


class ModsListPopoverView(ModsListPopoverViewMeta):

    def _populate(self):
        super(ModsListPopoverView, self)._populate()
        g_eventsManager.onListUpdated += self.__collectModsData
        self.as_setStaticDataS(g_dataProvider.staticData)
        return

    def _dispose(self):
        g_eventsManager.onListUpdated -= self.__collectModsData
        super(ModsListPopoverView, self)._dispose()
        return

    def __collectModsData(self):
        self.as_setModsDataS(g_dataProvider.modsData)
        return

    def getModsList(self):
        self.__collectModsData()
        return

    def invokeModification(self, modificationID):
        g_eventsManager.invokeModification(modificationID)
        return


return
