## HolidayOpsAutoCollect

World-of-Tanks-Mod, der die Ressourcen der Feiertags-Ops (2027) automatisch
abholt, ohne dass das Feiertagsdorf geöffnet werden muss:

* **eigene Ressourcen** (Bereich „Ressourcen“ im Dorf)
* **Ressourcen bei den besten Freunden**, deren Abklingzeit abgelaufen ist

Außerdem schließt er **Steves Aufgaben automatisch ab**, sobald genug warmer
Bernstein bzw. Meteoreisen da ist, also auch direkt nach dem Abholen. Jede
Aufgabe erhöht die wirtschaftlichen Boni (u. a. Credits). Aufgaben, die
Bergkristall oder reinen Smaragd kosten, kauft der Mod nie.

Geprüft wird beim **Login**, bei **jeder Rückkehr in die Garage** und per Timer
zum nächsten Abklingzeit-Ende (z. B. **Tageswechsel**, während du in der Garage
bist). Es kommen die normalen Meldungen des Spiels unten rechts
(„Ressourcen gesammelt“ bzw. „Ressourcen bei *Freund* gesammelt“).

* reiner Python-Mod, **keine ersetzten Spielressourcen und kein Method-Patching**:
  der Mod hört nur auf `g_playerEvents` und ruft dieselben Funktionen auf,
  die auch die Buttons im Feiertagsdorf benutzen
* verträgt sich mit HolidayOpsFastTransitions, DistanceMarker-Plus,
  AltMinimapVehiclenames und allen anderen Mods, weil er nichts im Spiel verändert
* ohne Event (kein `holiday_ops`-Paket) bleibt er still
* einstellbar über den Mod-Konfigurator (izeberg ModsSettingsAPI, optional) oder per `config.json`

### Einstellungen

* **An/Aus:** Schalter des Mod-Konfigurators
* **Eigene Ressourcen abholen** (Standard: an)
* **Ressourcen bei Freunden abholen** (Standard: an)
* **Steves Aufgaben automatisch mit Bernstein / Meteoreisen abschließen** (Standard: an):
  kauft immer die nächste freigeschaltete Aufgabe ohne Bestätigungsdialog, danach kommt
  die normale Systemnachricht des Spiels

Config-Datei: `[WoT]/mods/configs/HolidayOpsAutoCollect/config.json`

```json
{
    "buyQuests": true,
    "collectFriends": true,
    "collectOwn": true,
    "enabled": true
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
