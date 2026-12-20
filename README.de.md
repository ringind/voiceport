# VoicePort
Dein Voice PE hört zu. Der gewählte Home Assistant Mediaplayer antwortet.

[English](README.md) · **Deutsch**

VoicePort gibt die Antworten des [Home Assistant Voice Preview Edition](https://www.home-assistant.io/voice-pe/) (Voice PE) auf einem Mediaplayer deiner Wahl aus, mit eigener Sprachlautstärke. Danach läuft die Musik mit der alten Lautstärke weiter, soweit der Player das zulässt. Es besteht aus zwei Teilen, beide sind nötig:

- **Integration** für Home Assistant (`custom_components/voiceport/`)
- **Firmware** für den Voice PE (`firmware/`). Sie ersetzt die Original-Firmware.

> **Entwicklungsstand:** Version 0.8, noch keine stabile 1.0. Die Firmware baut auf einer Vorabversion der Original-Firmware auf (26.12.0). Geprüft mit einem Voice PE und einem Sonos-Lautsprecher, direkt und über Music Assistant, nicht mit anderen Playern. Der Rückweg zur Original-Firmware ist noch nicht erprobt. VoicePort ist kein Projekt von Home Assistant oder Nabu Casa.

[Änderungen am Voice PE](#was-sich-am-voice-pe-ändert) · [Player-Grenzen](#welche-player-funktionieren) · [Installation](#installation) · [Aktualisieren](#aktualisieren) · [Rechte und Datenschutz](#rechte-und-datenschutz) · [Probleme](#wenn-etwas-nicht-klappt) · [Original-Firmware](#zurück-zur-original-firmware) · [Deinstallation](#deinstallation)

## Was sich am Voice PE ändert
- Antworten spielt nur noch der gewählte Player. Fällt er oder Home Assistant aus, bleibt die Antwort aus. Der Voice PE springt nicht ein.
- Signaltöne, Timer und Musik auf dem Voice PE bleiben.
- Taste, Wake Word oder „Stop“ beenden die Antwort. Stellt der Assistent eine Rückfrage, hört der Voice PE danach ohne Wake Word zu.
- **Ansagen und Gespräche aus Home Assistant** (`assist_satellite.announce`, `assist_satellite.start_conversation`, `assist_satellite.ask_question`) spielt ebenfalls der gewählte Player. Den Hinweiston davor spielt der Voice PE selbst, in seiner eigenen Lautstärke. `preannounce: false` schaltet ihn ab. Nach der Ansage eines Gesprächs hört der Voice PE ohne Wake Word zu. Nötig ist Firmware ab Version 0.8.0, für eigene Audiodateien (`media_id`) auch die Integration ab 0.8.0. Am Gerät geprüft (mit Sonos): Textansagen mit und ohne Hinweiston, auch bei laufender Musik, und ein Gespräch mit Antwort. Eigene Audiodateien sind nur am Rechner geprüft.
- Kommt eine Frage nicht zustande (Stopp, Fehler am Player oder Mikrofon stumm), hört der Voice PE nicht zu. `ask_question` wartet dann weiter auf eine Antwort, setze deshalb in Automationen eine Zeitgrenze.
- **Aktivierungswörter:** Wie bei der Original-Firmware wählst du in Home Assistant beim Voice PE bis zu zwei, in den Feldern „Aktivierungswort“ und „Aktivierungswort 2“. Das zweite startet „Assistent 2“, „keins“ schaltet ein Feld ab. Zwei Wörter gleichzeitig sind am Gerät geprüft. Noch nicht geprüft sind dort „keins“ im zweiten Feld und ob das zweite Wort wirklich „Assistent 2“ startet. VoicePort nutzt dafür eine interne Funktion von Home Assistant. Ändert ein Update sie, bleiben die zuletzt gewählten Wörter aktiv, bis VoicePort angepasst ist.
- Lange Antworten beginnen wie im Original, während der Assistent noch schreibt. Das geht nur, wenn die Sprachausgabe Ton streamen kann. Geprüft ist es mit Home Assistant Cloud und Sonos.
- Updates der Original-Firmware bietet der Voice PE nicht mehr an. Neue VoicePort-Versionen baust und flashst du selbst.
- **Aktivierungswort und Frage ohne Pause:** Geht ab Version 0.7, wenn in Home Assistant „Next-generation voice“ an ist ([Schritt 5](#5-aktivierungswörter-wählen-und-antwort-testen)). Der Aktivierungston entfällt dann, nur das Licht zeigt, dass der Voice PE zuhört.

## Welche Player funktionieren
Im Zweifel lässt VoicePort die laufende Wiedergabe in Ruhe und die Antwort entfällt. Der LED-Ring leuchtet dann etwa 1 Sekunde rot.

| Player | Nichts läuft | Musik läuft | Musik ist pausiert |
| --- | --- | --- | --- |
| **Sonos** | Antwort | Antwort, Sonos senkt die Musik selbst ab | Antwort, Musik bleibt pausiert |
| **Music Assistant** (ab Version 0.8.0, mit einem Sonos-Lautsprecher geprüft) | Antwort | Antwort, Music Assistant senkt die Musik ab oder hält sie an und setzt sie fort | Antwort, Musik bleibt pausiert |
| **Andere, einfaches Medium** (Webradio oder Datei per `http(s)` oder Medienquelle) | Antwort | Antwort, danach startet das Medium wieder. Dateien an der alten Stelle, Radio live | keine Antwort |
| **Andere mit möglicher Warteschlange** (kann Titel wechseln, mischen oder einreihen, zum Beispiel viele Streaming-Player) | Antwort | keine Antwort | keine Antwort |
| **Gruppen in Home Assistant**, Player ohne Medienwiedergabe oder mit nur angenommenem Zustand | nie | nie | nie |

Außerdem entfällt die Antwort,
- wenn der Player nicht verfügbar ist oder seinen Zustand nicht klar meldet,
- wenn eine Sprachlautstärke gesetzt ist, Home Assistant die Lautstärke des Players aber nicht ändern oder nicht wiederherstellen kann,
- bei Sonos und Music Assistant, wenn die Sprachlautstärke 0 ist,
- bei Sonos, wenn der Lautsprecher keine Durchsagen beherrscht (ältere Modelle),
- wenn auf anderen Playern Video, eine Playlist oder ein Medium läuft, das nur die App des Anbieters starten kann (zum Beispiel `spotify:`).

Ohne gesetzte Sprachlautstärke bleibt der Pegel des Players unverändert, Sonos wählt ihn dann selbst. Änderst du während einer Antwort die Lautstärke, gilt deine Wahl.

**Bei Music Assistant** gelten zusätzlich dessen Einstellungen für Durchsagen am jeweiligen Player: Es begrenzt die Sprachlautstärke ab Werk auf 15 bis 75 %. Ohne gesetzte Sprachlautstärke bestimmt es sie selbst. Ein Stopp am Voice PE bricht die Durchsage dort nicht ab, sie spricht zu Ende. Ein ausgeschalteter Player bleibt nach der Antwort an.

VoicePort senkt laufende Musik auf 30 % ihrer Lautstärke, solange der Voice PE zuhört. Das lässt sich in den Optionen abschalten. Vor 0.7.0 eingerichtete Einträge behalten ihre Einstellung. So versteht er dich besser. Vor der Antwort gilt wieder die alte Lautstärke. Das geht nur, wenn Home Assistant die Lautstärke des Players kennt und ändern kann.

## Installation
Die Reihenfolge ist wichtig: Die Firmware kommt zuletzt, denn ohne eingerichtete Integration bleiben alle Antworten aus.

### Voraussetzungen
- Home Assistant ab 2026.12.2 und ein Konto mit Administratorrechten
- Ein Voice PE mit Original-Firmware, in Home Assistant über **ESPHome** eingerichtet. Er muss dir bereits antworten. Falls nicht, hilft die [Anleitung zum Voice PE](https://www.home-assistant.io/voice-pe/).
- Ein Mediaplayer in Home Assistant, der [unterstützt wird](#welche-player-funktionieren)
- Für die Firmware: ein Rechner mit macOS oder Linux, ein USB-C-Datenkabel, [uv](https://docs.astral.sh/uv/), `git`, rund 5 GB Platz und die WLAN-Zugangsdaten (2,4 GHz). Der erste Build dauerte im Test etwa 15 Minuten.

### 1. Player mit einer Testansage prüfen
Das geht vor jeder Änderung am Voice PE. Beende zuerst die Musik auf dem Player, die Testansage kann sie ersetzen.

1. **Einstellungen > Werkzeuge > Aktionen** öffnen und auf **YAML-Modus** umschalten.
2. Beide Entitäten durch deine eigenen ersetzen und ausführen:

```yaml
action: tts.speak
target:
  entity_id: tts.deine_sprachausgabe
data:
  media_player_entity_id: media_player.dein_player
  message: Das ist eine Testansage.
```

Hörst du nichts, erreicht der Player Home Assistant meist nicht. Prüfe unter **Einstellungen > System > Netzwerk** die lokale URL: Der Player muss sie öffnen können. Erst weitermachen, wenn die Ansage zu hören ist.

### 2. Integration installieren
**Über den Marketplace** (seit Home Assistant 2026.11 eingebaut, früher HACS). Für Repositorys außerhalb des Katalogs verlangt der Marketplace ein verbundenes GitHub-Konto.

1. **Einstellungen > Marketplace** öffnen. Beim ersten Mal den Risikohinweis lesen und bestätigen.
2. Falls noch nicht geschehen, GitHub verbinden: **Einstellungen > Geräte & Dienste > Marketplace**, Dreipunktmenü, **Neu konfigurieren**.
3. Im Marketplace oben rechts **Über Link hinzufügen** wählen, `https://github.com/ringind/voiceport` eintragen und hinzufügen. Wird nach dem Typ gefragt, Integration wählen.
4. VoicePort öffnen und **Installieren** wählen.

Schritt 3 geht auch über diesen Link: [VoicePort im Marketplace öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=ringind&repository=voiceport&category=integration).

**Von Hand:** `voiceport.zip` aus dem [neuesten Release](https://github.com/ringind/voiceport/releases/latest) in den Ordner `custom_components/voiceport` im Konfigurationsordner von Home Assistant entpacken, sodass `custom_components/voiceport/manifest.json` neben `configuration.yaml` liegt. Danach Home Assistant neu starten.

### 3. Integration einrichten
1. **Einstellungen > Geräte & Dienste > Integration hinzufügen** und **VoicePort** wählen.
2. Deinen Voice PE auswählen. Für jeden weiteren Voice PE einen eigenen Eintrag anlegen.
3. In den Optionen des neuen Eintrags (Zahnrad) den **Mediaplayer** auswählen. **Musik beim Zuhören leiser stellen** ist dort schon eingeschaltet und lässt sich abschalten.
4. Auf der Geräteseite des Voice PE die **Sprachlautstärke** einstellen. Beginne niedrig, zum Beispiel mit 20 %.
5. Nur bei Sonos: Auf der Geräteseite des Lautsprechers die Taste **Durchsage abbrechen** („Cancel announcement“) aktivieren. Sie ist ab Werk deaktiviert. Ohne sie spricht Sonos nach einem Stopp zu Ende.

Bis zur neuen Firmware antwortet der Voice PE weiter selbst.

### 4. Firmware bauen und flashen
Lies vorher [Zurück zur Original-Firmware](#zurück-zur-original-firmware). `voiceport-firmware.zip` aus demselben [Release](https://github.com/ringind/voiceport/releases/latest) wie die Integration entpacken (oder dieses Repository klonen). Es enthält die Quellen, kein fertiges Abbild, denn die gebaute Firmware enthält deine WLAN-Daten. Dann im Ordner `firmware/`:

1. WLAN-Daten anlegen und in `secrets.yaml` eintragen. Sie kommen nur aus dieser Datei, eine Einrichtung per Bluetooth oder App gibt es mit dieser Firmware nicht.

   ```sh
   cp secrets.example.yaml secrets.yaml
   ```

2. Prüfen und bauen. Das verändert das Gerät noch nicht.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.1 esphome config voiceport.yaml
   uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.yaml
   ```

3. Den Voice PE per USB anschließen und flashen. **Dieser Befehl ersetzt die Original-Firmware.** Bei mehreren Anschlüssen fragt er nach dem richtigen. Kabel bis zum Ende nicht trennen.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.1 esphome upload voiceport.yaml --device SERIAL
   ```

4. Warten, bis der Voice PE in Home Assistant wieder verfügbar ist. Name und Entitäten bleiben erhalten. Je nach vorheriger Firmware löscht der erste Start die Einstellungen auf dem Gerät, auch den Schlüssel von Home Assistant. Dann meldet ESPHome, das Gerät habe die Verschlüsselung deaktiviert. Direkt nach dem Flashen kannst du das bestätigen, Home Assistant setzt danach laut Quellcode wieder einen Schlüssel.

`secrets.yaml`, der Ordner `.esphome/` und die gebaute Firmware enthalten dein WLAN-Passwort. Nicht weitergeben.

### 5. Aktivierungswörter wählen und Antwort testen
1. Auf der Geräteseite des Voice PE **Aktivierungswort** und, wenn gewünscht, **Aktivierungswort 2** wählen. Nach dem ersten Flashen gilt „Okay Nabu“.
2. Auf Wunsch das Sprechen ohne Pause einschalten: **Einstellungen > System > Labs**, **Next-generation voice**. Mit Home Assistant OS wird die App „Voice Support“ dabei von selbst installiert, bei einem Container musst du sie selbst betreiben ([Anleitung](https://www.home-assistant.io/integrations/voice_support/)). Sie lädt zuerst etwa 174 MB und prüft „Okay Nabu“, „Hey Jarvis“ und „Hey Mycroft“. Ist ein anderes Wort aktiv, bleibt es beim Aktivierungston und der kurzen Pause.
3. Ohne Musik: Wake Word sagen und „Wie spät ist es?“ fragen. Ohne Schritt 2 erst nach dem Ton sprechen. Die Antwort kommt nur aus dem gewählten Player.
4. Sprachlautstärke anpassen und wiederholen.
5. Mit Musik, sofern dein Player das laut [Tabelle](#welche-player-funktionieren) kann: Musik bei 22 %, Sprache bei 45 %. Nach dem letzten Wort spielt dasselbe Medium bei 22 % weiter.
6. Eine längere Frage stellen und die Antwort mit der Taste am Voice PE abbrechen.

## Aktualisieren
Was sich ändert und ob die Firmware betroffen ist, steht im [Änderungsverlauf](docs/de/CHANGELOG.md) und beim jeweiligen [Release](https://github.com/ringind/voiceport/releases).

1. **Integration:** Im Marketplace VoicePort öffnen und aktualisieren, danach Home Assistant neu starten. Player, Sprachlautstärke und Optionen bleiben erhalten.
2. **Firmware:** Nur nötig, wenn das Release es nennt. Dann mit den neuen Quellen und deiner `secrets.yaml` wie in [Schritt 4](#4-firmware-bauen-und-flashen) bauen und flashen. Für 0.8.0 ist es nur nötig, wenn du Ansagen und Gespräche aus Home Assistant nutzen willst. Für Music Assistant genügt die neue Integration. Kommst du von einer Version vor 0.7.0, ist es empfohlen: Erst seitdem beginnen lange Antworten früher und geht das Sprechen ohne Pause. Der erste Build dauert dann wieder länger, weil ESPHome 2026.12.1 neue Werkzeuge lädt.

**Von Hand installiert und jetzt zum Marketplace wechseln:** Den Ordner `custom_components/voiceport` sichern, den Eintrag unter **Geräte & Dienste** behalten und VoicePort wie in [Schritt 2](#2-integration-installieren) über den Marketplace installieren. Er ersetzt den Ordner. Danach Home Assistant neu starten.

## Rechte und Datenschutz
- **In Home Assistant:** Einrichten können nur Administratoren. Wie jede eigene Integration läuft VoicePort mit vollem Zugriff innerhalb von Home Assistant. Es bedient nur den gewählten Player, dessen Sonos-Taste zum Abbrechen und die Statusaktion des Voice PE.
- **Am Voice PE:** Die ESPHome-Option, mit der ein Gerät Home-Assistant-Aktionen ausführen darf, ist nicht nötig und kann aus bleiben.
- **Im Netzwerk:** Der Player lädt die Antwort direkt von Home Assistant. VoicePort nutzt keinen eigenen Cloud-Dienst.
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
| Der Voice PE antwortet noch selbst | Die Original-Firmware läuft. In den Diagnosedaten steht `has_voiceport_firmware: false`. |
| LED-Ring etwa 1 Sekunde rot, keine Antwort | Ist in den Optionen ein Player gewählt? Passt er zur [Tabelle](#welche-player-funktionieren)? |
| Keine Antwort, rot erst nach etwa 5 Sekunden | Die Integration fehlt, ist deaktiviert oder Home Assistant ist nicht erreichbar. |
| Keine Antwort, rot erst nach etwa 20 Sekunden | Der Player erreicht Home Assistant nicht. Testansage aus Schritt 1 wiederholen. |
| Der Anfang der Frage fehlt | Ohne „Next-generation voice“ erst nach dem Aktivierungston sprechen, siehe [Schritt 5](#5-aktivierungswörter-wählen-und-antwort-testen). |
| Trotz „Next-generation voice“ kommt der Aktivierungston | Läuft die App „Voice Support“? Kann sie alle gewählten Aktivierungswörter prüfen? |
| Hinweis unter **Einstellungen > System > Reparaturen** | Der Player fehlt oder wird nicht unterstützt. Der Hinweis nennt den nächsten Schritt. |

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
4. Fragt das Programm, ob der Speicher gelöscht werden soll: Beides ist möglich. Rechne damit, das WLAN danach neu einzurichten, denn beim Wechsel zu VoicePort können die alten Einstellungen verloren gehen.
5. Testfrage stellen. Der Voice PE antwortet wieder selbst.

Die Integration darf dabei installiert bleiben, sie hat dann nur nichts zu tun. Prüfsumme des Werksabbilds: [firmware/README.md](docs/de/firmware/README.md#rückweg-zur-original-firmware).

## Deinstallation
Zuerst die Firmware, sonst bleibt der Voice PE stumm.

1. [Original-Firmware aufspielen](#zurück-zur-original-firmware) und mit einer Frage prüfen.
2. **Einstellungen > Geräte & Dienste > VoicePort**: jeden Eintrag über das Dreipunktmenü löschen. Die Entität „Sprachlautstärke“ verschwindet mit. Home Assistant warnt allgemein vor dem Löschen von Geräten, der Voice PE bleibt aber in ESPHome eingerichtet.
3. Im Marketplace VoicePort öffnen, Dreipunktmenü, **Deinstallieren**. Danach unter **Über Link hinzufügen** den Link entfernen. Bei Installation von Hand stattdessen den Ordner `custom_components/voiceport` löschen.
4. Home Assistant neu starten.
5. Eigene Ergänzungen zurücknehmen: `recorder:` und `logger:` in `configuration.yaml`, bei Sonos die Taste „Durchsage abbrechen“.
6. Auf dem Rechner `firmware/secrets.yaml` und `firmware/.esphome/` löschen, sie enthalten das WLAN-Passwort.

## Entwicklung
Beide Teile liegen in diesem Repository. Technische Doku: [Protokoll](docs/de/protocol.md), [Prüfliste](docs/de/checks.md), [Firmware](docs/de/firmware/README.md), [Tests](docs/de/tests/README.md), [Roadmap](docs/de/ROADMAP.md).

1. Das Repository klonen und den Ordner im Coding Assistant öffnen. [START.md](START.md) als Prompt verwenden.
2. Nach jedem abgeschlossenen Schritt kannst du den Chat leeren und im selben Ordner „weitermachen“ schreiben. Assistenten ohne automatisches AGENTS.md benötigen dessen Inhalt als dauerhafte Projektregel. Dateien einschließlich STATUS.md bei einem Rechnerwechsel mitnehmen.
3. `python next.py` (Python 3) zeigt nur die aktuelle Karte. Der Assistent aktualisiert STATUS.md nach bestandenem Test.
4. `python tools/package.py` baut getrennte Archive für Integration und Firmware in `dist/`, siehe [Prüfliste](docs/de/checks.md), „Pakete“.

## Lizenz
VoicePort steht unter der [MIT-Lizenz](LICENSE). Die Firmware baut auf [home-assistant-voice-pe](https://github.com/esphome/home-assistant-voice-pe) und [ESPHome](https://github.com/esphome/esphome) auf, die beim Bauen geladen werden und eigene Lizenzen haben (GPLv3 und MIT, Töne CC BY 4.0). Für gebaute Firmware gilt deshalb auch die GPLv3: [firmware/README.md](docs/de/firmware/README.md#lizenz).
