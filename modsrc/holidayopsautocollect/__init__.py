# HolidayOpsAutoCollect - der Feiertags-Mod von Lena_Kze. Sammelt die
# Feiertagsressourcen automatisch ein und erledigt auf Wunsch die uebrigen
# Klicks im Dorf: Ferdinands Beutel, Sparschwein, Geschenkautomat (auch
# Muenzkauf), Aufwerten, Deko, Steves Aufgaben, Haustier. Dazu schnellere
# Kamerafahrten im Dorf (frueher eigener Mod HolidayOpsFastTransitions).
#
# Ansatz: Die Automatik hoert nur auf g_playerEvents (Garage angezeigt /
# Schlacht / Verbindung getrennt) und ruft danach dieselben Spiel-Funktionen
# auf, die auch die Buttons im Feiertagsdorf benutzen. Method-Patching nur an
# zwei Stellen: die Schalter fuer die roten Punkte (red_dots.py, nur solange
# einer an ist) und die Uebergaenge (transitions.py / transitions_bar.py,
# drei Kamera-Methoden + eine Methode der Dorf-Ansicht). Siehe docs/TECHNIK.md.

import logging

logger = logging.getLogger(__name__)

MOD_NAME = 'HolidayOpsAutoCollect'
MOD_ID = 'com.github.lena.holidayopsautocollect'


class HolidayOpsAutoCollectMod(object):

    def __init__(self):
        self.__inited = False

    def init(self):
        if self.__inited:
            return
        try:
            from holidayopsautocollect.config import g_config
            g_config.load()
            from holidayopsautocollect.collector import g_collector
            g_collector.start()
            self.__startAutomation()
            self.__syncRedDots()
            self.__runSafely('Kamera-Hooks', self.__installTransitions)
            self.__runSafely('Leisten-Hook', self.__installTransitionBar)
            self.__registerSettingsSafely()
            self.__inited = True
            logger.info('%s initialisiert (%s)', MOD_NAME, g_config.describe())
        except Exception:
            logger.error('%s: Fehler bei der Initialisierung', MOD_NAME, exc_info=True)

    def fini(self):
        try:
            from holidayopsautocollect.collector import g_collector
            g_collector.stop()
            from holidayopsautocollect.automation import g_automation
            g_automation.stop()
            from holidayopsautocollect.red_dots import g_redDots
            g_redDots.uninstall()
            from holidayopsautocollect import transitions, transitions_bar
            transitions_bar.uninstall()
            transitions.uninstall()
        except Exception:
            logger.error('%s: Fehler beim Beenden', MOD_NAME, exc_info=True)
        self.__inited = False

    @staticmethod
    def __startAutomation():
        # eigenstaendig: faellt die Dorf-Automatik aus, sammelt der Mod trotzdem
        try:
            from holidayopsautocollect.automation import g_automation
            g_automation.start()
        except Exception:
            logger.error('%s: Dorf-Automatik nicht gestartet', MOD_NAME, exc_info=True)

    @staticmethod
    def __runSafely(label, func):
        # Jeder Teil fuer sich: faellt einer weg, laufen die anderen weiter.
        try:
            func()
        except Exception:
            logger.error('%s: %s nicht gestartet', MOD_NAME, label, exc_info=True)

    @staticmethod
    def __installTransitions():
        from holidayopsautocollect import transitions
        transitions.install()

    @staticmethod
    def __installTransitionBar():
        from holidayopsautocollect import transitions_bar
        transitions_bar.install()

    @staticmethod
    def __syncRedDots():
        try:
            from holidayopsautocollect.red_dots import g_redDots
            g_redDots.sync()
        except Exception:
            logger.error('%s: Schalter fuer rote Punkte nicht aktiv', MOD_NAME, exc_info=True)

    @staticmethod
    def __registerSettingsSafely():
        try:
            from gui.modsSettingsApi import g_modsSettingsApi
        except ImportError:
            logger.info('%s: ModsSettingsAPI nicht gefunden, nur config.json aktiv', MOD_NAME)
            return
        except Exception:
            logger.warning('%s: ModsSettingsAPI fehlerhaft, ignoriert', MOD_NAME, exc_info=True)
            return
        if g_modsSettingsApi is None:
            return
        from holidayopsautocollect import settings_ui
        settings_ui.register(g_modsSettingsApi)


g_mod = HolidayOpsAutoCollectMod()
