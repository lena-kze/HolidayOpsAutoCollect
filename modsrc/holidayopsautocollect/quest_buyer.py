# Steves Aufgaben (Gast-Quests) automatisch abschliessen, sobald genug
# warmer Bernstein bzw. Meteoreisen da ist. Jede abgeschlossene Aufgabe
# erhoeht die wirtschaftlichen Boni (Credits usw.) des Events.
#
# Vanilla-Weg (challenge_guest.ChallengeGuest.__buyCelebrityQuest):
#   Bestaetigungsdialog -> BuyCelebrityQuestProcessor
#   -> festivityFactory.getProcessor().buyCelebrityQuest(guest, index, cb)
#   -> Systemnachricht HO_GUEST_QUEST_COMPLETED_MESSAGE
# Wir rufen denselben Server-Befehl ohne Dialog auf und zeigen dieselbe
# Systemnachricht. Gekauft wird nur die jeweils naechste freigeschaltete
# Aufgabe, eine nach der anderen, und nur gegen Bernstein/Meteoreisen.
#
# Passt zum Auto-Sammeln: frisch abgeholte Ressourcen loesen
# onBalanceUpdated aus und werden direkt in Aufgaben umgesetzt.

import logging
import time

logger = logging.getLogger(__name__)

AMBER = 'ny_amber'
IRON = 'ny_iron'
AUTO_BUY_CURRENCIES = (AMBER, IRON)

CHECK_DELAY = 1.5
AFTER_PURCHASE_DELAY = 2.0
PAUSE_AFTER_ERROR = 120.0


def _getConfig():
    from holidayopsautocollect.config import g_config
    return g_config


def findNextPurchase(api):
    """(guestName, questIndex, currency, price) der naechsten kaufbaren
    Aufgabe oder None."""
    for guestName in api.guests():
        quests = api.quests(guestName)
        if not quests:
            continue
        index = api.completedCount(guestName)
        if index < 0 or index >= len(quests):
            continue
        quest = quests[index]
        if not api.isAvailable(quest):
            continue
        currency, price = api.price(quest)
        if currency not in AUTO_BUY_CURRENCIES or price <= 0:
            continue
        if api.balance(currency) < price:
            continue
        return guestName, index, currency, price
    return None


class GameApi(object):
    """Duenne Schicht ueber die Event-Controller (in Tests ersetzbar)."""

    def __init__(self):
        from helpers import dependency
        from holiday_ops.skeletons.game_control import IHolidayOpsController, ICelebrityController
        from skeletons.gui.game_control import IWalletController
        self.ho = dependency.instance(IHolidayOpsController)
        self.celebrity = dependency.instance(ICelebrityController)
        self.wallet = dependency.instance(IWalletController)

    # --- Ereignisse ----------------------------------------------------------
    def subscribe(self, handler):
        self.ho.currencies.onBalanceUpdated += handler
        self.celebrity.onCelebCompletedTokensUpdated += handler

    def unsubscribe(self, handler):
        for event in (self.ho.currencies.onBalanceUpdated, self.celebrity.onCelebCompletedTokensUpdated):
            try:
                event -= handler
            except Exception:
                pass

    # --- Zustand -------------------------------------------------------------
    def ready(self):
        return bool(self.ho.isEnabled() and self.wallet.isAvailable)

    def guests(self):
        from holiday_ops.gui.ho_constants import GuestsQuestsTokens
        return GuestsQuestsTokens.GUESTS_ALL

    def quests(self, guestName):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        holder = GuestsQuestsConfigHelper.getHOQuestsByGuest(guestName)
        return list(holder.getQuests()) if holder is not None else []

    def completedCount(self, guestName):
        return self.celebrity.getCompletedGuestQuestsCount(guestName)

    def isAvailable(self, quest):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        return GuestsQuestsConfigHelper.isQuestAvailable(quest)

    def price(self, quest):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        return GuestsQuestsConfigHelper.getQuestPrice(quest)

    def balance(self, currency):
        return self.ho.currencies.getResourceBalance(currency)

    # --- Aktionen ------------------------------------------------------------
    def buy(self, guestName, questIndex, callback):
        from helpers import dependency
        from skeletons.festivity_factory import IFestivityFactory
        processor = dependency.instance(IFestivityFactory).getProcessor()
        processor.buyCelebrityQuest(guestName, questIndex, callback)

    def notifyPurchased(self, ext):
        from helpers import dependency
        from skeletons.gui.system_messages import ISystemMessages
        from holiday_ops.messenger.m_constants import SCH_CLIENT_MSG_TYPE
        channel = dependency.instance(ISystemMessages).proto.serviceChannel
        channel.pushClientMessage('', SCH_CLIENT_MSG_TYPE.HO_GUEST_QUEST_COMPLETED_MESSAGE, auxData=ext)


