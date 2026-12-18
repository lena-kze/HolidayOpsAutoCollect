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
#   buyCoins        Muenzen fuer den Automaten automatisch kaufen (Standard:
#                   aus; nur aus Ressourcen-Ueberschuss, siehe automation.py)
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
#   fastTransitions schnellere Kamerafahrten und untere Leiste im Dorf
#   transitionSpeed Tempo: 1.0 = Original, 1.5..10.0 = schneller, 11.0 = Sofort
#                   (frueher eigener Mod HolidayOpsFastTransitions; dessen
#                   config.json wird beim ersten Start uebernommen)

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
    'buyCoins': False,
    'upgradeObjects': True,
    'hangDecorations': True,
    'buyQuests': True,
    'claimPetGifts': True,
    'hideAllDots': False,
    'hideFriendsDot': False,
    'hideChallengeDot': False,
    'hideDecorationDot': False,
    'fastTransitions': True,
    'transitionSpeed': 3.0,
}

SPEED_KEY = 'transitionSpeed'
SPEED_MIN = 1.0
SPEED_INSTANT = 11.0
SPEED_MAX = SPEED_INSTANT
SPEED_STEP = 0.5

# Alter Einzel-Mod, dessen Funktion hier aufgegangen ist
LEGACY_TRANSITIONS_PATH = os.path.join('mods', 'configs', 'HolidayOpsFastTransitions', 'config.json')


def _toBool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _toSpeed(value, default):
    try:
        speed = float(value)
    except (TypeError, ValueError):
        return default
    if speed != speed:  # NaN
        return default
    speed = max(SPEED_MIN, min(SPEED_MAX, speed))
    # auf Slider-Raster runden, damit Menue und Datei uebereinstimmen
    return round(speed / SPEED_STEP) * SPEED_STEP


def sanitize(raw):
    """Liefert ein vollstaendiges, gueltiges Settings-Dict."""
    raw = raw if isinstance(raw, dict) else {}
    values = dict((key, _toBool(raw.get(key), default)) for key, default in DEFAULTS.items()
                  if key != SPEED_KEY)
    values[SPEED_KEY] = _toSpeed(raw.get(SPEED_KEY), DEFAULTS[SPEED_KEY])
    return values


def legacyTransitions(path=LEGACY_TRANSITIONS_PATH):
    """Werte aus der config.json von HolidayOpsFastTransitions oder {}."""
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, 'r') as f:
            raw = json.load(f)
    except Exception:
        logger.warning('Alte Einstellungen von HolidayOpsFastTransitions unlesbar', exc_info=True)
        return {}
    if not isinstance(raw, dict):
        return {}
    result = {}
    if 'enabled' in raw:
        result['fastTransitions'] = raw['enabled']
    speed = raw.get('speed')
    if raw.get('mode') == 'instant':
        speed = SPEED_INSTANT
    if speed is not None:
        result[SPEED_KEY] = speed
    return result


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

    # --- Uebergaenge im Dorf -------------------------------------------------
    def transitionsOn(self):
        return self.isOn('fastTransitions')

    def transitionsInstant(self):
        return self.transitionsOn() and self.values[SPEED_KEY] >= SPEED_INSTANT

    def transitionFactor(self):
        """Multiplikator fuer die Flugdauer (1.0 = unveraendert)."""
        if not self.transitionsOn() or self.transitionsInstant():
            return 1.0
        return 1.0 / self.values[SPEED_KEY]

    def describe(self):
        return ' '.join('%s=%s' % (key, self.values[key]) for key in sorted(self.values))

    def load(self, legacyPath=LEGACY_TRANSITIONS_PATH):
        raw = None
        if os.path.isfile(self.path):
            try:
                with open(self.path, 'r') as f:
                    raw = json.load(f)
            except Exception:
                logger.warning('config.json unlesbar, verwende Standardwerte', exc_info=True)
        if not (isinstance(raw, dict) and SPEED_KEY in raw):
            # Erster Start nach dem Zusammenlegen: Tempo aus dem alten Mod
            legacy = legacyTransitions(legacyPath)
            if legacy:
                raw = dict(raw) if isinstance(raw, dict) else {}
                raw.update(legacy)
                logger.info('Einstellungen von HolidayOpsFastTransitions uebernommen: %s', legacy)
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
