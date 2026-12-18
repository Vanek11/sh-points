# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/web/web_client_api/ui/shop_sales_event.py
from helpers import dependency
from skeletons.gui.game_control import IShopSalesEventController
from web.web_client_api import Field, W2CSchema, w2c

class _OpenShopSalesEventViewSchema(W2CSchema):
    url = Field(required=False, type=basestring)
    origin = Field(required=False, type=basestring)


class OpenShopSalesEventViewWebApiMixin(object):
    __shopSales = dependency.descriptor(IShopSalesEventController)

    @w2c(_OpenShopSalesEventViewSchema, 'shop_sales_event')
    def openShopSalesEventWindow(self, cmd):
        self.__shopSales.openMainView(cmd.url, cmd.origin)
        return


return

# okay decompiling scripts/client/web/web_client_api/ui\shop_sales_event.pyc
