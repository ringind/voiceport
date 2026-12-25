# Änderungsverlauf
Integration und Firmware haben dieselbe Version. Details stehen beim jeweiligen [Release](https://github.com/ringind/voiceport/releases). Maßgeblich ist die [englische Fassung](../../CHANGELOG.md).

## 0.13.2 (2026-12-25)
Firmware: neu flashen, wenn du von 0.12.2 oder älter kommst, nach 0.13.0 nicht.
- **„Wie bitte?“ mitten in der Antwort** gilt auch, wenn die Spracherkennung davor irgendein falsches Wort hört. [Ergebnisse](checks.md#wie-bitte-n8-2026-12-25)

## 0.13.1 (2026-12-25)
Firmware: neu flashen, wenn du von 0.12.2 oder älter kommst, nach 0.13.0 nicht. Enthält alles aus der Vorabversion 0.13.0.
- **„Wie bitte?“ und „kürzer bitte“** sind am Gerät mit einer Computerstimme geprüft. Zwei Sätze, die die Spracherkennung leicht falsch verstanden hat, gelten jetzt auch. [Ergebnisse](checks.md#wie-bitte-n8-2026-12-25)

## 0.13.0 (Vorabversion, 2026-12-25)
Firmware: für alles neu flashen. „Ins Wort fallen“ und „Einfach weiterreden“ sind am Gerät mit einer Computerstimme geprüft, „Wie bitte?“ nur am Rechner.
- **Ins Wort fallen:** Sag während einer Antwort das Aktivierungswort und gleich deine nächste Frage. Die Antwort endet und die Frage gilt, ohne das Aktivierungswort noch einmal zu sagen. Ab Werk an, Schalter „Ask while speaking“. [Wie das geht](firmware/audio.md#ins-wort-fallen-2026-12-25)
- **Einfach weiterreden:** Nach jeder Antwort hört der Voice PE noch ein paar Sekunden zu, mit leisem Ton. Die nächste Frage braucht kein Aktivierungswort. Ab Werk an, Schalter „Keep listening“. [Wie das geht](firmware/audio.md#einfach-weiterreden-2026-12-25)
- **„Wie bitte?“ und „kürzer bitte“:** VoicePort sagt die letzte Antwort noch einmal, etwas lauter, oder nur ihren Kern. Auf Deutsch und Englisch, braucht nur die Integration. Ab Werk an, Option **Nach „Wie bitte?“ wiederholen**. [Wie das geht](checks.md#wie-bitte-n8-2026-12-25)
- **„Thinking sound“ ist ab Werk an.** Die neue Firmware schaltet ihn einmal ein, auch auf Geräten, auf denen er schon aus ist. Schaltest du ihn danach aus, bleibt er aus.
- Gebaut mit ESPHome 2026.12.2 statt 2026.12.1, das nur Fehler behebt.

## 0.12.2 (2026-12-25)
Firmware: neu flashen, wenn du von 0.11.2 oder älter kommst, nach 0.12.0 nicht. Enthält alles aus den Vorabversionen 0.12.0 und 0.12.1, die Funktionen sind unverändert. Am Gerät mit Sonos geprüft, direkt und über Music Assistant. Nicht am Gerät geprüft: die alte Lautstärke nach einem Absturz von Home Assistant.
- **„Sonos schon vor der Antwort starten“ ausgeschaltet lassen:** Im Test begann die Antwort nicht spürbar früher, und eine von drei Antworten kam zweimal. Die Option ist ab Werk aus. [Ergebnisse](checks.md#gerätetest-von-0121-2026-12-25)

## 0.12.1 (Vorabversion, 2026-12-23)
Firmware: nach 0.12.0 nicht neu flashen. Auf dem Rechner geprüft, noch nicht am Gerät.
- **Lautstärke an einem Ort:** Das Leiserstellen beim Zuhören und die Sprachlautstärke folgen jetzt denselben Regeln. Änderst du die Lautstärke kurz vor einer Antwort oder schaltest den Player beim Zuhören stumm, bleibt deine Wahl in mehr Fällen erhalten. [Architektur](ARCHITECTURE.md#lautstärke)
- **Anweisungen für das Sprachmodell:** ein Text zum Kopieren für schnellere Antworten, und was sie bremst. [Anleitung](fast_path.md#anweisungen-für-das-sprachmodell)

## 0.12.0 (Vorabversion, 2026-12-23)
Firmware: für alles neu flashen. Die ältere funktioniert weiter. Das Neue ist auf dem Rechner geprüft, noch nicht am Gerät.
- **Antwort beginnt früher:** VoicePort bereitet die Ausgabe vor, während der Assistent nachdenkt, lädt die Sprache nur einmal und reicht sie sofort weiter. Bei einfachen Playern entfällt das Warten auf die alte Lautstärke. [Wie das geht und was du tun kannst](fast_path.md)
- **Der Voice PE spricht auch,** wenn kein Player gewählt ist, wenn der Player die Antwort nicht lädt und mit der neuen Firmware, wenn VoicePort nicht antwortet. Bisher blieb es still. Doppelt ist die Antwort nie zu hören.
- **Alte Lautstärke nach einem Absturz:** Endet Home Assistant, während die Musik abgesenkt ist, kehrt die alte Lautstärke nach dem Start zurück.
- **Ein Lautsprecher über Sonos und Music Assistant** gilt als ein Player. Antworten überlagern sich nicht mehr.
- **Schalter „Thinking sound“** (neue Firmware, ab Werk aus): ein kurzer Ton, wenn die Antwort länger als eine Sekunde braucht.
- **Option „Sonos schon vor der Antwort starten“** (neue Firmware, ab Werk aus): ein Versuch für einen noch früheren Beginn.
- **Beispiele für Sprachbefehle:** Radiosender starten, Artikel auf eine Einkaufsliste deiner Wahl setzen und abhaken und ein Bestätigungston für Sprachmodelle. [Anleitung](voice_commands.md)

## 0.11.2 (2026-12-21)
Firmware: neu flashen nicht nötig. Enthält alles aus den Vorabversionen 0.11.0 und 0.11.1. Am Gerät mit Sonos-Lautsprechern geprüft: der Voice PE als Ersatz, das Umschalten des Ausgabe-Players, die Taste „Ausgabe testen“ und ein weiterer Player, der bis zum Ende der Antwort leise bleibt.

## 0.11.1 (Vorabversion, 2026-12-21)
Firmware: neu flashen nicht nötig. Enthält alles aus der Vorabversion 0.11.0, am Gerät geprüft bis auf die Änderung unten.
- **Weitere Player bleiben leiser, bis die Antwort zu Ende ist,** zum Beispiel der Fernseher. Bisher kehrten sie nach 2 bis 4 Sekunden zu ihrer Lautstärke zurück, wenn das Zuhören endete, was kaum zu hören war. Ein Befehl wie „Fernseher lauter“ geht von ihrer alten Lautstärke aus.

## 0.11.0 (Vorabversion, 2026-12-20)
Firmware: neu flashen nicht nötig. Das Neue ist am Rechner geprüft, noch nicht am Gerät.
- **Voice PE spricht, wenn der Player ausfällt:** Ist der Player nicht verfügbar oder kann er gerade keine Antwort abspielen, spricht der Voice PE sie selbst, auch bei bestehenden Einträgen. Bisher entfiel die Antwort. Das lässt sich in den Optionen abschalten. [Grenzen](../../README.de.md#grenzen)
- **Entität „Ausgabe-Player“:** Wähle in den Optionen weitere Player, dann schaltest du oder eine Automation um, welcher antwortet, zum Beispiel je nach Raum.
- **Weitere Player werden beim Zuhören leiser,** zum Beispiel der Fernseher.
- **Knopf „Ausgabe testen“:** spielt einen Testton über den gewählten Player. Klappt es nicht, nennt eine Meldung den Grund. Er ersetzt den Test mit YAML bei der Installation.

## 0.10.1 (2026-12-20)
Firmware: neu flashen nicht nötig. Enthält alles aus der Vorabversion 0.10.0. Am Gerät mit einem Sonos-Lautsprecher geprüft: Ton statt Bestätigung, „leiser“ bei laufender Musik und die Aktion `voiceport.stop`.
- **„Leiser“ mit Music Assistant:** gilt auch dann für die alte Lautstärke, wenn der Assistent nur die zweite Entität des Lautsprechers kennt, zum Beispiel die von Sonos.
- **README:** warum ein Stopp mit Music Assistant nicht wirkt und welchen Player man bei Sonos stattdessen wählt.

## 0.10.0 (Vorabversion, 2026-12-20)
Firmware: neu flashen nicht nötig. Das Neue ist am Rechner geprüft, noch nicht am Gerät.
- **Ton oder Stille statt Antwort:** wählbar für Sätze, die Home Assistant nicht erkannt hat, und für Bestätigungen, auf Wunsch mit eigenen Tönen. Auch ein einzelner Befehl kann um Stille bitten. [README](../../README.de.md#gesprochen-ton-oder-still)
- **Aktion `voiceport.stop`:** stoppt Antworten und Ansagen aus einer Automation.
- **Stopp bei Sonos:** Home Assistant bietet an, die Taste „Durchsage abbrechen“ mit einem Klick zu aktivieren.
- **Dieselbe Ansage an mehrere Voice PE** mit einem Player ist nur noch einmal zu hören.
- **„Leiser“ bei laufender Musik** gilt jetzt für die Lautstärke vor dem Sprechen. Bisher konnte es von der abgesenkten ausgehen oder wirkungslos bleiben.
- **Mehr Player:** Squeezebox und ESPHome sprechen auch bei laufender Musik. Nicht mit echten Playern geprüft, Grenzen: [README](../../README.de.md#welche-player-funktionieren).
- **Versuch für Sonos:** Der Lautsprecher kann die Musik beim Zuhören selbst absenken, ab Werk aus.
- **README:** Vergleich mit [hass-tts-relay](../../README.de.md#alternativen).

## 0.9.0 (2026-12-20)
Firmware: neu flashen nicht nötig.
- **Firmware ohne Selbstbau:** Jedes Release enthält jetzt ein fertiges Abbild, dazu gibt es einen [Installer für den Browser](https://ringind.github.io/voiceport/). Die WLAN-Daten gibst du nach dem Flashen ein, das Abbild enthält keine. Selbst bauen geht weiter wie bisher.
- **Anleitungen:** einfachere Installation in fünf Schritten, Fragen und Antworten, alle Grenzen in einer Tabelle. Alle Dokumente sind auf Deutsch und Englisch auf dem aktuellen Stand.
- **Englisch ist jetzt Hauptsprache** von README, Anleitungen, Änderungsverlauf und Code-Kommentaren. Deutsche Fassungen stehen in der [README.de.md](../../README.de.md) und unter [docs/de](README.md). Die Integration selbst richtet sich weiter nach der Sprache von Home Assistant.

## 0.8.0 (2026-12-20)
Firmware: neu flashen nur für Ansagen und Gespräche aus Home Assistant nötig.
- **Ansagen und Gespräche aus Home Assistant** (`assist_satellite.announce`, `start_conversation`, `ask_question`) spielt der gewählte Player. Am Gerät mit Sonos geprüft, eigene Audiodateien (`media_id`) nur am Rechner.
- **Music Assistant:** Antworten und Ansagen kommen auch bei laufender Musik. Nach dem Release mit einem Sonos-Lautsprecher geprüft, Grenzen: [README](../../README.de.md#welche-player-funktionieren).

## 0.7.0 (2026-12-20)
Firmware: neu flashen empfohlen.
- Aktivierungswort und Frage ohne Pause, mit „Next-generation voice“ in Home Assistant.
- Lange Antworten beginnen, während der Assistent noch schreibt.
- „Musik beim Zuhören leiser stellen“ ist bei neuen Einträgen eingeschaltet.

## 0.6.0 (2026-12-19)
Firmware: neu flashen nicht nötig.
- Zwei Aktivierungswörter, in Home Assistant wählbar.

## 0.5.0 (2026-12-19)
Erste veröffentlichte Version.
