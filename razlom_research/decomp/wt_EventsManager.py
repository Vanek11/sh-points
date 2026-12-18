# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: ./build/res/scripts/client/gui/mods/wotstat_widgets/main/EventsManager.py
# Compiled at: 2026-10-28 04:34:59
import Event

class EventsManager:

    def __init__(self):
        self.createWidgetEvent = Event.Event()
        self.changeUrlEvent = Event.Event()
        return

    def createWidget(self, url, width, height=-1):
        self.createWidgetEvent(url, width, height)
        return

    def changeUrl(self, wid, url):
        self.changeUrlEvent(wid, url)
        return


manager = EventsManager()
return
