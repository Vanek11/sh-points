# mod_skip_superboss_video.py
# Skips the SuperBoss (Ratte) transition cutscene video in the "Razlom" PvE mode.
# The video is a local fullscreen overlay opened by SuperBossTransitionController
# when the server switches the battle to SUPER_BOSS_TRANSITION state. Suppressing
# the overlay window is purely cosmetic on this client: the server keeps its own
# transition timer and moves everyone to SUPER_BOSS_FIGHT at the same moment.
import BigWorld

try:
    from debug_utils import LOG_NOTE
except ImportError:
    def LOG_NOTE(message):
        pass

MODULE_PATH = 'portal.gui.battle_control.controllers.super_boss_transition.super_boss_transition_controller'
PATCHED_FLAG = '_skipSuperBossVideoPatched'
ATTEMPTS = [0]
MAX_ATTEMPTS = 60


def _startVideoStub(self):
    # Called by the scheduler callback instead of the real video startup:
    # do not open the fullscreen video window, just drop the stale callback id.
    self._SuperBossTransitionController__videoStartCallback = None


def _patch():
    try:
        module = __import__(MODULE_PATH, fromlist=['SuperBossTransitionController'])
        controllerClass = module.SuperBossTransitionController
        if not getattr(controllerClass, PATCHED_FLAG, False):
            controllerClass._SuperBossTransitionController__startVideo = _startVideoStub
            setattr(controllerClass, PATCHED_FLAG, True)
            LOG_NOTE('SKIP_SUPERBOSS_VIDEO: transition video will be skipped')
        else:
            LOG_NOTE('SKIP_SUPERBOSS_VIDEO: already patched')
        return True
    except Exception:
        # Personality package of the mode is not mounted yet - retry a bit later.
        if ATTEMPTS[0] < MAX_ATTEMPTS:
            ATTEMPTS[0] += 1
            BigWorld.callback(1.0, _patch)
        return False


def _onAvatarBecomePlayer(*args):
    # Fires when entering any battle; Razlom scripts are mounted by this moment.
    ATTEMPTS[0] = 0
    BigWorld.callback(1.0, _patch)


try:
    from PlayerEvents import g_playerEvents
    g_playerEvents.onAvatarBecomePlayer += _onAvatarBecomePlayer
except Exception:
    LOG_NOTE('SKIP_SUPERBOSS_VIDEO: failed to subscribe to player events')

# Fallback for the case when the Razlom hangar personality is already active.
BigWorld.callback(5.0, _patch)
