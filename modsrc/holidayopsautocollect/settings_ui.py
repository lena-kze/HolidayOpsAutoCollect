# Einstellungsseite im Mod-Konfigurator (izeberg ModsSettingsAPI, optional).
# An/Aus = Schalter des Konfigurators, dazu ein Haken je Automatik:
# links Ressourcen / Freunde / Ferdinand / Automat, rechts Dorf-Ausbau und
# Steves Aufgaben.

import logging

from holidayopsautocollect import MOD_ID, MOD_NAME
from holidayopsautocollect.config import g_config
from holidayopsautocollect.translations import tr

logger = logging.getLogger(__name__)

_KEYS = ('enabled', 'collectOwn', 'collectFriends', 'claimPiggyBank', 'openSacks', 'useGiftMachine',
         'upgradeObjects', 'hangDecorations', 'buyQuests', 'claimPetGifts',
         'hideAllDots', 'hideFriendsDot', 'hideChallengeDot', 'hideDecorationDot')

_syncing = [False]


def _tooltip(header, body):
    return '{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def toMsaSettings(values):
    return dict((key, values[key]) for key in _KEYS)


def fromMsaSettings(settings):
    return dict((key, bool(settings[key])) for key in _KEYS if key in settings)


def _checkbox(key, values):
    return {'type': 'CheckBox', 'text': tr(key), 'varName': key, 'value': values[key],
            'tooltip': _tooltip(tr(key), tr(key + '_tip'))}


def buildTemplate(values):
    msa = toMsaSettings(values)
    return {
        'modDisplayName': MOD_NAME,
        'enabled': msa['enabled'],
        'column1': [
            {'type': 'Label', 'text': tr('section')},
            _checkbox('collectOwn', msa),
            _checkbox('collectFriends', msa),
            _checkbox('claimPiggyBank', msa),
            {'type': 'Label', 'text': tr('rewards_section')},
            _checkbox('openSacks', msa),
            _checkbox('useGiftMachine', msa),
            {'type': 'Label', 'text': tr('dots_section')},
            _checkbox('hideAllDots', msa),
            _checkbox('hideFriendsDot', msa),
            _checkbox('hideChallengeDot', msa),
            _checkbox('hideDecorationDot', msa),
        ],
        'column2': [
            {'type': 'Label', 'text': tr('village_section')},
            _checkbox('upgradeObjects', msa),
            _checkbox('hangDecorations', msa),
            {'type': 'Label', 'text': tr('quests_section')},
            _checkbox('buyQuests', msa),
            {'type': 'Label', 'text': tr('pet_section')},
            _checkbox('claimPetGifts', msa),
        ],
    }


def onModSettingsChanged(linkage, newSettings):
    if linkage != MOD_ID or _syncing[0]:
        return
    try:
        g_config.update(fromMsaSettings(newSettings))
        from holidayopsautocollect.automation import g_automation
        g_automation.schedule()
        from holidayopsautocollect.red_dots import g_redDots
        g_redDots.sync()
    except Exception:
        logger.error('Einstellungen aus dem Menue nicht uebernommen', exc_info=True)


def register(api):
    api.setModTemplate(MOD_ID, buildTemplate(g_config.values), onModSettingsChanged)
    # config.json gewinnt: Menue auf den Stand der Datei bringen.
    _syncing[0] = True
    try:
        api.updateModSettings(MOD_ID, toMsaSettings(g_config.values))
    finally:
        _syncing[0] = False
    logger.info('Einstellungsseite registriert')
