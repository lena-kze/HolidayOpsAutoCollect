# Dorf-Automatik: erledigt nacheinander, was im Feiertagsdorf sonst ein Klick
# waere. Jede Aktion ist einzeln abschaltbar (config.json / Mod-Konfigurator):
#
#   openSacks       Ferdinands Beutel oeffnen (Belohnung fuer seine Auftraege)
#                   = ChallengeSackOwner "Oeffnen" -> HOSacksHelper.onOpenBox
#   claimPiggyBank  Sparschwein-Belohnung im Freunde-Tab abholen (Fortschritt
#                   kommt vom Sammeln bei Freunden; offene Belohnung = roter
#                   Punkt am Freunde-Tab) = ResourceBoxPresenter.__onGetReward
#   useGiftMachine  vorhandene Muenzen in den Geschenkautomaten werfen
#                   = GiftMachineView.__tryApplyCoin
#   buyCoins        (Standard aus, braucht useGiftMachine) Muenzen fuer den
#                   Automaten kaufen, je eine, sobald keine mehr da ist
#                   = GiftMachineCoinPurchaseDialogView.__buyCoins. Bezahlt
#                   wird nur aus Ueberschuss: von jeder Ressource bleibt
#                   liegen, was die naechste Stufe von Baum/Markt/Installation
#                   und Steves naechste Aufgabe kosten. Es zahlt die Ressource
#                   mit dem groessten Ueberschuss.
#   upgradeObjects  Weihnachtsbaum / Weihnachtsmarkt / Installation aufwerten,
#                   sobald die Ressourcen reichen = HOGladeView.__onLevelUp
#   hangDecorations leere, freigeschaltete Deko-Plaetze mit einer zufaelligen
#                   Dekoration der seltensten vorhandenen Stufe fuellen
#                   (nie etwas Aufgehaengtes ersetzen) = NyToysList.__hangToy
#   buyQuests       Steves naechste Aufgabe mit warmem Bernstein / Meteoreisen
#                   abschliessen = ChallengeGuest.__buyCelebrityQuest
#   claimPetGifts   Haustier in der Garage (ganzjaehrig): Geschenk abholen und
#                   taeglichen Synergie-Klick = PetSystemController.__openEvent
#                   / sendFirstClick
#
# Ist der Mod "Pet Auto Claim" aktiv, macht der die Beutel und das Haustier;
# dann ueberspringt diese Automatik beides (siehe village_api).
#
# Immer nur eine Server-Anfrage gleichzeitig, danach kurze Pause und neue
# Pruefung. Ausloeser: Garage angezeigt und Aenderungen an Ressourcen,
# Muenzen, Event-Daten, Beuteln und Steves Aufgaben. Kein Method-Patching.
# Solange der Spieler selbst im Feiertagsdorf ist, wartet die Automatik
# (keine Konflikte mit Animationen/Fenstern) und prueft alle 5 s erneut.
# Endet eine Pause (Fehler, Sperrzeit), plant die Automatik selbst die
# naechste Pruefung ein.
#
# Kisten-Sperre: Zwischen zwei geoeffneten Kisten (Muenze und Beutel sind
# beides Lootboxen) antwortet der Server kurz mit COOLDOWN. Das gilt nicht als
# Fehler: kein Fehlertext, neuer Versuch nach 5 s. Oeffnet "Pet Auto Claim"
# gerade Beutel, wartet der Automat damit (max. 60 s), denn dessen Beutel-Logik
# versucht einen abgelehnten Beutel erst wieder, wenn sich die Anzahl aendert.

import logging
import random
import time

logger = logging.getLogger(__name__)

AMBER = 'ny_amber'
IRON = 'ny_iron'
AUTO_BUY_CURRENCIES = (AMBER, IRON)

