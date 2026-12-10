## To-do

### ~~Geschenkautomat: Münzen werden nicht eingelöst~~ (gemeldet 2026-12-10, v1.2.0; behoben in 1.2.1)

**Noch offen: Live-Test mit Münzen.** Sobald Lena wieder Münzen hat, im game.log prüfen,
ob kurz nach dem Login `Dorf-Automatik: Geschenkautomat - Muenze einwerfen` kommt.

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
