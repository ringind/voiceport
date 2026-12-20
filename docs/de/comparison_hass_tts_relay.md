# Vergleich mit hass-tts-relay
Stand 2026-12-20, [English](../comparison_hass_tts_relay.md). Verglichen: [charludo/hass-tts-relay](https://github.com/charludo/hass-tts-relay) Version 0.2.0 (Commit `23795d5` vom 2026-11-27) mit [ringind/voiceport](https://github.com/ringind/voiceport) 0.9.0. Nur gelesen, nichts übernommen.

> **Lizenz:** hass-tts-relay steht unter **AGPL-3.0**. VoicePort steht unter MIT. Code aus hass-tts-relay darf deshalb nicht in VoicePort kopiert werden, sonst müsste VoicePort unter AGPL. Ideen und Verhalten nachbauen ist erlaubt, die Umsetzung muss eigenständig geschrieben werden. Alle Vorschläge unten sind so gemeint.

## 1. Was hass-tts-relay macht

Gleiches Ziel wie VoicePort: Antworten und Ansagen eines Sprachsatelliten auf einem beliebigen `media_player` abspielen, Musik beim Zuhören leiser machen. Der Weg ist aber grundverschieden.

| Punkt | hass-tts-relay | VoicePort |
| --- | --- | --- |
| **Ansatz** | Reine HA-Integration. Hängt sich per Monkey-Patch in die internen Methoden `AssistSatelliteEntity._internal_on_pipeline_event` und `_resolve_announcement_media_id` und liest so die Antwort-URL mit | Eigene Firmware auf dem Voice PE übergibt die URL per Event an die Integration, kein Eingriff in HA-Interna (außer `wake_words.py` als Fallback) |
| **Satelliten** | Jeder `assist_satellite`: Voice PE mit Originalfirmware, Linux Voice Assistant, Wyoming usw. | Nur Voice PE mit VoicePort-Firmware |
| **Firmware** | Bleibt original, Updates von Nabu Casa laufen weiter | Muss geflasht werden, Updates nur per USB |
| **Satellit hört man trotzdem?** | Ja, er spielt die Antwort weiter selbst. Option `silence`: Satellit bekommt eine per ffmpeg erzeugte stumme Kopie gleicher Länge, damit LED und Rückfrage-Timing passen. Oder Lautsprecher abstecken | Nein, interne Sprachausgabe ist in der Firmware ersetzt, Dialog wartet auf das echte Ende am Player |
| **Zielplayer** | Nur Player mit Announce-Funktion (Sonos, Music Assistant, ESPHome, Squeezebox, B&O, OwnTone). Andere nur über Music Assistant | Sonos und Music Assistant per Announce, alle anderen per `PLAY` oder `RESTORE` mit eigener Lautstärke- und Wiederherstellungslogik |
| **Konfiguration** | Eine Integration, "Routen" als Subentries (mehrere Satelliten → ein Player) oder YAML | Ein Config-Entry pro Voice PE |
| **Antwortregeln** | Jinja-Regeln pro Route: Antwort durch Ton ersetzen, weglassen (`drop`), z. B. "still bei Fehlerkennung", "Ton statt Bestätigung", Intent-Karte `type: tts_relay` mit `title: silent` | Nichts dergleichen |
| **Eigene Töne** | Ordner `<config>/tts_relay/sounds/`, Aktion `tts_relay.reload` | Nein |
| **Ducking beim Zuhören** | Ab `run-start` bis `stt-vad-end`. Sonos: stumme Ansage (`duck.mp3`) wird gestartet und per Sonos-Websocket abgebrochen. Andere: Lautstärke auf 30 % | Ab Satellitenzustand `listening`, Lautstärke auf 30 %, gemeinsam pro Player, nie während einer Antwort |
| **Lautstärkeänderung während Ducking** | Patcht `async_set_volume_level` / `volume_up` / `volume_down` des Players und hält Änderungen zurück; "leiser" wirkt relativ zur Lautstärke vor dem Ducking | Änderungen des Nutzers bleiben erhalten (`user_change.py`) |
| **Streaming langer LLM-Antworten** | Option `stream`, startet bei `intent-progress` mit `tts_start_streaming` | Firmware übergibt die URL schon während der Assistent schreibt (0.7.0) |
| **Format** | Voice PE fordert FLAC, Sonos kann das nicht: Option `convert_to_wav` per ffmpeg, Repair-Hinweis | Firmware fordert MP3, kein Problem |
| **Ende der Wiedergabe** | Nicht erkannt, "fire and forget" | Länge wird gemessen, genau eine Endmeldung an das Gerät, Rückfrage erst wenn Player frei ist |
| **Stopp** | Aktion `tts_relay.stop`, bricht Sonos-Ansagen direkt über den internen Sonos-Websocket ab | Stoppwort/Knopf am Gerät; Sonos-Abbruch nur, wenn der standardmäßig deaktivierte HA-Button "Cancel announcement" aktiviert ist |
| **Ansagen an mehrere Satelliten** | Gleicher Text an denselben Player innerhalb 5 s wird nur einmal gespielt | Duplikate nur per ID pro Gerät erkannt, gleiche Ansage über zwei Voice PEs läuft zweimal |
| **Vorab-Gong bei Ansagen** | Wird verworfen | Spielt der Voice PE selbst |
| **Tests/CI** | pytest, hassfest, HACS, Nix-Flake, Release-Zip | pytest, hassfest, HACS, Firmware-Build, Browser-Installer, Release mit Firmware |
| **Mindestversion HA** | 2026.11 | 2026.12.2 |

## 2. Vorteile von hass-tts-relay gegenüber VoicePort

1. **Kein Flashen.** Größter Vorteil: Installation in Minuten, Originalfirmware und deren Updates bleiben, kein USB, kein WLAN neu eingeben.
2. **Jeder Satellit.** Funktioniert auch mit Linux Voice Assistant, Wyoming- und anderen ESPHome-Satelliten. Mehrere Satelliten pro Route.
3. **Antwortregeln und eigene Töne.** "Still bei Fehlerkennung" macht Fehlauslösungen deutlich angenehmer, "Ton statt Bestätigung" und `silent` per Intent-Karte sparen Redezeit. Regeln können auf HA-Zustände reagieren (Nachtmodus).
4. **Sonos-Ducking per stummer Ansage.** Die Musik duckt Sonos selbst, es wird nie die echte Lautstärke angefasst, also nichts wiederherzustellen.
5. **Sonos-Ansage direkt abbrechbar,** ohne dass der Nutzer einen versteckten Button aktivieren muss.
6. **Lautstärke-Befehle während Ducking** werden sauber relativ zur Ausgangslautstärke umgesetzt.
7. **Ansage-Deduplizierung** über mehrere Satelliten.
8. **YAML-Konfiguration** für Leute, die alles im Git haben wollen.
9. **Kleiner Code** (ca. 70 KB Python), leichter zu überblicken.

## 3. Nachteile von hass-tts-relay gegenüber VoicePort

1. **Abhängig von HA-Interna.** Drei Monkey-Patches (Pipeline-Callback, Ansage-Auflösung, Lautstärkemethoden des Players) plus Zugriff auf interne Sonos-Objekte (`speaker.websocket`). Jedes HA-Update kann es still brechen, der Autor warnt selbst davor. VoicePort ist hier deutlich robuster.
2. **Doppelte Ausgabe** ohne `silence`. Mit `silence` braucht es ffmpeg und eine Transcodierung pro Antwort.
3. **Kein Ende-Abgleich.** Der Satellit kennt nur die Länge der (stummen) Kopie, nicht ob der Player wirklich gespielt hat. Rückfrage kann starten, während der Player noch spricht oder wenn er gar nicht gespielt hat. VoicePort meldet genau ein Ende und öffnet das Mikro erst danach.
4. **Nur Announce-fähige Player.** VoicePort kann zusätzlich einfache Player mit eigener Lautstärke und Wiederherstellung (inkl. Wiederaufnahme der Musik).
5. **Keine Fehlerrückmeldung am Gerät.** Fällt der Player aus, merkt es niemand. VoicePort zeigt den roten LED-Ring.
6. **FLAC-Problem mit Sonos** beim Voice PE, braucht Konvertierung (+ bis 100 ms) oder eigene Firmware.
7. **Ducking-Ende an `stt-vad-end`,** Ducking-Start erst bei `run-start`; Ansagen innerhalb von 5 s mit gleichem Text werden absichtlich verworfen (auch legitime Wiederholungen).
8. **AGPL-3.0,** für Nutzer egal, für Wiederverwendung restriktiv.
9. **Kaum erprobt:** Version 0.2.0, ein Autor, getestet mit Sonos.

**Fazit:** hass-tts-relay gewinnt bei Einstieg und Reichweite (kein Flashen, jeder Satellit) und bei Komfortfunktionen (Regeln, Töne). VoicePort gewinnt bei Robustheit, Dialog-Synchronität, Player-Abdeckung und Fehlerverhalten. Die Komfortfunktionen lassen sich für VoicePort eigenständig nachbauen, der Grundansatz (HA-Interna patchen) passt nicht zu unseren Designentscheidungen.

## 4. Verbesserungen und neue Features für VoicePort

Nummern R1 bis R11 (R = „Relay-Vergleich“), damit sie nicht mit Z/B/D/T aus den [Ideen](improvements.md) kollidieren. Wo: Integration (I), Firmware (F), Repository/Doku (R). Aufwand in Karten.

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
| --- | --- | --- | --- | --- | --- |
| **R1** | **"Still bei Fehlerkennung":** Wenn kein Intent passte, keine Entschuldigung sprechen (optional, Schalter in den Optionen). Die Firmware kennt den Antworttext (`on_tts_start`) und kann ihn bzw. ein Kennzeichen mit `voiceport_tts` mitsenden; sauberer: HA liefert `no_intent_match` im Intent-Ergebnis, das per `on_intent_end` bzw. Pipeline-Event am Gerät ankommt. Machbarkeit zuerst in der Probe prüfen | F, I | hoch, Fehlauslösungen werden fast unhörbar | mittel, 1–2 Karten | mittel, Flashen |
| **R2** | **Antwortregeln light:** Pro Voice PE wählbar "Ton statt Bestätigung" (Intent erfolgreich → kurzer Ton auf dem Player oder dem Voice PE) und "Intent-Karte `silent`" (keine Antwort, z. B. bei Musik starten). Ohne Jinja-Engine, nur feste Regeln, braucht dieselbe Info wie R1 | F, I | mittel bis hoch | mittel, 2 Karten (nach R1) | mittel |
| **R3** | **Eigene Töne:** Ordner `<config>/voiceport/sounds/` für Bestätigungs-/Fehlerton, statisch über HA ausgeliefert. Grundlage für R2 | I | mittel | niedrig, 1 Karte | niedrig |
| **R4** | **Sonos-Stopp ohne versteckten Button:** Beim Einrichten prüfen, ob "Cancel announcement" aktiv ist, sonst Repair-Hinweis mit Ein-Klick-Erklärung, oder den Button nach Zustimmung im Config-Flow aktivieren. Kein Zugriff auf Sonos-Interna | I | mittel, Stoppwort wirkt wirklich | niedrig, 1 Karte | niedrig |
| **R5** | **Aktion `voiceport.stop`:** Laufende Antwort/Ansage aus Automationen abbrechen (z. B. Türklingel unterbricht). Nutzt den vorhandenen Stopp-Pfad | I | mittel | niedrig, 1 Karte | niedrig |
| **R6** | **Ansage-Deduplizierung:** Dieselbe Ansage (gleicher Text oder gleiche Medien-URL) für denselben Player innerhalb weniger Sekunden nur einmal spielen, wenn mehrere Voice PEs auf einen Player zeigen. Beide Geräte bekommen trotzdem eine Endmeldung | I | mittel, bei mehreren Voice PEs pro Raum | niedrig, 1 Karte | niedrig |
| **R7** | **Lautstärke-Befehle während Ducking prüfen:** Test "leiser"/"Lautstärke 50" bei laufender Musik. Erwartung: wirkt auf Ausgangslautstärke, nicht auf die gesenkte. Falls Rennen zwischen Wiederherstellung und Intent: Wiederherstellung vor Intent-Ausführung abschließen. Kein Patchen von Player-Methoden | – / I | mittel, verhindert "Musik plötzlich viel zu leise" | niedrig, 1 Karte Test (+1 Fix) | niedrig |
| **R8** | **Sonos-Ducking per Ansage-Clip (Variante prüfen):** Statt Lautstärke 30 % eine stumme Ansage, die Sonos selbst duckt. Abbruch über den HA-Button aus R4 statt Sonos-Websocket. Vorteil: echte Lautstärke wird nie angefasst. Erst prüfen, ob der Abbruch über den offiziellen Button schnell genug ist | I | mittel | mittel, 1–2 Karten | mittel, Sonos-Verhalten |
| **R9** | **Weitere Announce-Player:** ESPHome-Media-Player (z. B. zweiter Voice PE, ESP-Lautsprecher) und Squeezebox als `ANNOUNCE`-Adapter, nur nach Test von Lautstärke und Musikfortsetzung | I | mittel | mittel, je 1 Karte + Test | niedrig bis mittel |
| **R10** | **README-Abschnitt "Alternativen":** Ehrlicher Vergleich mit hass-tts-relay (kein Flashen, beliebige Satelliten vs. Dialog-Synchronität, Fehleranzeige, alle Player). Hilft Nutzern bei der Wahl und schärft unser Profil. Nur verlinken, nichts übernehmen | R | mittel | niedrig | keins |
| **R11** | **Strategische Option "Modus ohne Firmware":** VoicePort-Integration könnte für Satelliten ohne VoicePort-Firmware einen passiven Modus anbieten. Bewusst **nicht empfohlen**: bräuchte dieselben HA-Interna-Patches, widerspricht unserer Designentscheidung und doppelt hass-tts-relay. Stattdessen R10 | I | hoch (Reichweite) | hoch | hoch |

### Bezug zu bestehenden Punkten
- **B5 (Nachtlautstärke)** wird durch R2/R3 ergänzbar (leiserer Ton nachts), bleibt aber als README-Beispiel sinnvoll.
- **Z1 (Notausgabe am Voice PE)** bleibt unser Alleinstellungsmerkmal gegenüber hass-tts-relay, das gar keine Fehlerrückmeldung hat.
- **D6 (Firmware-Updates über HA)** gewinnt an Gewicht: "kein Flashen" ist der größte Vorteil des anderen Projekts. Je bequemer Updates bei uns sind, desto kleiner der Abstand.

## 5. Empfohlene Reihenfolge
1. **R10, R4, R5, R6** – klein, risikoarm, nur Integration/Doku, ein Release.
2. **R7** – kurzer Gerätetest mit Daniel, ggf. Fix.
3. **R1** – größter Komfortgewinn, erst Machbarkeit in der Probe, dann Firmware + Flashen mit Daniels Ja.
4. **R3, dann R2** – baut auf R1 auf.
5. **R8, R9** – bei Bedarf.
6. **R11** – nicht umsetzen.

**Ergebnis (2026-12-20):** Daniel hat entschieden, alles außer R11 umzusetzen. R1 bis R10 sind in Version 0.10.0, ohne Änderung an der Firmware. Wie, und was nicht an echten Playern geprüft ist: [checks.md](checks.md#vergleich-mit-hass-tts-relay-r1-bis-r10-2026-12-20).
