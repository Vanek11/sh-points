# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/web/web_external_cache.py


class IWebExternalCache(object):

    class IStorage(object):

        def get(self, url):
            raise NotImplementedError
            return


return
