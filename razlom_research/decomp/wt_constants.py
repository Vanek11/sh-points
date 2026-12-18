# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/constants.py
# Compiled at: 2026-10-28 04:34:59
import os
from .common.CrossGameUtils import gamePublisher, PUBLISHER
CEF_PATH = os.path.join('mods', 'wotstat.widgets.cef')
CEF_EXE_NAME = 'wotstat.widgets.cef.exe'
CEF_EXE_PATH = os.path.join(CEF_PATH, CEF_EXE_NAME)
CONFIG_PATH = './mods/configs/wotstat.widgets/config.cfg'
ACTIVE_WIDGETS_PATH = './mods/configs/wotstat.widgets/activeWidgets.json'
WOTSTAT_WIDGETS_EVENT_OPEN_SETTINGS = 'WOTSTAT_WIDGETS_EVENT_OPEN_SETTINGS'
GITHUB_URL = 'https://api.github.com/repos/WOT-STAT/wotstat-widgets/releases/latest'
WIDGETS_COLLECTION_URL_RU = 'https://widgets.mtstat.info'
WIDGETS_COLLECTION_URL = WIDGETS_COLLECTION_URL_RU if gamePublisher() == PUBLISHER.LESTA else 'https://widgets.wotstat.info'
return
