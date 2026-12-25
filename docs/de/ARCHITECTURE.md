# Architektur
Wie VoicePort aufgebaut ist und warum. Für alle, die den Code ändern oder prüfen wollen. Installation und Nutzung: [README](../../README.de.md). Maßgeblich ist die [englische Fassung](../../ARCHITECTURE.md).

Das hier ist der Überblick. Einzelheiten und Nachweise stehen in den verlinkten Dokumenten, vor allem im [Protokoll](protocol.md), im [Audiopfad der Firmware](firmware/audio.md) und in der [Prüfliste](checks.md).

## Überblick
Der Voice PE hört zu, Home Assistant (HA) denkt, ein Mediaplayer deiner Wahl spricht. VoicePort besteht aus zwei Teilen, die nur zusammen funktionieren:

- Die **Firmware** ersetzt die interne Sprachausgabe. Statt eine Antwort abzuspielen, übergibt sie deren Adresse an HA und hält den Dialog offen, bis die Wiedergabe beendet ist.
- Die **Integration** nimmt die Adresse entgegen, spielt sie auf dem gewählten Player ab, stellt den Player wieder her und meldet dem Gerät das Ergebnis.

```mermaid
flowchart LR
  subgraph PE["Voice PE (Firmware)"]
    VA["voice_assistant<br/>(ESPHome)"] --> Relay["vp_relay<br/>stummer Player"]
    Relay --> Handover["uebergabe.yaml<br/>ID, Ereignisse, Zeitgrenzen"]
    Relay -- "Vorton" --> Speaker["interner Lautsprecher"]
  end
  subgraph HA["Home Assistant"]
    Pipeline["Assist-Pipeline<br/>und Sprachausgabe"]
    VP["Integration VoicePort"]
  end
  Player["Gewählter Mediaplayer"]
  VA <-- "Audio, Pipeline-Ereignisse" --> Pipeline
  Handover -- "Ereignis voiceport_prepare / _tts / _stop" --> VP
  VP -- "Aktion voiceport_status" --> Handover
  VP -- "Wiedergabe, Lautstärke, Rückkehr" --> Player
  Player -- "lädt das Audio" --> VP
  VP -- "lädt es einmal" --> Pipeline
```

Alles zwischen Voice PE und HA läuft über die bestehende, verschlüsselte ESPHome-Verbindung. VoicePort öffnet keinen Port und hat keinen eigenen Dienst. An Spracherkennung, Assistent und Sprachausgabe ist es nicht beteiligt.

## Bestandteile
### Integration (`custom_components/voiceport/`)
Ein Konfigurationseintrag je Voice PE, erkannt an der MAC-Adresse. Player, Sprachlautstärke, der Umgang mit der Musik und die Antwortregeln stehen in den Optionen des Eintrags.

