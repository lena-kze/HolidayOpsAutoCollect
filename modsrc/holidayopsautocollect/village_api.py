# Spiel-Zugriffe der Dorf-Automatik (Stand 2.4.2.1/2.4.2.2, holiday_ops.pkg 2027).
#
# Alle Aktionen benutzen die Prozessoren bzw. Controller-Funktionen, die auch
# die Buttons im Feiertagsdorf aufrufen - nur ohne Fenster und ohne
# Bestaetigungsdialog. Die Meldungen unten rechts sind dieselben wie im Spiel.
# Alle Imports sind lazy: ohne Event-Paket laeuft nur der Haustier-Teil.
#
# Vertraeglichkeit mit "Pet Auto Claim" (gravity.pet_gift_auto_claim): der
# Mod holt Haustier-Geschenke/Synergie ab und oeffnet Ferdinands Beutel (per
# Patch von HOSacksHelper.onLobbyInited). Ist er aktiv, ueberlaesst dieser Mod
# ihm beides komplett, damit nie zwei Anfragen fuer dasselbe laufen.

import logging
import sys

from adisp import adisp_process

logger = logging.getLogger(__name__)


def _instance(skeleton):
    from helpers import dependency
    return dependency.instance(skeleton)


def _quietCooldown(processorCls):
    """Unterklasse eines Kisten-Prozessors: eine COOLDOWN-Antwort des Servers
    (zu schnell nach der letzten Kiste) erzeugt keinen Fehlertext, sondern
    setzt nur `cooldown`."""

    class _QuietCooldown(processorCls):
        cooldown = False

        def _errorHandler(self, code, errStr='', ctx=None):
            if errStr == 'COOLDOWN':
                from gui.shared.gui_items.processors import makeError
                self.cooldown = True
                return makeError('')
            return super(_QuietCooldown, self)._errorHandler(code, errStr, ctx)

    return _QuietCooldown


def _pushI18n(result):
    if result is not None and result.userMsg:
        from gui import SystemMessages
        SystemMessages.pushI18nMessage(result.userMsg, type=result.sysMsgType)


