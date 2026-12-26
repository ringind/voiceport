# VoicePort
Dein Voice PE hört zu. Der gewählte Home Assistant Mediaplayer antwortet.

[English](README.md) · **Deutsch**

▶ **[VoicePort-Video auf YouTube ansehen](https://youtu.be/vARNSBvoVkI)**

## Kurzfassung
- **Was es tut:** VoicePort gibt die Antworten des [Home Assistant Voice Preview Edition](https://www.home-assistant.io/voice-pe/) (Voice PE) auf einem Mediaplayer deiner Wahl aus, mit eigener Sprachlautstärke. Danach läuft die Musik mit der alten Lautstärke weiter, soweit der Player das zulässt.
- **Zwei Teile, beide sind nötig:** eine **Integration** für Home Assistant (`custom_components/voiceport/`) und eine **Firmware** für den Voice PE (`firmware/`), die die Original-Firmware ersetzt.
- **Vorab wichtig:** Am besten geht es mit Sonos und Music Assistant. Bei vielen anderen Playern muss der Voice PE selbst sprechen, solange Musik läuft, siehe [Welche Player funktionieren](#welche-player-funktionieren) und [Grenzen](#grenzen).
- **So installierst du es:** Player prüfen, Integration installieren, dann die Firmware, in [fünf Schritten](#installation). Du kannst [zurück zur Original-Firmware](#zurück-zur-original-firmware).

## Was VoicePort besonders macht
- **Deine Lautsprecher statt des kleinen im Voice PE:** Die Antwort kommt aus einem Home Assistant Mediaplayer deiner Wahl, mit eigener Sprachlautstärke.
- **Rücksicht auf die Musik:** Sie wird leiser, solange du sprichst, und läuft danach weiter wie zuvor. Im Zweifel rührt VoicePort deine Warteschlange nicht an, und der Voice PE spricht selbst.
- **Der Voice PE bleibt ein vollwertiger Sprachassistent:** Rückfragen, „Stop“, Timer, zwei Aktivierungswörter, Ansagen und Gespräche aus Home Assistant und lange Antworten, die beginnen, während der Assistent noch schreibt.
- **So leise, wie du magst:** Bestätigungen durch einen kurzen Ton ersetzen, nach einer Fehlauslösung still bleiben und [eigene Töne](#gesprochen-ton-oder-still) verwenden.
- **Alles in Home Assistant:** Einrichtung über die Oberfläche auf Deutsch oder Englisch, mit Diagnosedaten und Reparaturhinweisen. Kein eigener Cloud-Dienst, kein YAML nötig.
- **Firmware ohne Selbstbau:** Installation im Browser. Das veröffentlichte Abbild enthält keine WLAN-Daten und kommt mit vollständigem Quellcode.
- **Offen und nachvollziehbar:** feste Versionen, automatische Tests bei jeder Änderung und eine [Prüfliste](docs/de/checks.md) mit dem Nachweis zu jeder Entscheidung. Was nicht geprüft ist, steht auch so da.
- **Gemacht für die Arbeit mit einem Coding Assistant:** kleine Karten, gespeicherter Fortschritt und feste Regeln, siehe [Entwicklung](#entwicklung).

> **Entwicklungsstand:** Version 0.13, noch keine stabile 1.0. Die Firmware baut auf einer Vorabversion der Original-Firmware auf (26.12.0). Geprüft mit einem Voice PE und einem Sonos-Lautsprecher, direkt und über Music Assistant, nicht mit anderen Playern. Was in 0.13 neu ist, wurde am Gerät mit einer Computerstimme geprüft, nicht mit einer echten. Die alte Lautstärke nach einem Absturz von Home Assistant ist dort nicht geprüft. Der Rückweg zur Original-Firmware mit dem offiziellen Installationsprogramm hat am Gerät geklappt. VoicePort ist kein Projekt von Home Assistant oder Nabu Casa.

[Änderungen am Voice PE](#was-sich-am-voice-pe-ändert) · [Player](#welche-player-funktionieren) · [Gesprochen, Ton oder still](#gesprochen-ton-oder-still) · [Grenzen](#grenzen) · [Installation](#installation) · [Q&A](#fragen-und-antworten) · [Alternativen](#alternativen) · [Aktualisieren](#aktualisieren) · [Rechte und Datenschutz](#rechte-und-datenschutz) · [Probleme](#wenn-etwas-nicht-klappt) · [Original-Firmware](#zurück-zur-original-firmware) · [Deinstallation](#deinstallation)

## Was sich am Voice PE ändert
- Antworten spielt der gewählte Player. Der Voice PE spricht nur noch selbst, wenn der Player ausfällt. Signaltöne, Timer und Musik auf dem Voice PE bleiben.
- Taste oder „Stop“ beenden die Antwort. Stellt der Assistent eine Rückfrage, hört der Voice PE danach ohne Wake Word zu.
- **Ins Wort fallen:** Sag während einer Antwort das Aktivierungswort und gleich deine nächste Frage: „Okay Nabu, und morgen?“ Die Antwort endet, und die Frage gilt. Machst du nach dem Aktivierungswort eine Pause, wartet er etwa eine halbe Sekunde, bis der Lautsprecher still ist, und hört dann zu. Ist der Lautsprecher am Voice PE sehr laut, kann er die Frage falsch verstehen. Der Schalter **Ask while speaking** auf der Geräteseite schaltet das aus, das Aktivierungswort beendet dann nur die Antwort.
- **Einfach weiterreden:** Nach einer Antwort hört der Voice PE noch etwa fünf Sekunden zu. Ein leiser Ton und das Licht zeigen es an. „Und am Wochenende?“ geht dann ohne Aktivierungswort. Sagt niemand etwas, endet es still. Es zählt nur, wer etwa so laut ist wie vorher das Aktivierungswort, damit der Fernseher oder ein Gespräch weiter weg meist nicht stört. Nach fünf Fragen hintereinander ohne Aktivierungswort musst du es wieder sagen. Der Schalter **Keep listening** auf der Geräteseite schaltet das aus, und ohne **Wake sound** entfällt der leise Ton.
- **„Wie bitte?“ und „kürzer bitte“:** „Wie bitte?“ sagt die letzte Antwort noch einmal, etwas lauter. „Kürzer bitte“ sagt nur den Kern. Direkt nach der Antwort geht das ohne Aktivierungswort. Auch „Was hast du gesagt?“, „Sag das noch mal“ oder „Fass das zusammen“, und dasselbe auf Englisch. Deine Sprachlautstärke bleibt, wie sie ist. Abschalten kannst du das in den Optionen mit **Nach „Wie bitte?“ wiederholen**.
- **Ansagen und Gespräche aus Home Assistant** (`assist_satellite.announce`, `assist_satellite.start_conversation`, `assist_satellite.ask_question`) spielt ebenfalls der gewählte Player. Den Hinweiston davor spielt der Voice PE selbst, in seiner eigenen Lautstärke. `preannounce: false` schaltet ihn ab. Nach der Ansage eines Gesprächs hört der Voice PE ohne Wake Word zu.
- **Aktivierungswörter:** Wie bei der Original-Firmware wählst du in Home Assistant beim Voice PE bis zu zwei, in den Feldern „Aktivierungswort“ und „Aktivierungswort 2“. Das zweite startet „Assistent 2“, „keins“ schaltet ein Feld ab.
- Lange Antworten beginnen wie im Original, während der Assistent noch schreibt.
- **Aktivierungswort und Frage ohne Pause:** Geht, wenn in Home Assistant „Next-generation voice“ an ist ([Schritt 5](#5-aktivierungswörter-wählen-und-antwort-testen)). Der Aktivierungston entfällt dann, nur das Licht zeigt, dass der Voice PE zuhört.
- VoicePort senkt laufende Musik auf 30 % ihrer Lautstärke, solange der Voice PE zuhört. So versteht er dich besser. Vor der Antwort gilt wieder die alte Lautstärke. Das lässt sich in den Optionen abschalten.
- **Auf Wunsch wird auch der Fernseher leiser:** Unter **Diese Player bei einer Frage auch leiser stellen** wählst du weitere Player. Sie werden leiser, sobald der Voice PE zuhört, und haben wieder ihre alte Lautstärke, wenn die Antwort zu Ende ist. Änderst du ihre Lautstärke per Sprache, etwa „Fernseher lauter“, geht das von der alten Lautstärke aus.
- **Denkton:** Der Voice PE spielt einen kurzen Ton, wenn die Antwort länger als eine Sekunde braucht. Ausschalten kannst du das auf der Geräteseite mit **Thinking sound**.
- **„Leiser“ bei laufender Musik** gilt für die Lautstärke, die du vor dem Sprechen hattest, nicht für die abgesenkte.
- **Mehrere Voice PE, ein Player:** Geht dieselbe Ansage innerhalb von 5 Sekunden an mehrere Voice PE mit demselben Player, ist sie nur einmal zu hören. Stoppst du sie, endet sie auch für alle.
- **Fällt der Player aus,** spricht der Voice PE die Antwort selbst, siehe [Grenzen](#grenzen). Das lässt sich in den Optionen mit **Voice PE spricht, wenn der Player ausfällt** abschalten. Dann entfällt die Antwort, und der LED-Ring leuchtet etwa 1 Sekunde rot.

## Welche Player funktionieren
Im Zweifel lässt VoicePort die laufende Wiedergabe in Ruhe. Wo in der Tabelle „Keine Antwort“ oder „Nie“ steht, bleibt der Player still und der Voice PE spricht die Antwort selbst, außer du hast das abgeschaltet.

| Player | Nichts läuft | Musik läuft | Musik ist pausiert |
| --- | --- | --- | --- |
| **Sonos** | Antwort | Antwort, Sonos senkt die Musik selbst ab | Antwort, Musik bleibt pausiert |
| **Music Assistant** (mit einem Sonos-Lautsprecher geprüft) | Antwort | Antwort, Music Assistant senkt die Musik ab oder hält sie an und setzt sie fort | Antwort, Musik bleibt pausiert |
| **Squeezebox** (nicht mit einem echten Player geprüft) | Antwort | Antwort, Squeezebox hält die Musik an und setzt sie fort | Antwort, Musik bleibt pausiert |
| **ESPHome** mit getrennten Kanälen für Medien und Ansagen (nicht mit einem echten Player geprüft) | Antwort | Antwort über der Musik, in der Lautstärke der Musik | Antwort in der Lautstärke der Musik, Musik bleibt pausiert |
| **Andere, einfaches Medium** (Webradio oder Datei per `http(s)` oder Medienquelle) | Antwort | Antwort, danach startet das Medium wieder. Dateien an der alten Stelle, Radio live | keine Antwort |
| **Andere mit möglicher Warteschlange** (kann Titel wechseln, mischen oder einreihen, zum Beispiel viele Streaming-Player) | Antwort | keine Antwort | keine Antwort |
| **Gruppen in Home Assistant**, Player ohne Medienwiedergabe oder mit nur angenommenem Zustand | nie | nie | nie |

Ohne gesetzte Sprachlautstärke bleibt der Pegel des Players unverändert, Sonos und Music Assistant wählen ihn dann selbst. Änderst du während einer Antwort die Lautstärke, gilt deine Wahl.

## Gesprochen, Ton oder still
In den Optionen des VoicePort-Eintrags kannst du Antworten verkürzen, für jeden Voice PE getrennt. Ab Werk wird alles gesprochen.

| Option | Gilt für | Auswahl |
| --- | --- | --- |
| **Wenn kein Befehl erkannt wurde** | „Das habe ich nicht verstanden“, zum Beispiel nach einer Fehlauslösung | sprechen, Ton, still |
| **Nach einem ausgeführten Befehl** | „Licht eingeschaltet“ und ähnliche Bestätigungen | sprechen, Ton, still |

Beides gilt nur für das, was Home Assistant selbst erledigt. Antworten auf Fragen, Fehler mit einem Grund und Rückfragen werden immer gesprochen, ebenso jede Antwort eines Sprachmodells. Ist dein Assistent ein Sprachmodell, beantwortet es auch die Sätze, die Home Assistant nicht erkennt. Die erste Option wirkt dann nicht.

**Eigene Töne:** Lege `confirm.mp3` und `error.mp3` (oder `.wav`) in den Ordner `voiceport/sounds` im Konfigurationsordner von Home Assistant. Sie gelten sofort. Ohne sie nimmt VoicePort zwei kurze eingebaute Töne. Sie kommen aus dem gewählten Player in der Sprachlautstärke.

**Still bei einem einzelnen Befehl:** Ein eigener Intent kann mit einer Karte um Stille bitten, unabhängig von den Optionen. Beispiel für `configuration.yaml`, danach neu starten:

```yaml
conversation:
  intents:
    StartRadio:
      - "starte das radio"
intent_script:
  StartRadio:
    action:
      - action: media_player.play_media
        target:
          entity_id: media_player.dein_player
        data:
          media_content_id: http://dein.radio/stream.mp3
          media_content_type: music
    speech:
      text: "OK"
    card:
      type: voiceport
      title: silent
      content: ""
```

**Stoppen aus einer Automation:** Die Aktion `voiceport.stop` stoppt laufende und wartende Antworten und Ansagen, zum Beispiel wenn es klingelt. Sie kehrt zurück, wenn die Player wiederhergestellt sind. Mit `device_id` gilt sie nur für bestimmte Voice PE.

```yaml
action: voiceport.stop
```

**Nachts leiser:** Diese Automation senkt die Sprachlautstärke am Abend und hebt sie am Morgen wieder an. Lege eine neue Automation an, wähle im Dreipunktmenü **In YAML bearbeiten**, füge den Text ein und ersetze die Entität (zweimal) durch die **Sprachlautstärke** deines Voice PE. Passe Zeiten und Werte an, die Werte sind Prozent. Nimm nicht 0, manche Player geben dann [keine Antwort](#grenzen). Bei Music Assistant gilt zusätzlich dessen Untergrenze von 15 %. Der Hinweiston vor Ansagen ändert sich nicht, ihn spielt der Voice PE selbst.

```yaml
alias: Voice PE nachts leiser
triggers:
  - trigger: time
    at: "22:00:00"
    id: night
  - trigger: time
    at: "07:00:00"
    id: day
actions:
  - if:
      - condition: trigger
        id: night
    then:
      - action: number.set_value
        target:
          entity_id: number.dein_voice_pe_sprachlautstaerke
        data:
          value: 10
    else:
      - action: number.set_value
        target:
          entity_id: number.dein_voice_pe_sprachlautstaerke
        data:
          value: 25
```

**Anderer Player je nach Raum oder Uhrzeit:** Wähle in den Optionen unter **Weitere Player zum Umschalten** einen oder mehrere aus. Das Gerät des Voice PE hat dann die Entität **Ausgabe-Player**. Damit schaltest du oder eine Automation um, welcher Player antwortet. Zur Auswahl stehen Entitäts-IDs. Ein Wechsel gilt ab der nächsten Frage, eine schon gestellte wird noch auf ihrem Player beantwortet.

```yaml
alias: Voice PE antwortet auf der Soundbar, solange der Fernseher an ist
triggers:
  - trigger: state
    entity_id: media_player.dein_fernseher
actions:
  - action: select.select_option
    target:
      entity_id: select.dein_voice_pe_ausgabe_player
    data:
      option: >-
        {{ 'media_player.dein_player'
           if is_state('media_player.dein_fernseher', ['off', 'standby', 'unavailable'])
           else 'media_player.deine_soundbar' }}
```

**Weitere Beispiele:** Radiosender starten, eine Einkaufsliste deiner Wahl und ein Bestätigungston für Sprachmodelle, zum Kopieren mit deutschen Sätzen: [Sprachbefehle](docs/de/voice_commands.md).

## Grenzen
| Bereich | Grenze |
| --- | --- |
| **Ausfall** | Fällt Home Assistant aus, bleibt die Antwort aus. Antwortet nur VoicePort nicht, spricht der Voice PE nach 2 bis 15 Sekunden selbst. Fällt der Player aus, spricht der Voice PE selbst, außer du hast das abgeschaltet. |
| **Voice PE spricht, wenn der Player ausfällt** | Ab Werk an, aber bisher nur mit einem nachgebildeten Voice PE geprüft. Er springt ein, wenn kein Player gewählt ist oder der Player nicht verfügbar ist, gerade keine Antwort abspielen kann, zum Beispiel wegen einer Warteschlange, oder sie nicht innerhalb von 5 bis 15 Sekunden lädt. Er spricht in seiner eigenen Lautstärke, nicht in der Sprachlautstärke. Er springt nicht ein bei Sprachlautstärke 0 und nicht mehr, sobald der Player die Antwort geladen hat, denn sonst könntest du sie doppelt hören. |
| **Zustand des Players** | Keine Antwort, wenn der Player nicht verfügbar ist oder seinen Zustand nicht klar meldet. |
| **Sprachlautstärke** | Keine Antwort, wenn eine gesetzt ist, Home Assistant die Lautstärke des Players aber nicht ändern oder nicht wiederherstellen kann. Bei Sonos, Music Assistant und Squeezebox auch keine bei Sprachlautstärke 0. |
| **Sonos** | Keine Antwort auf Lautsprechern, die keine Durchsagen beherrschen (ältere Modelle). |
| **Music Assistant** | Dessen eigene Einstellungen für Durchsagen gelten zusätzlich: Ab Werk begrenzt es die Sprachlautstärke auf 15 bis 75 %. Ein Stopp am Voice PE oder mit `voiceport.stop` bricht die Durchsage nicht ab, sie spricht zu Ende. Wähle für einen Sonos-Lautsprecher stattdessen den der Sonos-Integration, dort wirkt der Stopp, auch wenn Music Assistant die Musik spielt. Ein ausgeschalteter Player bleibt nach der Antwort an. |
| **Squeezebox und ESPHome** | Nach deren Quellcode gebaut und nur mit nachgebildeten Playern geprüft. ESPHome spricht bei Musik in deren Lautstärke statt in der Sprachlautstärke und kann die Antwort nicht abbrechen. |
| **Andere Player** | Keine Antwort, solange dort Video, eine Playlist oder ein Medium läuft, das nur die App des Anbieters starten kann (zum Beispiel `spotify:`). |
| **Musik beim Zuhören leiser** | Geht nur, wenn Home Assistant die Lautstärke des Players kennt und ändern kann. Viele Fernseher lassen das nicht zu, wenn der Ton aus einer Soundbar kommt. Wähle dann die Soundbar. Stürzt Home Assistant ab, während du sprichst, bleiben die Player leise, bis es wieder gestartet ist. |
| **Sonos die Musik selbst leiser machen lassen** | Ein Versuch, ab Werk aus und nicht an einem echten Lautsprecher geprüft. Statt die Lautstärke zu ändern, spielt VoicePort bis zu 15 Sekunden Stille als Ansage. Braucht die Taste „Durchsage abbrechen“, sonst wird wie üblich die Lautstärke geändert. |
| **Sonos schon vor der Antwort starten** | Ein Versuch, ab Werk aus und nicht empfohlen: Im Gerätetest mit Sonos begann die Antwort nicht spürbar früher, und eine von drei Antworten kam zweimal. Der Lautsprecher spielt Stille, während der Assistent nachdenkt. Die Musik bleibt in dieser Zeit leiser. Braucht die Taste „Durchsage abbrechen“ und wirkt nicht zusammen mit **Sonos die Musik selbst leiser machen lassen**. [Einzelheiten](docs/de/fast_path.md) |
| **Ton oder Stille statt Antwort** | Was der Assistent getan hat, liest VoicePort aus internen Debug-Daten von Home Assistant. Ändert ein Update sie, wird jede Antwort gesprochen. |
| **Nach „Wie bitte?“ wiederholen** | Nur die letzte Antwort, 10 Minuten lang, und keine Ansagen. Hat dich ein Sprachmodell gerade etwas gefragt, geht „Wie bitte?“ an das Modell, das dann selbst antwortet, in normaler Lautstärke. Spricht der Voice PE, weil der Player ausfällt, wird es nicht lauter. Fragt ein anderes Gerät dasselbe während deiner Frage, bestätigt Home Assistant das dort nur. |
| **Ansagen und Gespräche** | Am Gerät geprüft (mit Sonos): Textansagen mit und ohne Hinweiston, auch bei laufender Musik, und ein Gespräch mit Antwort. Eigene Audiodateien (`media_id`) sind nur am Rechner geprüft. |
| **`ask_question`** | Kommt die Frage nicht zustande (Stopp, Fehler am Player oder Mikrofon stumm), hört der Voice PE nicht zu und die Aktion wartet weiter. Setze in Automationen eine Zeitgrenze. |
| **Aktivierungswörter** | Zwei gleichzeitig sind am Gerät geprüft, nicht aber „keins“ im zweiten Feld und ob das zweite Wort wirklich „Assistent 2“ startet. VoicePort nutzt dafür eine interne Funktion von Home Assistant. Ändert ein Update sie, bleiben die zuletzt gewählten Wörter aktiv, bis VoicePort angepasst ist. |
| **Früher Start langer Antworten** | Nur, wenn die Sprachausgabe Ton streamen kann. Geprüft mit Home Assistant Cloud und Sonos. |
| **Firmware-Updates** | Updates der Original-Firmware bietet der Voice PE nicht mehr an, und auch VoicePort-Updates erscheinen nicht in Home Assistant. Du installierst sie [per USB](#aktualisieren). |

## Installation
Plane etwa eine halbe Stunde ein. Halte die Reihenfolge ein: Player prüfen, Integration einrichten und erst dann die Firmware ändern. Bis Schritt 4 antwortet der Voice PE weiter selbst, vorher kannst du also jederzeit aufhören.

| Schritt | Was du tust | Wo |
| --- | --- | --- |
| 1 | Prüfen, ob der Player geeignet ist | Home Assistant |
| 2 | Integration installieren | Home Assistant |
| 3 | Voice PE und Player verbinden, Ausgabe testen | Home Assistant |
| 4 | Firmware installieren | Rechner mit USB |
| 5 | Aktivierungswörter wählen und testen | Home Assistant und Voice PE |

### Voraussetzungen
- Home Assistant ab 2026.12.2 und ein Konto mit Administratorrechten
- Ein Voice PE, der in Home Assistant über **ESPHome** eingerichtet ist und dir bereits antwortet. Falls nicht, hilft die [Anleitung zum Voice PE](https://www.home-assistant.io/voice-pe/).
- Ein Mediaplayer in Home Assistant, der [unterstützt wird](#welche-player-funktionieren)
- Für Schritt 4: ein Rechner mit Chrome oder Edge, ein USB-C-Datenkabel (kein reines Ladekabel) sowie Name und Passwort deines WLANs (2,4 GHz)

### 1. Player prüfen
Suche deinen Player in der [Tabelle](#welche-player-funktionieren). Er passt, wenn es eine Antwort gibt, solange nichts läuft. Gibt es denselben Lautsprecher mehrfach, zum Beispiel über Sonos und Music Assistant, ist der von Sonos die bessere Wahl, denn dort lässt sich eine Antwort stoppen.

**Fertig, wenn** du weißt, welchen Player du auswählst. Ob er wirklich Ton aus Home Assistant abspielen kann, testest du in Schritt 3 mit einem Knopf, bevor du die Firmware änderst.

### 2. Integration installieren
**Über den Marketplace** (empfohlen):

1. Einmalig GitHub verbinden, falls noch nicht geschehen: **Einstellungen > Geräte & Dienste > Marketplace**, Dreipunktmenü, **Neu konfigurieren**. Der Marketplace verlangt das für Repositorys außerhalb seines Katalogs.
2. [VoicePort im Marketplace öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=ringind&repository=voiceport&category=integration) anklicken. Falls der Link nicht geht: **Einstellungen > Marketplace**, oben rechts **Über Link hinzufügen**, `https://github.com/ringind/voiceport` eintragen, Typ Integration.
3. VoicePort öffnen und **Installieren** wählen.
4. Home Assistant neu starten.

**Von Hand** (ohne Marketplace): `voiceport.zip` aus dem [neuesten Release](https://github.com/ringind/voiceport/releases/latest) in den Ordner `custom_components/voiceport` im Konfigurationsordner von Home Assistant entpacken. Danach muss es die Datei `custom_components/voiceport/manifest.json` geben. Home Assistant neu starten.

**Fertig, wenn** VoicePort unter **Einstellungen > Geräte & Dienste > Integration hinzufügen** erscheint.

### 3. Integration einrichten
1. **Einstellungen > Geräte & Dienste > Integration hinzufügen** und **VoicePort** wählen.
2. Deinen Voice PE auswählen. Für jeden weiteren Voice PE einen eigenen Eintrag anlegen.
3. Die Optionen des neuen Eintrags öffnen (Zahnrad) und den **Mediaplayer** auswählen. **Musik beim Zuhören leiser stellen** ist dort schon eingeschaltet und lässt sich abschalten.
4. Auf der Geräteseite des Voice PE die **Sprachlautstärke** einstellen. Beginne niedrig, zum Beispiel mit 20 %.
5. Nur bei Sonos: Home Assistant zeigt unter **Einstellungen > System > Reparaturen** einen Hinweis. Öffne ihn und sende ihn ab, um die Taste **Durchsage abbrechen** („Cancel announcement“) des Lautsprechers zu aktivieren. Sie ist ab Werk deaktiviert. Ohne sie spricht Sonos nach einem Stopp zu Ende. Etwa 30 Sekunden später lädt Home Assistant Sonos neu.

6. Die Musik auf dem Player beenden und auf der Geräteseite des Voice PE **Ausgabe testen** drücken. Aus dem Player kommen vier kurze Töne in der Sprachlautstärke. Stimmt etwas nicht, zeigt Home Assistant eine Meldung mit dem Grund. Erreicht der Player Home Assistant nicht, prüfe unter **Einstellungen > System > Netzwerk** die lokale URL: Der Player muss sie öffnen können.

**Fertig, wenn** du den Testton hörst. Der Voice PE antwortet weiter selbst, das ist an dieser Stelle richtig.

### 4. Firmware installieren
**Dieser Schritt ersetzt die Original-Firmware.** Lies vorher [Zurück zur Original-Firmware](#zurück-zur-original-firmware). Die Installation des veröffentlichten Abbilds hat bei unserem Voice PE geklappt, ausgehend von der Original-Firmware 26.9.0.

1. Den Voice PE per USB an den Rechner anschließen.
2. Den [VoicePort-Installer](https://ringind.github.io/voiceport/) in Chrome oder Edge öffnen.
3. **Install VoicePort** wählen, den Anschluss des Voice PE auswählen und den Schritten folgen. Kabel bis zum Ende nicht trennen.
4. Auf Nachfrage Name und Passwort deines WLANs eingeben. Sie gehen über das Kabel direkt an den Voice PE. Hast du die Frage verpasst, richtest du das WLAN wie bei einem neuen Voice PE mit der Home Assistant App über Bluetooth ein.
5. Warten, bis der Voice PE in Home Assistant wieder verfügbar ist. Name und Entitäten bleiben erhalten.
6. Meldet ESPHome, das Gerät habe die Verschlüsselung deaktiviert, bestätige das. Es liegt daran, dass der erste Start die alten Einstellungen löschen kann, auch den Schlüssel von Home Assistant. Home Assistant setzt danach von selbst einen neuen.

**Fertig, wenn** der Voice PE in Home Assistant wieder verfügbar ist. Klappt der Installer bei dir nicht, lade `voiceport-voice-pe.factory.bin` aus dem [neuesten Release](https://github.com/ringind/voiceport/releases/latest) und installiere diese Datei mit [ESPHome Web](https://web.esphome.io/), oder [baue die Firmware selbst](#firmware-selbst-bauen).

### 5. Aktivierungswörter wählen und Antwort testen
1. Auf der Geräteseite des Voice PE **Aktivierungswort** und, wenn gewünscht, **Aktivierungswort 2** wählen. Nach dem ersten Flashen gilt „Okay Nabu“.
2. Ohne Musik: Aktivierungswort sagen, den Ton abwarten und „Wie spät ist es?“ fragen. Die Antwort kommt nur aus dem gewählten Player.
3. Sprachlautstärke anpassen und wiederholen.
4. Mit Musik, sofern dein Player [das kann](#welche-player-funktionieren): Nach der Antwort läuft die Musik mit der alten Lautstärke weiter.
5. Eine längere Frage stellen und die Antwort mit der Taste am Voice PE abbrechen.

**Fertig, wenn** die Antwort aus deinem Player kommt. Falls nicht, hilft [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt).

**Auf Wunsch, Sprechen ohne Pause:** Unter **Einstellungen > System > Labs** die Funktion **Next-generation voice** einschalten. Dann musst du den Ton nicht mehr abwarten. Mit Home Assistant OS wird die App „Voice Support“ dabei von selbst installiert, bei einem Container musst du sie selbst betreiben ([Anleitung](https://www.home-assistant.io/integrations/voice_support/)). Sie lädt zuerst etwa 174 MB und prüft „Okay Nabu“, „Hey Jarvis“ und „Hey Mycroft“. Ist ein anderes Wort aktiv, bleibt es bei Ton und kurzer Pause.

## Firmware selbst bauen
Nur nötig, wenn du die Firmware ändern oder das fertige Abbild nicht verwenden willst. Du brauchst macOS oder Linux, [uv](https://docs.astral.sh/uv/), `git` und rund 5 GB Platz. Der erste Build dauerte im Test etwa 15 Minuten. `voiceport-firmware.zip` aus dem [neuesten Release](https://github.com/ringind/voiceport/releases/latest) entpacken oder dieses Repository klonen. Dann im Ordner `firmware/`:

1. WLAN-Daten anlegen und in `secrets.yaml` eintragen. Bei dieser Variante kommen sie nur aus dieser Datei, eine Einrichtung per Bluetooth oder App gibt es nicht.

   ```sh
   cp secrets.example.yaml secrets.yaml
   ```

2. Prüfen und bauen. Das verändert das Gerät noch nicht.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.2 esphome config voiceport.yaml
   uvx --python 3.13 --from esphome==2026.12.2 esphome compile voiceport.yaml
   ```

3. Den Voice PE per USB anschließen und flashen. Bei mehreren Anschlüssen fragt er nach dem richtigen. Kabel bis zum Ende nicht trennen.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.2 esphome upload voiceport.yaml --device SERIAL
   ```

`secrets.yaml`, der Ordner `.esphome/` und selbst gebaute Firmware enthalten dein WLAN-Passwort. Nicht weitergeben.

Danach geht es mit Punkt 5 von [Schritt 4](#4-firmware-installieren) weiter.

## Fragen und Antworten
**Warum braucht der Voice PE eine andere Firmware?** Die Original-Firmware spielt jede Antwort selbst ab. Erst die VoicePort-Firmware übergibt sie an Home Assistant und wartet, bis der Player fertig ist.

**Wie kommt die Antwort schneller?** Die meiste Zeit vergeht, während ein Sprachmodell nachdenkt. Am meisten helfen ein kurzer erster Satz und einfache Befehle ohne Sprachmodell. Wie das geht und was VoicePort selbst tut: [schneller Weg](docs/de/fast_path.md).

**Brauche ich einen Sonos-Lautsprecher?** Nein, aber mit Sonos und Music Assistant geht es am besten, weil sie auch bei laufender Musik sprechen können. Was andere Player können, zeigt die [Tabelle](#welche-player-funktionieren).

**Warum antwortet mein Streaming-Player nicht, während er spielt?** Viele Player haben eine Warteschlange, die Home Assistant weder lesen noch wiederherstellen kann. Eine Antwort würde sie löschen, deshalb lässt VoicePort den Player in Ruhe und der Voice PE spricht selbst. Gibt es den Player auch über Music Assistant, wähle ihn dort.

**Macht der Voice PE selbst noch Geräusche?** Ja: Signaltöne, Timer, den Hinweiston vor Ansagen und Musik, die du auf ihm abspielst. Die Sprache geht an den Player und kommt nur vom Voice PE, wenn der Player ausfällt.

**Was passiert, wenn der Player oder Home Assistant ausfällt?** Fällt der Player aus, spricht der Voice PE die Antwort selbst. Schaltest du in den Optionen **Voice PE spricht, wenn der Player ausfällt** aus, bleibt die Antwort aus und der LED-Ring leuchtet rot. Fällt Home Assistant aus, gibt es nie eine Antwort.

**Verliere ich mein Gerät oder Automationen in Home Assistant?** Name und Entitäten des Voice PE bleiben erhalten. Die WLAN-Daten musst du meist neu eingeben.

**Enthält die veröffentlichte Firmware WLAN-Daten?** Nein. Deine gibst du nach dem Flashen ein, sie liegen nur auf deinem Voice PE. Selbst gebaute Firmware enthält deine Daten, gib sie deshalb nicht weiter.

**Schickt VoicePort etwas in die Cloud?** VoicePort hat keinen eigenen Cloud-Dienst. Ob deine Frage in die Cloud geht, hängt von Spracherkennung, Assistent und Sprachausgabe ab, die du in Home Assistant nutzt.

**Kann ich mehrere Voice PE nutzen?** Ja, mit je einem VoicePort-Eintrag, jeder mit eigenem Player und eigener Sprachlautstärke. Sie können sich auch einen Player teilen.

**Geht es mit anderen ESPHome-Sprachassistenten?** Nein, nur mit dem Home Assistant Voice Preview Edition.

**Antworten dauern lange. Liegt das an VoicePort?** Meist nicht. In unseren Messungen brauchte VoicePort selbst etwa 0,1 Sekunden, der Assistent dagegen mehrere Sekunden: [Messungen](docs/de/performance.md).

**Bekomme ich Updates automatisch?** Updates der Integration zeigt der Marketplace an. Die Firmware installierst du per USB, und nur, wenn das Release es nennt: [Aktualisieren](#aktualisieren).

**Kann ich zurück?** Ja, mit dem offiziellen Installationsprogramm: [Zurück zur Original-Firmware](#zurück-zur-original-firmware). Das hat bei unserem Gerät geklappt.

## Alternativen
[hass-tts-relay](https://github.com/charludo/hass-tts-relay) hat dasselbe Ziel und geht einen anderen Weg. Verglichen am 2026-12-20 mit dessen Version 0.2.0, anhand von Quellcode und Doku, ohne es auszuführen.

| | hass-tts-relay | VoicePort |
| --- | --- | --- |
| **Installation** | Nur eine Integration, der Satellit behält Original-Firmware und Updates | Integration und eine Firmware per USB |
| **Satelliten** | Jeder Assist-Satellit, auch Linux Voice Assistant oder Wyoming | Nur der Voice PE |
| **Player** | Solche mit Ansagen, andere über Music Assistant | Auch einfache Player, deren Medium danach weiterläuft |
| **Ende der Antwort** | Wird am Player nicht erkannt. Der Satellit richtet sich nach der Länge des Tons | Rückfragen beginnen erst, wenn der Player fertig ist |
| **Player fällt aus** | Wird am Satelliten nicht angezeigt | Der Voice PE spricht selbst oder zeigt einen roten LED-Ring |
| **Regeln für Antworten** | Vorlagen, auch abhängig von Zuständen in Home Assistant | Zwei Optionen und eine Karte |
| **Home Assistant** | Hängt sich in interne Funktionen ein, was ein Update brechen kann | Nutzt ein Ereignis und eine Aktion, Interna nur für Extras |

**Kurz:** Willst du nichts flashen oder hast du andere Satelliten, nimm hass-tts-relay. Hast du einen Voice PE und sind dir Rückfragen, Fehleranzeige oder ein einfacher Player wichtig, nimm VoicePort. Nutze nicht beide für denselben Voice PE.

## Aktualisieren
Was sich ändert und ob die Firmware betroffen ist, steht im [Änderungsverlauf](docs/de/CHANGELOG.md) und beim jeweiligen [Release](https://github.com/ringind/voiceport/releases).

1. **Integration:** Player, Sprachlautstärke und Optionen bleiben erhalten.
   - VoicePort unter **Einstellungen > Marketplace** öffnen. Gibt es eine neue Version, steht dort **Update verfügbar**. **Aktualisieren** wählen und bestätigen.
   - Fehlt die neue Version: Dreipunktmenü, **Informationen aktualisieren**. Von selbst prüft der Marketplace Repositorys außerhalb seines Katalogs nur alle 48 Stunden und nach einem Neustart von Home Assistant.
   - Home Assistant neu starten, über **Home Assistant neu starten** auf derselben Seite oder den Hinweis unter **Einstellungen > System > Reparaturen**. Bis dahin läuft die alte Version weiter.
2. **Firmware:** Nur nötig, wenn das Release es nennt. Installiere sie wie in [Schritt 4](#4-firmware-installieren). Wirst du gefragt, ob das Gerät gelöscht werden soll, lass es, dann bleiben die WLAN-Daten erhalten. Baust du selbst, nimm die neuen Quellen und deine vorhandene `secrets.yaml`.

**Von Hand installiert und jetzt zum Marketplace wechseln:** Den Ordner `custom_components/voiceport` sichern, den Eintrag unter **Geräte & Dienste** behalten und VoicePort wie in [Schritt 2](#2-integration-installieren) über den Marketplace installieren. Er ersetzt den Ordner. Danach Home Assistant neu starten.

## Rechte und Datenschutz
- **In Home Assistant:** Einrichten können nur Administratoren. Wie jede eigene Integration läuft VoicePort mit vollem Zugriff innerhalb von Home Assistant. Es bedient nur die Player, die du auswählst, deren Sonos-Taste zum Abbrechen, die Statusaktion des Voice PE und dessen eigenen Player, wenn deiner ausfällt. Diese Taste aktiviert es nur, wenn du den Reparaturhinweis bestätigst.
- **Am Voice PE:** Die ESPHome-Option, mit der ein Gerät Home-Assistant-Aktionen ausführen darf, ist nicht nötig und kann aus bleiben.
- **Im Netzwerk:** Der Player lädt die Antwort direkt von Home Assistant. VoicePort nutzt keinen eigenen Cloud-Dienst.
- **„Wie bitte?“:** Die letzte Antwort hält VoicePort nur im Arbeitsspeicher, nicht in Protokoll, Zustand oder Diagnose. Bei „kürzer bitte“ bekommt das Sprachmodell deines Assistenten eine längere Antwort, die nicht von Home Assistant selbst stammt, noch einmal.
- **Töne:** Bestätigungs- und Fehlerton lassen sich ohne Anmeldung von Home Assistant abrufen, weil der Player sie laden muss. Andere Dateien im Ordner werden nicht ausgeliefert.
- **Adresse für den Player:** Der Player bekommt eine Antwort über eine Adresse von VoicePort mit zufälligem Namen. Sie funktioniert ohne Anmeldung, nur für diese Antwort, und wird zurückgezogen, wenn der Player sie nicht nutzt.
- **Antwort-Adressen:** Die Adresse (URL) einer Antwort enthält ein Zugriffstoken. Wer sie kennt, kann die Antwort ohne Anmeldung abrufen, bis sie nach einigen Minuten verfällt. VoicePort protokolliert sie nicht. Home Assistant speichert sie aber in der Recorder-Datenbank und schreibt sie bei Protokollstufe DEBUG mit, ebenso das Geräteprotokoll des Voice PE. Protokolle deshalb vor dem Teilen prüfen.

Wer die Adressen nicht in der Datenbank haben will, ergänzt `configuration.yaml` und startet neu. Einen vorhandenen Abschnitt `recorder:` erweitern, nicht doppelt anlegen:

```yaml
recorder:
  exclude:
    event_types:
      - esphome.voiceport_tts
```

## Wenn etwas nicht klappt
| Beobachtung | Prüfen |
| --- | --- |
| Der Voice PE antwortet selbst | Entweder kann der Player die Antwort gerade nicht abspielen: Drücke auf der Geräteseite des Voice PE **Ausgabe testen**, die Meldung nennt den Grund. Oder die Original-Firmware läuft: Dann steht in den Diagnosedaten `has_voiceport_firmware: false`. |
| LED-Ring etwa 1 Sekunde rot, keine Antwort | Auf der Geräteseite des Voice PE **Ausgabe testen** drücken, die Meldung nennt den Grund. Ist in den Optionen ein Player gewählt? Passt er zur [Tabelle](#welche-player-funktionieren)? |
| Der Voice PE antwortet erst nach mehreren Sekunden selbst | Die Integration fehlt oder ist deaktiviert, oder der Player erreicht Home Assistant nicht. Auf der Geräteseite des Voice PE **Ausgabe testen** drücken, die Meldung nennt den Grund. |
| Keine Antwort, rot erst nach etwa 15 Sekunden | Home Assistant ist nicht erreichbar. |
| Keine Antwort, rot erst nach 20 Sekunden oder mehr | Der Player hat die Antwort geladen, aber keinen Start gemeldet. Auf der Geräteseite des Voice PE **Ausgabe testen** drücken, die Meldung nennt den Grund. |
| Der Anfang der Frage fehlt | Ohne „Next-generation voice“ erst nach dem Aktivierungston sprechen, siehe [Schritt 5](#5-aktivierungswörter-wählen-und-antwort-testen). |
| Trotz „Next-generation voice“ kommt der Aktivierungston | Läuft die App „Voice Support“? Kann sie alle gewählten Aktivierungswörter prüfen? |
| Hinweis unter **Einstellungen > System > Reparaturen** | Der Player fehlt oder wird nicht unterstützt. Der Hinweis nennt den nächsten Schritt. |
| Keine Antwort, aber auch kein rotes Licht | Ist in den [Optionen](#gesprochen-ton-oder-still) ein Ton oder Stille gewählt? |

**Diagnosedaten:** **Einstellungen > Geräte & Dienste > VoicePort**, Dreipunktmenü des Eintrags, **Diagnosedaten herunterladen**. `next_response` zeigt, wie eine Antwort jetzt gespielt würde oder warum nicht, zum Beispiel `queue` (mögliche Warteschlange) oder `paused`. Enthalten ist die Entitäts-ID des Players, aber keine Titel, Adressen oder MAC.

**Protokoll:** Den Grund für ausgelassene Antworten schreibt VoicePort auf Stufe INFO („not played on“). Einschalten in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.voiceport: info
```

## Zurück zur Original-Firmware
1. Voice PE per USB anschließen.
2. Das [offizielle Installationsprogramm](https://esphome.github.io/home-assistant-voice-pe/) in einem Browser mit Web Serial öffnen, etwa Chrome oder Edge am Rechner.
3. Verbinden, den Anschluss des Voice PE wählen und installieren. 26.9.0 ist das neueste stabile Release, es steht unter „Install Specific Version“.
4. Auf Nachfrage die WLAN-Daten im Browser eingeben. Nach der Installation bietet das Programm auch „Erase User Data“ an. Das brauchst du nicht.
5. In Home Assistant braucht der Voice PE unter **Einstellungen > Geräte & Dienste** deine Aufmerksamkeit: Bestätige, dass er die Verschlüsselung deaktiviert hat. Bis dahin sind seine Entitäten nicht verfügbar. Danach setzt Home Assistant von selbst einen neuen Schlüssel.
6. Aktivierungswörter neu wählen, Empfindlichkeit und Lautstärke prüfen. Sie stehen wieder auf Standard („Okay Nabu“). Name, Bereich und Assistenten bleiben erhalten.
7. Testfrage stellen. Der Voice PE antwortet wieder selbst.

Die Integration darf dabei installiert bleiben, sie hat dann nur nichts zu tun. Prüfsumme des Werksabbilds: [firmware/README.md](docs/de/firmware/README.md#rückweg-zur-original-firmware).

## Deinstallation
Zuerst die Firmware, sonst bleibt der Voice PE stumm.

1. [Original-Firmware aufspielen](#zurück-zur-original-firmware) und mit einer Frage prüfen.
2. **Einstellungen > Geräte & Dienste > VoicePort**: jeden Eintrag über das Dreipunktmenü löschen. Die Entitäten von VoicePort, zum Beispiel „Sprachlautstärke“, verschwinden mit. Home Assistant warnt allgemein vor dem Löschen von Geräten, der Voice PE bleibt aber in ESPHome eingerichtet.
3. Im Marketplace VoicePort öffnen, Dreipunktmenü, **Deinstallieren**. Danach unter **Über Link hinzufügen** den Link entfernen. Bei Installation von Hand stattdessen den Ordner `custom_components/voiceport` löschen.
4. Home Assistant neu starten.
5. Eigene Ergänzungen zurücknehmen: `recorder:` und `logger:` in `configuration.yaml`, den Ordner `voiceport/sounds`, bei Sonos die Taste „Durchsage abbrechen“.
6. Falls du die Firmware selbst gebaut hast, auf dem Rechner `firmware/secrets.yaml` und `firmware/.esphome/` löschen, sie enthalten das WLAN-Passwort.

## Entwicklung
Beide Teile liegen in diesem Repository. Einstieg: [Architektur](docs/de/ARCHITECTURE.md). Technische Doku: [Protokoll](docs/de/protocol.md), [Prüfliste](docs/de/checks.md), [Firmware](docs/de/firmware/README.md), [Tests](docs/de/tests/README.md), [Messungen](docs/de/performance.md), [Ideen](docs/de/improvements.md), [Roadmap](docs/de/ROADMAP.md). Alle Dokumente gibt es auf Deutsch und [Englisch](README.md).

1. Das Repository klonen und den Ordner im Coding Assistant öffnen. [START.md](START.md) als Prompt verwenden.
2. Nach jedem abgeschlossenen Schritt kannst du den Chat leeren und im selben Ordner „weitermachen“ schreiben. Assistenten ohne automatisches AGENTS.md benötigen dessen Inhalt als dauerhafte Projektregel. Dateien einschließlich STATUS.md bei einem Rechnerwechsel mitnehmen.
3. `python next.py` (Python 3) zeigt nur die aktuelle Karte. Der Assistent aktualisiert STATUS.md nach bestandenem Test.
4. `python tools/package.py` baut getrennte Archive für Integration und Firmware in `dist/`, siehe [Prüfliste](docs/de/checks.md), „Pakete“. Fertiges Firmware-Abbild und Web-Installer baut GitHub, sobald ein Release veröffentlicht wird („CI: Firmware“).

## Lizenz
VoicePort steht unter der [MIT-Lizenz](LICENSE). Die Firmware baut auf [home-assistant-voice-pe](https://github.com/esphome/home-assistant-voice-pe) und [ESPHome](https://github.com/esphome/esphome) auf, die beim Bauen geladen werden und eigene Lizenzen haben (GPLv3 und MIT, Töne CC BY 4.0). Für gebaute Firmware gilt deshalb auch die GPLv3. Jedes veröffentlichte Abbild kommt mit seinem vollständigen Quellcode und allen Lizenztexten: [firmware/README.md](docs/de/firmware/README.md#lizenz).
