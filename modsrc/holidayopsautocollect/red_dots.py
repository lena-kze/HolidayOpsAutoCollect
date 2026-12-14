# Rote Punkte an den Tabs des Feiertagsdorfs ausblenden (ein Schalter fuer
# alle und je Bereich einer, Standard: aus). Nur die Anzeige: der Status im
# Spiel ("gesehen", offene Belohnung) bleibt unveraendert. Schalter aus =
# Punkt ist beim naechsten Oeffnen wieder da, falls noch etwas ansteht.
#
# Woher die Punkte kommen (holiday_ops/gui/impl/tabs_controller.py): jede Tab-
# Leiste hat einen TabsController, dessen mit @tabUpdateFunc markierte
# Funktionen viewModel.setUnseenCount(...) setzen. TabsController.__init__
# sammelt diese Funktionen bei jedem Oeffnen des Dorfs ueber die Klasse ein.
#
# Einziger Eingriff des Mods ins Spiel: Ist mindestens ein Schalter an, ersetzt
# er die betroffenen Funktionen in ihrer Klasse durch eine Huelle. Die ruft das
# Original auf, gibt ihm aber - nur wenn der Schalter an ist - ein Tab-Modell,
# bei dem setUnseenCount immer "kein Punkt" setzt. Alles andere bleibt gleich.
# Sind alle Schalter aus, stellt der Mod die Originale wieder her.
# Aenderungen wirken beim naechsten Oeffnen des Dorfs.

import logging

logger = logging.getLogger(__name__)

# Schalter -> [(Klasse, Funktion)]
TARGETS = (
    ('hideFriendsDot', (('HOMainTabsController', '_updateFriends'),)),
    ('hideChallengeDot', (('HOMainTabsController', '_updateChallenge'),
                          ('ChallengeTabsController', '_updateTournament'),
                          ('ChallengeTabsController', '_updateSackOwner'))),
    ('hideDecorationDot', (('HOMainTabsController', '_updateGlade'),
                           ('GladeTabsController', '_updateFir'),
                           ('GladeTabsController', '_updateFair'),
                           ('GladeTabsController', '_updateInstallation'))),
)
ALL_KEY = 'hideAllDots'
KEYS = (ALL_KEY,) + tuple(key for key, _ in TARGETS)
_MARK = '_hoacRedDotOriginal'


def _getConfig():
    from holidayopsautocollect.config import g_config
    return g_config


class NoDotModel(object):
    """Tab-Modell, bei dem der rote Punkt immer aus bleibt."""
    __slots__ = ('_model',)

    def __init__(self, model):
        self._model = model

    def __getattr__(self, name):
        return getattr(self._model, name)

    def setUnseenCount(self, value):
        self._model.setUnseenCount(False)


def isHidden(key):
    config = _getConfig()
    return config.isOn(ALL_KEY) or config.isOn(key)


def _wrap(original, key):
    def patched(self, viewModel, isFirst=False):
        try:
            hide = isHidden(key)
        except Exception:
            hide = False
        return original(self, viewModel if not hide else NoDotModel(viewModel), isFirst)
    patched.tabName = original.tabName
    patched.__name__ = getattr(original, '__name__', 'patched')
    setattr(patched, _MARK, original)
    return patched


def _loadTabsModule():
    from holiday_ops.gui.impl import tabs_controller
    return tabs_controller


class RedDots(object):

    def __init__(self, loader=_loadTabsModule):
        self._loader = loader
        self._installed = False

    @property
    def installed(self):
        return self._installed

    def sync(self):
        """Huellen anbringen, wenn ein Schalter an ist, sonst entfernen."""
        config = _getConfig()
        wanted = any(config.isOn(key) for key in KEYS)
        try:
            if wanted and not self._installed:
                self._install()
            elif not wanted and self._installed:
                self.uninstall()
        except ImportError:
            pass  # kein Feiertags-Event im Client
        except Exception:
            logger.error('Rote Punkte: Umschalten fehlgeschlagen', exc_info=True)

    def _install(self):
        module = self._loader()
        done = []
        for key, targets in TARGETS:
            for clsName, funcName in targets:
                cls = getattr(module, clsName, None)
                original = cls.__dict__.get(funcName) if cls is not None else None
                if original is None or not getattr(original, 'tabName', None):
                    logger.warning('Rote Punkte: %s.%s nicht gefunden, uebersprungen', clsName, funcName)
                    continue
                if getattr(original, _MARK, None) is not None:
                    continue  # schon angebracht
                setattr(cls, funcName, _wrap(original, key))
                done.append('%s.%s' % (clsName, funcName))
        self._installed = True
        logger.info('Rote Punkte: Schalter aktiv fuer %s', ', '.join(done) or '-')

    def uninstall(self):
        if not self._installed:
            return
        self._installed = False
        try:
            module = self._loader()
        except Exception:
            return
        for _, targets in TARGETS:
            for clsName, funcName in targets:
                cls = getattr(module, clsName, None)
                current = cls.__dict__.get(funcName) if cls is not None else None
                original = getattr(current, _MARK, None)
                if original is not None:  # nur die eigene Huelle entfernen
                    setattr(cls, funcName, original)
        logger.info('Rote Punkte: Originale wiederhergestellt')


g_redDots = RedDots()
