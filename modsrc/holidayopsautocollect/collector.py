# Ablauf:
#
#   g_playerEvents.onAccountShowGUI  (Login und jede Rueckkehr in die Garage)
#     -> nach START_DELAY s check()
#        * wartet, bis Lobby/Event-Controller/Freundes-Service bereit sind
#        * holt die eigenen Ressourcen ab, wenn verfuegbar
#        * laedt die Freundesliste und holt bei jedem besten Freund ab,
#          dessen Cooldown abgelaufen ist
#     -> plant einen Timer auf das naechste Cooldown-Ende (spaetestens 1 h),
#        damit auch ein Tageswechsel waehrend des Spielens erkannt wird
#
#   g_playerEvents.onAvatarBecomePlayer (Schlacht) / onDisconnected
#     -> Timer stoppen
#
# Schutz vor Request-Spam: jedes Ziel (eigene Ressourcen / ein Freund) wird
# nach einem Versuch fuer eine Weile gesperrt, bei Fehlern laenger.

import logging

from adisp import adisp_process

logger = logging.getLogger(__name__)

START_DELAY = 4.0         # s nach dem Anzeigen der Garage
NOT_READY_DELAY = 5.0     # s bis zum naechsten Versuch, wenn die Lobby noch laedt
NOT_READY_TRIES = 12      # = max. 1 min warten
MIN_TIMER = 30.0
MAX_TIMER = 3600.0
TIMER_SLACK = 5.0         # s Puffer nach Cooldown-Ende
SUCCESS_GUARD = 120.0     # s Sperre nach erfolgreichem Abholen (bis Server-Daten synchron sind)
RETRY_INTERVAL = 600.0    # s Sperre nach einem Fehler
BUSY_TIMEOUT = 120.0      # s, falls eine Server-Antwort nie kommt

OWN = 'own'

_REMOVED = 'removed'
_COOLDOWN = 'resources_gather_cooldown'


def _cooldownLeft(data, now):
    try:
        return float(data.get(_COOLDOWN) or 0) - now
    except (TypeError, ValueError):
        return 0.0


def dueFriends(bestFriends, now):
    """spaIds der besten Freunde, deren Ressourcen abholbereit sind (Reihenfolge wie im Spiel)."""
    result = []
    for spaId, data in (bestFriends or {}).items():
        if not isinstance(data, dict) or data.get(_REMOVED):
            continue
        if _cooldownLeft(data, now) <= 0:
            try:
                result.append(int(spaId))
            except (TypeError, ValueError):
                continue
    return result


def nextFriendDelay(bestFriends, now):
    """Sekunden, bis der naechste beste Freund wieder abholbereit ist (None = keiner wartet)."""
    delays = [_cooldownLeft(data, now) for data in (bestFriends or {}).values()
              if isinstance(data, dict) and not data.get(_REMOVED)]
    delays = [d for d in delays if d > 0]
    return min(delays) if delays else None


def computeNextDelay(candidates):
    """Timer-Dauer aus den Wartezeiten (Sekunden) aller Ziele."""
    positive = [c for c in candidates if c is not None and c > 0]
    delay = min(positive) + TIMER_SLACK if positive else MAX_TIMER
    return max(MIN_TIMER, min(MAX_TIMER, delay))


