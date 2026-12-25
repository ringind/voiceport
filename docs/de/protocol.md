# Protokoll zwischen Voice PE und Integration
Stand 2026-12-23, Version 2 (Vorbereitung, Lease, Sprache auf dem Gerät), davor Karte 06 vom 2026-12-19. Grundlage: [firmware/audio.md](firmware/audio.md), ESPHome 2026.6.0, HA Core 2026.12.2. Seit Karte 40 läuft die Firmware mit ESPHome 2026.12.2, die Protokollprobe ist damit ohne Fehler wiederholt.

## Entscheidung
Das Gerät übergibt, nicht HA. Hinweg ist ein ESPHome-Ereignis, Rückkanal eine ESPHome-Aktion. Beides läuft über die bestehende, verschlüsselte API-Verbindung.

| Weg | Bewertung |
| --- | --- |
| **Ereignis vom Gerät** (gewählt) | `homeassistant.event` landet auf dem HA-Ereignisbus, HA ergänzt `device_id`. Keine Sonderrechte nötig ([manager.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/manager.py), 353 bis 375) |
| Aktion vom Gerät aufrufen | Braucht die ESPHome-Option „Aktionen erlauben“, die bei neuen Einträgen aus ist |
| HA-seitig abgreifen | Die Pipeline-Ereignisse gehen nur an die Satelliten-Entität, `assist_pipeline/pipeline.py` sendet nichts auf den Bus. Es bliebe ein Eingriff in HA-Interna. Eigene Firmware ist ohnehin nötig, um die interne Sprache abzuschalten |

Seit Karte 40 starten lange Antworten (über 60 Zeichen) wie im Original schon, während der Agent noch schreibt ([audio.md](firmware/audio.md), „Früher Start“).

## Vorbereitung: `esphome.voiceport_prepare`
Ausgelöst nach `STT_END`, also sobald die Frage verstanden ist. Felder `id` und `v` wie unten. Das folgende `voiceport_tts` hat dieselbe `id`. Die Integration antwortet `ready` und hält das Gerät mit `lease` auf dem Laufenden. Endet der Lauf ohne Antwort, sendet das Gerät `voiceport_stop`. Nach 300 s ohne Antwort vergisst die Integration die Vorbereitung. Eine Ansage hat keine Vorbereitung.

## Hinweg: `esphome.voiceport_tts`
Ausgelöst, sobald ESPHome die Antwort abspielen will (`TTS_END`, bei langen Antworten schon `INTENT_PROGRESS`), und seit Karte 41 bei Ansagen aus HA. Genau einmal je Antwort oder Ansage.

| Feld | Inhalt |
| --- | --- |
| `device_id` | Von HA ergänzt, bestimmt den Satelliten. Das Gerät darf das Feld nicht selbst senden, es würde den Wert überschreiben |
| `id` | 16 Hexzeichen, vom Gerät je Antwort zufällig erzeugt. Eindeutig zusammen mit `device_id` |
| `url` | Vollständige TTS-URL aus `TTS_END`, beim frühen Start dieselbe aus `RUN_START`. Bei Ansagen mit eigenen Medien die Adresse des Umwandlers von ESPHome |
| `v` | Version des Protokolls, `"2"`. Fehlt sie, kennt das Gerät die Status `ready`, `lease` und `local` nicht |

Die Integration nimmt nur Ereignisse des eingerichteten Geräts an, verlangt nicht leere Felder und eine URL dieser HA-Instanz unter `/api/tts_proxy/` oder, seit Karte 41, unter `/api/esphome/ffmpeg_proxy/<eigene device_id>/`. Der Umwandler beendet bei jedem Abruf den vorigen. Die Integration lädt den Ton deshalb selbst, genau einmal, und reicht ihn an den Player weiter ([fast_path.md](fast_path.md)). Bereits bekannte IDs ignoriert sie.

## Rückkanal: Aktion `voiceport_status`
In HA heißt sie `esphome.<gerätename>_voiceport_status`, Bindestriche im Namen werden zu Unterstrichen. Parameter `id` und `status`, beide Text.

| `status` | Bedeutung | Ende |
| --- | --- | --- |
| `ready` | Version 2: Die Vorbereitung ist angekommen, um die Antwort kümmert sich HA | nein |
| `lease` | Version 2: alle 5 s, solange eine Vorbereitung oder Antwort offen ist. Bleibt es aus, hilft sich das Gerät selbst | nein |
| `accepted` | Auftrag geprüft und eingereiht, sofort senden | nein |
| `playing` | Wiedergabe läuft, Stopp-Wort darf aktiv werden | nein |
| `finished` | vollständig abgespielt, bei Sonos angenommen und Dauer abgelaufen, bei Music Assistant dessen Durchsage beendet | ja |
| `stopped` | auf Wunsch abgebrochen, am Gerät, am Player oder mit `voiceport.stop`. Auch ohne `accepted` davor, wenn eine Antwortregel die Antwort still hält | ja |
| `error` | abgelehnt, Player nicht verfügbar oder Zeit überschritten | ja |
| `local` | Version 2: Kein Player hat die Antwort, das Gerät spricht sie selbst. Die ID ist damit erledigt | ja |

