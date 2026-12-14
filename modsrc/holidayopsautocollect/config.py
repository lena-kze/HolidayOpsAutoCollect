# Konfiguration: mods/configs/HolidayOpsAutoCollect/config.json
#
# Die Datei ist die einzige Quelle der Wahrheit; das Einstellungsmenue
# (ModsSettingsAPI) liest und schreibt sie nur.
#
#   enabled         Mod an/aus
#   collectOwn      eigene Ressourcen (Bereich "Ressourcen" im Dorf) abholen
#   collectFriends  Ressourcen bei den besten Freunden abholen
#   claimPiggyBank  Sparschwein-Belohnung im Freunde-Tab abholen
#   openSacks       Ferdinands Beutel oeffnen
#   useGiftMachine  vorhandene Muenzen in den Geschenkautomaten werfen
#   upgradeObjects  Baum / Markt / Installation aufwerten
#   hangDecorations leere Deko-Plaetze automatisch fuellen
#   buyQuests       Steves Aufgaben automatisch mit Bernstein/Meteoreisen
#                   abschliessen
#   claimPetGifts   Haustier in der Garage: Geschenk + Synergie-Klick
#                   (nur, wenn "Pet Auto Claim" nicht installiert ist)
#   hideAllDots     alle roten Punkte im Feiertagsdorf ausblenden
#   hideFriendsDot / hideChallengeDot / hideDecorationDot
#                   roten Punkt am jeweiligen Tab im Feiertagsdorf ausblenden
#                   (Standard: aus; nur Anzeige, der Status im Spiel bleibt)

import json
import logging
import os

logger = logging.getLogger(__name__)

CONFIG_DIR = os.path.join('mods', 'configs', 'HolidayOpsAutoCollect')
CONFIG_PATH = os.path.join(CONFIG_DIR, 'config.json')

DEFAULTS = {
    'enabled': True,
    'collectOwn': True,
    'collectFriends': True,
    'claimPiggyBank': True,
    'openSacks': True,
    'useGiftMachine': True,
    'upgradeObjects': True,
    'hangDecorations': True,
    'buyQuests': True,
    'claimPetGifts': True,
    'hideAllDots': False,
    'hideFriendsDot': False,
    'hideChallengeDot': False,
    'hideDecorationDot': False,
}


def _toBool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def sanitize(raw):
    """Liefert ein vollstaendiges, gueltiges Settings-Dict."""
    raw = raw if isinstance(raw, dict) else {}
    return dict((key, _toBool(raw.get(key), default)) for key, default in DEFAULTS.items())


class Config(object):

    def __init__(self, path=CONFIG_PATH):
        self.path = path
        self.values = dict(DEFAULTS)

    @property
    def enabled(self):
        return self.values['enabled']

    @property
    def collectOwn(self):
        return self.enabled and self.values['collectOwn']

    @property
    def collectFriends(self):
        return self.enabled and self.values['collectFriends']

    @property
    def buyQuests(self):
        return self.isOn('buyQuests')

    def isOn(self, key):
        return self.enabled and bool(self.values.get(key))

    def describe(self):
        return ' '.join('%s=%s' % (key, self.values[key]) for key in sorted(self.values))

    def load(self):
        raw = None
        if os.path.isfile(self.path):
            try:
                with open(self.path, 'r') as f:
                    raw = json.load(f)
            except Exception:
                logger.warning('config.json unlesbar, verwende Standardwerte', exc_info=True)
        self.values = sanitize(raw)
        if raw != self.values:
            self.save()
        return self.values

    def update(self, newValues):
        merged = dict(self.values)
        merged.update(newValues or {})
        self.values = sanitize(merged)
        self.save()
        logger.info('Einstellungen geaendert: %s', self.describe())

    def save(self):
        try:
            folder = os.path.dirname(self.path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            with open(self.path, 'w') as f:
                json.dump(self.values, f, indent=4, sort_keys=True)
        except Exception:
            logger.error('config.json konnte nicht geschrieben werden', exc_info=True)


g_config = Config()
