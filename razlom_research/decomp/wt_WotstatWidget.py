# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/WotstatWidget.py
# Compiled at: 2026-10-28 04:34:59
import BigWorld
from gui import SystemMessages
from helpers import dependency
from skeletons.connection_mgr import IConnectionManager
from skeletons.gui.shared.utils import IHangarSpace
from .CefArchive import cefArchive
from .common.ServerLoggerBackend import ServerLoggerBackend
from .common.Logger import Logger, SimpleLoggerBackend
from .common.Config import Config
from .main.MainView import setup as mainViewSetup
from .main.SettingsWindow import setup as settingsWindowSetup, show as showSettingsWindow
from .main.ChangeUrlWindow import setup as changeUrlWindowSetup
from .main.CefServer import server
from .main.WebSocketInterface import WebSocketInterface
from .common.Notifier import Notifier
from .main.WhatsNewNotifier import WhatsNewNotifier
from .common.i18n import t
from .common.CrossGameUtils import gamePublisher, PUBLISHER
from .common.ModUpdater import ModUpdater, UpdateStatus
from .dataProvider import setup as setupDataProvider
from .constants import CEF_PATH, CONFIG_PATH, WOTSTAT_WIDGETS_EVENT_OPEN_SETTINGS, GITHUB_URL
DEBUG_MODE = False
CEF_SERVER_CHECKSUM = '6e2404dc8113bd77cd7b7302b025514676f16e9d6c3469cb9a2e078cafb36413'
logger = Logger.instance()
notifier = Notifier.instance()

class WotstatWidget(object):

    def __init__(self):
        self.afterConnected = False
        logger.info('Starting WotStatWidget')
        self.config = Config(CONFIG_PATH)
        version = self.config.get('version')
        logger.info('Config loaded. Version: %s' % version)
        logger.setup([
         SimpleLoggerBackend(prefix='[MOD_WOTSTAT_WIDGET]', minLevel='INFO' if not DEBUG_MODE else 'DEBUG'),
         ServerLoggerBackend(url=self.config.get('lokiURL'), prefix='[MOD_WOTSTAT_WIDGET]', source='mod_widget', modVersion=version, minLevel='INFO')])
        cefArchive.onReady += self.onCefArchiveReady
        cefArchive.setup(CEF_SERVER_CHECKSUM)
        mainViewSetup()
        settingsWindowSetup()
        changeUrlWindowSetup()
        self.setupModListApi()
        self.checkAndUpdate(version)
        whatsNewNotifier = WhatsNewNotifier.instance()
        whatsNewNotifier.showModNews(version)
        whatsNewNotifier.showServerNews()
        self.wsInterface = WebSocketInterface()
        self.wsInterface.setup()
        hangarSpace = dependency.instance(IHangarSpace)
        connectionMgr = dependency.instance(IConnectionManager)
        connectionMgr.onConnected += self.onConnected
        hangarSpace.onSpaceCreate += self.onHangarLoaded
        logger.info('WotStatWidget started')
        setupDataProvider(logger)
        return

    def onCefArchiveReady(self):
        cefArchive.onReady -= self.onCefArchiveReady
        port = None
        try:
            port = int(self.config.get('cefServerPort'))
        except:
            pass

        server.enable(self.config.get('devtools'), port)
        return

    def fini(self):
        logger.info('Stopping WotStatWidget')
        server.dispose()
        cefArchive.dispose()
        self.wsInterface.dispose()
        logger.info('WotStatWidget stopped')
        return

    def onConnected(self, *a, **k):
        self.afterConnected = True
        return

    def onHangarLoaded(self, *a, **k):
        if not self.afterConnected:
            return
        self.afterConnected = False
        if self.hasModListApi():
            return
        notifier.showNotification(t('notification.addWidget') % WOTSTAT_WIDGETS_EVENT_OPEN_SETTINGS, SystemMessages.SM_TYPE.InformationHeader, messageData={'header': (t('notification.addWidget.header'))})
        return

    def hasModListApi(self):
        try:
            from gui.modsListApi import g_modsListApi
            return True
        except:
            return False

        return

    def setupModListApi(self):
        try:
            from gui.modsListApi import g_modsListApi

            def callback():
                showSettingsWindow()
                return

            g_modsListApi.addModification(id='wotstat_widgets', name=t('modslist.title'), description=t('modslist.description'), icon='scripts/client/gui/mods/wotstat_widgets/maps/modsListApi.png', enabled=True, login=False, lobby=True, callback=callback)
            return True
        except:
            return False

        return

    def checkAndUpdate(self, currentVersion):
        updater = ModUpdater(modName='wotstat.widgets', currentVersion=currentVersion, ghUrl=GITHUB_URL)

        def onRuServerComplete(status):
            logger.info('Ru server update status: %s' % status)
            if status in (UpdateStatus.BAD_INFO, UpdateStatus.NOT_OK_RESPONSE):
                updater.updateToGitHubReleases((lambda status: logger.info('Update status: %s' % status)))
            return

        def onMainServerComplete(status):
            logger.info('Main server update status: %s' % status)
            if status in (UpdateStatus.BAD_INFO, UpdateStatus.NOT_OK_RESPONSE):
                updater.updateToLatestVersion('https://ru.install.wotstat.info/api/mod/wotstat.widgets/latest', onRuServerComplete)
            return

        def onMtstatServerComplete(status):
            logger.info('Mtstat server update status: %s' % status)
            if status in (UpdateStatus.BAD_INFO, UpdateStatus.NOT_OK_RESPONSE):
                updater.updateToLatestVersion('https://install.wotstat.info/api/mod/wotstat.widgets/latest', onMainServerComplete)
            return

        if gamePublisher() == PUBLISHER.LESTA:
            updater.updateToLatestVersion('https://install.mtstat.info/api/mod/wotstat.widgets/latest', onMtstatServerComplete)
        else:
            updater.updateToLatestVersion('https://install.wotstat.info/api/mod/wotstat.widgets/latest', onMainServerComplete)
        return


return