| Bereich | Module | Aufgabe |
| --- | --- | --- |
| Einrichtung | `__init__.py`, `config_flow.py`, `satellite.py`, `number.py`, `select.py`, `button.py` | Verbindet alle Teile, findet den Voice PE in den Registern, stellt die Entitäten bereit |
| Ausgabe-Player | `selection.py` | Hält den Player von der Frage bis zum Ende der Antwort fest, auch wenn eine Automation ihn umschaltet |
| Eingang | `incoming.py` | Nimmt die drei Ereignisse des eigenen Geräts an und prüft ID und URL |
| Reihenfolge | `queue.py` | Je Player eine Antwort nach der anderen, erkennt Doppelte, sendet genau eine Endmeldung |
| Entscheidung | `player_state.py`, `player_types.py`, `strategy.py` | Erfasst den Player, weiß, was seine Integration kann, und entscheidet, ob und wie er unterbrochen werden darf |
| Antwort | `responses.py`, `warm.py` | Bereitet vor, während der Assistent nachdenkt, und entscheidet, wer spricht: der Player oder der Voice PE |
| Wiedergabe | `speech.py`, `relay.py`, `announce.py`, `output.py`, `playback.py`, `duration.py` | Führt eine Antwort aus, reicht den Ton weiter, steuert den Player, erkennt Start und Ende |
| Lautstärke | `volume.py`, `user_change.py`, `journal.py` | Der einzige Ort, der eine Lautstärke ändert. Kennt die echte, lässt die Wahl des Benutzers stehen und stellt nach einem Absturz zurück |
| Rückkehr | `restore.py` | Bringt den Player nach einer Antwort zu seinem Medium zurück |
| Zuhören | `ducking.py` | Stellt den Ausgabe-Player und weitere gewählte Player leiser, während der Voice PE zuhört |
| Lautstärkebefehle | `volume_command.py` | Wendet „leiser“ und ähnliche Befehle auf die alte Lautstärke an, wenn sie die abgesenkte getroffen haben |
| „Wie bitte?“ | `pardon.py` | Merkt sich die letzte Antwort und beantwortet „Wie bitte?“ und „kürzer bitte“ über Satzauslöser von HA |
| Antwortregeln | `rules.py`, `sounds.py` | Entscheidet, ob eine Antwort gesprochen, durch einen Ton ersetzt oder weggelassen wird, und liefert die Töne aus |
| Mehrere Geräte | `repeats.py`, `speaker.py` | Spielt dieselbe Ansage an mehrere Voice PE mit einem Player nur einmal, erkennt einen Lautsprecher mit zwei Entitäten |
| Automationen | `services.py` | Aktion `voiceport.stop` |
| Einrichtungshilfe | `output_check.py` | Spielt einen Testton wie eine Antwort und nennt den Grund, wenn es nicht klappt |
| Rückmeldung | `status.py`, `target.py`, `repairs.py`, `diagnostics.py` | Status an das Gerät, Reparaturhinweise, auch behebbare, Diagnosedaten |
| Kompatibilität | `wake_words.py` | Füllt die Felder für Aktivierungswörter bei Firmware, die keine Ansagen meldet. Sonst tut es nichts |

Warteschlange und Leiserstellen teilen sich alle Einträge über `hass.data`, weil mehrere Voice PE denselben Player nutzen können.

### Firmware (`firmware/`)
Eine ESPHome-Konfiguration auf Basis des Originals `home-assistant-voice-pe`, das auf einen Commit festgelegt ist und beim Bauen geladen wird.

| Datei | Aufgabe |
| --- | --- |
| `core.yaml` | Gemeinsamer Teil: festgelegte Basis, Töne, Aktivierungswörter, MP3 als Ansageformat |
| `voiceport.yaml` | Zum Selbstbauen, WLAN-Daten aus `secrets.yaml` |
| `voiceport.factory.yaml` | Für das veröffentlichte Abbild, WLAN-Einrichtung nach dem Flashen, keine Zugangsdaten |
| `components/voiceport_relay/` | Stummer Player `vp_relay`. ESPHome glaubt, dass er spielt, tatsächlich wird die Adresse weitergereicht |
| `uebergabe.yaml` | Übergabe an HA: IDs, Ereignisse, Statusaktion und Zeitgrenzen |
| `dialog.yaml`, `dialog.h` | Halten den Dialog von ESPHome im Takt mit der externen Wiedergabe: LED, Stopp-Wort, Rückfrage |
| `probe/` | Führt Protokoll und Dialog als Programm auf dem Rechner aus, ohne Gerät |

Töne, Timer und Musik auf dem Voice PE nutzen weiter dessen internen Player.

### Installer (`web/`, `tools/release_firmware.py`)
Eine statische Seite auf GitHub Pages mit ESP Web Tools. Sie flasht das veröffentlichte Abbild aus dem Browser über USB. Die Seite lädt alles von der eigenen Adresse, ESP Web Tools liegt mit fester Prüfsumme bei. `tools/release_firmware.py` prüft das fertige Abbild auf Zugangsdaten und erzeugt die Seite sowie Quellen und Lizenztexte für das Release.

