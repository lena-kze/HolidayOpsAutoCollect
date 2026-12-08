# -*- coding: utf-8 -*-
# Texte fuer das Einstellungsmenue (Deutsch fuer DE-Client, sonst Englisch).

_TEXTS = {
    'de': {
        'section': u'Ressourcen automatisch abholen (Login / Garage)',
        'collectOwn': u'Eigene Ressourcen abholen',
        'collectOwn_tip': u'Holt die Ressourcen im Feiertagsdorf ab, sobald sie bereitliegen: '
                          u'beim Login, bei jeder Rückkehr in die Garage und beim Tageswechsel.<br/>'
                          u'Das Dorf muss dafür nicht geöffnet werden, die Meldung kommt unten rechts.',
        'collectFriends': u'Ressourcen bei Freunden abholen',
        'collectFriends_tip': u'Holt bei allen besten Freunden die Ressourcen ab, deren Abklingzeit '
                              u'abgelaufen ist, ohne ihre Garage zu öffnen.<br/>'
                              u'Für jeden Freund kommt die normale Meldung des Spiels.',
    },
    'en': {
        'section': u'Collect resources automatically (login / garage)',
        'collectOwn': u'Collect own resources',
        'collectOwn_tip': u'Collects the holiday village resources as soon as they are ready: '
                          u'on login, whenever you return to the garage and at the daily reset.<br/>'
                          u'No need to open the village, the notification appears bottom right.',
        'collectFriends': u'Collect resources from friends',
        'collectFriends_tip': u'Collects the resources of every best friend whose cooldown has ended, '
                              u'without opening their garage.<br/>'
                              u'The game shows its usual notification for each friend.',
    },
}

_lang = [None]


def _language():
    if _lang[0] is None:
        try:
            from helpers import getClientLanguage
            _lang[0] = 'de' if getClientLanguage().lower().startswith('de') else 'en'
        except Exception:
            _lang[0] = 'en'
    return _lang[0]


def tr(key, lang=None):
    texts = _TEXTS.get(lang or _language(), _TEXTS['en'])
    return texts.get(key, _TEXTS['en'].get(key, key))
