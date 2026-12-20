# Firmwarebasis
Maßgeblich ist die [englische Fassung](../../../firmware/README.md).

Stand 2026-12-20, Version 0.7.0. Neu sind der frühe Start langer Antworten und die Basis 26.12.0 (Karte 40). Am Gerät geprüft in den Karten 36 und 38 bis 40 ([checks.md](https://github.com/ringind/voiceport/blob/main/docs/checks.md), „Gerätetest“ und folgende). Die VoicePort-Firmware steht in [core.yaml](../../../firmware/core.yaml). [voiceport.yaml](../../../firmware/voiceport.yaml) ergänzt die eigenen WLAN-Daten, [voiceport.factory.yaml](../../../firmware/voiceport.factory.yaml) die WLAN-Einrichtung nach dem Flashen für das veröffentlichte Abbild. Sie spielt Antworten nicht mehr intern ab, sondern übergibt sie an HA ([uebergabe.yaml](../../../firmware/uebergabe.yaml)) und hält den Dialog bis zum Ende der externen Ausgabe ([dialog.yaml](../../../firmware/dialog.yaml), seit Karte 27, [audio.md](audio.md)).

## Referenz
| Punkt | Wert | Beleg |
| --- | --- | --- |
| Quelle | `esphome/home-assistant-voice-pe`, Release 26.12.0 vom 2026-12-18, Vorabversion | [Release](https://github.com/esphome/home-assistant-voice-pe/releases/tag/26.12.0) |
| Commit | `2d48808b3a5b3be0a236998ca8b5c10830a69d0b` | Tag 26.12.0 |
| ESPHome | 2026.12.1. Damit baut das Release, `min_version` ist 2026.12.0 | [Release](https://github.com/esphome/home-assistant-voice-pe/releases/tag/26.12.0) |
| Framework | ESP-IDF 6.1.1 | Bauprotokoll |
| Build-Datei | `home-assistant-voice.factory.yaml`, Ziel ESP32-S3 | build.yml |
| XMOS-Firmware | 1.3.1, per MD5 festgelegt | `home-assistant-voice.yaml` |

Seit Karte 40 ist die Basis die Vorabversion 26.12.0 (Entscheidung von Daniel, 2026-12-20), weil erst sie das Sprechen ohne Pause nach dem Aktivierungswort kann ([audio.md](audio.md), „Ohne Pause sprechen“). Das neueste stabile Release ist 26.9.0, die Abschnitte „Original bauen“ und „Rückweg“ beziehen sich darauf. Bei einem neueren stabilen Release Commit (dreimal in `core.yaml`) und ESPHome-Version gemeinsam anheben.

## Lizenz
- Code: [ESPHome-Lizenz](https://github.com/esphome/home-assistant-voice-pe/blob/26.12.0/LICENSE). C++ und Laufzeitcode (`.c`, `.cpp`, `.h`, `.hpp`, `.tcc`, `.ino`) unter GPLv3, Python und alles Übrige unter MIT.
- Töne in `sounds/`: [CC BY 4.0](https://github.com/esphome/home-assistant-voice-pe/blob/26.12.0/sounds/LICENSE.md), © 2024 Clayton Charles Tapp. Namensnennung nötig.
- VoicePort selbst steht unter der [MIT-Lizenz](../../../LICENSE). Sie ist mit GPLv3 und MIT verträglich. Dieses Projekt enthält keinen Code der Basis, sondern lädt ihn beim Bauen.
- Fertige Firmware ist mit dem ESPHome-Laufzeitcode verbunden. Wer sie weitergibt, muss die Pflichten der GPLv3 einhalten (Quellcode anbieten) und die Töne nennen. Wie VoicePort das macht: „Veröffentlichtes Abbild“.
- XMOS-Firmware 1.3.1, Teil des Abbilds: [XMOS Public Licence 1](../../../firmware/licenses/XMOS.rst). Der Lizenztext muss jeder Kopie beiliegen.

## VoicePort-Firmware
Im Ordner `firmware/` ausführen, benötigt `git` und [uv](https://docs.astral.sh/uv/):

```sh
cp secrets.example.yaml secrets.yaml   # danach eigene WLAN-Daten eintragen
uvx --python 3.13 --from esphome==2026.12.1 esphome config voiceport.yaml
uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.yaml
```

Die Beispielwerte reichen für `config` und `compile`. `secrets.yaml` und `.esphome/` stehen in `.gitignore`. Die erzeugte Firmware und `.esphome/` enthalten die WLAN-Daten, selbst gebaute Abbilder aus `voiceport.yaml` also nicht weitergeben. `esphome run` und `esphome upload` flashen und sind nur mit Freigabe von Daniel erlaubt.

Entscheidungen:
- **Basis ist `home-assistant-voice.yaml`, nicht die `factory`-Datei.** Diese bietet Updates auf die Original-Firmware an, die VoicePort überschreiben würden. Bei `voiceport.yaml` kommen die WLAN-Daten aus `secrets.yaml`. `voiceport.factory.yaml` übernimmt aus der `factory`-Datei nur die WLAN-Einrichtung per Bluetooth und USB (Improv).
- **Festgelegt auf Commits** sind Basis, Töne, `voice_kit` und die Modelle `hey_jarvis`, `hey_mycroft` und `vad`. `okay_nabu` hat eine Versionsangabe im Link. Nicht festgelegt bleiben das Modell `stop` (Link ohne Version) und transitive Python-Pakete.
- **`dev` wird noch geladen, aber nicht benutzt.** Den Eintrag der Basis für `voice_kit` kann ESPHome nicht ersetzen, nur ergänzen. Der spätere Eintrag hat Vorrang. Fehlt `voice_kit` einmal auf `dev`, schlägt `config` fehl.
- **`project.name` bleibt** wie im Original, daran erkennt die Integration das Gerät. `project.version` ist die VoicePort-Version. Gerätename und API-Schlüssel (von HA gesetzt) sind unverändert aus der Basis.
- **Keine interne Sprache (Karten 24 und 41):** `voice_assistant` nutzt statt `external_media_player` den stummen `vp_relay` ([components/voiceport_relay](../../../firmware/components/voiceport_relay/media_player.py)). Alle Stellen, an denen `voice_assistant.cpp` Antworten oder Ansagen abspielt, landen dort und gehen an VoicePort. Ein `speaker:` ist nicht gesetzt. Bis 0.7.0 war gar kein Player zugeordnet, Ansagen entfielen deshalb: [audio.md](audio.md), „Ansagen“.
- **Töne, Timer und Musik bleiben.** Sie nutzen `external_media_player` direkt. Dazu gehört der Hinweis `error_cloud_expired` (8 s, bei `cloud-auth-failed`, also abgelaufener Cloud-Anmeldung). Laut Kommentar der Basis leitet er den Nutzer an, ist also vermutlich gesprochen (nicht angehört). Er ist eine Fehlermeldung des Geräts, keine Antwort, und bleibt deshalb.
- **Ansageformat MP3 statt FLAC:** HA erzeugt die Antwort im gemeldeten Ansageformat, auch ohne Zuordnung zum Player (`_update_tts_format` in `assist_satellite.py`). Sonos nimmt nur MP3 und WAV, MP3 ist kleiner. Eingebaute Töne spielen weiter, weil jede Datei ihren eigenen Typ trägt. Beide Decoder bleiben eingebaut.
- **Ohne Aktivierungston (Karte 40):** Fordert HA den Ton rund um das Aktivierungswort an, entfallen Aktivierungston und Wartezeit, sonst bleibt beides. Die Wartezeit auf die Prüfung ist von 2 s auf 5 s erhöht: [audio.md](audio.md), „Ohne Pause sprechen“.
- **Neuer Schalter „Timer ringing“:** Ihn bringt die Basis 26.12.0 mit.
- **Aktivierungswörter:** Die Auswahl läuft über die Felder der ESPHome-Integration: [audio.md](audio.md), „Aktivierungswörter“.
- **Übergabe (Karte 25):** `on_speech` des stummen Players (bis 0.7.0 `on_tts_end`) ruft `vp_send` auf, das je Antwort eine neue ID vergibt und `esphome.voiceport_tts` sendet. Ablauf, Rückkanal und Fristen: [protocol.md](../protocol.md). `vp_release_satellite` steht seit Karte 27 in `dialog.yaml`, weil es `va` braucht und die Protokollprobe keinen Sprachassistenten hat.

Nachweis Karte 41 (2026-12-20): Vollständiger Build erfolgreich, Flash 35,5 %, RAM 43,4 %. Protokoll- und Dialogprobe am Rechner ohne Fehler. Geflasht am selben Tag.

Nachweis Karte 40 (2026-12-20): Vollständiger Build mit ESPHome 2026.12.1 erfolgreich, Flash 35,5 %, RAM 43,4 %. Geflasht und mit Sprache geprüft (checks.md, „Performance“).

Die folgenden Nachweise geben den Stand der jeweiligen Karte wieder, also vor dem ersten Flashen in Karte 36.

Nachweis Karte 27 (2026-12-19): Vollständiger Build der endgültigen Fassung mit `dialog.yaml` und `dialog.h` erfolgreich, `firmware.factory.bin` 2.922.912 Bytes, Flash 35,2 %, RAM 22,0 %. Dialogfolgen: audio.md, „Dialog“. Nicht geflasht, nicht am Gerät geprüft.

Nachweis Karte 25 (2026-12-19): Erster vollständiger Build, `compile` erfolgreich nach 940 s. `firmware.factory.bin` 2.920.672 Bytes, Flash 35,1 %, RAM 21,7 %. Genau eine Übergabe je Antwort: ESPHome löst `on_tts_end` je `TTS_END` einmal aus (`voice_assistant.cpp`, 869 bis 892), in der erzeugten `main.cpp` hängt genau eine Automation daran, und die Probe am Rechner (protocol.md, 22 von 22) sieht je Auftrag ein Ereignis. Nicht geflasht, nicht am Gerät geprüft.

Nachweis Karte 24 (2026-12-19): `config` gültig. Aufgelöste Konfiguration und erzeugte `main.cpp` vorher und nachher verglichen: Inhaltlich entfallen nur `va->set_media_player(...)` und, beim Wechsel von `flac` auf `mp3`, die Angabe `sample_bytes`. Alle Tondateien und Timer-Auslöser sind unverändert. Nicht kompiliert, nicht am Gerät gehört.

Nachweis Karte 23 (2026-12-19) mit Beispielwerten in einem leeren Ordner: `config` meldet „Configuration is valid!“, in der aufgelösten Konfiguration verweist nur noch der unbenutzte `voice_kit`-Eintrag auf `dev`. ESPHome lädt `voice_kit` aus dem festgelegten Commit (Modulpfad geprüft). `compile --only-generate` erzeugt den Quellcode mit dem richtigen `project.name`. Nicht vollständig kompiliert (siehe Karte 25). Nichts geflasht.

## Veröffentlichtes Abbild
Ab Version 0.9.0 baut GitHub das Abbild, sobald ein Release veröffentlicht wird, hängt es an und legt es in den [Web-Installer](https://ringind.github.io/voiceport/). Ablauf und Einstellungen: [checks.md](https://github.com/ringind/voiceport/blob/main/docs/checks.md), „CI: firmware“ (englisch).

- **Keine WLAN-Daten:** `voiceport.factory.yaml` und die eingebundenen Dateien enthalten kein `!secret`, und im CI-Lauf gibt es keine `secrets.yaml`. `tools/release_firmware.py` prüft die Konfiguration und sucht danach im fertigen Abbild nach den Werten aus `secrets.example.yaml` und, falls vorhanden, `secrets.yaml`.
- **WLAN-Einrichtung** wie beim Original: nach dem Flashen im Browser (Improv per USB) oder mit der Home Assistant App (Improv per Bluetooth, mit der mittleren Taste bestätigt). Bluetooth ist aus, solange WLAN verbunden ist.
- **Keine Updates über Home Assistant:** Die `update`-Entität des Originals fehlt absichtlich, sie würde die Original-Firmware installieren. Eine eigene gibt es noch nicht.
- **GPLv3:** Jedes Release enthält das Abbild, `voiceport-firmware-source.tar.gz` (eigene Dateien, das von ESPHome erzeugte Projekt mit allem C++-Code und den Bibliotheken, die geladenen Repositorys) und `voiceport-firmware-licenses.txt` (Lizenztexte aller eingebundenen Teile). ESP-IDF, ESPHome selbst und die XMOS-Quellen nennt das Archiv mit Version und Link. Das ist eine sorgfältige Lesart der Lizenzen, keine Rechtsberatung.
- **Installer:** [web/index.html](https://github.com/ringind/voiceport/blob/main/web/index.html) mit ESP Web Tools 10.5.2, mit fester Prüfsumme geladen und von derselben Seite ausgeliefert, also ohne fremde Server. Das Manifest heißt „VoicePort“ und nicht wie der Projektname des Geräts. Sonst hielte ESP Web Tools einen originalen Voice PE für ein älteres VoicePort. Es fragt, ob gelöscht werden soll, denn sonst würde es immer löschen und die WLAN-Daten gingen bei jedem Update verloren.

Dasselbe Abbild lokal bauen, im Ordner `firmware/`. Es liegt danach samt Installer in `dist/firmware/` im Projektordner. Der zweite Befehl braucht das ganze Repository:

```sh
uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.factory.yaml
uv run --no-project --python 3.13 python ../tools/release_firmware.py
```

Nachweis (2026-12-20): Vollständiger Build in einem leeren Ordner ohne `secrets.yaml` unter macOS erfolgreich, Flash 39,7 %, RAM 49,6 %, Abbild 3.289.568 Bytes. Prüfungen, Quellen, Lizenzen und Installer-Seite erzeugt, Seite lokal im Browser geöffnet. Die aufgelöste Konfiguration von `voiceport.yaml` ist dieselbe wie vor der Aufteilung. Nicht geflasht. WLAN-Einrichtung, Installer mit Gerät und CI-Lauf sind ungeprüft.

## Original bauen
Der Tag allein ist nicht reproduzierbar: `home-assistant-voice.yaml` lädt die Komponente `voice_kit` und 16 Tondateien vom Branch `dev`. Der Befehl stellt diese 17 Verweise auf den Tag um. Im Ordner `firmware/` ausführen, benötigt `git`, `perl` und [uv](https://docs.astral.sh/uv/):

```sh
git clone --depth 1 --branch 26.9.0 https://github.com/esphome/home-assistant-voice-pe.git build/upstream
cd build/upstream
test "$(git rev-parse HEAD)" = 2644f4c794271d735d182ca7ebf899ed46164f4e
perl -pi -e 's{^(\s*ref:) dev$}{$1 26.9.0}; s{/raw/dev/}{/raw/26.9.0/}' home-assistant-voice.yaml
uvx --python 3.13 --from esphome==2026.6.0 esphome config home-assistant-voice.factory.yaml
uvx --python 3.13 --from esphome==2026.6.0 esphome compile home-assistant-voice.factory.yaml
```

`config` prüft nur, `compile` baut. Beide greifen nicht auf das Gerät zu. `esphome run` und `esphome upload` würden flashen und sind nur mit Freigabe von Daniel erlaubt.

Hier nicht festgelegt sind die Wake-Word-Modelle (zwei ohne Versionsangabe im Link oder nur per Name) und transitive Python-Pakete.

### Nachweis
2026-12-19 auf macOS (Apple Silicon), Python 3.13.12, ESPHome 2026.6.0, mit den 17 umgestellten Verweisen: `compile` erfolgreich nach 13 Minuten bei leerem Cache. Ergebnis `firmware.factory.bin` 3.312.256 Bytes, offizielles Abbild 3.315.584 Bytes. Nicht bitgleich und nicht am Gerät getestet. Der Build lief in einer festen Python-Umgebung statt über `uvx`, die übrigen Befehle wurden wörtlich geprüft. Platzbedarf rund 5 GB.

## Rückweg zur Original-Firmware
Das Werksabbild von 26.9.0 heißt `home-assistant-voice-esp32s3.factory.bin`, SHA-256 `98b7e304e6e91335384a66eaa73aa2bd2dd43c55460cce8694d40e6a7fb9d9da` (laut Release-Manifest). Alternativ das [offizielle Installationsprogramm](https://esphome.github.io/home-assistant-voice-pe/). Der Rückweg ist noch nicht am Gerät erprobt (Karte 36).

Gesichert am 2026-12-19 vor dem ersten Flashen in `build/rueckweg/` (in `.gitignore`, nur auf Daniels Mac):
- Werksabbild 26.9.0, Prüfsumme stimmt.
- `vorher_boot_otadata.bin` (ab 0x0, 64 KB) und `vorher_app1.bin` (ab 0x7d0000, 4 MB): der tatsächliche Stand des Geräts. Aktiv war `app1` mit Version 2026.9.2 (ESPHome 2026.9.0), Abbildprüfsumme gültig. Der Bereich `nvs` (ab 0xf90000, WLAN und HA-Schlüssel) ist bewusst nicht gesichert.

**Befund beim Flashen (2026-12-19): `nvs` geht verloren.** Die Firmware 2026.9.2 (ESPHome 2026.9.0) enthält `nvs_sec_provider`, und im Chip liegt ein Schlüssel `HMAC_UP`: Sie speichert `nvs` offenbar verschlüsselt. VoicePort (ESPHome 2026.6.0, `CONFIG_NVS_ENCRYPTION` aus) kann das nicht lesen. `ESP32Preferences::open` löscht `nvs` dann. Beobachtet: Das Gerät nahm nach dem Flashen den HA-Schlüssel nicht mehr an, HA meldete „Verschlüsselung deaktiviert“. Damit sind auch die mit der App eingerichteten WLAN-Daten und die Geräteeinstellungen weg. Nach jedem Rückweg ist das WLAN deshalb neu einzurichten (Bluetooth oder USB). Das Werksabbild 26.9.0 enthält `nvs_sec_provider` nicht.

Genau den alten Stand zurückspielen, im Ordner `build/rueckweg/` (flasht, nur mit Freigabe, nicht erprobt):

```sh
uvx --python 3.13 --from esptool esptool --chip esp32s3 --port ANSCHLUSS write-flash 0x0 vorher_boot_otadata.bin 0x7d0000 vorher_app1.bin
```

Das Gerät meldet sich am USB mit der Werks-MAC, in HA und im WLAN mit der eigenen MAC aus den eFuses. Beides ist dasselbe Gerät (per `espefuse summary` geprüft). Die Werte stehen nur lokal in `build/rueckweg/GERAET.md`.
