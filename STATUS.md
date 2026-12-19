40
Release 0.6.0 ist veröffentlicht (2026-12-19, CI grün, 475 Tests bestanden), Anleitungen aktualisiert, siehe docs/checks.md, „Release 0.6.0“. Enthält Karte 38 (Musik beim Zuhören leiser, `ducking.py`) und 39 (zwei Aktivierungswörter, `wake_words.py`). Testbefehl: `.venv/bin/python -m pytest`.
In Daniels HA ist 0.6.0 über den Marketplace installiert. HA ist neu gestartet (17:43), 0.6.0 geladen, Player „C Büro 2“, Sprachlautstärke 20 %, „Musik beim Zuhören“ und beide Aktivierungswörter sind erhalten. Sprachanfrage seitdem nicht getestet. Sicherung des alten Ordners: `ha-config-docs/backups/2026-12-19_voiceport_vor_marketplace/`. Voice PE läuft mit Firmware 0.5.0, neu flashen ist nicht nötig.
Daniels Reihenfolge: jetzt 40 (Messungen, Performanceverbesserung: analysieren, konzipieren, erst nach Daniels Freigabe umsetzen), dann 37. HA-Änderungen im lokalen Änderungslog (`ha-config-docs/CHANGELOG.md`).
Öffentliches Git-Repo (SHA-256, Branch main): keine MAC-Adressen, IP-Adressen oder Zugangsdaten in Dateien. Gerätewerte stehen lokal in `firmware/build/rueckweg/GERAET.md`.
Nicht geprüft: „keins“ im zweiten Feld, ob das zweite Wort „Assistent 2“ startet, Ausfall von HA oder Player am Gerät, andere Player als Sonos, Rückweg der Firmware.
Wiedereinstieg: steps/40.md.
