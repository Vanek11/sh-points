# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/dataProvider/DataProviderSDK.py
# Compiled at: 2026-10-28 04:34:59
import json
from typing import List
from .WebSocketDataProvider import WebSocketDataProvider, WSClient
from .ILogger import ILogger

def canSerializeValue(value):
    try:
        str = json.dumps(value)
        return True
    except Exception as e:
        return e

    return


class State(object):

    def __init__(self, path, wsDataProvider, initialValue=None):
        self.__path = path
        self.__wsDataProvider = wsDataProvider
        self.__value = initialValue
        self.__oldSerializedValue = None
        return

    def getValue(self):
        return self.__value

    def setValue(self, value):
        if self.__value == value:
            return
        e = canSerializeValue(value)
        if e != True:
            raise Exception('Failed to serialize value: %s' % e)
        self.__value = value
        path, value = self.getPathValue()
        serializedValue = json.dumps({'type': 'state', 'path': path, 'value': value})
        if serializedValue == self.__oldSerializedValue:
            return
        self.__oldSerializedValue = serializedValue
        self.__wsDataProvider.sendMessage(serializedValue)
        return

    def getPathValue(self):
        return (('.').join(self.__path), self.__value)


class Trigger(object):

    def __init__(self, path, wsDataProvider):
        self.__path = path
        self.__wsDataProvider = wsDataProvider
        return

    def trigger(self, value=None):
        e = canSerializeValue(value)
        if e != True:
            raise Exception('Failed to serialize value: %s' % e)
        self.__wsDataProvider.sendMessage(json.dumps({'type': 'trigger', 'path': (('.').join(self.__path)), 'value': value}))
        return


class DPExtension(object):

    def __init__(self, name, sdk):
        self.__sdk = sdk
        self.__name = name
        return

    def createState(self, path, initialValue=None):
        return self.__sdk.createState(['extensions', self.__name] + path, initialValue)

    def createTrigger(self, path):
        return self.__sdk.createTrigger(['extensions', self.__name] + path)


class DataProviderSDK(object):

    def __init__(self, wsDataProvider, logger):
        self.wsDataProvider = wsDataProvider
        self.logger = logger
        self.states = []
        self.extensionsState = self.createState('registeredExtensions', [])
        wsDataProvider.onClientConnected += self.__onClientConnected
        return

    def createState(self, path, initialValue=None):
        if isinstance(path, str):
            path = [
             path]
        state = State(path, self.wsDataProvider, initialValue)
        self.states.append(state)
        self.logger.debug('State created: %s' % str(path))
        return state

    def createTrigger(self, path):
        if isinstance(path, str):
            path = [
             path]
        trigger = Trigger(path, self.wsDataProvider)
        self.logger.debug('Trigger created: %s' % str(path))
        return trigger

    def registerExtension(self, extension):
        if extension in self.extensionsState.getValue():
            raise Exception('Extension already registered: %s' % extension)
        self.extensionsState.setValue(self.extensionsState.getValue() + [extension])
        return DPExtension(extension, self)

    def setup(self):
        self.wsDataProvider.setup()
        return

    def dispose(self):
        self.wsDataProvider.dispose()
        self.logger.info('DataProviderSDK disposed')
        return

    def __onClientConnected(self, client):
        client.send_message_text(json.dumps({'type': 'init', 
           'states': [{'path': (t[0]), 'value': (t[1])} for t in [state.getPathValue() for state in self.states]]}))
        self.logger.info('Sent all states to new client')
        return


return
