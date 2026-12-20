# Ideen für Verbesserungen
Stand 2026-12-20, [English](../improvements.md). Nur offene Punkte. Was erledigt ist, steht im [Änderungsverlauf](CHANGELOG.md), Messungen stehen in [performance.md](performance.md). Nichts davon ist entschieden oder freigegeben. Jeder Punkt wird eine eigene Karte unter `steps/`. Weitere Vorschläge (R1 bis R11) aus dem [Vergleich mit hass-tts-relay](comparison_hass_tts_relay.md).

Nutzen, Aufwand und Risiko: hoch, mittel oder niedrig. Aufwand in Karten, eine Karte ist ein Durchlauf mit Test. „Wo“: Integration (I), Firmware (F), Einstellungen in Home Assistant (HA) oder Repository (R). Firmware braucht Flashen mit Daniels Ja, die Integration ein Update mit Neustart von Home Assistant durch Daniel.

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| Z1 | **Notfall-Ausgabe am Voice PE:** Kommt nach der Übergabe nicht bald `accepted`, spielt der Voice PE die Antwort selbst (optional, in Home Assistant schaltbar). Heute zeigt nur die rote LED den Ausfall | F, I | hoch, Antwort kommt immer an | mittel bis hoch, 2 Karten | mittel, darf nicht doppelt spielen |
| Z2 | **Gesenkte Musik nach einem Absturz von Home Assistant zurückstellen:** alten Pegel beim Senken speichern, beim Start prüfen und zurückstellen. Heute bleibt die Musik dann leise | I | mittel | niedrig, 1 Karte | niedrig |
| Z4 | **Weg von der Vorabversion:** umstellen, sobald eine stabile Basis der Voice-PE-Firmware mit Sprechen ohne Pause erscheint, und den Gerätetest wiederholen. Bekanntes Risiko: abgelehntes „Okay Nabu“ (Core, Issue 197655) | F | mittel | niedrig bis mittel, 1 Karte | mittel, Flashen |
| Z6 | **Gleiches Aktivierungswort wie ein Echo Show:** verschiedene Wörter nehmen oder die Geräte nach Räumen trennen, Hinweis zu `duplicate_wake_up_detected` in der README | HA, R | mittel, keine verlorenen Fragen | niedrig | keins |
| Z7 | **Ungeprüfte Fälle am Gerät abarbeiten:** „keins“ im zweiten Feld, „Assistent 2“ über das zweite Wort, Ausfall von Home Assistant oder Player, langsame Prüfung | – | mittel | niedrig, 1 Karte mit Daniel | niedrig |
| B3 | **Status in Home Assistant:** Sensor „Letzte Antwort“ (Zeit bis zum Ton, Ergebnis, Fehlergrund) am VoicePort-Gerät | I | mittel, Fehler ohne Protokoll sichtbar | mittel, 1 Karte | niedrig |
| B4 | **Ersatzplayer:** ein zweiter Player, falls der erste nicht verfügbar ist oder die Strategie „keine Antwort“ ergibt | I | mittel | mittel, 1 bis 2 Karten | niedrig bis mittel |
| B5 | **Nachtlautstärke als Beispiel:** Automation in der README, die die Sprachlautstärke abends senkt | R | niedrig bis mittel | niedrig | keins |
| D3 | **Aufnahme in den Standardkatalog von HACS:** prüfen und beantragen. Externer Schritt, nur mit Daniel | R | mittel, leichter zu finden | mittel | niedrig, Prüfung durch Dritte |
| D4 | **Update im Marketplace prüfen,** über die Oberfläche, und den Klickweg beschreiben | R | mittel | niedrig | keins |
| D6 | **Firmware-Updates über Home Assistant:** eigene `update`-Entität, die das Manifest der Installer-Seite liest | F, R | mittel bis hoch, kein USB-Kabel nötig | mittel, 1 bis 2 Karten | mittel, ein fehlerhaftes Abbild erreicht alle Geräte |
| T1 | **Nächtlicher Lauf gegen die Beta von Home Assistant:** `wake_words.py` nutzt eine interne Funktion, ein Bruch fiele heute erst bei Nutzern auf | R | hoch, Frühwarnung | niedrig bis mittel, 1 Karte | niedrig, darf rot werden, ohne ein Release zu blockieren |
| T3 | **Dialogprobe in die CI,** sie läuft heute nur am Rechner | R | mittel | mittel | niedrig |
| T5 | **0.10 am Gerät prüfen:** Ton statt Bestätigung, „leiser“ bei laufender Musik, `voiceport.stop`, und mit einem direkt gewählten Sonos-Lautsprecher die Taste per Klick und das Absenken per Ansage (Zeit bis zum Ende der Stille) | – | hoch, alles Neue ist nur am Rechner geprüft | niedrig, 1 Karte mit Daniel | niedrig |
| T4 | **Echter Test mit einem anderen Player-Typ,** zum Beispiel einem DLNA-Gerät, Squeezebox oder ESPHome. Bisher Sonos, direkt und über Music Assistant | – | mittel | niedrig, mit Daniel | niedrig |

Der Vergleich mit hass-tts-relay (R1 bis R10) ist umgesetzt, siehe [checks.md](checks.md#vergleich-mit-hass-tts-relay-r1-bis-r10-2026-12-20). R11, ein Modus ohne unsere Firmware, wird nicht umgesetzt (Daniel, 2026-12-20).

## Empfohlene Reihenfolge
1. **T5 und Z7:** 0.10 prüfen und die ungeprüften Fälle am Gerät abarbeiten.
2. **T1 und Z2:** kleine Karten, die vor stillen Fehlern schützen.
3. **Z1:** die größte verbliebene Lücke für Nutzer.
4. **D4, dann D3.** Der Rest nach Bedarf.
