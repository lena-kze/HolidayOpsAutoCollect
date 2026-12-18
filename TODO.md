## To-do

### 1.4.0 im Spiel testen (2026-12-18)

- **Münzkauf** (Standard aus): einschalten, prüfen, dass eine Münze gekauft und gleich
  eingeworfen wird und die Reserve für Aufwerten/Steve bleibt. Live noch nie gelaufen.
- **Übergänge** (aus HolidayOpsFastTransitions übernommen): Tempo wie vorher? Alte
  Einstellung übernommen? Der alte Mod darf nicht mehr installiert sein.
- **Credits** ganz unten rechts auf der Einstellungsseite sichtbar?
- Client 2.4.2.2: `mods/2.4.2.2` war beim Bauen noch leer (Aslain-Modpack noch nicht neu
  installiert). Nach dem Aslain-Durchlauf prüfen, dass der Mod dort liegt und lädt.

### ~~Rote Benachrichtigungspunkte einzeln abschaltbar~~ (Wunsch 2026-12-11; umgesetzt in 1.3.0, siehe docs/TECHNIK.md)

Läuft im Spiel: Alle acht Tab-Funktionen werden gefunden (game.log 2026-12-11 18:41). Der
Turnier-Tab wurde mit eingeschalteten Schaltern mehrfach ohne Probleme geöffnet. Lenas Blick
darauf, ob die Punkte weg sind, steht noch aus. Der Schalter „Alle“ kam danach dazu.

**Beobachten: Spiel hing am 2026-12-11 um 21:03** beim Öffnen von Herausforderungen →
Turnier, direkt nach einem Gefecht. Der PC drehte hoch, viele Sounds, nur WoT hing. Das
game.log endet nach dem Laden der Partikel-Effekte der Turnier-Szene. Es gibt keinen
Python-Fehler und keinen Dump. Derselbe Tab ging am selben Tag mit 1.3.0 mindestens sechsmal
ohne Probleme, also vermutlich ein Spiel- oder Grafik-Hänger. Tritt es wieder auf: die
Schalter für die roten Punkte ausschalten und vergleichen.

Lena wünscht sich im Mod-Konfigurator 3 eigene Schalter, die jeweils einen roten Punkt
im Feiertagsdorf ausblenden:

1. **Freunde-Tab:** Der Punkt erscheint, solange das Sparschwein eine nicht abgeholte
   Belohnung hat (`HOMainTabsController._updateFriends`). Die Option „Sparschwein-Belohnung
   abholen“ entfernt ihn schon indirekt.
2. **Steves Aufträge:** Woher der Punkt kommt, muss noch gesucht werden (Tab
   Herausforderungen / Gast A).
3. **Neue Dekorationen im Dorf:** Erscheint, wenn man neue Deko bekommt. Die Quelle muss
   noch gesucht werden (vermutlich Zähler für „neue Spielzeuge“).

Zu klären:

- Die Punkte lassen sich nur ausblenden, wenn der Mod in die Tab-/Zähler-Logik des Spiels
  eingreift. Das widerspricht dem bisherigen Grundsatz „kein Method-Patching“. Prüfen, ob
  es eine saubere Alternative gibt, z. B. den „gesehen“-Status setzen, wie es das Spiel
  beim Öffnen des Tabs selbst tut. Sonst einen möglichst kleinen Eingriff wählen, der nur
  aktiv ist, wenn der jeweilige Schalter an ist.
- Prüfen, ob der Punkt auch in der Garage am Feiertagsdorf-Eingang erscheint, und den
  dann mit abschalten.

### ~~Geschenkautomat: Münzen werden nicht eingelöst~~ (gemeldet 2026-12-10, v1.2.0; behoben in 1.2.1)

**Live getestet am 2026-12-11:** Die Münzen wurden direkt nach dem Login eingeworfen
(game.log 18:34:00, Lena bestätigt).

Ursachen, gefunden in 1.2.1:

- `currencies.getCoinsCount()` ist ein zwischengespeicherter Zähler. Er stand nach dem
  Login auf 0, obwohl 3 Münzen da waren (Test 23:08). Jetzt wird direkt aus dem Inventar
  gelesen.
- Bei `COOLDOWN` wird nach 5 s erneut versucht. Nach jeder Pause gibt es einen
  automatischen neuen Versuch. Liegen Beutel für Pet Auto Claim bereit, wartet der Automat
  damit.

Ursprüngliche Meldung:

Lena: Die Münzen am Automaten wurden nicht automatisch eingelöst.

Log vom 2026-12-10 (`game.log`):

```
22:18:53.637 Dorf-Automatik: Geschenkautomat - Muenze einwerfen
22:18:54.112 onClientUpdate: diff = {'tokens': {'lootBox:271206': None}, ...}   <- Beutel (hoSack) gerade geöffnet
22:18:54.117 Server fail response: code=-5, error='COOLDOWN'
22:18:54.118 Dorf-Automatik: Geschenkautomat fehlgeschlagen - Pause 120.0s
```

Danach gab es keinen weiteren Versuch mehr.

Vermutung, noch nicht geprüft:

1. **COOLDOWN:** Pet Auto Claim hatte im selben Moment einen Beutel von Ferdinand
   geöffnet. Münze und Beutel sind beides Lootboxen (`hoCoin` / `hoSack`), und der
   Server erlaubt zwischen zwei Öffnungen nur eine kurze Pause. Ideen dazu:
   - Bei `COOLDOWN` nach wenigen Sekunden erneut versuchen, statt 2 min zu pausieren
     und das als Fehler zu zählen.
   - Nicht direkt nach einer fremden Lootbox-Öffnung starten.
2. **Kein neuer Versuch nach der Pause:** Wenn die Pause abläuft, plant die Automatik
   keine neue Prüfung ein. Sie wartet auf das nächste Ereignis (Ressourcen ändern sich,
   Rückkehr in die Garage). Das betrifft alle Optionen. Lösung: zum Pausenende einen
   Timer setzen.
3. Prüfen, ob dabei eine Fehlermeldung des Spiels unten rechts erschien.
