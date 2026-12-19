38
Karte 38 umgesetzt, Gerätetest offen (2026-12-19): `custom_components/voiceport/ducking.py`, Option `duck_music` (Vorgabe aus), Texte, Diagnose, README. Entscheidungen: docs/checks.md, „Musik beim Zuhören“ (am Ende). pytest: 469 bestanden, davon 35 in `tests/test_ducking.py`.
Neue Dateien liegen seit 15:31 in Daniels HA (`/Volumes/config/custom_components/voiceport`, gleich mit dem Quellordner). **HA noch nicht neu gestartet**, bis dahin läuft der alte Stand. `dist/` ist neu gebaut.
Wiedereinstieg: 1. HA neu starten. 2. Im Eintrag `01MA75V90F17YC18XGCCRXA0E7` „Musik beim Zuhören leiser stellen“ einschalten (`duck_music: true`, Player `media_player.buro_c_buro_2`). 3. Mit Daniel prüfen: Musik an und fragen, Rückfrage, Abbruch per Taste, ohne Musik. Pegel im HA-Verlauf nachsehen. 4. Ergebnis in docs/checks.md und im HA-Changelog eintragen, dann auf 39 stellen.
Danach 39 (Aktivierungswort), dann 37. HA-Änderungen: `/Users/dring/projects/home_assistant/ha-config-docs/CHANGELOG.md`.
Voice PE unverändert, Karte 38 braucht kein Flashen. Rückweg der Firmware: firmware/README.md, nicht erprobt.
Offen für 37: Lizenz, öffentliches Repo, Beschreibung und Topics. Nicht geprüft: Ausfall von HA oder Player am Gerät, andere Player als Sonos.