Je ID genau eine Endmeldung, und zwar erst nach der Wiederherstellung des Players. Ursachen stehen nur im HA-Protokoll, ohne URL und Text. Das Gerät quittiert jeden Aufruf (`api.respond`). Bei `unknown_id` oder `unknown_status` wirft die HA-Aktion `HomeAssistantError`. Das gilt als veraltet, nicht wiederholen. Bei `unknown_id` auf einen Status, der keine Endmeldung ist, beendet die Integration die Antwort, denn das Gerät hat sie aufgegeben.

**Anspruch:** Mit Version 2 startet die Integration den Player nur, wenn das Gerät einen Status bestätigt hat, der vor weniger als 10 s gesendet wurde. Das Gerät wartet 15 s, bevor es selbst spricht. So können nicht beide sprechen.

Nach jedem Ende, auch bei Zeitüberschreitung, und sofort beim Stopp am Gerät sendet das Gerät selbst `VoiceAssistantAnnounceFinished`. Damit wechselt der Satellit in HA von „antwortet“ auf „bereit“ ([assist_satellite.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/assist_satellite.py), 774 bis 778).

## Stopp: `esphome.voiceport_stop`
Taste, Stopp-Wort oder Wake Word während eines offenen Auftrags senden dieses Ereignis einmal mit derselben `id`. Das Gerät ist danach sofort bereit und wartet nur noch für das Protokoll auf die Endmeldung. Die Integration bricht ab oder entfernt den Auftrag aus der Warteschlange, stellt den Player wieder her und meldet `stopped`. Kommt eine neue Antwort, während ein Auftrag offen ist, sendet das Gerät zuerst den Stopp für den alten. Unbekannte IDs ignoriert die Integration.

## Zeitgrenzen
Startwerte. Am Gerät bestätigt sind nur die 5 s ohne Statusmeldung (Karte 36).

| Wo | Grenze | Folge |
| --- | --- | --- |
| Gerät | 5 s nach dem Hinweg ohne Statusmeldung, 2 s, wenn die Integration seit dem Verbinden schon Version 2 genutzt hat | Stopp an HA, das Gerät spricht selbst |
| Gerät | Nach `ready` oder `lease`: 15 s ohne jede Meldung | Stopp an HA. Das Gerät spricht selbst, wenn es noch kein `accepted` gab, sonst Auftrag lokal beendet |
| Gerät | 5 s nach einem Stopp ohne Statusmeldung | Auftrag lokal beendet |
| Gerät | Ohne `lease`: 90 s nach `accepted` ohne `playing` | Stopp an HA, Auftrag lokal beendet |
| Gerät | Ohne `lease`: 330 s nach `playing` ohne Endmeldung. Auch für die eigene Sprache | Stopp an HA, Auftrag lokal beendet |
| HA | 60 s in der Warteschlange | `error`. Muss deutlich unter 300 s bleiben, denn HA hält eine ungenutzte TTS-URL standardmäßig nur so lange vor (`time_memory`) |
| HA | 20 s nach Aufruf der Wiedergabe ohne belegten Start | stoppen, wiederherstellen, `error` |
| HA | 10 s, später 5 bis 15 s, ohne dass der Player den Ton lädt | Adresse zurückgezogen, Player wiederhergestellt, `local` oder Sprache über den Player des Voice PE |
| HA | 3 `lease` in Folge ohne Bestätigung | stoppen, wiederherstellen |
| HA | 300 s Wiedergabe | stoppen, wiederherstellen, `error` |

## Fehlerfälle
- **Integration fehlt:** Kein Status, das Gerät spricht nach 5 s selbst.
- **HA ist getrennt:** Auch das Gerät kann die Antwort nicht laden und endet mit der Fehleranzeige.
- **Endmeldung geht verloren:** HA stellt den Player trotzdem wieder her und wiederholt nichts. Das Gerät endet über seine Grenze.
- **Verspätete Meldung nach Zeitgrenze:** Das Gerät lehnt sie mit `unknown_id` ab.
- **Gerät startet neu:** Die ID ist dort vergessen. HA spielt zu Ende und stellt wieder her.

