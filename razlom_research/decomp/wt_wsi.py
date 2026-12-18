# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/main/WebSocketInterface.py
# Compiled at: 2026-10-28 04:34:59
import time, BigWorld
from threading import Thread
from ..common.simple_websocket_server import WebSocket, WebSocketServer
from ..common.ExceptionHandling import withExceptionHandling
from ..common.Logger import Logger
from .EventsManager import manager
enabled = True
logger = Logger.instance()
lastAddTime = 0

class WSClient(WebSocket):

    @withExceptionHandling()
    def handle(self):
        global lastAddTime
        logger.debug('Received message: %s' % str(self.data))
        if self.data == 'ping':
            self.send_message_text('pong')
        if self.data.startswith('ADD_WIDGET'):
            if BigWorld.time() - lastAddTime < 1:
                return
            lastAddTime = BigWorld.time()
            parts = self.data.split(' ')
            if len(parts) != 2:
                return
            url = parts[1]
            manager.createWidgetEvent(url, 170, -1)
        return

    @withExceptionHandling()
    def connected(self):
        logger.info('Connected %s' % str(self.address))
        return


class WebSocketInterface(object):

    def __init__(self):
        self.server = None
        self.serverThread = None
        return

    def setup(self):
        self.server = WebSocketServer('', 38201, WSClient)
        self.serverThread = Thread(target=self._requestLoop, args=(self.server,))
        self.serverThread.start()
        logger.info('WebSocketInterface started')
        return

    def _requestLoop(self, server):
        global enabled
        while enabled:
            try:
                server.handle_request()
            except Exception as e:
                logger.error('Error in requestLoop: %s' % e)
                time.sleep(0.1)

        return

    def dispose(self):
        global enabled
        enabled = False
        logger.info('WebSocketInterface stopping')
        if self.server is not None:
            self.server.close()
            self.server = None
        if self.serverThread is not None:
            self.serverThread.join()
        logger.info('WebSocketInterface stopped')
        return


return
