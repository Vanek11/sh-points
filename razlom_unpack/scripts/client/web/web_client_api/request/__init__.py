# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/web/web_client_api/request/__init__.py
from web.web_client_api import w2capi
from web.web_client_api.request.access_token import AccessTokenWebApiMixin
from web.web_client_api.request.graphics_settings import GraphicsSettingsWebApiMixin
from web.web_client_api.request.settings import SettingsWebApiMixin
from web.web_client_api.request.spa_id import SpaIdWebApiMixin
from web.web_client_api.request.wgni_token import WgniTokenWebApiMixin

@w2capi('request', 'request_id')
class RequestWebApi(AccessTokenWebApiMixin, GraphicsSettingsWebApiMixin, SettingsWebApiMixin, SpaIdWebApiMixin, WgniTokenWebApiMixin):
    pass


return

# okay decompiling scripts/client/web/web_client_api/request\__init__.pyc
