# Alle Zugriffe auf den Client an einer Stelle (Stand 2.4.2.1 #1011,
# Feiertags-Ops 2027, res/packages/holiday_ops.pkg).
#
# Es werden nur oeffentliche Funktionen aufgerufen, die das Spiel selbst
# fuer die Buttons im Feiertagsdorf benutzt - nichts wird ersetzt:
#
#   eigene Ressourcen:
#     holiday_ops.processor.CollectingResourcesProcessor
#       (= ResourceCollectingHelper.collect ohne Warte-Overlay)
#       -> Server-Befehl CMD_HOLIDAY_OPS_MANUAL_RESOURCE_COLLECTING
#       -> Spiel zeigt seine eigene Meldung "Ressourcen gesammelt"
#
#   Ressourcen der besten Freunde (wie "Freund besuchen" -> "Sammeln"):
#     IFriendServiceController.updateFriendList()     (Freundesliste + Cooldowns)
#     IWebController.sendRequest(FriendStateCtx)      (= Garage des Freundes betreten)
#     IWebController.sendRequest(GatherFriendsResourcesCtx)
#     danach dieselbe Systemnachricht wie FriendServiceController.collectFriendResources
#
# Alle Imports sind lazy: ohne Event-Paket (holiday_ops) bleibt der Mod still.

import logging

from adisp import adisp_async, adisp_process

logger = logging.getLogger(__name__)

# Reihenfolge der Ressourcen in der Spiel-Meldung (wie Vanilla)
_FRIEND_MSG_RESOURCES = ('ny_crystal', 'ny_emerald', 'ny_amber', 'ny_iron')


def _instance(skeleton):
    from helpers import dependency
    return dependency.instance(skeleton)


class GameApi(object):

    # --- Zustand -----------------------------------------------------------
    @staticmethod
    def hasEventPackage():
        try:
            import holiday_ops.skeletons.game_control  # noqa: F401
        except ImportError:
            return False
        return True

    @staticmethod
    def __ho():
        from holiday_ops.skeletons.game_control import IHolidayOpsController
        return _instance(IHolidayOpsController)

    @staticmethod
    def __friends():
        from holiday_ops.skeletons.game_control import IFriendServiceController
        return _instance(IFriendServiceController)

    @staticmethod
    def isLobby():
        import BigWorld
        player = BigWorld.player()
        return player is not None and type(player).__name__ == 'PlayerAccount'

    def isReady(self):
        """True, sobald Lobby, Event-Controller und Freundes-Service fertig sind."""
        from skeletons.gui.shared import IItemsCache
        if not _instance(IItemsCache).isSynced():
            return False
        ho = self.__ho()
        # Der Event-Status ist bis HolidayOpsController.onLobbyInited None.
        if not (ho.isEnabled() or ho.isFinished() or ho.isSuspended()):
            return False
        return self.__friends().isServiceEnabled is not None

    def isEventActive(self):
        return bool(self.__ho().isEnabled())

    @staticmethod
    def now():
        from helpers import time_utils
        return time_utils.getServerUTCTime()

    # --- Eigene Ressourcen -------------------------------------------------
    @staticmethod
    def ownCollectAvailable():
        from holiday_ops.helpers.ho_resource_collecting_helper import isCollectingAvailable
        return bool(isCollectingAvailable(forceFriend=False))

    @staticmethod
    def ownCooldown():
        """Sekunden bis zur naechsten Abholung (0 = jetzt), None = unbekannt."""
        from holiday_ops.helpers.ho_resource_collecting_helper import getCollectingCooldownTime
        cooldown = getCollectingCooldownTime()
        return None if cooldown is None or cooldown < 0 else cooldown

    @adisp_async
    @adisp_process
    def collectOwn(self, callback=None):
        from gui import SystemMessages
        from holiday_ops.processor import CollectingResourcesProcessor
        result = yield CollectingResourcesProcessor().request()
        # Erfolg: der Prozessor schickt selbst die Spiel-Meldung (HO_COLLECTING_MESSAGE).
        if result.userMsg:
            SystemMessages.pushMessage(result.userMsg, type=result.sysMsgType)
        callback(bool(result.success))

    # --- Freunde -----------------------------------------------------------
    def isFriendServiceEnabled(self):
        return bool(self.__friends().isServiceEnabled)

    def updateFriendList(self):
        # bereits adisp_async: liefert ein Callable fuer "yield"
        return self.__friends().updateFriendList()

    def bestFriends(self):
        return self.__friends().bestFriendList

    def notifyFriendCollected(self):
        # wie Vanilla nach jedem Abholen: Erinnerungen/Marker aktualisieren sich
        self.__friends().onSwitchFriendCollectingState(False)

    @adisp_async
    @adisp_process
    def collectFriend(self, spaId, callback=None):
        from skeletons.gui.web import IWebController
        from gui.wgcg.friends_service.contexts import FriendStateCtx, GatherFriendsResourcesCtx
        web = _instance(IWebController)
        visit = yield web.sendRequest(ctx=FriendStateCtx(spaId))
        if not visit.isSuccess():
            logger.warning('Garage von Freund %s nicht abrufbar: %s', spaId, visit)
            callback(False)
            return
        response = yield web.sendRequest(ctx=GatherFriendsResourcesCtx(spaId))
        if response.isSuccess():
            self.__pushFriendCollected(spaId)
        else:
            logger.warning('Ressourcen von Freund %s nicht abholbar: %s', spaId, response)
            self.__pushFriendError()
        callback(bool(response.isSuccess()))

    def __friendName(self, spaId):
        friends = self.__friends()
        try:
            name = (friends.friendList.get(spaId) or {}).get('name')
            if name:
                return name
        except Exception:
            pass
        return friends.getFriendName(spaId)

    def __pushFriendCollected(self, spaId):
        """Dieselbe Meldung wie FriendServiceController.collectFriendResources."""
        from gui import SystemMessages
        from gui.impl import backport
        from gui.impl.gen import R
        from gui.shared.notifications import NotificationPriorityLevel
        from holiday_ops.helpers.ho_resource_collecting_helper import getHOResourceCollectingConfig
        header = backport.text(R.strings.holiday_ops.notification.friendService.collectFriendResources.header(),
                               friendName=self.__friendName(spaId))
        resources = getHOResourceCollectingConfig().getFriendResources()
        body = [backport.text(R.strings.system_messages.holidayOps.resources.dyn(res)(), count=resources[res])
                for res in _FRIEND_MSG_RESOURCES if res in resources]
        SystemMessages.pushMessage('\n'.join(body), type=SystemMessages.SM_TYPE.InformationHeader,
                                   priority=NotificationPriorityLevel.MEDIUM, messageData={'header': header})

    @staticmethod
    def __pushFriendError():
        from gui import SystemMessages
        from gui.impl import backport
        from gui.impl.gen import R
        from gui.shared.notifications import NotificationPriorityLevel
        SystemMessages.pushMessage(
            backport.text(R.strings.holiday_ops.notification.friendService.collectFriendResources.requestError()),
            type=SystemMessages.SM_TYPE.ErrorSimple, priority=NotificationPriorityLevel.MEDIUM)

    # --- Timer & Events ----------------------------------------------------
    @staticmethod
    def callback(delay, func):
        import BigWorld
        return BigWorld.callback(delay, func)

    @staticmethod
    def cancelCallback(callbackID):
        import BigWorld
        try:
            BigWorld.cancelCallback(callbackID)
        except Exception:
            pass

    @staticmethod
    def playerEvents():
        from PlayerEvents import g_playerEvents
        return g_playerEvents