CHECK_DELAY = 1.5
AFTER_ACTION_DELAY = 2.0
PAUSE_AFTER_ERROR = 120.0    # erste Pause nach einem Fehler, verdoppelt sich je Fehler
MAX_ERROR_PAUSE = 1800.0
VILLAGE_RECHECK = 5.0
COOLDOWN = 'cooldown'        # Rueckgabe einer Aktion: Server-Sperre zwischen zwei Kisten
COOLDOWN_RETRY = 5.0
MAX_COOLDOWN_RETRIES = 6     # danach zaehlt es als normaler Fehler
SACK_WAIT = 3.0              # Automat wartet, solange gerade Beutel geoeffnet werden ...
SACK_DEFER_MAX = 60.0        # ... aber hoechstens so lange
PIGGY_GUARD = 60.0           # s, bis die Server-Quests nach dem Abholen synchron sind
PET_GUARD = 30.0             # s, bis die Haustier-Daten nach dem Abholen synchron sind
RATE_WINDOW = 60.0
RATE_LIMIT = 20              # max. Aktionen pro Minute (Notbremse, bremst nur lange Serien)
RATE_PAUSE = 30.0

# Herkunft der Dekoration = ihre Stufe im Spiel (seltenste zuerst)
DECORATION_TIERS = ('advent_calendar', 'big_boxes', 'guest', 'sack_owner', 'customization_objects')


_loggedOnce = set()


def _logOnce(key, message):
    if key not in _loggedOnce:
        _loggedOnce.add(key)
        logger.info(message)


def _getConfig():
    from holidayopsautocollect.config import g_config
    return g_config


# --- reine Entscheidungslogik (ohne Spiel testbar) -------------------------
def nextQuests(api):
    """[(guestName, questIndex, currency, price)] der jeweils naechsten offenen
    Aufgabe von Steve, die mit Bernstein/Meteoreisen bezahlt werden kann."""
    result = []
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
        result.append((guestName, index, currency, price))
    return result


def findNextPurchase(api):
    """(guestName, questIndex, currency, price) der naechsten kaufbaren
    Aufgabe von Steve oder None."""
    for entry in nextQuests(api):
        if api.balance(entry[2]) >= entry[3]:
            return entry
    return None


def coinReserve(api):
    """{currency: menge}, die der Muenzkauf nie anruehrt: naechste Stufe
    jedes Dorf-Objekts plus Steves naechste Aufgabe(n)."""
    reserve = {}
    for _name, _level, price in api.upgradeCandidates():
        for currency, count in (price or {}).items():
            reserve[currency] = reserve.get(currency, 0) + count
    for _guest, _index, currency, price in nextQuests(api):
        reserve[currency] = reserve.get(currency, 0) + price
    return reserve


def findCoinCurrency(currencies, coinPrice, balance, reserve):
    """Ressource mit dem groessten Ueberschuss, der fuer eine Muenze reicht,
    oder None."""
    if not coinPrice or coinPrice <= 0:
        return None
    best = None
    for index, currency in enumerate(currencies):
        surplus = balance(currency) - reserve.get(currency, 0)
        if surplus >= coinPrice and (best is None or surplus > best[0]):
            best = (surplus, -index, currency)
    return best[2] if best else None


def findSack(sacks, ownerLevel):
    """Wie HOSacksHelper.__getSackToOpen: Beutel der aktuellen Ferdinand-Stufe."""
    for box, level, count in sacks:
        if level == ownerLevel + 1 and count > 0:
            return box
    return None


def isPiggyRewardPending(status):
    _tokens, completed, received, _maxValue = status
    return completed is not None and received is not None and received < completed


def findUpgrade(candidates, balance):
    """candidates: [(objectName, level, {currency: preis})]. Liefert das
    bezahlbare Objekt mit der niedrigsten Stufe (Dorf waechst gleichmaessig)."""
    affordable = [(level, index, name) for index, (name, level, price) in enumerate(candidates)
                  if price and all(balance(currency) >= count for currency, count in price.items())]
    if not affordable:
        return None
    return min(affordable)[2]


