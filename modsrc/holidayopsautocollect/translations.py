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
        'claimPiggyBank': u'Sparschwein-Belohnung bei Freunden abholen',
        'claimPiggyBank_tip': u'Das Sammeln bei Freunden füllt das Sparschwein im Freunde-Tab. '
                              u'Ist eine Belohnung fällig, wird sie automatisch abgeholt, '
                              u'damit verschwindet auch der rote Punkt am Freunde-Tab.',
        'rewards_section': u'Ferdinand und Geschenkautomat',
        'openSacks': u'Ferdinands Beutel öffnen',
        'openSacks_tip': u'Für jeden erledigten Auftrag von Ferdinand (Redshire-Kater) gibt es einen Beutel. '
                         u'Liegen Beutel bereit, werden sie automatisch geöffnet, die Belohnung kommt unten rechts.<br/>'
                         u'Ferdinands Pakete (Echtgeld) werden nie gekauft.<br/>'
                         u'Ist der Mod „Pet Auto Claim“ installiert, öffnet der die Beutel; dann hält sich '
                         u'dieser Mod raus.',
        'useGiftMachine': u'Münzen im Geschenkautomaten einsetzen',
        'useGiftMachine_tip': u'Vorhandene Münzen werden automatisch in den Geschenkautomaten geworfen, '
                              u'eine nach der anderen. Münzen kauft der Mod nur, wenn „Münzen automatisch '
                              u'kaufen“ an ist.<br/>'
                              u'Solange du selbst im Dorf bist, wartet der Mod.',
        'buyCoins': u'Münzen automatisch kaufen',
        'buyCoins_tip': u'Ist keine Münze mehr da, kauft der Mod eine neue und wirft sie in den '
                        u'Geschenkautomaten, eine nach der anderen. Braucht „Münzen im Geschenkautomaten '
                        u'einsetzen“.<br/><br/>'
                        u'Bezahlt wird nur mit Überschuss: Von jeder Ressource bleibt immer so viel übrig, '
                        u'wie die nächste Stufe von Baum, Markt und Installation und Steves nächste Aufgabe '
                        u'kosten. Es zahlt die Ressource, von der am meisten übrig ist.<br/><br/>'
                        u'Standard: aus.',
        'village_section': u'Dorf automatisch ausbauen',
        'upgradeObjects': u'Baum, Markt und Installation aufwerten',
        'upgradeObjects_tip': u'Sobald die Ressourcen für die nächste Stufe reichen, wird '
                              u'Weihnachtsbaum, Weihnachtsmarkt oder Installation aufgewertet '
                              u'(ohne Bestätigungsdialog, die niedrigste Stufe zuerst).',
        'hangDecorations': u'Leere Deko-Plätze automatisch füllen',
        'hangDecorations_tip': u'Hängt in jeden leeren, freigeschalteten Platz eine zufällige Dekoration '
                               u'der höchsten vorhandenen Stufe (Adventskalender, große Kisten, Steve, '
                               u'Ferdinand, Aufwerten). Bereits aufgehängte Deko wird nie ersetzt.',
        'quests_section': u'Aufgaben von Steve',
        'buyQuests': u'Automatisch mit Bernstein / Meteoreisen abschließen',
        'buyQuests_tip': u'Sobald genug warmer Bernstein oder Meteoreisen da ist, wird die nächste '
                         u'Aufgabe von Steve automatisch abgeschlossen (ohne Bestätigungsdialog). '
                         u'Jede Aufgabe erhöht die wirtschaftlichen Boni, z.B. Credits.<br/>'
                         u'Aufgaben, die Bergkristall oder reinen Smaragd kosten, werden nie automatisch gekauft.',
        'pet_section': u'Haustier in der Garage',
        'claimPetGifts': u'Geschenk und täglichen Synergie-Klick abholen',
        'claimPetGifts_tip': u'Holt das Geschenk deines Haustiers ab, sobald es bereitliegt (ohne Fenster, '
                             u'die Belohnung kommt unten rechts), und macht den täglichen Klick für Synergie. '
                             u'Funktioniert das ganze Jahr.<br/>'
                             u'Ist der Mod „Pet Auto Claim“ installiert, übernimmt der das; dann hält sich '
                             u'dieser Mod raus.',
        'dots_section': u'Rote Punkte im Feiertagsdorf ausblenden',
        'hideAllDots': u'Alle',
        'hideAllDots_tip': u'Blendet alle roten Punkte im Feiertagsdorf aus (Freunde, Herausforderungen, '
                           u'neue Dekorationen), egal wie die einzelnen Schalter stehen.<br/>'
                           u'Nur die Anzeige: Am Status im Spiel ändert sich nichts. Schaltest du es wieder aus, '
                           u'sind die Punkte zurück, falls dort noch etwas ansteht.<br/>'
                           u'Wirkt beim nächsten Öffnen des Dorfs.',
        'hideFriendsDot': u'Freunde',
        'hideFriendsDot_tip': u'Blendet den roten Punkt am Tab „Freunde“ aus (offene Sparschwein-Belohnung, '
                              u'Erinnerung bei fehlenden Freunden).<br/>Wirkt beim nächsten Öffnen des Dorfs.',
        'hideChallengeDot': u'Herausforderungen (Steve, Ferdinand)',
        'hideChallengeDot_tip': u'Blendet die roten Punkte am Tab „Herausforderungen“ und an den Unterseiten '
                                u'für Steves Aufträge und Ferdinand aus.<br/>Wirkt beim nächsten Öffnen des Dorfs.',
        'hideDecorationDot': u'Neue Dekorationen',
        'hideDecorationDot_tip': u'Blendet die roten Punkte für neue Dekorationen am Tab „Dorf“ sowie an Baum, '
                                 u'Markt und Installation aus. Die Markierung an der einzelnen Deko bleibt.<br/>'
                                 u'Wirkt beim nächsten Öffnen des Dorfs.',
        'petGift_header': u'Haustiergeschenk abgeholt',
        'petGift_text': u'Das Geschenk deines Haustiers wurde abgeholt.',
        'transitions_section': u'Übergänge im Feiertagsdorf',
        'fastTransitions': u'Schnellere Kamerafahrten',
        'fastTransitions_tip': u'Beschleunigt die Kamerafahrten zwischen den Bereichen des Dorfs (Baum, '
                               u'Installation, Feldküche, Geschenkautomat …), in Steves Aufgabenmenü und auf '
                               u'dem Marktplatz. Die untere Leiste (Dekorationsplätze, Stufe steigern) '
                               u'erscheint entsprechend schneller.<br/>'
                               u'Früher der eigene Mod HolidayOpsFastTransitions.',
        'transitionSpeed': u'Tempo (1x = Original, 11x = Sofort)',
        'transitionSpeed_tip': u'Wie schnell die Kamera zwischen den Bereichen der Wintergarage wechselt.<br/>'
                               u'1x = Originalgeschwindigkeit<br/>'
                               u'1,5x bis 10x = Kamerafahrt entsprechend schneller<br/>'
                               u'11x = Sofort: die Kamera springt ohne Fahrt zum Ziel',
        'credits': u'Von Lena_Kze in Deutschland gemacht. <3',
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
        'claimPiggyBank': u'Claim piggy bank reward from friends',
        'claimPiggyBank_tip': u'Collecting at friends fills the piggy bank on the Friends tab. '
                              u'When a reward is due it is claimed automatically, '
                              u'which also removes the red dot on the Friends tab.',
        'rewards_section': u'Ferdinand and gift machine',
        'openSacks': u"Open Ferdinand's sacks",
        'openSacks_tip': u"Every completed task of Ferdinand (the Redshire cat) gives a sack. "
                         u'Ready sacks are opened automatically, the reward appears bottom right.<br/>'
                         u"Ferdinand's bundles (real money) are never bought.<br/>"
                         u'If the mod "Pet Auto Claim" is installed, it opens the sacks and this mod '
                         u'stays out of it.',
        'useGiftMachine': u'Use coins in the gift machine',
        'useGiftMachine_tip': u'Coins you already have are put into the gift machine automatically, '
                              u'one by one. Coins are only bought if "Buy coins automatically" is on.<br/>'
                              u'Nothing happens while you are in the village yourself.',
        'buyCoins': u'Buy coins automatically',
        'buyCoins_tip': u'When no coin is left, the mod buys a new one and puts it into the gift machine, '
                        u'one by one. Needs "Use coins in the gift machine".<br/><br/>'
                        u'Only surplus is spent: of every resource, enough always stays for the next level '
                        u'of tree, market and installation and for Steve\'s next task. The resource with the '
                        u'largest surplus pays.<br/><br/>'
                        u'Default: off.',
        'village_section': u'Upgrade the village automatically',
        'upgradeObjects': u'Upgrade tree, market and installation',
        'upgradeObjects_tip': u'As soon as you have enough resources for the next level, the '
                              u'holiday tree, holiday market or installation is upgraded '
                              u'(no confirmation dialog, lowest level first).',
        'hangDecorations': u'Fill empty decoration slots automatically',
        'hangDecorations_tip': u'Places a random decoration of the highest available tier (advent calendar, '
                               u'big boxes, Steve, Ferdinand, upgrades) into every empty unlocked slot. '
                               u'Decorations already placed are never replaced.',
        'quests_section': u"Steve's tasks",
        'buyQuests': u'Complete automatically with amber / meteoric iron',
        'buyQuests_tip': u"As soon as you have enough warm amber or meteoric iron, Steve's next task "
                         u'is completed automatically (no confirmation dialog). '
                         u'Every task raises the economic bonuses, e.g. credits.<br/>'
                         u'Tasks that cost rock crystal or pure emerald are never bought automatically.',
        'pet_section': u'Pet in the garage',
        'claimPetGifts': u'Claim gift and daily synergy click',
        'claimPetGifts_tip': u"Claims your pet's gift as soon as it is ready (no window, the reward "
                             u'appears bottom right) and does the daily synergy click. Works all year.<br/>'
                             u'If the mod "Pet Auto Claim" is installed, it does this and this mod '
                             u'stays out of it.',
        'dots_section': u'Hide red dots in the holiday village',
        'hideAllDots': u'All',
        'hideAllDots_tip': u'Hides all red dots in the holiday village (friends, challenges, new decorations), '
                           u'regardless of the single switches.<br/>'
                           u'Display only: nothing changes in the game. Switch it off and the dots are back '
                           u'if something is still pending.<br/>'
                           u'Takes effect the next time you open the village.',
        'hideFriendsDot': u'Friends',
        'hideFriendsDot_tip': u'Hides the red dot on the Friends tab (unclaimed piggy bank reward, '
                              u'reminder when you have no friends).<br/>Takes effect the next time you open the village.',
        'hideChallengeDot': u'Challenges (Steve, Ferdinand)',
        'hideChallengeDot_tip': u"Hides the red dots on the Challenges tab and on the pages for Steve's tasks "
                                u'and Ferdinand.<br/>Takes effect the next time you open the village.',
        'hideDecorationDot': u'New decorations',
        'hideDecorationDot_tip': u'Hides the red dots for new decorations on the Village tab and on tree, market '
                                 u'and installation. The mark on the decoration itself stays.<br/>'
                                 u'Takes effect the next time you open the village.',
        'petGift_header': u'Pet gift claimed',
        'petGift_text': u"Your pet's gift has been claimed.",
        'transitions_section': u'Transitions in the holiday village',
        'fastTransitions': u'Faster camera transitions',
        'fastTransitions_tip': u'Speeds up the camera between the areas of the village (tree, installation, '
                               u'field kitchen, gift machine ...), in Steve\'s task menu and on the marketplace. '
                               u'The bottom bar (decoration slots, level up) appears that much faster.<br/>'
                               u'Formerly the separate mod HolidayOpsFastTransitions.',
        'transitionSpeed': u'Speed (1x = original, 11x = instant)',
        'transitionSpeed_tip': u'How fast the camera moves between the areas of the holiday garage.<br/>'
                               u'1x = original speed<br/>'
                               u'1.5x to 10x = camera flight that much faster<br/>'
                               u'11x = instant: the camera jumps straight to the target',
        'credits': u'Von Lena_Kze in Deutschland gemacht. <3',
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
