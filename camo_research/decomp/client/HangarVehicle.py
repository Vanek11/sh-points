# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)]
# Embedded file name: scripts/client/HangarVehicle.py
from gui.hangar_cameras.hangar_camera_common import CameraMovementStates, CameraDistanceModes
from ClientSelectableCameraVehicle import ClientSelectableCameraVehicle
from helpers import dependency
from skeletons.gui.shared.utils import IHangarSpace
from gui.shared import g_eventBus, EVENT_BUS_SCOPE, events

class HangarVehicle(ClientSelectableCameraVehicle):
    hangarSpace = dependency.descriptor(IHangarSpace)

    def __init__(self):
        self.selectionId = ''
        self.clickSoundName = ''
        self.releaseSoundName = ''
        self.mouseOverSoundName = ''
        self.edgeMode = 0
        self.modelName = ''
        super(HangarVehicle, self).__init__()
        self.camDistState = CameraDistanceModes.CUSTOM
        return

    def onEnterWorld(self, prereqs):
        super(HangarVehicle, self).onEnterWorld(prereqs)
        self.hangarSpace.onSpaceCreate += self.__onSpaceCreated
        g_eventBus.addListener(events.HangarCustomizationEvent.CHANGE_VEHICLE_MODEL_TRANSFORM, self.__changeVehicleModelTransform, scope=EVENT_BUS_SCOPE.LOBBY)
        g_eventBus.addListener(events.HangarCustomizationEvent.RESET_VEHICLE_MODEL_TRANSFORM, self.__resetVehicleModelTransform, scope=EVENT_BUS_SCOPE.LOBBY)
        self.setEnable(False)
        self.setState(CameraMovementStates.ON_OBJECT)
        return

    def onLeaveWorld(self):
        self.hangarSpace.onSpaceCreate -= self.__onSpaceCreated
        g_eventBus.removeListener(events.HangarCustomizationEvent.CHANGE_VEHICLE_MODEL_TRANSFORM, self.__changeVehicleModelTransform, scope=EVENT_BUS_SCOPE.LOBBY)
        g_eventBus.removeListener(events.HangarCustomizationEvent.RESET_VEHICLE_MODEL_TRANSFORM, self.__resetVehicleModelTransform, scope=EVENT_BUS_SCOPE.LOBBY)
        super(HangarVehicle, self).onLeaveWorld()
        return

    def __onSpaceCreated(self):
        self.setEnable(False)
        self.setState(CameraMovementStates.ON_OBJECT)
        return

    def _setStartValues(self):
        return

    def __changeVehicleModelTransform(self, event):
        ctx = event.ctx
        targetPos = ctx['targetPos']
        rotateYPR = ctx['rotateYPR']
        shadowYOffset = ctx['shadowYOffset']
        self._setVehicleModelTransform(targetPos, rotateYPR, shadowYOffset)
        return

    def __resetVehicleModelTransform(self, event):
        self._resetVehicleModelTransform()
        return


return
