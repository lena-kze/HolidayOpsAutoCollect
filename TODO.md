## To-do

### Geschenkautomat: Münzen werden nicht eingelöst (gemeldet 2026-12-10, v1.2.0)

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