class VillageApi(object):

    def __init__(self):
        from skeletons.gui.game_control import IWalletController
        from skeletons.gui.shared import IItemsCache
        self.wallet = _instance(IWalletController)
        self.itemsCache = _instance(IItemsCache)
        self.ho = self.celebrity = self.friends = self.giftMachine = self.pet = None
        try:
            from holiday_ops.skeletons.game_control import (IHolidayOpsController, ICelebrityController,
                                                            IFriendServiceController, IGiftMachineController)
        except ImportError:
            pass  # kein Feiertags-Event im Client
        else:
            self.ho = _instance(IHolidayOpsController)
            self.celebrity = _instance(ICelebrityController)
            self.friends = _instance(IFriendServiceController)
            self.giftMachine = _instance(IGiftMachineController)
        try:
            from skeletons.gui.pet_system import IPetSystemController
        except ImportError:
            pass
        else:
            self.pet = _instance(IPetSystemController)
        if self.ho is None and self.pet is None:
            raise ImportError('weder Feiertags-Event noch Haustiersystem')
        self._events = []

    # --- Ereignisse ----------------------------------------------------------
    def subscribe(self, handler):
        events = []
        if self.ho is not None:
            events += [self.ho.currencies.onBalanceUpdated, self.ho.currencies.onHOCoinsUpdate,
                       self.ho.onDataUpdated, self.celebrity.onCelebCompletedTokensUpdated]
            sacks = self.ho.sacksHelper
            if sacks is not None:
                events.append(sacks.onUpdated)  # Beutel + Quest-Sync (Sparschwein)
        if self.pet is not None:
            events += [self.pet.onUpdateEventData, self.pet.onUpdateSynergy]
        for event in events:
            event += handler
        self._events = events

    def unsubscribe(self, handler):
        for event in self._events:
            try:
                event -= handler
            except Exception:
                pass
        self._events = []

    # --- Zustand -------------------------------------------------------------
    def ready(self):
        return bool(self.wallet.isAvailable and self.itemsCache.isSynced())

    def hoReady(self):
        # nicht waehrend eines Besuchs im Dorf eines Freundes: dann liefert
        # der Event-Controller dessen Daten
        return bool(self.ho is not None and self.ho.isEnabled() and not self.friends.isInFriendHangar)

    def villageOpen(self):
        """True, solange der Spieler selbst im Feiertagsdorf ist."""
        if self.ho is None:
            return False
        from gui.Scaleform.lobby_entry import getLobbyStateMachine
        from holiday_ops.gui.impl.lobby.states import HolidayOpsState
        lsm = getLobbyStateMachine()
        state = lsm.getStateByCls(HolidayOpsState) if lsm is not None else None
        return bool(state is not None and state.isEntered())

    def balance(self, currency):
        return self.ho.currencies.getResourceBalance(currency)

    # --- andere Mods ---------------------------------------------------------
    @staticmethod
    def _petAutoClaimModule():
        for name, module in list(sys.modules.items()):
            if module is not None and name.endswith('mod_auto_pet_claim'):
                return module
        return None

    def otherModOpensSacks(self):
        """True, wenn "Pet Auto Claim" Ferdinands Beutel oeffnet."""
        module = self._petAutoClaimModule()
        return bool(module is not None and getattr(module, '_sack_hooks', None) is not None)

    def sackOpening(self):
        """True, solange das Spiel (oder Pet Auto Claim) gerade einen Beutel oeffnet."""
        sacksHelper = self.ho.sacksHelper
        return bool(sacksHelper is not None and getattr(sacksHelper, '_HOSacksHelper__onOpenProcess', False))

    def sacksHandledElsewhere(self):
        return self.otherModOpensSacks() or self.sackOpening()

    @staticmethod
    def petHandledElsewhere():
        """True, wenn "Pet Auto Claim" die Haustier-Geschenke abholt."""
        from account_helpers.pet_system import PetSystem
        return bool(getattr(PetSystem, '_pet_auto_claim_patched', False))

    # --- Ferdinand: Beutel ---------------------------------------------------
    def sacks(self):
        from holiday_ops_common.ho_constants import SACK_CATEGORY_TO_LEVEL
        sacksHelper = self.ho.sacksHelper
        if sacksHelper is None:
            return []
        return [(box, SACK_CATEGORY_TO_LEVEL.get(box.getCategory(), 1), box.getInventoryCount())
                for box in sacksHelper.getAllBoxes()]

    @staticmethod
    def sackOwnerLevel():
        from holiday_ops.helpers.celebrity_quests_helpers import getSackOwnerLevel
        return getSackOwnerLevel()

    @adisp_process
    def openSack(self, box, callback):
        from holiday_ops.processor import HOLootBoxOpenProcessor
        from holidayopsautocollect.automation import COOLDOWN
        # Erfolg: der Prozessor zeigt selbst die Belohnungs-Meldung.
        processor = _quietCooldown(HOLootBoxOpenProcessor)(box, 1)
        result = yield processor.request()
        if processor.cooldown:
            callback(COOLDOWN)
            return
        _pushI18n(result)
        callback(bool(result and result.success))

    # --- Sparschwein (Freunde-Tab) ------------------------------------------
    @staticmethod
    def piggyStatus():
        from holiday_ops.helpers.ho_piggy_bank_helper import getPiggyBankStatus
        try:
            return getPiggyBankStatus()
        except Exception:
            logger.debug('Sparschwein-Status nicht lesbar', exc_info=True)
            return None, None, None, None

    @adisp_process
    def claimPiggy(self, callback):
        from gui import SystemMessages
        from holiday_ops.processor import PiggyBankRewardsProcessor
        result = yield PiggyBankRewardsProcessor().request()
        if result is not None and result.userMsg:
            SystemMessages.pushMessage(result.userMsg, type=SystemMessages.SM_TYPE.ErrorSimple)
        callback(bool(result and result.success))

    # --- Geschenkautomat -----------------------------------------------------
    def coinsCount(self):
        # Nicht currencies.getCoinsCount(): der Wert ist zwischengespeichert und
        # wird nur beim Garagen-Start und bei Token-Aenderungen neu gesetzt
        # (beim Start evtl. noch 0/None). Daher direkt aus dem Inventar.
        coins = self.ho.currencies.getCoins()
        return (coins.getInventoryCount() or 0) if coins is not None else 0

    def giftMachineFree(self):
        # Animation laeuft noch (Dorf wird ohnehin abgewartet, siehe villageOpen)
        return not self.giftMachine.isGiftMachineBusy

    @adisp_process
    def applyCoin(self, callback):
        from gui import SystemMessages
        from gui.impl import backport
        from gui.impl.gen import R
        from holiday_ops.processor import ApplyHOCoinProcessor
        from holidayopsautocollect.automation import COOLDOWN
        coins = self.ho.currencies.getCoins()
        if coins is None:
            callback(False)
            return
        # Erfolg: der Prozessor zeigt selbst die Belohnungs-Meldung.
        processor = _quietCooldown(ApplyHOCoinProcessor)(coins)
        result = yield processor.request()
        if processor.cooldown:
            callback(COOLDOWN)
            return
        _pushI18n(result)
        ok = bool(result and result.success)
        if ok and not (result.auxData or {}).get('bonus'):
            SystemMessages.pushMessage(backport.text(R.strings.system_messages.holidayOps.coin23.apply.server_error()),
                                       type=SystemMessages.SM_TYPE.Error)
        callback(ok)

    # --- Muenzen kaufen ------------------------------------------------------
    def coinBuyingAvailable(self):
        return bool(self.giftMachine.isBuyingCoinsAvailable)

    @staticmethod
    def coinPrice():
        from holiday_ops.helpers.gift_machine_helper import getCoinPrice
        return getCoinPrice() or 0

    @staticmethod
    def coinCurrencies():
        from holiday_ops_common.ho_constants import HOCurrency
        return tuple(HOCurrency.ALL)

    @adisp_process
    def buyCoin(self, currency, callback):
        # wie der Kaufdialog am Automaten, nur ohne Fenster; bei Erfolg zeigt
        # der Prozessor selbst die Meldung "Muenze gekauft"
        from gui import SystemMessages
        from gui.shared.notifications import NotificationPriorityLevel
        from holiday_ops.processor import BuyHOCoinProcessor
        result = yield BuyHOCoinProcessor(currency, 1).request()
        if result is not None and result.userMsg:
            SystemMessages.pushMessage(result.userMsg, type=result.sysMsgType,
                                       priority=NotificationPriorityLevel.MEDIUM)
        callback(bool(result and result.success))

    # --- Haustier in der Garage ---------------------------------------------
    def _petUsable(self):
        return bool(self.pet is not None and self.pet.isEnabled)

    def petGiftPending(self):
        from gui.pet_system.requester import INVALID_EVENT_ID
        return self._petUsable() and self.pet.getActiveEvent() not in (None, 0, INVALID_EVENT_ID)

    def petFirstClickPending(self):
        from gui.pet_system.requester import INVALID_PET_ID
        return (self._petUsable() and self.pet.getActivePet() not in (None, INVALID_PET_ID)
                and self.pet.isFirstClickEnable())

    @adisp_process
    def claimPetGift(self, callback):
        """= PetSystemController.__openEvent, nur ohne Fenster: Belohnung als
        Meldung unten rechts. Fehler meldet der Prozessor selbst."""
        from gui.pet_system.processor import PetEventOpenProcessor
        result = yield PetEventOpenProcessor().request()
        ok = bool(result and result.success)
        if ok:
            try:
                self.__pushPetGift((result.auxData or {}).get('bonus'))
            except Exception:
                logger.warning('Haustier: Meldung nicht angezeigt', exc_info=True)
        callback(ok)

    @staticmethod
    def __pushPetGift(bonus):
        from gui import SystemMessages
        from messenger.formatters.service_channel import QuestAchievesFormatter
        from holidayopsautocollect.translations import tr
        text = ''
        if isinstance(bonus, (list, tuple)):
            merged = {}
            for entry in bonus:
                if isinstance(entry, dict):
                    merged.update(entry)
            bonus = merged
        if isinstance(bonus, dict) and bonus:
            try:
                text = QuestAchievesFormatter.formatQuestAchieves(dict(bonus), asBattleFormatter=False,
                                                                  processCustomizations=True,
                                                                  processTokens=False) or ''
            except Exception:
                logger.warning('Haustier: Belohnung nicht formatierbar', exc_info=True)
        SystemMessages.pushMessage(text or tr('petGift_text'), type=SystemMessages.SM_TYPE.InformationHeader,
                                   messageData={'header': tr('petGift_header')})

    @adisp_process
    def petFirstClick(self, callback):
        """= PetSystemController.sendFirstClick (Klick aufs Haustier)."""
        from gui.pet_system.processor import FirstClickSynergyProcessor
        result = yield FirstClickSynergyProcessor(self.pet.getActivePet()).request()
        ok = bool(result and result.success)
        if ok:
            try:
                self.pet.petProxy.firstClick()  # Animation wie beim Klicken
            except Exception:
                pass
        callback(ok)

    # --- Baum / Markt / Installation aufwerten -------------------------------
    def upgradeCandidates(self):
        from holiday_ops_common.ho_constants import CustomizationObjects
        objects = self.ho.customizationObjects
        config = objects.getConfig()
        result = []
        for name in CustomizationObjects.ALL:
            descr = config.getObjectByID(name) if config is not None else None
            if descr is None:
                continue
            level = objects.getLevel(name)
            nextLevel = descr.getNextLevel(level)
            if nextLevel is not None:
                result.append((name, level, dict(nextLevel.getLevelPrice())))
        return result

    @adisp_process
    def upgrade(self, objectName, callback):
        from gui import SystemMessages
        from holiday_ops.processor import BuyObjectLevel
        result = yield BuyObjectLevel(objectName).request()
        if result is not None and result.userMsg:
            SystemMessages.pushMessage(result.userMsg, type=result.sysMsgType, priority=result.msgPriority)
        ok = bool(result and result.success)
        if ok and result.auxData:
            try:
                self.__pushLevelUp(result.auxData)
            except Exception:
                logger.warning('Aufwerten: Meldung nicht angezeigt', exc_info=True)
        callback(ok)

    def __pushLevelUp(self, data):
        """Dieselben Meldungen wie HOGladeView.__onLevelUp."""
        from gui import SystemMessages
        from gui.SystemMessages import SM_TYPE
        from gui.impl import backport
        from gui.impl.gen import R
        from gui.shared.notifications import NotificationPriorityLevel
        from holiday_ops.helpers.holiday_ops_helper import formatRomanNumber
        from holiday_ops.helpers.ho_notifications_helpers import checkAndNotifyAllDecorationReceived
        from holiday_ops_common.ho_constants import (TOY_TYPES_BY_OBJECT, CurrentHOConstants, CustomizationObjects,
                                                     HOFriendServiceDataTokens, ToyDropSources)
        from holiday_ops_common.items.holiday_ops import g_cache as toyCache
        tokens = data.get('tokens')
        objectName = data.get('objectName')
        level = data.get('level', 0)
        header = {'header': backport.text(R.strings.system_messages.holidayOps.objectLevelUp.header())}
        decorationTokens = []
        if tokens:
            tokenIDs = set(tokens)
            decorationTokens = [t for t in HOFriendServiceDataTokens.HANGAR_DECORATIONS if t in tokenIDs]
        toysCount = 0
        if decorationTokens and objectName in CustomizationObjects.ALL and \
                self.ho.customizationObjects.isMaxLevel(objectName, level):
            for slotType in TOY_TYPES_BY_OBJECT[objectName]:
                slotCount = self.ho.getNumberOfSlotsByType(slotType)
                toysCount += len([toy for toy in toyCache.toys.values() if toy.type == slotType and
                                  toy.dropSource == ToyDropSources.CUSTOMIZATION_OBJECTS]) * slotCount
            SystemMessages.pushMessage(backport.text(R.strings.system_messages.holidayOps.objectMaxLevel.dyn(objectName)()),
                                       type=SM_TYPE.InformationHeader, priority=NotificationPriorityLevel.LOW,
                                       messageData=header)
            checkAndNotifyAllDecorationReceived()
        else:
            for group in data.get(CurrentHOConstants.TOYS, {}).values():
                toysCount += sum(group.values())
            SystemMessages.pushMessage(backport.text(R.strings.system_messages.holidayOps.objectLevelUp.dyn(objectName)(),
                                                     level=formatRomanNumber(level), items=toysCount),
                                       type=SM_TYPE.InformationHeader, priority=NotificationPriorityLevel.LOW,
                                       messageData=header)

    # --- Dekorationen aufhaengen ---------------------------------------------
    def emptySlots(self):
        """[(slotID, {toyID: dropSource})] fuer jeden leeren, freigeschalteten
        Platz - mit den Dekorationen, die dafuer im Inventar liegen."""
        from holiday_ops_common.ho_constants import INVALID_TOY_ID, TOY_USUAL_TYPES, getObjectByType
        festivity = self.itemsCache.items.festivity
        slotsData = festivity.getSlotsData()
        inventory = festivity.getToys()
        result = []
        for slot in self.ho.getSlotDescrs():
            if slot is None or slot.id >= len(slotsData) or slotsData[slot.id] != INVALID_TOY_ID:
                continue
            if slot.type in TOY_USUAL_TYPES:  # wie ToyHangValidator
                unlockLevel = getattr(slot, 'unlockLevelID', 0) or 0
                if self.ho.customizationObjects.getLevel(getObjectByType(slot.type)) < unlockLevel:
                    continue
            toys = {}
            for toyID, toy in (inventory.get(slot.id) or {}).items():
                if toy.getCount() > 0:
                    descr = self.ho.getToyDescr(toyID)
                    toys[toyID] = getattr(descr, 'dropSource', '') if descr is not None else ''
            if toys:
                result.append((slot.id, toys))
        return result

    @adisp_process
    def hangToy(self, toyID, slotID, callback):
        # Fehler meldet hangToy selbst
        result = yield self.ho.hangToy(toyID, slotID)
        callback(bool(result and result.success))

    # --- Steves Aufgaben -----------------------------------------------------
    @staticmethod
    def guests():
        from holiday_ops.gui.ho_constants import GuestsQuestsTokens
        return GuestsQuestsTokens.GUESTS_ALL

    @staticmethod
    def quests(guestName):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        holder = GuestsQuestsConfigHelper.getHOQuestsByGuest(guestName)
        return list(holder.getQuests()) if holder is not None else []

    def completedCount(self, guestName):
        return self.celebrity.getCompletedGuestQuestsCount(guestName)

    @staticmethod
    def isAvailable(quest):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        return GuestsQuestsConfigHelper.isQuestAvailable(quest)

    @staticmethod
    def price(quest):
        from holiday_ops.helpers.celebrity_quests_helpers import GuestsQuestsConfigHelper
        return GuestsQuestsConfigHelper.getQuestPrice(quest)

    @staticmethod
    def buy(guestName, questIndex, callback):
        from skeletons.festivity_factory import IFestivityFactory
        processor = _instance(IFestivityFactory).getProcessor()
        processor.buyCelebrityQuest(guestName, questIndex, callback)

    @staticmethod
    def notifyPurchased(ext):
        from skeletons.gui.system_messages import ISystemMessages
        from holiday_ops.messenger.m_constants import SCH_CLIENT_MSG_TYPE
        channel = _instance(ISystemMessages).proto.serviceChannel
        channel.pushClientMessage('', SCH_CLIENT_MSG_TYPE.HO_GUEST_QUEST_COMPLETED_MESSAGE, auxData=ext)
