# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/web/client_web_api/stronghold/__init__.py
from gui.ClientUpdateManager import g_clientUpdateManager
from gui.impl.lobby.stronghold.stronghold_helpers import getClanSeasonProgressLevel, CLAN_SEASON_PROGRESS_PREFIX
from gui.shared import g_eventBus, events, EVENT_BUS_SCOPE
from web.client_web_api.api import C2WHandler, c2w

class StrongholdEventHandler(C2WHandler):

    def init(self):
        super(StrongholdEventHandler, self).init()
        g_clientUpdateManager.addCallback('tokens', self.__onTokensUpdate)
        g_eventBus.addListener(events.StrongholdEvent.STRONGHOLD_REWARD_SELECTED, self.__sendRewardSelected, EVENT_BUS_SCOPE.STRONGHOLD)
        return

    def fini(self):
        g_eventBus.removeListener(events.StrongholdEvent.STRONGHOLD_REWARD_SELECTED, self.__sendRewardSelected, EVENT_BUS_SCOPE.STRONGHOLD)
        g_clientUpdateManager.removeObjectCallbacks(self, True)
        super(StrongholdEventHandler, self).fini()
        return

    def __onTokensUpdate(self, diff):
        if CLAN_SEASON_PROGRESS_PREFIX in diff:
            self.__sendToken({CLAN_SEASON_PROGRESS_PREFIX: (getClanSeasonProgressLevel())})
        return

    @c2w(name='stronghold_token_update')
    def __sendToken(self, tokenInfo):
        return tokenInfo

    @c2w(name='stronghold_reward_selected')
    def __sendRewardSelected(self, *args, **kwargs):
        return 'StrongholdRewardSelected'


return
