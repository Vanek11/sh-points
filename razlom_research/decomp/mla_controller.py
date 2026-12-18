# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/controller.py
# Compiled at: 2025-01-03 16:39:53
from .events import g_eventsManager
from .utils import getLogger
__all__ = ('g_controller', )
logger = getLogger(__name__)

class ApiLogicController(object):

    @property
    def modifications(self):
        return self.__modifications

    @property
    def isInLobby(self):
        return self.__isInLobby

    @isInLobby.setter
    def isInLobby(self, isInLobby):
        self.__isInLobby = isInLobby
        return

    @property
    def isModsExist(self):
        return len(self.__modifications)

    def __init__(self):
        self.__modifications = dict()
        self.__isInLobby = False
        return

    def addModification(self, id, name=None, description=None, icon=None, enabled=None, login=None, lobby=None, callback=None):
        if id in self.__modifications.keys():
            return self.updateModification(id, name, description, icon, enabled, login, lobby, callback)
        else:
            if name is None or description is None or enabled is None or login is None or lobby is None or callback is None:
                return logger.error('method @addModification required mandatory parameters [name, description, ' + 'enabled, login, lobby, callback]')
            from .data import ModificationItem
            modification = self.__modifications[id] = ModificationItem()
            modification.setData(id, name, description, icon, enabled, login, lobby, callback)
            return

    def updateModification(self, id, name=None, description=None, icon=None, enabled=None, login=None, lobby=None, callback=None):
        if id not in self.__modifications.keys():
            return logger.error('method @updateModification required ModificationItem instance, use ' + '@addModification instead updateModification')
        modification = self.__modifications[id]
        modification.setData(id, name, description, icon, enabled, login, lobby, callback)
        return

    def removeModification(self, id):
        if id not in self.__modifications.keys():
            return logger.error('method @removeModification required ModificationItem instance')
        del self.__modifications[id]
        g_eventsManager.onListUpdated()
        return

    def alertModification(self, id):
        if id not in self.__modifications.keys():
            return logger.error('method @alertModification required ModificationItem instance, check ' + 'the id argument')
        modification = self.__modifications[id]
        modification.setAlerting(True)
        return

    def clearModificationAlert(self, id):
        if id not in self.__modifications.keys():
            return logger.error('method @clearModificationAlert required ModificationItem instance, ' + 'check the id argument')
        modification = self.__modifications[id]
        modification.setAlerting(False)
        return


g_controller = ApiLogicController()
return
