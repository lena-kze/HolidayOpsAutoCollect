# Technik

Stand: Client 2.4.2.1 (#1011), Feiertags-Ops 2027 (`res/packages/holiday_ops.pkg`).

## Wie das Spiel selbst abholt (dekompiliert, uncompyle6)

### Eigene Ressourcen

* `holiday_ops/helpers/ho_resource_collecting_helper.py`
  * `isCollectingAvailable(forceFriend=False)` / `getCollectingCooldownTime()`:
    Abklingzeit aus `itemsCache.items.festivity.getResourceCollecting()` und der
    Server-Config (`ResourceCollectingConfig`, Cooldown in Sekunden oder `endOfGameDay`).
  * `ResourceCollectingHelper.collect()` (Button im Dorf) →
    `holiday_ops.processor.CollectingResourcesProcessor().request()` →
    Server-Befehl `CMD_HOLIDAY_OPS_MANUAL_RESOURCE_COLLECTING`.
  * Bei Erfolg schickt der Prozessor selbst die Meldung
    `SCH_CLIENT_MSG_TYPE.HO_COLLECTING_MESSAGE` (unten rechts).
* `holiday_ops/notification/listeners.py` (`HOResourceReminderListener`): das Spiel
  prüft beim Login nur, ob abgeholt werden kann, und zeigt eine Erinnerung.

### Ressourcen bei Freunden

* `holiday_ops/gui/game_control/friend_service_controller.py`
  * `updateFriendList()` → `FriendListCtx`: Freunde + beste Freunde
    (`best_friends[*].resources_gather_cooldown` = Zeitstempel, `removed`).
  * Im Dorf: `enterFriendHangar(spaId)` → `FriendStateCtx(spaId)`, dann
    `collectFriendResources()` → `GatherFriendsResourcesCtx(spaId)` (POST an den
    Freundes-Web-Service). `collectFriendResources` verlangt nur clientseitig,
    dass man in der Garage des Freundes steht.
  * Danach Meldung „Ressourcen bei *Freund*“ und `onSwitchFriendCollectingState(False)`.

## Was der Mod macht

Keine ersetzten Dateien. Nur Event-Abos (Ausnahme: rote Punkte, siehe unten):

| Event | Aktion |
|---|---|
| `g_playerEvents.onAccountShowGUI` (Login, jede Rückkehr in die Garage) | nach 4 s prüfen |
| Timer (nächstes Cooldown-Ende + 5 s, mind. 30 s, max. 1 h) | erneut prüfen, z. B. beim Tageswechsel |
| `g_playerEvents.onAvatarBecomePlayer` (Schlacht) | Timer stoppen |
| `g_playerEvents.onDisconnected` | Timer stoppen, Sperren zurücksetzen |

Prüfung (`collector.py`):

1. Warten, bis Lobby, `IItemsCache`, `IHolidayOpsController` (Event-Status gesetzt)
   und `IFriendServiceController` bereit sind (max. 1 min, alle 5 s).
2. Event nicht aktiv → nichts tun.
3. Eigene Ressourcen verfügbar → `CollectingResourcesProcessor().request()`
   (wie der Button, nur ohne Warte-Overlay). Fehlertext des Spiels wird angezeigt.
4. `updateFriendList()`, dann für jeden besten Freund mit abgelaufener Abklingzeit
   dasselbe wie im Dorf: `FriendStateCtx` (Garage besuchen) → `GatherFriendsResourcesCtx`,
   danach die Spiel-Meldung und `onSwitchFriendCollectingState(False)`, damit sich
   Erinnerungen und Marker des Spiels aktualisieren.
5. Timer auf das nächste Cooldown-Ende planen.

Alle Spielzugriffe liegen in `game_api.py`.

Schutz vor Request-Spam:

* nach jedem Versuch ist das Ziel (eigene / ein Freund) gesperrt:
  2 min nach Erfolg (bis die Server-Daten synchron sind), 10 min nach Fehler,
* nie zwei Durchläufe parallel (Rückfall nach 2 min, falls eine Antwort ausbleibt).

## Dorf-Automatik (`automation.py`, Spielzugriffe in `village_api.py`)

Ebenfalls nur Event-Listener. Bei jedem Garagen-Start (`g_playerEvents.onAccountShowGUI`)
meldet sich der Mod an `currencies.onBalanceUpdated`, `currencies.onHOCoinsUpdate`,
`IHolidayOpsController.onDataUpdated`, `sacksHelper.onUpdated` (Beutel-Tokens und
Quest-Sync) und `ICelebrityController.onCelebCompletedTokensUpdated` an (beim Verlassen
der Garage / Trennen wieder ab). Nach jeder Änderung prüft er nach 1,5 s die Aufgaben in
dieser Reihenfolge und führt die erste fällige aus. Danach wartet er 2 s und prüft erneut:

| Option | fällig wenn | Aktion (= Button im Dorf) |
|---|---|---|
| `openSacks` | Beutel der aktuellen Ferdinand-Stufe im Inventar (`HOSacksHelper.__getSackToOpen`) | `HOLootBoxOpenProcessor(beutel, 1)`; Belohnungs-Meldung kommt vom Prozessor |
| `claimPiggyBank` | `getPiggyBankStatus()`: erreichte Stufen > abgeholte | `PiggyBankRewardsProcessor()` (danach 60 s Sperre bis zum Quest-Sync) |
| `useGiftMachine` | `currencies.getCoins().getInventoryCount() > 0` (nicht `getCoinsCount()`: zwischengespeichert, nach dem Login evtl. 0), keine Automaten-Animation (`isGiftMachineBusy`) | `ApplyHOCoinProcessor(muenzen)` |
| `upgradeObjects` | nächste Stufe (`ObjectsConfig.getObjectByID(obj).getNextLevel(level)`) bezahlbar | `BuyObjectLevel(obj)` ohne Dialog, Meldungen wie `HOGladeView.__onLevelUp` |
| `hangDecorations` | leerer Platz (`slotsData[id] == INVALID_TOY_ID`), freigeschaltet wie `ToyHangValidator`, passende Deko mit `getCount() > 0` | `IHolidayOpsController.hangToy(toy, slot)` |
| `buyQuests` | nächste Aufgabe von Steve freigeschaltet, Preis in `ny_amber`/`ny_iron` bezahlbar | `buyCelebrityQuest(guest, index)` + `HO_GUEST_QUEST_COMPLETED_MESSAGE` |
| `claimPetGifts` | `IPetSystemController.getActiveEvent()` gültig bzw. `isFirstClickEnable()` | `PetEventOpenProcessor()` ohne Fenster, Belohnung als Meldung (danach 30 s Sperre); `FirstClickSynergyProcessor(aktivesHaustier)` wie `sendFirstClick` |

Das Haustier gibt es ganzjährig: diese Option braucht kein Feiertags-Event, alle anderen
schon. Zusätzliche Auslöser: `IPetSystemController.onUpdateEventData` / `onUpdateSynergy`.

Weitere Regeln:

* Nichts passiert, solange man selbst im Feiertagsdorf ist (Lobby-State `HolidayOpsState`
  betreten), also auch nicht beim Besuch eines Freundesdorfs (`isInFriendHangar`). So gibt
  es keine Konflikte mit Animationen und offenen Fenstern (Automat, Beutel, Aufwerten). Die
  Automatik prüft dann alle 5 s, ob man wieder draußen ist. `IGiftMachineController.machineState`
  taugt dafür nicht, es bleibt nach dem Schließen des Automaten gesetzt.
* Immer nur eine Server-Anfrage gleichzeitig. Scheitert eine Aktion, pausiert nur
  diese Option: 2 min, bei jedem weiteren Fehler doppelt so lang (max. 30 min), damit
  Fehlermeldungen des Spiels nicht dauernd erscheinen. Notbremse: höchstens 20 Aktionen
  pro Minute.
* Endet eine Pause, plant die Automatik selbst die nächste Prüfung (Timer). Ein Ereignis
  während einer langen Pause zieht die Prüfung vor.
* Kisten-Sperre: Münze (`hoCoin`) und Beutel (`hoSack`) sind beides Lootboxen. Direkt nach
  einer geöffneten Kiste antwortet der Server mit `code=-5, error='COOLDOWN'`. Der Mod
  öffnet mit einer eigenen Unterklasse des Prozessors (`_quietCooldown`), die dann keinen
  Fehlertext erzeugt. Neuer Versuch nach 5 s, erst nach 6 Sperren in Folge zählt es als
  Fehler.
* Automat und Pet Auto Claim: Dessen Beutel-Logik versucht einen abgelehnten Beutel erst
  wieder, wenn sich die Anzahl ändert. Liegen also Beutel bereit, die er öffnen wird
  (oder öffnet das Spiel gerade einen, `HOSacksHelper.__onOpenProcess`), wartet der
  Automat damit, höchstens 60 s.
* Aufwerten: von den bezahlbaren Objekten das mit der niedrigsten Stufe.
* Deko: Die Spieldaten (`item_defs/ho27/toys.xml`) kennen keine Stufe, nur die Herkunft
  (`dropSource`). Als Stufe gilt die Seltenheit: `advent_calendar` > `big_boxes` >
  `guest` > `sack_owner` > `customization_objects`. Aus der höchsten vorhandenen Stufe
  wird zufällig gewählt. Belegte Plätze werden nie geändert.
* Roter Punkt am Freunde-Tab (`HOMainTabsController._updateFriends`): Er steht, solange
  das Sparschwein eine nicht abgeholte Belohnung hat. Die holt `claimPiggyBank` ab.
* Nie gekauft wird etwas gegen Gold oder Echtgeld: keine Münzen, keine Ferdinand-Pakete.

## Rote Punkte ausblenden (`red_dots.py`)

Die Punkte an den Tabs des Feiertagsdorfs setzt `holiday_ops/gui/impl/tabs_controller.py`.
Jede Tab-Leiste hat einen `TabsController`, dessen mit `@tabUpdateFunc(tab)` markierte
Funktionen `viewModel.setUnseenCount(...)` aufrufen. `TabsController.__init__`
(`gui/impl/common/tabs_controller.py`) sammelt sie per `inspect.getmembers(Klasse)` ein,
und zwar bei jedem Öffnen des Dorfs (`HOMenuComponent`, `HOSidebarComponent`).

`hideAllDots` blendet alle drei Bereiche aus, egal wie die einzelnen Schalter stehen.

| Schalter | ersetzte Funktionen | Bedingung im Spiel |
|---|---|---|
| `hideFriendsDot` | `HOMainTabsController._updateFriends` | Sparschwein-Belohnung offen, oder keine Freunde (Erinnerung alle paar Tage) |
| `hideChallengeDot` | `HOMainTabsController._updateChallenge`, `ChallengeTabsController._updateTournament` / `_updateSackOwner` | `hasCelebrityBubble()`: ungesehene Aufträge, Rabatt nicht genutzt, Ferdinand-Seite nicht besucht oder Beutel vorhanden |
| `hideDecorationDot` | `HOMainTabsController._updateGlade`, `GladeTabsController._updateFir` / `_updateFair` / `_updateInstallation` | `checkForNewToys…()`: Deko mit `getUnseenCount() > 0` in einem freigeschalteten Platz |

Der einzige Eingriff ins Spiel: Ist mindestens ein Schalter an, ersetzt der Mod diese
Funktionen in ihrer Klasse durch eine Hülle mit derselben `tabName`-Kennung. Ist der
zugehörige Schalter an, gibt die Hülle dem Original ein Tab-Modell, bei dem
`setUnseenCount` immer `False` setzt. Das funktioniert auch, wenn das Original
(`_updateFriends`, adisp) erst später setzt. Ist der Schalter aus, reicht sie unverändert
durch. Sind alle Schalter aus (oder der Mod aus), stellt der Mod die Originale wieder her.
Der „gesehen“-Status im Spiel bleibt unberührt, ebenso die Markierung an einzelnen Dekos
(`NyToysList`, `HOGladeView`).

## Verträglichkeit

* **Pet Auto Claim** (`gravity.pet_gift_auto_claim`, dekompiliert v2.0.7) patcht
  `PetSystem.synchronize` (Geschenk + Synergie-Klick aller Haustiere) und
  `HOSacksHelper.onLobbyInited`/`clear` (öffnet Ferdinands Beutel über `onOpenBox`).
  Erkennung: `PetSystem._pet_auto_claim_patched` bzw. `_sack_hooks` im Modul
  `mod_auto_pet_claim`. Ist er aktiv, überspringt dieser Mod `claimPetGifts` und
  `openSacks` vollständig. Zusätzlich wird nie ein Beutel geöffnet, solange
  `HOSacksHelper.__onOpenProcess` gesetzt ist (Spiel oder anderer Mod öffnet gerade).
* Paketname `holidayopsautocollect`, keine gemeinsamen Module mit anderen Mods.
* HolidayOpsFastTransitions patcht nur das Garagen-Kamerasystem und die Dorf-Ansicht,
  dieser Mod berührt keine Kamera- oder UI-Klassen.
* Öffnet man währenddessen selbst das Dorf, sieht man denselben Zustand wie nach
  einem Klick auf „Sammeln“ (das Spiel aktualisiert sich über `onClientUpdated`).

## Log-Einträge (`game.log` im Spielordner)

```
holidayopsautocollect.collector: Auto-Sammeln aktiv (Login / Garage)
holidayopsautocollect.settings_ui: Einstellungsseite registriert
holidayopsautocollect: HolidayOpsAutoCollect initialisiert (buyQuests=True claimPiggyBank=True ...)
holidayopsautocollect.collector: Eigene Ressourcen werden abgeholt
holidayopsautocollect.collector: Ressourcen bei Freund 123456 werden abgeholt
holidayopsautocollect.automation: Dorf-Automatik: Ferdinands Beutel - oeffnen
holidayopsautocollect.automation: Dorf-Automatik: Aufwerten - Fir
holidayopsautocollect.automation: Dorf-Automatik: Steves Aufgabe - guest_A #3 fuer 400 ny_amber
```
