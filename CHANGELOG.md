# Änderungsverlauf
Integration und Firmware haben dieselbe Version. Details stehen beim jeweiligen [Release](https://github.com/ringind/voiceport/releases).

## 0.8.0 (2026-12-20)
Firmware: neu flashen nur für Ansagen und Gespräche aus Home Assistant nötig.
- **Ansagen und Gespräche aus Home Assistant** (`assist_satellite.announce`, `start_conversation`, `ask_question`) spielt der gewählte Player. Am Gerät mit Sonos geprüft, eigene Audiodateien (`media_id`) nur am Rechner.
- **Music Assistant:** Antworten und Ansagen kommen auch bei laufender Musik. Noch nicht am Gerät geprüft, Grenzen: [README](README.md#welche-player-funktionieren).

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