class QuestAutoBuyer(object):

    def __init__(self, apiFactory=GameApi, callLater=None, cancel=None, clock=time.time):
        self._apiFactory = apiFactory
        self._callLater = callLater or self._bwCallback
        self._cancel = cancel or self._bwCancel
        self._clock = clock
        self._api = None
        self._callbackID = None
        self._busy = False
        self._pausedUntil = 0.0
        self._started = False

    @staticmethod
    def _bwCallback(delay, func):
        import BigWorld
        return BigWorld.callback(delay, func)

    @staticmethod
    def _bwCancel(callbackID):
        import BigWorld
        try:
            BigWorld.cancelCallback(callbackID)
        except Exception:
            pass

    # --- Lebenszyklus --------------------------------------------------------
    def start(self):
        if self._started:
            return
        from PlayerEvents import g_playerEvents
        g_playerEvents.onAccountShowGUI += self.onLobby
        g_playerEvents.onAccountBecomeNonPlayer += self.detach
        g_playerEvents.onDisconnected += self.detach
        self._started = True

    def stop(self):
        if self._started:
            from PlayerEvents import g_playerEvents
            g_playerEvents.onAccountShowGUI -= self.onLobby
            g_playerEvents.onAccountBecomeNonPlayer -= self.detach
            g_playerEvents.onDisconnected -= self.detach
            self._started = False
        self.detach()

    def onLobby(self, *_):
        # Die Event-Controller leeren ihre Listener beim Verlassen der
        # Garage, daher bei jedem Garagen-Start frisch anmelden.
        self.detach()
        try:
            self._api = self._apiFactory()
            self._api.subscribe(self.schedule)
        except ImportError:
            self._api = None  # kein Feiertags-Event im Client
            return
        except Exception:
            self._api = None
            logger.warning('Auto-Kauf: Event-Controller nicht erreichbar', exc_info=True)
            return
        self.schedule()

    def detach(self, *_):
        self._cancelPending()
        if self._api is not None:
            self._api.unsubscribe(self.schedule)
        self._api = None
        self._busy = False

    # --- Ablauf --------------------------------------------------------------
    def schedule(self, *_, **kwargs):
        delay = kwargs.get('delay', CHECK_DELAY)
        if self._api is None or self._callbackID is not None:
            return
        self._callbackID = self._callLater(delay, self._check)

    def _cancelPending(self):
        if self._callbackID is not None:
            self._cancel(self._callbackID)
            self._callbackID = None

    def _check(self):
        self._callbackID = None
        api = self._api
        if api is None or self._busy or self._clock() < self._pausedUntil:
            return
        config = _getConfig()
        if not config.buyQuests:
            return
        try:
            if not api.ready():
                return
            target = findNextPurchase(api)
        except Exception:
            logger.error('Auto-Kauf: Aufgaben nicht pruefbar', exc_info=True)
            return
        if target is None:
            return
        guestName, index, currency, price = target
        logger.info('Auto-Kauf: Aufgabe %s #%s fuer %s %s', guestName, index + 1, price, currency)
        self._busy = True
        try:
            api.buy(guestName, index, lambda code, errStr='', ext=None: self._onBought(api, code, errStr, ext))
        except Exception:
            self._busy = False
            self._pausedUntil = self._clock() + PAUSE_AFTER_ERROR
            logger.error('Auto-Kauf: Anfrage fehlgeschlagen', exc_info=True)

    def _onBought(self, api, code, errStr, ext):
        self._busy = False
        if api is not self._api:
            return  # inzwischen Garage verlassen
        if code is not None and code >= 0:
            try:
                api.notifyPurchased(ext)
            except Exception:
                logger.warning('Auto-Kauf: Systemnachricht nicht angezeigt', exc_info=True)
            self.schedule(delay=AFTER_PURCHASE_DELAY)
        else:
            self._pausedUntil = self._clock() + PAUSE_AFTER_ERROR
            logger.warning('Auto-Kauf: Server lehnt ab (code=%s, %s) - Pause %ss', code, errStr, PAUSE_AFTER_ERROR)


g_questBuyer = QuestAutoBuyer()
