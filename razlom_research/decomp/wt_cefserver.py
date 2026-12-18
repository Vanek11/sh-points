# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/main/CefServer.py
# Compiled at: 2026-10-28 04:34:59
import os, BigWorld, subprocess, threading, socket, struct
from Queue import Queue
from typing import Tuple
import base64
from Event import Event
from external_strings_utils import unicode_from_utf8
from helpers import dependency
from skeletons.account_helpers.settings_core import ISettingsCore
from ..common.utils import isPortAvailable
from ..common.ExceptionHandling import withExceptionHandling
from ..common.Logger import Logger
from ..constants import CEF_EXE_PATH
logger = Logger.instance()
getPreferencesFilePath = BigWorld.wg_getPreferencesFilePath if hasattr(BigWorld, 'wg_getPreferencesFilePath') else BigWorld.getPreferencesFilePath
_preferences_path = unicode_from_utf8(getPreferencesFilePath())[1]
CACHE_PATH = os.path.normpath(os.path.join(os.path.dirname(_preferences_path), 'mods', 'wotstat.widgets', 'webcache'))
CACHE_PATH_BASE64 = base64.b64encode(CACHE_PATH.encode('utf-8')).decode('ascii')
logger = Logger.instance()

@withExceptionHandling()
def setup():
    if not os.path.isdir(CACHE_PATH):
        os.makedirs(CACHE_PATH)
    return


setup()

class Commands():
    OPEN_NEW_WIDGET = 'OPEN_NEW_WIDGET'
    RESIZE_WIDGET = 'RESIZE_WIDGET'
    RELOAD_WIDGET = 'RELOAD_WIDGET'
    CLOSE_WIDGET = 'CLOSE_WIDGET'
    SET_INTERFACE_SCALE = 'SET_INTERFACE_SCALE'
    REDRAW_WIDGET = 'REDRAW_WIDGET'
    SUSPENSE_WIDGET = 'SUSPENSE_WIDGET'
    RESUME_WIDGET = 'RESUME_WIDGET'
    CHANGE_URL = 'CHANGE_URL'
    TERMINATE = 'TERMINATE'
    WIDGET_COMMAND = 'WIDGET_COMMAND'
    READY_TO_CONNECT = 'READY_TO_CONNECT'


def prepareString(obj):
    if isinstance(obj, str):
        try:
            obj.decode('utf-8')
        except UnicodeDecodeError:
            return base64.b64encode(obj)

    return obj