def _tierRank(dropSource):
    try:
        return DECORATION_TIERS.index(dropSource)
    except ValueError:
        return len(DECORATION_TIERS)


def pickDecoration(emptySlots, rng=random):
    """emptySlots: [(slotID, {toyID: dropSource})] - nur verfuegbare Dekos.
    Liefert (toyID, slotID): zufaellige Deko der hoechsten vorhandenen Stufe
    fuer den ersten leeren Platz, fuer den es eine gibt."""
    for slotID, toys in emptySlots:
        if not toys:
            continue
        best = min(_tierRank(source) for source in toys.values())
        choices = sorted(toyID for toyID, source in toys.items() if _tierRank(source) == best)
        return rng.choice(choices), slotID
    return None


# --- Aufgaben ---------------------------------------------------------------
class Wait(object):
    """Rueckgabe von find(): jetzt nicht, aber in `seconds` erneut pruefen."""

    def __init__(self, seconds):
        self.seconds = seconds


class _Task(object):
    name = ''
    configKey = ''
    guard = 0.0
    needsHO = True   # nur waehrend des Feiertags-Events

    def find(self, api, now):
        raise NotImplementedError

    def perform(self, api, target, done):
        raise NotImplementedError

    def describe(self, target):
        return str(target)


class OpenSacksTask(_Task):
    name = 'Ferdinands Beutel'
    configKey = 'openSacks'

    def find(self, api, now):
        if api.sacksHandledElsewhere():
            _logOnce('sacks', 'Dorf-Automatik: Ferdinands Beutel oeffnet ein anderer Mod (Pet Auto Claim) oder das Spiel')
            return None
        return findSack(api.sacks(), api.sackOwnerLevel())

    def perform(self, api, target, done):
        api.openSack(target, done)

    def describe(self, target):
        return 'oeffnen'


class PiggyBankTask(_Task):
    name = 'Sparschwein'
    configKey = 'claimPiggyBank'
    guard = PIGGY_GUARD

    def find(self, api, now):
        return True if isPiggyRewardPending(api.piggyStatus()) else None

    def perform(self, api, target, done):
        api.claimPiggy(done)

    def describe(self, target):
        return 'Belohnung abholen'


class GiftMachineTask(_Task):
    name = 'Geschenkautomat'
    configKey = 'useGiftMachine'

    def __init__(self):
        self._deferSince = None

    def find(self, api, now):
        if api.coinsCount() <= 0 or not api.giftMachineFree():
            self._deferSince = None
            return None
        if api.sackOpening():
            return Wait(SACK_WAIT)
        if api.otherModOpensSacks() and findSack(api.sacks(), api.sackOwnerLevel()) is not None:
            if self._deferSince is None:
                self._deferSince = now
            if now - self._deferSince < SACK_DEFER_MAX:
                return Wait(SACK_WAIT)
        else:
            self._deferSince = None
        return True

    def perform(self, api, target, done):
        api.applyCoin(done)

    def describe(self, target):
        return 'Muenze einwerfen'


class BuyCoinTask(_Task):
    name = 'Muenzkauf'
    configKey = 'buyCoins'

    def find(self, api, now):
        if not _getConfig().isOn('useGiftMachine'):
            _logOnce('buyCoins', 'Dorf-Automatik: Muenzkauf braucht "Geschenkautomat benutzen"')
            return None
        # erst vorhandene Muenzen einwerfen (GiftMachineTask), dann neu kaufen
        if api.coinsCount() > 0 or not api.coinBuyingAvailable():
            return None
        currencies = api.coinCurrencies()
        return findCoinCurrency(currencies, api.coinPrice(), api.balance, coinReserve(api))

    def perform(self, api, target, done):
        api.buyCoin(target, done)

    def describe(self, target):
        return '1 Muenze fuer %s' % target


