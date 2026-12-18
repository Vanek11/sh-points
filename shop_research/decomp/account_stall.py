# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/account_helpers/stall.py
from typing import TYPE_CHECKING
import AccountCommands
if TYPE_CHECKING:
    from typing import Callable

class Stall(object):

    def __init__(self):
        self.__account = None
        return

    def setAccount(self, account):
        self.__account = account
        return

    def purchaseProduct(self, productCode, count=1, callback=None):
        if callback is not None:
            proxy = lambda requestID, resultID, errorStr, ext={}: callback(requestID, resultID, errorStr, ext)
        else:
            proxy = None
        self.__account._doCmdIntStr(AccountCommands.CMD_PURCHASE_STALL_PRODUCT, count, productCode, proxy)
        return


return