class CefServer(object):

    class Flags:
        AUTO_HEIGHT = 1
        READY_TO_CLEAR_DATA = 2
        USE_SNIPER_MODE = 4
        HANGAR_ONLY = 8
        PREFERRED_TOP_LAYER = 16
        UNLIMITED_SIZE = 32

    killNow = threading.Event()
    socket = None
    queue = Queue()
    onFrame = Event()
    isReady = False
    onSetupComplete = Event()
    hasProcessError = False
    lastProcessError = None
    port = None
    onProcessError = Event()
    settingsCore = dependency.descriptor(ISettingsCore)

    def __init__(self):
        self._checkQueueLoop()
        self.receiverThread = None
        self.outputThread = None
        self.errorOutputThread = None
        self.killNow.set()
        self.process = None
        return

    @withExceptionHandling()
    def enable(self, devtools=False, port=None):
        self.killNow.clear()
        targetProt = port
        if not targetProt:
            targetProt = 33100
            while not isPortAvailable(targetProt):
                targetProt += 1

            logger.info('Use auto port: %s' % str(targetProt))
        else:
            logger.info('Use config specified port: %s' % str(targetProt))

        def start():
            try:
                self._startServer(devtools, targetProt)
            except Exception as e:
                logger.critical('Error starting CEF server: %s' % prepareString(e))
                if self.process and self.process.poll() is None:
                    self.process.terminate()
                self.killNow.set()
                self.hasProcessError = True
                self.lastProcessError = 'Error starting CEF server: %s' % str(e)
                self.onProcessError(str(e))

            return

        BigWorld.callback(1, start)
        return

    def _startServer(self, devtools, port):
        startupInfo = subprocess.STARTUPINFO()
        if not devtools:
            startupInfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupInfo.wShowWindow = subprocess.SW_HIDE
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env['PYTHONUTF8'] = '1'
        env['PYTHONLEGACYWINDOWSSTDIO'] = '1'
        self.port = port
        self.process = subprocess.Popen([
         CEF_EXE_PATH,
         '--port=' + str(port),
         '--devtools=' + str(devtools),
         '--cachePathBase64=' + CACHE_PATH_BASE64], startupinfo=startupInfo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.outputThread = threading.Thread(target=self._readOutputLoop)
        self.outputThread.start()
        self.errorOutputThread = threading.Thread(target=self._readErrorOutputLoop)
        self.errorOutputThread.start()
        logger.info('CEF server started')
        return

    def connect(self):
        logger.info('Waiting for a connection on port: %s...' % str(self.port))
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.connect(('localhost', self.port))
        logger.info('Connected')
        self.receiverThread = threading.Thread(target=self._socketReceiverLoop, args=(self.socket, self.queue))
        self.receiverThread.start()
        self.settingsCore.interfaceScale.onScaleChanged += self._setInterfaceScale
        self.isReady = True
        self._setInterfaceScale()
        self.onSetupComplete()
        return

    @withExceptionHandling()
    def dispose(self):
        if self.killNow.is_set():
            return
        else:
            logger.info('CEF server stopping')
            self.isReady = False
            try:
                self._wrightInput(Commands.TERMINATE)
            except Exception as e:
                pass

            self.killNow.set()
            if self.outputThread:
                self.outputThread.join()
            if self.receiverThread:
                self.receiverThread.join()
            if self.errorOutputThread:
                self.errorOutputThread.join()
            if self.process.poll() is None:
                try:
                    self.process.wait(1)
                except Exception as e:
                    self.process.terminate()

            logger.info('CEF server stopped')
            return

    def createNewWidget(self, wid, url, width, height):
        self._sendCommand(Commands.OPEN_NEW_WIDGET, wid, url, width, height)
        return

    def changeWidgetUrl(self, wid, url):
        logger.debug('Change widget URL: %s to %s' % (wid, url))
        self._sendCommand(Commands.CHANGE_URL, wid, url)
        return

    def resizeWidget(self, wid, width, height):
        logger.debug('Resize widget: %s to %sx%s' % (wid, width, height))
        self._sendCommand(Commands.RESIZE_WIDGET, wid, width, height)
        return

    def reloadWidget(self, wid):
        logger.debug('Reload widget: %s' % wid)
        self._sendCommand(Commands.RELOAD_WIDGET, wid)
        return

    def closeWidget(self, wid):
        logger.debug('Close widget: %s' % wid)
        self._sendCommand(Commands.CLOSE_WIDGET, wid)
        return

    def redrawWidget(self, wid):
        logger.debug('Redraw widget: %s' % wid)
        self._sendCommand(Commands.REDRAW_WIDGET, wid)
        return

    def suspenseWidget(self, wid):
        logger.debug('Suspense widget: %s' % wid)
        self._sendCommand(Commands.SUSPENSE_WIDGET, wid)
        return

    def resumeWidget(self, wid):
        logger.debug('Resume widget: %s' % wid)
        self._sendCommand(Commands.RESUME_WIDGET, wid)
        return

    def sendWidgetCommand(self, wid, command):
        logger.debug('Send widget command: %s' % command)
        self._sendCommand(Commands.WIDGET_COMMAND, wid, command)
        return

    def _setInterfaceScale(self, scale=None):
        if scale is None:
            scale = self.settingsCore.interfaceScale.get()
        logger.info('Set interface scale: %s' % scale)
        self._sendCommand(Commands.SET_INTERFACE_SCALE, scale)
        return

    def _readErrorOutputLoop(self):
        while not self.killNow.is_set():
            if not self.process:
                continue
            output = self.process.stderr.readline()
            if output == '' and self.process.poll() is not None:
                continue
            if not output:
                continue
            line = output.decode('utf-8', errors='replace').strip()
            if not line:
                continue
            if line.startswith('DevTools listening on'):
                logger.info(line)
                continue
            logger.error(line)

        logger.info('Error output loop stopped')
        return

    def _readOutputLoop(self):
        while not self.killNow.is_set():
            if not self.process:
                continue
            output = self.process.stdout.readline()
            if output == '' and self.process.poll() is not None:
                continue
            if not output:
                continue
            line = output.decode('utf-8', errors='replace').strip()
            if not line:
                continue
            if 'Third-party cookie will be blocked.' in line:
                continue
            if line.startswith('command:'):
                command = line[8:]
                if command == Commands.READY_TO_CONNECT and not self.isReady:
                    self.connect()
                else:
                    logger.warning('Received unexpected command: %s' % command)
                continue
            if line.startswith('[LOG]'):
                line = line[5:]
                if line.endswith('\n'):
                    line = line[:-1]
                template = '[SERVER] %s'
                if line.startswith('[DEBUG]'):
                    logger.debug(template % line[7:])
                elif line.startswith('[INFO]'):
                    logger.info(template % line[6:])
                if line.startswith('[WARN]'):
                    logger.warn(template % line[6:])
                elif line.startswith('[ERROR]'):
                    logger.error(template % line[7:])
                else:
                    logger.error('Unknown level: %s' % line)
            elif line.startswith('[CONSOLE]'):
                logger.info(line)
            else:
                logger.error('Unknown format: %s' % line)

        logger.info('Output loop stopped')
        return

    def _wrightInput(self, inputData):
        try:
            logger.debug('Send input data: %s' % str(inputData))
            self.process.stdin.write(str(inputData) + '\n')
            self.process.stdin.flush()
        except Exception as e:
            error = 'Error writing input: %s' % str(e)
            logger.error(error)
            if not self.killNow.is_set():
                self.isReady = False
                self.killNow.set()
                self.hasProcessError = True
                self.lastProcessError = error
                self.onProcessError(str(e))

        return

    @withExceptionHandling()
    def _sendCommand(self, command, *args):
        if self.killNow.is_set():
            return
        cmd = command + ' ' + (' ').join([str(arg) for arg in args])
        self._wrightInput(str(cmd))
        return

    def _readFrame(self, sock):
        wid_bytes = sock.recv(4)
        if not wid_bytes:
            return None
        else:
            flags_bytes = sock.recv(4)
            if not flags_bytes:
                return None
            insets_bytes = sock.recv(16)
            if not insets_bytes:
                return None
            width_bytes = sock.recv(4)
            if not width_bytes:
                return None
            height_bytes = sock.recv(4)
            if not height_bytes:
                return None
            length_bytes = sock.recv(4)
            if not length_bytes:
                return None
            wid = struct.unpack('!I', wid_bytes)[0]
            flags = struct.unpack('!I', flags_bytes)[0]
            insets = struct.unpack('!4f', insets_bytes)
            width = struct.unpack('!I', width_bytes)[0]
            height = struct.unpack('!I', height_bytes)[0]
            length = struct.unpack('!I', length_bytes)[0]
            READ_SIZE = 4096
            read = 0
            data = ''
            while read < length:
                temp = sock.recv(min(READ_SIZE, length - read))
                if not temp:
                    return None
                read += len(temp)
                data += temp

            if not data:
                return None
            return (
             wid, flags, insets, width, height, length, data)

    def _socketReceiverLoop(self, sock, queue):
        while not self.killNow.is_set():
            try:
                frame = self._readFrame(sock)
                if frame is None:
                    logger.info('Disconnected from server.')
                    break
                queue.put(frame)
            except Exception as e:
                if not self.killNow.is_set():
                    error = 'Error reading frame: %s' % str(e)
                    logger.error(error)
                    self.lastProcessError = error
                break

        return

    def _checkQueueLoop(self):
        BigWorld.callback(1 / 120, self._checkQueueLoop)
        newFrames = {}
        while not self.queue.empty():
            wid, flags, insets, width, height, length, data = self.queue.get()
            newFrames[wid] = (flags, insets, width, height, length, data)

        for wid, frame in newFrames.items():
            flags, insets, width, height, length, data = frame
            if data:
                self.onFrame(wid, flags, insets, width, height, length, data)

        return


server = CefServer()
return