class UpgradeTask(_Task):
    name = 'Aufwerten'
    configKey = 'upgradeObjects'

    def find(self, api, now):
        return findUpgrade(api.upgradeCandidates(), api.balance)

    def perform(self, api, target, done):
        api.upgrade(target, done)


class DecorationTask(_Task):
    name = 'Dekoration'
    configKey = 'hangDecorations'

    def find(self, api, now):
        return pickDecoration(api.emptySlots())

    def perform(self, api, target, done):
        toyID, slotID = target
        api.hangToy(toyID, slotID, done)

    def describe(self, target):
        return 'Deko %s auf Platz %s' % target


class QuestTask(_Task):
    name = 'Steves Aufgabe'
    configKey = 'buyQuests'

    def find(self, api, now):
        return findNextPurchase(api)

    def perform(self, api, target, done):
        guestName, index = target[0], target[1]

        def onBought(code, errStr='', ext=None):
            ok = code is not None and code >= 0
            if ok:
                try:
                    api.notifyPurchased(ext)
                except Exception:
                    logger.warning('Steves Aufgabe: Systemnachricht nicht angezeigt', exc_info=True)
            else:
                logger.warning('Steves Aufgabe: Server lehnt ab (code=%s, %s)', code, errStr)
            done(ok)
        api.buy(guestName, index, onBought)

    def describe(self, target):
        return '%s #%s fuer %s %s' % (target[0], target[1] + 1, target[3], target[2])


class PetTask(_Task):
    name = 'Haustier'
    configKey = 'claimPetGifts'
    guard = PET_GUARD
    needsHO = False

    def find(self, api, now):
        if api.petHandledElsewhere():
            _logOnce('pet', 'Dorf-Automatik: Haustier uebernimmt Pet Auto Claim')
            return None
        if api.petGiftPending():
            return 'gift'
        if api.petFirstClickPending():
            return 'click'
        return None

    def perform(self, api, target, done):
        if target == 'gift':
            api.claimPetGift(done)
        else:
            api.petFirstClick(done)

    def describe(self, target):
        return 'Geschenk abholen' if target == 'gift' else 'Synergie-Klick'


# Reihenfolge = Vorrang: Aufwerten und Steve vor dem Muenzkauf
TASK_CLASSES = (OpenSacksTask, PiggyBankTask, GiftMachineTask, UpgradeTask, DecorationTask, QuestTask,
                BuyCoinTask, PetTask)


