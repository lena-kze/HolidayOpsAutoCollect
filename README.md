## HolidayOpsAutoCollect

World-of-Tanks-Mod, der die Ressourcen der Feiertags-Ops (2027) automatisch
abholt, ohne dass das Feiertagsdorf geöffnet werden muss:

* **eigene Ressourcen** (Bereich „Ressourcen“ im Dorf)
* **Ressourcen bei den besten Freunden**, deren Abklingzeit abgelaufen ist

Dazu erledigt er auf Wunsch die übrigen Klicks im Dorf (jeweils einzeln abschaltbar):

* **Sparschwein bei Freunden:** fällige Belohnung abholen, damit verschwindet
  auch der rote Punkt am Freunde-Tab
* **Ferdinand (Redshire-Kater):** Beutel aus seinen Aufträgen öffnen
  (seine Echtgeld-Pakete werden nie gekauft)
* **Geschenkautomat:** vorhandene Münzen einwerfen (es werden nie Münzen gekauft)
* **Dorf ausbauen:** Weihnachtsbaum, Weihnachtsmarkt und Installation aufwerten,
  sobald die Ressourcen reichen
* **Deko:** leere, freigeschaltete Plätze mit einer zufälligen Dekoration der
  höchsten vorhandenen Stufe füllen (Aufgehängtes wird nie ersetzt)
* **Steves Aufgaben** abschließen, sobald genug warmer Bernstein bzw. Meteoreisen
  da ist. Jede Aufgabe erhöht die wirtschaftlichen Boni (u. a. Credits). Aufgaben,
  die Bergkristall oder reinen Smaragd kosten, kauft der Mod nie.
* **Haustier in der Garage** (ganzjährig, auch ohne Event): Geschenk abholen und
  täglichen Synergie-Klick machen

Ist der Mod **Pet Auto Claim** (`gravity.pet_gift_auto_claim`) installiert, macht
der Haustier-Geschenke, Synergie und Ferdinands Beutel. Dieser Mod erkennt das und
hält sich bei diesen Punkten komplett raus, damit nie zwei Mods dasselbe abholen.

Geprüft wird beim **Login**, bei **jeder Rückkehr in die Garage** und per Timer
zum nächsten Abklingzeit-Ende (z. B. **Tageswechsel**, während du in der Garage
bist). Es kommen die normalen Meldungen des Spiels unten rechts
(„Ressourcen gesammelt“ bzw. „Ressourcen bei *Freund* gesammelt“).

* reiner Python-Mod, **keine ersetzten Spielressourcen und kein Method-Patching**:
  der Mod hört nur auf `g_playerEvents` und ruft dieselben Funktionen auf,
  die auch die Buttons im Feiertagsdorf benutzen
* verträgt sich mit HolidayOpsFastTransitions, DistanceMarker-Plus,
  AltMinimapVehiclenames und allen anderen Mods, weil er nichts im Spiel verändert
* ohne Event (kein `holiday_ops`-Paket) holt er nur noch das Haustier-Geschenk ab
* einstellbar über den Mod-Konfigurator (izeberg ModsSettingsAPI, optional) oder per `config.json`

### Einstellungen

* **An/Aus:** Schalter des Mod-Konfigurators
* **Eigene Ressourcen abholen** (Standard: an)
* **Ressourcen bei Freunden abholen** (Standard: an)
* **Sparschwein-Belohnung bei Freunden abholen** (Standard: an)
* **Ferdinands Beutel öffnen** (Standard: an)
* **Münzen im Geschenkautomaten einsetzen** (Standard: an)
* **Baum, Markt und Installation aufwerten** (Standard: an): ohne Bestätigungsdialog,
  das Objekt mit der niedrigsten Stufe zuerst
* **Leere Deko-Plätze automatisch füllen** (Standard: an). Deko hat im Spiel keine
  eigene Stufe, „Stufe“ ist hier die Herkunft, seltenste zuerst:
  Adventskalender → große Kisten → Steve → Ferdinand → Aufwerten
* **Steves Aufgaben automatisch mit Bernstein / Meteoreisen abschließen** (Standard: an):
  kauft immer die nächste freigeschaltete Aufgabe ohne Bestätigungsdialog, danach kommt
  die normale Systemnachricht des Spiels
* **Haustier: Geschenk und täglichen Synergie-Klick abholen** (Standard: an), nur aktiv,
  wenn Pet Auto Claim nicht installiert ist

Solange du selbst im Feiertagsdorf bist, wartet die Dorf-Automatik und legt los, sobald
du wieder in der Garage bist. So kommt sie dir nicht in die Quere. Das Ressourcen-Sammeln
läuft trotzdem.

Reihenfolge, wenn mehreres gleichzeitig ansteht: Beutel → Sparschwein → Automat →
Aufwerten → Deko → Steves Aufgaben → Haustier. Aufwerten kommt also vor Steves Aufgaben, falls
beide dieselbe Ressource brauchen.

Config-Datei: `[WoT]/mods/configs/HolidayOpsAutoCollect/config.json`

```json
{
    "buyQuests": true,
    "claimPetGifts": true,
    "claimPiggyBank": true,
    "collectFriends": true,
    "collectOwn": true,
    "enabled": true,
    "hangDecorations": true,
    "openSacks": true,
    "upgradeObjects": true,
    "useGiftMachine": true
}
```

### Installation

`HolidayOpsAutoCollect_X.wotmod` nach `[WoT]/mods/[Spielversion]/` kopieren.
Für das Einstellungsmenü wird `izeberg.modssettingsapi` benötigt (z. B. aus Aslains Modpack).

### Bauen

Voraussetzungen (Windows): Python 3 und Python 2.7 über den `py`-Launcher.

```powershell
py -3 tools\build.py            # Tests + Build nach build\
py -3 tools\build.py --install  # zusätzlich ins neueste mods\<Version>\ und Aslains Custom_mods kopieren
```

Technische Details: [docs/TECHNIK.md](docs/TECHNIK.md)