class AutoCollector(object):

    def __init__(self, api=None):
        self.__api = api
        self.__started = False
        self.__timerID = None
        self.__busySince = None
        self.__blockedUntil = {}
        self.__notReadyTries = 0

    @property
    def api(self):
        if self.__api is None:
            from holidayopsautocollect.game_api import GameApi
            self.__api = GameApi()
        return self.__api

    @property
    def isBusy(self):
        return self.__busySince is not None

    @property
    def hasTimer(self):
        return self.__timerID is not None

    # --- Lebenszyklus ------------------------------------------------------
    def start(self):
        if self.__started:
            return
        if not self.api.hasEventPackage():
            logger.info('Feiertags-Ops nicht im Client - Mod bleibt inaktiv')
            return
        events = self.api.playerEvents()
        events.onAccountShowGUI += self.__onAccountShowGUI
        events.onAvatarBecomePlayer += self.__onLeaveLobby
        events.onDisconnected += self.__onDisconnected
        self.__started = True
        logger.info('Auto-Sammeln aktiv (Login / Garage)')

    def stop(self):
        if self.__started:
            events = self.api.playerEvents()
            events.onAccountShowGUI -= self.__onAccountShowGUI
            events.onAvatarBecomePlayer -= self.__onLeaveLobby
            events.onDisconnected -= self.__onDisconnected
        self.__started = False
        self.__cancelTimer()

    def __onAccountShowGUI(self, *_args, **_kwargs):
        self.__notReadyTries = 0
        self.__schedule(START_DELAY)

    def __onLeaveLobby(self, *_args, **_kwargs):
        self.__cancelTimer()

    def __onDisconnected(self, *_args, **_kwargs):
        self.__cancelTimer()
        self.__blockedUntil.clear()
        self.__busySince = None

    # --- Timer -------------------------------------------------------------
    def __schedule(self, delay):
        self.__cancelTimer()
        self.__timerID = self.api.callback(delay, self.__onTimer)

    def __cancelTimer(self):
        if self.__timerID is not None:
            self.api.cancelCallback(self.__timerID)
            self.__timerID = None

    def __onTimer(self):
        self.__timerID = None
        try:
            self.check()
        except Exception:
            logger.error('Pruefung fehlgeschlagen', exc_info=True)

    # --- Pruefung ----------------------------------------------------------
    def check(self):
        from holidayopsautocollect.config import g_config
        if not g_config.enabled:
            return
        api = self.api
        if self.isBusy:
            if api.now() - self.__busySince < BUSY_TIMEOUT:
                return
            logger.warning('Letzte Abholung ohne Antwort - wird zurueckgesetzt')
            self.__busySince = None
        if not api.isLobby():
            return
        if not api.isReady():
            self.__notReadyTries += 1
            if self.__notReadyTries <= NOT_READY_TRIES:
                self.__schedule(NOT_READY_DELAY)
            else:
                logger.warning('Garage nicht bereit - Abholung bis zum naechsten Garagenbesuch ausgesetzt')
            return
        self.__notReadyTries = 0
        if not api.isEventActive():
            logger.debug('Feiertags-Ops nicht aktiv')
            return
        self.__run(g_config.collectOwn, g_config.collectFriends)

    def __allowed(self, key, now):
        return now >= self.__blockedUntil.get(key, 0)

    def __block(self, key, success):
        self.__blockedUntil[key] = self.api.now() + (SUCCESS_GUARD if success else RETRY_INTERVAL)

    @adisp_process
    def __run(self, own, friends):
        api = self.api
        self.__busySince = api.now()
        try:
            if own and api.ownCollectAvailable() and self.__allowed(OWN, api.now()):
                logger.info('Eigene Ressourcen werden abgeholt')
                ok = yield api.collectOwn()
                self.__block(OWN, ok)
                logger.info('Eigene Ressourcen: %s', 'abgeholt' if ok else 'Fehler')
            if friends and api.isFriendServiceEnabled():
                listOk = yield api.updateFriendList()
                if listOk:
                    for spaId in dueFriends(api.bestFriends(), api.now()):
                        if not self.__allowed(spaId, api.now()):
                            continue
                        logger.info('Ressourcen bei Freund %s werden abgeholt', spaId)
                        ok = yield api.collectFriend(spaId)
                        self.__block(spaId, ok)
                        if ok:
                            api.notifyFriendCollected()
                else:
                    logger.warning('Freundesliste nicht abrufbar')
        except Exception:
            logger.error('Abholen fehlgeschlagen', exc_info=True)
        self.__busySince = None
        self.__scheduleNext(own, friends)

    def __scheduleNext(self, own, friends):
        try:
            api = self.api
            if not api.isLobby():
                return
            now = api.now()
            candidates = [until - now for until in self.__blockedUntil.values()]
            if own:
                candidates.append(api.ownCooldown())
            if friends:
                candidates.append(nextFriendDelay(api.bestFriends(), now))
            delay = computeNextDelay(candidates)
            logger.debug('Naechste Pruefung in %.0f s', delay)
            self.__schedule(delay)
        except Exception:
            logger.error('Timer konnte nicht geplant werden', exc_info=True)


g_collector = AutoCollector()