# --- Ablaufsteuerung --------------------------------------------------------
class VillageAutomation(object):

    def __init__(self, apiFactory=None, callLater=None, cancel=None, clock=time.time, tasks=None):
        self._apiFactory = apiFactory or self._gameApi
        self._callLater = callLater or self._bwCallback
        self._cancel = cancel or self._bwCancel
        self._clock = clock
        self._tasks = tasks if tasks is not None else [cls() for cls in TASK_CLASSES]
        self._api = None
        self._callbackID = None
        self._callbackAt = 0.0
        self._cooldowns = {}
        self._busy = False
        self._pausedUntil = {}
        self._failures = {}
        self._actionTimes = []
        self._started = False

    @staticmethod
    def _gameApi():
        from holidayopsautocollect.village_api import VillageApi
        return VillageApi()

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
            self._api = None  # weder Feiertags-Event noch Haustier im Client
            return
        except Exception:
            self._api = None
            logger.warning('Dorf-Automatik: Event-Controller nicht erreichbar', exc_info=True)
            return
        self.schedule()

    def detach(self, *_):
        self._cancelPending()
        if self._api is not None:
            try:
                self._api.unsubscribe(self.schedule)
            except Exception:
                pass
        self._api = None
        self._busy = False

    # --- Ablauf --------------------------------------------------------------
    def schedule(self, *_, **kwargs):
        delay = kwargs.get('delay', CHECK_DELAY)
        if self._api is None:
            return
        at = self._clock() + delay
        if self._callbackID is not None:
            if at >= self._callbackAt:
                return  # frueher schon eine Pruefung geplant
            self._cancelPending()  # z.B. lange Pause geplant, jetzt Ereignis
        self._callbackAt = at
        self._callbackID = self._callLater(delay, self._check)

    def _cancelPending(self):
        if self._callbackID is not None:
            self._cancel(self._callbackID)
            self._callbackID = None

    def _rateLimited(self, now):
        self._actionTimes = [t for t in self._actionTimes if now - t < RATE_WINDOW]
        return len(self._actionTimes) >= RATE_LIMIT

    def _check(self):
        self._callbackID = None
        api = self._api
        if api is None or self._busy:
            return
        config = _getConfig()
        if not config.enabled:
            return
        now = self._clock()
        if self._rateLimited(now):
            logger.warning('Dorf-Automatik: zu viele Aktionen, kurze Pause')
            self.schedule(delay=RATE_PAUSE)
            return
        try:
            if not api.ready():
                return
            if api.villageOpen():
                self.schedule(delay=VILLAGE_RECHECK)
                return
            hoReady = api.hoReady()
        except Exception:
            logger.error('Dorf-Automatik: Zustand nicht pruefbar', exc_info=True)
            return
        wakeAt = []
        for task in self._tasks:
            if not config.isOn(task.configKey) or (task.needsHO and not hoReady):
                continue
            pausedUntil = self._pausedUntil.get(task.name, 0)
            if now < pausedUntil:
                wakeAt.append(pausedUntil)
                continue
            try:
                target = task.find(api, now)
            except Exception:
                self._pausedUntil[task.name] = now + MAX_ERROR_PAUSE
                wakeAt.append(now + MAX_ERROR_PAUSE)
                logger.error('Dorf-Automatik: %s nicht pruefbar', task.name, exc_info=True)
                continue
            if target is None:
                continue
            if isinstance(target, Wait):
                wakeAt.append(now + target.seconds)
                continue
            self._run(api, task, target)
            return
        if wakeAt:
            # naechste Pruefung, sobald eine Pause/Wartezeit endet
            self.schedule(delay=max(min(wakeAt) - now, CHECK_DELAY))

    def _run(self, api, task, target):
        logger.info('Dorf-Automatik: %s - %s', task.name, task.describe(target))
        self._busy = True
        self._actionTimes.append(self._clock())
        try:
            task.perform(api, target, lambda ok: self._onDone(api, task, ok))
        except Exception:
            logger.error('Dorf-Automatik: %s - Anfrage fehlgeschlagen', task.name, exc_info=True)
            self._onDone(api, task, False)

    def _onDone(self, api, task, ok):
        self._busy = False
        if api is not self._api:
            return  # inzwischen Garage verlassen
        if ok == COOLDOWN:
            retries = self._cooldowns.get(task.name, 0) + 1
            if retries <= MAX_COOLDOWN_RETRIES:
                self._cooldowns[task.name] = retries
                self._pausedUntil[task.name] = self._clock() + COOLDOWN_RETRY
                logger.info('Dorf-Automatik: %s - Server-Sperre (COOLDOWN), neuer Versuch in %ss',
                            task.name, COOLDOWN_RETRY)
                self.schedule()
                return
            ok = False
        self._cooldowns.pop(task.name, None)
        if ok:
            self._failures.pop(task.name, None)
            if task.guard:
                self._pausedUntil[task.name] = self._clock() + task.guard
            self.schedule(delay=AFTER_ACTION_DELAY)
        else:
            failures = self._failures.get(task.name, 0) + 1
            self._failures[task.name] = failures
            pause = min(PAUSE_AFTER_ERROR * 2 ** (failures - 1), MAX_ERROR_PAUSE)
            self._pausedUntil[task.name] = self._clock() + pause
            logger.warning('Dorf-Automatik: %s fehlgeschlagen - Pause %ss', task.name, pause)
            self.schedule()


g_automation = VillageAutomation()
