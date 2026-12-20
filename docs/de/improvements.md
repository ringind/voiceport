# Ideen für Verbesserungen
Stand 2026-12-20, [English](../improvements.md). Nur offene Punkte. Was erledigt ist, steht im [Änderungsverlauf](CHANGELOG.md), Messungen stehen in [performance.md](performance.md). Nichts davon ist entschieden oder freigegeben. Jeder Punkt wird eine eigene Karte unter `steps/`.

Nutzen, Aufwand und Risiko: hoch, mittel oder niedrig. Aufwand in Karten, eine Karte ist ein Durchlauf mit Test. „Wo“: Integration (I), Firmware (F), Einstellungen in Home Assistant (HA) oder Repository (R). Firmware braucht Flashen mit Daniels Ja, die Integration ein Update mit Neustart von Home Assistant durch Daniel.

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| Z1 | **Notfall-Ausgabe am Voice PE:** Kommt nach der Übergabe nicht bald `accepted`, spielt der Voice PE die Antwort selbst (optional, in Home Assistant schaltbar). Fällt nur der Player aus, hilft schon die Option [Voice PE spricht, wenn der Player ausfällt](checks.md#voice-pe-als-ersatz-n2-2026-12-20). Fällt Home Assistant oder die Integration aus, zeigt das nur die rote LED | F, I | hoch, Antwort kommt immer an | mittel bis hoch, 2 Karten | mittel, darf nicht doppelt spielen |
| Z2 | **Gesenkte Musik nach einem Absturz von Home Assistant zurückstellen:** alten Pegel beim Senken speichern, beim Start prüfen und zurückstellen. Heute bleibt die Musik dann leise, mit weiteren Playern zum Leiserstellen auch der Fernseher | I | mittel | niedrig, 1 Karte | niedrig |
| Z4 | **Weg von der Vorabversion:** umstellen, sobald eine stabile Basis der Voice-PE-Firmware mit Sprechen ohne Pause erscheint, und den Gerätetest wiederholen. Bekanntes Risiko: abgelehntes „Okay Nabu“ (Core, Issue 197655) | F | mittel | niedrig bis mittel, 1 Karte | mittel, Flashen |
| Z6 | **Gleiches Aktivierungswort wie ein Echo Show:** verschiedene Wörter nehmen oder die Geräte nach Räumen trennen, Hinweis zu `duplicate_wake_up_detected` in der README | HA, R | mittel, keine verlorenen Fragen | niedrig | keins |
| Z7 | **Ungeprüfte Fälle am Gerät abarbeiten:** „keins“ im zweiten Feld, „Assistent 2“ über das zweite Wort, Ausfall von Home Assistant oder Player, langsame Prüfung | – | mittel | niedrig, 1 Karte mit Daniel | niedrig |
| B3 | **Status in Home Assistant:** Sensor „Letzte Antwort“ (Zeit bis zum Ton, Ergebnis, Fehlergrund) am VoicePort-Gerät | I | mittel, Fehler ohne Protokoll sichtbar | mittel, 1 Karte | niedrig |
| D3 | **Aufnahme in den Standardkatalog von HACS:** Die Voraussetzungen sind [geprüft und erfüllt](checks.md#standardkatalog-von-hacs-d3-2026-12-20). Der [Pull Request](https://github.com/hacs/default/pull/16859) ist eingereicht und wartet auf die Durchsicht. Nach der Aufnahme Schritt 2 der README vereinfachen | R | mittel, leichter zu finden, kein GitHub-Konto nötig | niedrig | niedrig, Prüfung durch Dritte |
| D6 | **Firmware-Updates über Home Assistant:** eigene `update`-Entität, die das Manifest der Installer-Seite liest | F, R | mittel bis hoch, kein USB-Kabel nötig | mittel, 1 bis 2 Karten | mittel, ein fehlerhaftes Abbild erreicht alle Geräte |
| T5 | **Rest von 0.10 am Gerät prüfen:** Absenken per Ansage mit einem direkt gewählten Sonos-Lautsprecher (Zeit bis zum Ende der Stille), die Taste per Klick, dieselbe Ansage auf mehreren Geräten. Der Rest ist [geprüft](checks.md#gerätetest-von-0100-2026-12-20-ab-1929) | – | mittel, nur am Rechner geprüft | niedrig, 1 Karte mit Daniel | niedrig |
| T4 | **Echter Test mit einem anderen Player-Typ,** zum Beispiel einem DLNA-Gerät, Squeezebox oder ESPHome. Bisher Sonos, direkt und über Music Assistant | – | mittel | niedrig, mit Daniel | niedrig |
| T6 | **N2 bis N5 am Gerät prüfen:** Voice PE als Ersatz (Ton, Stopp, Rückfrage), Player umschalten, einen echten Fernseher leiser stellen, der Testknopf. Nur am Rechner geprüft | – | hoch, vor einer stabilen Version | niedrig, 1 Karte mit Daniel | niedrig |
| N4b | **Weitere Player auch während der Antwort leise lassen.** Heute kehrt der Fernseher zu seiner Lautstärke zurück, wenn das Zuhören endet. Braucht eine Lösung für Befehle wie „Fernseher leiser“, die dann auf die abgesenkte Lautstärke treffen würden | I | mittel | niedrig bis mittel, 1 Karte | mittel |

Der [Vergleich mit hass-tts-relay](comparison_hass_tts_relay.md) (R1 bis R10) ist umgesetzt, siehe [checks.md](checks.md#vergleich-mit-hass-tts-relay-r1-bis-r10-2026-12-20). R11, ein Modus ohne unsere Firmware, wird nicht umgesetzt (Daniel, 2026-12-20).

## Empfohlene Reihenfolge
1. **T6, T5 und Z7:** das Neue und den Rest von 0.10 prüfen und die ungeprüften Fälle am Gerät abarbeiten.
2. **Z2:** eine kleine Karte, die vor einem stillen Fehler schützt.
3. **Z1:** die größte verbliebene Lücke für Nutzer.
4. Der Rest nach Bedarf. D3 wartet auf HACS.