## Datenschutz
Die URL enthält ein zufälliges Zugriffstoken und ist ohne Anmeldung abrufbar. Als Busereignis landet sie standardmäßig auch in der Recorder-Datenbank. Das Token verfällt nach der Haltezeit oben (geprüft wird etwa alle 5 Minuten). Wer das vermeiden will, schließt `esphome.voiceport_tts` über `recorder: exclude: event_types:` aus, Hinweis in die README (Karte 33). ESPHome selbst schreibt die URL auf Stufe DEBUG ins Geräteprotokoll (`voice_assistant.cpp`, `TTS_END`), für Karte 23 und 29 beachten.

## Nachweis
Geräteseite: [firmware/uebergabe.yaml](../../firmware/uebergabe.yaml), seit Karte 25 in `voiceport.yaml` eingebunden. Firmware und Probe nutzen dieselbe Datei. Das Verhalten im Dialog (LED, Stopp-Wort, Rückfragen) steht in [audio.md](firmware/audio.md), „Dialog“, mit eigener Probe. Die Probe läuft als ESPHome-Programm direkt auf dem Rechner, `check.py` spielt die HA-Seite über die echte ESPHome-API. Fristen sind dafür verkürzt. Im Ordner `firmware/probe/`:

```sh
uvx --python 3.13 --from esphome==2026.12.2 esphome compile host.yaml
.esphome/build/vpprobe/.pioenvs/vpprobe/program &
uvx --python 3.13 --from esphome==2026.12.2 python check.py
kill %1
```

Ergebnis 2026-12-19: 22 von 22 Prüfungen bestanden, nach dem Verschieben der Datei in Karte 25 erneut, darunter genau ein `voiceport_tts` je Antwort (das nächste Ereignis ist erst der Stopp), fremde und veraltete ID, unbekannter Status, alle drei Gerätefristen, Stopp mit und ohne Antwort und Ablösung durch einen neuen Auftrag.

Karte 26 (2026-12-19): Rückkanal, ID-Prüfung und Gerätefristen in `uebergabe.yaml` gegen dieses Protokoll gelesen, keine Änderung nötig. Probe neu gebaut und gelaufen, 22 von 22. Trace des Geräts mit verkürzten Fristen (Annahme 1,5 s, Start 2 s, Wiedergabe 3 s):

| Fall | Ergebnis |
| --- | --- |
| Fremde ID, beendete ID, ID nach Zeitgrenze, durch neuen Auftrag ersetzte ID | `unknown_id`, laufender Auftrag bleibt unberührt |
| Keine Meldung nach dem Hinweg | `finished: timeout`, eine Freigabe |
| Keine Meldung nach `accepted` | `finished: timeout`, eine Freigabe |
| Endmeldung nach `playing` verloren | `finished: timeout`, eine Freigabe |
| Meldung nach dem Stopp verloren | Ende über die kurze Frist, eine Freigabe |

Seit Karte 27 verlängert ein `accepted` oder `playing`, das beim Stopp schon unterwegs war, die Frist nicht mehr (`vp_stopping`, in der Dialogprobe geprüft). 22 von 22 gilt auch für diese Fassung.

Version 2 (2026-12-23): `check.py` besteht 40 von 40 Prüfungen, `check_dialog.py` 84 von 84, zusätzlich Vorbereitung, Lease, Sprache auf dem Gerät nach `local` und nach ausbleibender Meldung, Stopp und neuer Auftrag währenddessen. `esphome config` nimmt `voiceport.yaml` an. Nicht am Gerät geprüft.

`esp32.yaml` prüft zusätzlich, dass sich `on_tts_end` und das Senden von `VoiceAssistantAnnounceFinished` über `id(va).get_api_connection()` für den ESP32-S3 übersetzen lassen. `esphome compile` war mit ESPHome 2026.6.0 nach 8 Minuten erfolgreich. Übersetzt wurde dabei eine frühere Fassung von `uebergabe.yaml` ohne `accepted`, die endgültige wurde für `esp32.yaml` nur mit `esphome config` geprüft. Die vollständige Voice-PE-Konfiguration mit der endgültigen Fassung ist in Karte 25 gebaut ([firmware/README.md](firmware/README.md)).

Die HA-Seite (Karte 22) ist in Test-HA mit nachgebildeter Aktion geprüft, `tests/test_speech.py`. Mit echtem Home Assistant und dem Gerät als Rechnerprogramm geprüft in Karte 35 (checks.md, „HA-Abnahme“). Am Voice PE geprüft in Karte 36 (checks.md, „Gerätetest“). Das Verhalten von HA ist aus dem Quellcode abgeleitet.
