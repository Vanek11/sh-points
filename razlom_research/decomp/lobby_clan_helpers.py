# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/gui/Scaleform/daapi/view/lobby/clans/clan_helpers.py
import typing
from constants import ClansConfig
from helpers import dependency
from skeletons.gui.lobby_context import ILobbyContext

@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getClanQuestURL(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.QUEST_URL)


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getCraftMachineURL(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.CRAFT_MACHINE_URL)


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getStrongholdEventEnabled(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.STRONGHOLD_EVENT_ENABLED)


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getStrongholdEventUrl(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.STRONGHOLD_EVENT_URL)


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getStrongholdEventProgressionUrl(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.STRONGHOLD_EVENT_PROGRESSION_URL)


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getStrongholdEventBattleModeSettings(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.STRONGHOLD_EVENT_BATTLE_MODE, ('',
                                                                                                            0))


@dependency.replace_none_kwargs(lobbyContext=ILobbyContext)
def getStrongholdEventFreezeJournalUrl(lobbyContext=None):
    return lobbyContext.getServerSettings().getClansConfig().get(ClansConfig.STRONGHOLD_EVENT_FREEZE_JOURNAL_URL)


return
