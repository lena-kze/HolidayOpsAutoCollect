# HolidayOpsAutoCollect - sammelt die Feiertagsressourcen automatisch ein und
# schliesst auf Wunsch Steves Aufgaben mit Bernstein/Meteoreisen ab.
#
# Ansatz: kein Method-Patching. Der Mod hoert nur auf g_playerEvents
# (Garage angezeigt / Schlacht / Verbindung getrennt) und ruft danach
# dieselben Spiel-Funktionen auf, die auch die Buttons im Feiertagsdorf
# benutzen. Siehe docs/TECHNIK.md.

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
            self.__startQuestBuyer()
            self.__registerSettingsSafely()
            self.__inited = True
            logger.info('%s initialisiert (%s)', MOD_NAME, g_config.describe())
        except Exception:
            logger.error('%s: Fehler bei der Initialisierung', MOD_NAME, exc_info=True)

    def fini(self):
        try:
            from holidayopsautocollect.collector import g_collector
            g_collector.stop()
            from holidayopsautocollect.quest_buyer import g_questBuyer
            g_questBuyer.stop()
        except Exception:
            logger.error('%s: Fehler beim Beenden', MOD_NAME, exc_info=True)
        self.__inited = False

    @staticmethod
    def __startQuestBuyer():
        # eigenstaendig: faellt der Auto-Kauf aus, sammelt der Mod trotzdem
        try:
            from holidayopsautocollect.quest_buyer import g_questBuyer
            g_questBuyer.start()
        except Exception:
            logger.error('%s: Auto-Kauf nicht gestartet', MOD_NAME, exc_info=True)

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
