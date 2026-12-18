# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: python/gui/modsListApi/__init__.py
# Compiled at: 2025-02-21 23:57:09
__version__ = '1.6.01'
from .controller import g_controller
from .hooks import *
from .views import *
__all__ = ('g_modsListApi', )

class ModsListApiRepresentation(object):

    @staticmethod
    def addModification(*args, **kwargs):
        g_controller.addModification(*args, **kwargs)
        return

    @staticmethod
    def updateModification(*args, **kwargs):
        g_controller.updateModification(*args, **kwargs)
        return

    @staticmethod
    def removeModification(*args, **kwargs):
        g_controller.removeModification(*args, **kwargs)
        return

    @staticmethod
    def alertModification(*args, **kwargs):
        g_controller.alertModification(*args, **kwargs)
        return

    @staticmethod
    def clearModificationAlert(*args, **kwargs):
        g_controller.clearModificationAlert(*args, **kwargs)
        return


g_modsListApi = ModsListApiRepresentation()
return