### CI und Releases (`.github/workflows/`)
| Workflow | Läuft bei | Aufgabe |
| --- | --- | --- |
| `tests.yml` | Push, Pull Request, täglich | `pytest` mit festgelegten Paketen. Prüft auch Dokumente, Übersetzungen und Workflows |
| `beta.yml` | Täglich | `pytest` mit dem neuesten Home Assistant, Betas eingeschlossen. Blockiert nichts, warnt nur früh |
| `hassfest.yml`, `hacs.yml` | Push, Pull Request, täglich | Regeln von HA und HACS |
| `firmware.yml` | Änderungen an `firmware/`, `web/`, `tools/` oder am Workflow selbst, wöchentlich | Baut beide Varianten der Firmware von Grund auf |
| `probe.yml` | Änderungen an `firmware/` oder am Workflow selbst, wöchentlich | Spielt Home Assistant gegen den Dialog der Firmware, kompiliert für den Computer |
| `release.yml` | Ein Release wird veröffentlicht | Baut das Abbild, hängt es mit Quellen und Lizenzen an und veröffentlicht danach den Installer (nicht bei Vorabversionen) |

Integration und Firmware haben dieselbe Versionsnummer. `tools/package.py` baut `voiceport.zip` und `voiceport-firmware.zip` und bricht ab, wenn die Versionen voneinander abweichen. Beide Archive werden beim Anlegen des Releases angehängt. Schritte: [Prüfliste](checks.md#releases).

## Ablauf einer Sprachanfrage
```mermaid
sequenceDiagram
  participant D as Voice PE
  participant H as HA-Pipeline
  participant V as VoicePort
  participant P as Player
  D->>H: Aktivierungswort, Frage
  D->>V: voiceport_prepare (id)
  V->>D: ready
  Note over V,P: Musik ist leiser, während der Voice PE zuhört
  H->>D: Adresse der Antwort
  D->>V: voiceport_tts (id, url)
  V->>D: accepted
  V->>P: alte Lautstärke zurück, dann Antwort abspielen
  P->>V: lädt das Audio (von HA weitergereicht)
  V->>D: playing
  Note over V,P: Ende abwarten, Player wiederherstellen
  V->>D: finished
  Note over D: bereit, oder hört nach einer Rückfrage wieder zu
```

1. **Zuhören:** HA setzt den Satelliten auf `listening`. `ducking.py` stellt laufende Musik leiser. Sobald der Zustand wechselt, kommt die alte Lautstärke zurück.
2. **Adresse:** HA liefert die Adresse der Antwort am Ende der Pipeline. Bei langen Antworten reicht das Gerät sie schon weiter, während der Assistent noch schreibt, sofern die Sprachausgabe streamen kann.
3. **Übergabe:** `vp_relay` erhält den Abspielbefehl. Das Gerät erzeugt eine zufällige ID und sendet genau einmal `esphome.voiceport_tts`. HA ergänzt die `device_id`.
4. **Prüfung:** `incoming.py` nimmt nur Ereignisse des eigenen Geräts an, und nur Adressen dieser HA-Instanz unter den Pfaden für Sprachausgabe oder umgewandelte Ansagemedien.
5. **Regel und Warteschlange:** `rules.py` schlägt nach, was der Assistent getan hat. Eine Antwort, die still bleiben soll, erhält sofort `stopped` und geht nicht weiter. Sonst erhält die Antwort `accepted` und wartet, bis der Player frei ist, höchstens 60 s.
6. **Vorbereitung:** Zuerst wird die alte Lautstärke wiederhergestellt, damit die abgesenkte nie als ursprüngliche gilt. Erst danach wird der Player erfasst und eine Strategie gewählt.
7. **Wiedergabe:** Der Player lädt das Audio über eine Adresse von VoicePort, das es einmal von HA lädt und sofort weiterreicht. So kennt VoicePort die Länge und weiß, ob der Player es abgerufen hat. Viele Player melden das Ende nicht oder nicht unterscheidbar von einem Stopp, deshalb ist die Länge nötig, um beides auseinanderzuhalten. Ruft der Player es nicht rechtzeitig ab, wird die Adresse zurückgezogen und der Voice PE spricht ([schneller Weg](fast_path.md)).
8. **Ende:** Der Player wird wiederhergestellt, danach folgt genau eine Endmeldung: `finished`, `stopped` oder `error`. Das Gerät teilt HA mit, dass die Ausgabe vorbei ist. Nach `finished` hört es ohne Aktivierungswort wieder zu, falls der Assistent etwas gefragt hat.

**Stopp:** Taste, Stopp-Wort oder Aktivierungswort beenden den Dialog am Gerät sofort. Das Gerät sendet `esphome.voiceport_stop`, die Integration bricht die Antwort ab und stellt den Player wieder her. Eine bereits laufende Wiederherstellung unterbricht ein Stopp nicht.

**Fehler:** Beide Seiten haben eigene Zeitgrenzen, eine verlorene Meldung blockiert das Gerät also nie. Während einer Antwort meldet sich die Integration alle 5 s. Hört das Gerät gar nichts, spricht es selbst. Alle Grenzen: [Protokoll](protocol.md#zeitgrenzen).

## Ansagen und Gespräche
`assist_satellite.announce`, `start_conversation` und `ask_question` nehmen denselben Weg wie eine Antwort. Weil `voice_assistant` mit `vp_relay` einen Player hat, meldet ESPHome an HA, dass das Gerät Ansagen und Gespräche unterstützt.

- **Vorton:** Ihn spielt der Voice PE selbst. Nur die Sprache geht an den Player, weil zwei Aufträge nacheinander dort eine Pause erzeugen würden.
- **Sprache:** `vp_relay` reicht die Adresse als `voiceport_tts` weiter. Warteschlange, Strategie und Status sind dieselben wie bei einer Antwort.
- **Eigenes Audio (`media_id`):** HA leitet es über den Umwandler von ESPHome. Jeder Abruf beendet dort den vorigen. VoicePort ruft es nur einmal ab und reicht den Ton weiter.
- **Gespräch:** Nach `finished` hört das Gerät ohne Aktivierungswort zu. Nach einem Stopp, einem Fehler, bei stummem Mikrofon oder klingelndem Timer nicht.

Einzelheiten: [Audiopfad](firmware/audio.md#ansagen-karte-41-2026-12-20).

## Anbindung der Player
`check_player` in `strategy.py` ist eine Funktion ohne Nebenwirkungen. Sie entscheidet anhand des Player-Zustands und der Sprachlautstärke. Im Zweifel bleibt der Player unberührt, und der Voice PE spricht die Antwort selbst (Option `voice_pe_fallback`, ab Werk an).

| Strategie | Wann | Was passiert |
| --- | --- | --- |
| `ANNOUNCE` | Sonos, Music Assistant und Squeezebox, wenn der Player Ansagen unterstützt. ESPHome, wenn ein Medium aktiv ist und Ansagen eine eigene Pipeline haben | Der Player spricht mit eigener Lautstärke (ESPHome: mit der des Mediums) und setzt die Musik selbst fort |
| `PLAY` | Andere Player, es läuft nichts | Lautstärke setzen, abspielen, Lautstärke zurücksetzen |
| `RESTORE` | Andere Player mit einfachem Audio, das sich neu starten lässt | Pausieren, Lautstärke setzen, abspielen, dann das alte Medium an seiner Position neu starten |
| Auslassen | Alles andere, zum Beispiel mögliche Warteschlange, pausierte Medien, Gruppen oder angenommener Zustand | Keine Aktion am Player. Der Voice PE spricht selbst, oder `error` geht an das Gerät |

### Sonos
- **Wiedergabe:** `media_player.play_media` mit `announce: true` und der Lautstärke in `extra`. Sonos mischt die Sprache in die Musik.
- **Ende:** HA gibt es nicht weiter. VoicePort wartet die Länge der Antwort plus 1 s ab, gerechnet frühestens ab dem ersten verfügbaren Audio. `finished` heißt deshalb „angenommen und genug Zeit vergangen“, nicht „nachweislich gehört“.
- **Stopp:** Über die HA-Taste „Durchsage abbrechen“, die ab Werk deaktiviert ist. Ohne sie spricht der Lautsprecher die Antwort zu Ende.

### Music Assistant
- **Wiedergabe:** `music_assistant.play_announcement`, ohne dessen eigenen Vorton. Music Assistant mischt oder pausiert die Musik und stellt sie selbst wieder her.
- **Ende:** Die Aktion kehrt erst zurück, wenn die Durchsage vorbei ist. Der Start wird nicht gemeldet. Als Start gilt das erste verfügbare Audio, sonst die Startgrenze von 20 s.
- **Stopp:** Nicht möglich. Die Durchsage spricht zu Ende, obwohl das Gerät schon frei ist.
- **Lautstärke:** Music Assistant wendet eigene Grenzen an, ab Werk 15 bis 75 %.

Einzelheiten: [Music Assistant](music_assistant.md).

### Squeezebox und ESPHome
Nach dem Quellcode beider Integrationen gebaut, nur mit nachgebildeten Playern getestet.

- **Squeezebox:** `play_media` mit `announce: true` und `announce_volume`. Die Aktion sichert die Playlist, spielt, stellt alles wieder her und kehrt erst dann zurück. Ein Stopp sendet deshalb `media_stop` und lässt die Aktion zu Ende laufen, statt sie abzubrechen.
- **ESPHome:** `play_media` mit `announce: true`, ohne Lautstärke. Das Ende wird wie bei Sonos berechnet, ein Stopp ist nicht möglich. Ohne aktives Medium gilt die normale Wiedergabe, weil sie die Sprachlautstärke setzen kann.

Einzelheiten: [Prüfliste](checks.md#weitere-player-r9-2026-12-20).

### Andere Player
`output.py` steuert die Wiedergabe selbst und leiht sich die [Lautstärke](#lautstärke), `playback.py` verfolgt den Zustand des Players, und `restore.py` nimmt jede Änderung zurück. Jede Änderung wird vor dem Aufruf der Aktion vermerkt, damit auch eine fehlgeschlagene Aktion zurückgenommen wird. Ändert jemand währenddessen die Lautstärke, stoppt den Player oder startet etwas anderes, gilt diese Wahl.

### Was ein Player kann
`player_types.py` beschreibt jede bekannte Integration mit ihren Eigenschaften, zum Beispiel „hat eine eigene Lautstärke für Ansagen“, „meldet das Ende“ oder „kann abbrechen“. Alle anderen Module fragen nach einer Eigenschaft, nie nach dem Namen einer Integration. Für unbekannte Integrationen gelten die vorsichtigen Vorgaben.

| Eigenschaft | Sonos | Music Assistant | Squeezebox | ESPHome | Andere |
| --- | --- | --- | --- | --- | --- |
| Ansage mit eigener Lautstärke | ja | ja | ja | nein | nein |
| Ansage über laufende Medien, in deren Lautstärke | – | – | – | ja | nein |
| Meldet das Ende | nein | ja | ja | nein | nein |
| Kann abbrechen | ja, mit der Taste | nein | ja | nein | – |
| Alte Lautstärke muss vorher gemeldet sein | nein | ja | ja | ja | – |
| Kann beginnen, bevor es die Sprache gibt | ja | nein | nein | nein | nein |

Ein neuer Player mit eigenen Ansagen braucht einen Adapter in `announce.py` und einen Eintrag in `TYPES`. Die Funktion `MEDIA_ANNOUNCE` allein genügt nicht, denn sie belegt weder eine eigene Lautstärke noch, dass die Musik weiterläuft.

## Lautstärke
Zwei Teile von VoicePort ändern eine Lautstärke: das Leiserstellen beim Zuhören und die Sprachlautstärke. Beide tun das nur über `volume.py`, mit einem `SpeakerVolume` je Lautsprecher, auch wenn er zwei Entitäten hat.

- **Leihen und zurückgeben:** Wer eine andere Lautstärke braucht, leiht sie sich. Die alte wird vor der ersten Aktion im Speicher vermerkt. So kehrt sie auch nach einer fehlgeschlagenen Aktion oder einem Absturz zurück.
- **Die echte Lautstärke:** Player melden eine Änderung oft erst Sekunden später. Bis zu 10 s lang weiß `SpeakerVolume` deshalb, dass eine Meldung nahe der abgesenkten Lautstärke veraltet ist, und nennt die alte. Sonst muss das niemand beachten.
- **Der Benutzer gewinnt:** Wählt jemand währenddessen eine andere Lautstärke oder schaltet stumm, wird nichts zurückgegeben. Die Regeln dafür gibt es einmal, für das Zuhören und für die Antwort.
- **Reihenfolge:** Nur wer die Sperre des Lautsprechers in der Warteschlange hält, leiht sich die Lautstärke. Ausgenommen sind Lautstärkebefehle, sie gelten sofort.

`tests/test_volume.py` schlägt fehl, wenn ein anderes Modul eine Lautstärke setzt oder nach dem Namen einer Integration fragt.

## Leiserstellen beim Zuhören
Im Code heißt das „Ducking“: Die Musik wird leiser, während der Voice PE zuhört. Es ist von der Wiedergabe der Antwort getrennt.

- **Auslöser:** Der Zustand `listening` des Satelliten, auch bei Rückfragen. Jeder andere Zustand beendet es, nach 60 s endet es in jedem Fall.
- **Pegel:** 30 % der aktuellen Lautstärke, mindestens 1 %.
- **Je Player gemeinsam:** Die Musik bleibt leise, solange einer der Voice PE zuhört. Sonst hielte ein zweiter die abgesenkte Lautstärke für die ursprüngliche.
- **Nie während einer Antwort:** Das Leiserstellen braucht dieselbe Sperre wie die Warteschlange.
- **Weitere Player (Option):** jeder mit eigener Instanz, damit ein Fernseher, der nicht reagiert, nie die Antwort verzögert. Sie bleiben leise, bis der Satellit wieder ruht, also nach der Antwort, höchstens 5 Minuten. Eine Rückfrage lässt sie leise. Ein Lautstärkebefehl für einen von ihnen beendet das vorher und gilt für seine alte Lautstärke.
- **Vor der Antwort:** Zuerst wird die alte Lautstärke gesetzt. Bei Sonos genügt, dass der Player sie angenommen hat, weil die Ansage eine eigene Lautstärke hat. Einfache Player mit Sprachlautstärke warten ebenfalls nicht auf die Meldung, `volume.py` nennt die alte Lautstärke, bis sie gemeldet ist. Bei Music Assistant, Squeezebox, ESPHome und ohne Sprachlautstärke wartet VoicePort, bis HA die alte Lautstärke meldet, höchstens 10 s.
- **Entfällt**, wenn nichts läuft, der Player stumm oder eine HA-Gruppe ist, nur einen angenommenen Zustand hat oder seine Lautstärke unbekannt oder nicht einstellbar ist.
- **Eingriffe des Benutzers** in Lautstärke oder Stummschaltung während des Zuhörens bleiben erhalten.
- **Lautstärkebefehle:** HA führt „leiser“ oft aus, bevor der Player die alte Lautstärke gemeldet hat. `volume_command.py` liest den Befehl aus dem Chatprotokoll von HA, und das Ducking wendet ihn noch einmal auf die alte Lautstärke an. Methoden des Players werden nicht verändert.
- **Sonos mit einer Ansage (Option):** Statt die Lautstärke zu ändern, spielt VoicePort Stille als Ansage, für die Sonos die Musik selbst absenkt. Die Taste zum Abbrechen beendet sie.

## Wichtige Entscheidungen
| Entscheidung | Grund |
| --- | --- |
| Das Gerät übergibt die Antwort, HA greift sie nicht ab | Pipeline-Ereignisse gehen nur an die Satelliten-Entität. Abgreifen hieße, in HA-Interna einzugreifen, und die interne Sprache muss ohnehin in der Firmware abgeschaltet werden |
| Ereignis an HA, Aktion zurück an das Gerät | Ein Ereignis braucht keine Freigabe. Damit das Gerät Aktionen aufrufen darf, wäre eine ESPHome-Option nötig, die ab Werk aus ist |
| Stummer Player statt gar keinem | ESPHome behält seinen normalen Ablauf. LED, Rückfragen, Ansagen und die Meldung an HA funktionieren wie im Original |
| Lieber keine Antwort vom Player als eine zerstörte Warteschlange | HA kann die Warteschlange eines Players weder lesen noch wiederherstellen |
| Der interne Lautsprecher ersetzt nur einen ausgefallenen Player, abschaltbar | Sprache kommt vom gewählten Player. Der Voice PE spricht nur, wenn der Player den Ton nicht abgerufen hat und ihn auch nicht mehr bekommen kann. Sonst wäre sie womöglich doppelt zu hören |
| Länge berechnen statt dem Player vertrauen | Viele Player melden das Ende nicht oder nicht unterscheidbar von einem Stopp |
| Genau eine Endmeldung, nach der Wiederherstellung | Eine Rückfrage öffnet das Mikrofon erst, wenn der Player wieder frei ist |
| Adressen nie protokollieren | Sie enthalten ein Zugriffstoken. Die Protokolle nennen deshalb nur die Art eines Fehlers, nicht seine Meldung |
| Versionen und Commits festlegen | Builds bleiben reproduzierbar, soweit die Basis das zulässt. Änderungen an ESPHome-Interna fallen beim Aktualisieren auf |
| Für die Antwortregeln Debug-Daten lesen und im Zweifel sprechen | HA teilt dem Gerät nur den Text mit. Die Alternative wäre, die Pipeline abzugreifen. Fehlen die Daten, geht nichts kaputt |
| Abbild nur mit Quellen und Lizenzen veröffentlichen | Die Firmware steht unter der GPLv3 |

## Bekannte Grenzen
Die Grenzen für Nutzer stehen in der [README](../../README.de.md#grenzen). Für die Entwicklung sind diese wichtig:

- **ESPHome-Interna:** `dialog.h` greift auf geschützte Felder von `voice_assistant` zu. Fehlt eines, schlägt der Build fehl. Ändert sich nur ihr Verhalten, zeigt das nur die Dialogprobe. Die CI führt sie bei jeder Änderung an der Firmware aus, also auch bei einer ESPHome-Aktualisierung.
- **Vorabversion als Basis:** Die Firmware baut auf 26.12.0 des Originals auf, einer Vorabversion. Das Modell des Stopp-Worts und einige Python-Pakete sind nicht festgelegt.
- **HA-Interna:** `wake_words.py` nutzt eine private Methode der ESPHome-Integration, aber nur bei Firmware, die keine Ansagen meldet.
- **Weitere HA-Interna:** `rules.py` liest die Debug-Läufe von `assist_pipeline`, `volume_command.py` das Chatprotokoll von `conversation`. Beide lesen nur. Ändern sie sich, wird jede Antwort gesprochen und Befehle werden nicht mehr wiederholt. `pardon.py` meldet Sätze beim Agent-Manager von `conversation` an, aber nur, solange sein Voice PE zuhört. Ändert sich das, bekommt der Assistent „Wie bitte?“.
- **Ende bei Sonos:** Es ist berechnet, nicht gemeldet. Ist die Länge unbekannt, bleibt der Player 300 s reserviert.
- **Unbekannte Länge bei anderen Playern:** Ein Stopp am Player sieht dann wie ein normales Ende aus.
- **Zeitgrenzen im ungünstigsten Fall:** Nur mit älterer Firmware, ohne Meldungen alle 5 s: Das Gerät wartet 90 s auf den Start. Warteschlange (60 s), Rückkehr zur alten Lautstärke (10 s) und Start (20 s) können zusammen länger dauern. Das Gerät gibt dann auf, und die Integration beendet die Antwort.
- **HA stürzt beim Zuhören oder Sprechen ab:** Der Player behält die geänderte Lautstärke, bis HA wieder gestartet ist, dann stellt VoicePort sie wieder her. Unterbrochene Musik läuft nicht weiter.
- **Abgerufen heißt nicht gehört:** Hat ein Player den Ton abgerufen, spielt ihn aber nicht, bleibt er still und der Voice PE auch.
- **Ein Lautsprecher, zwei Entitäten:** Wird nur erkannt, wenn beide dieselbe eindeutige ID haben, wie bei Sonos und Music Assistant.
- **Keine Firmware-Updates über HA:** Die Update-Entität des Originals fehlt, weil sie die Original-Firmware installieren würde.
- **Geprüfte Hardware:** Ein Voice PE und ein Sonos-Lautsprecher, direkt und über Music Assistant. Der Weg für andere Player ist nur mit simulierten Playern geprüft.
