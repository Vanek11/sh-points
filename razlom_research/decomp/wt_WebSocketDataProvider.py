# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/dataProvider/WebSocketDataProvider.py
# Compiled at: 2026-10-28 04:34:59
import BigWorld
from threading import Thread, Lock
from Event import Event
from .simple_websocket_server import WebSocket, WebSocketServer
from .ILogger import ILogger
from .ExceptionHandling import withExceptionHandling
from typing import List
logger = None
clients = []
enabled = True
instance = None

class WSClient(WebSocket):

    @withExceptionHandling(logger)
    def handle(self):
        global logger
        logger.debug('Received message: %s' % str(self.data))
        self.send_message(self.data)
        return

    @withExceptionHandling(logger)
    def connected(self):
        global instance
        logger.info('Connected %s' % str(self.address))
        clients.append(self)
        instance.onClientConnected(self)
        return

    @withExceptionHandling(logger)
    def handle_close(self):
        logger.info('Disconnected %s' % str(self.address))
        clients.remove(self)
        return


class WebSocketDataProvider(object):

    def __init__(self, loggerInstance):
        global instance
        global logger
        logger = loggerInstance
        instance = self
        self.onClientConnected = Event()
        self.server = None
        self.serverThread = None
        return

    def setup(self):
        self.server = WebSocketServer('', 38200, WSClient)
        self.serverThread = Thread(target=self._requestLoop, args=(self.server,))
        self.serverThread.daemon = True
        self.serverThread.start()
        logger.info('WebSocket started')
        return

    def _requestLoop(self, server):
        global enabled
        while enabled or len(server.connections.items()) != 0:
            try:
                server.handle_request()
            except Exception as e:
                logger.error('Error in requestLoop: %s' % e)

        return

    def sendMessage(self, message):
        logger.debug('Sending message to %s clients: %s' % (len(clients), message))
        for client in clients:
            client.send_message_text(message)

        return

    def dispose(self):
        global enabled
        enabled = False
        if self.server is not None:
            self.server.close()
            self.server = None
        if self.serverThread is not None:
            self.serverThread.join()
        logger.info('WebSocketDataProvider stopped')
        return


return
