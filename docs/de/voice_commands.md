# Sprachbefehle: Radio, Einkaufsliste und Bestätigungston
Beispiele für eigene Automationen rund um den Voice PE. Sie gehören nicht zur Integration, und VoicePort läuft auch ohne sie. Die Sätze und gesprochenen Antworten sind deutsch, der Rest der Dateien ist englisch. Maßgeblich ist die [englische Fassung](../voice_commands.md).

| Datei | Was sie macht |
| --- | --- |
| [radio_script.yaml](../../examples/voice_commands/radio_script.yaml) | Skript „Play radio“: sucht einen Sender in den Sonos-Favoriten, sonst in Music Assistant, und spielt ihn in einem Raum |
| [radio_automation.yaml](../../examples/voice_commands/radio_automation.yaml) | „Spiele NDR 2 [im Wohnzimmer]“ startet das Skript ohne Sprachmodell |
| [shopping_list_add.yaml](../../examples/voice_commands/shopping_list_add.yaml) | „Füge Milch der Einkaufsliste hinzu“ schreibt auf die To-do-Liste deiner Wahl |
| [shopping_list_complete.yaml](../../examples/voice_commands/shopping_list_complete.yaml) | „Streiche Milch von der Einkaufsliste“ hakt den Artikel dort ab |
| [confirmation_tone.yaml](../../examples/voice_commands/confirmation_tone.yaml) | Ein kurzer Ton, wenn ein Befehl ohne gesprochene Antwort endet |

## Einrichten
1. **Skript:** Lege unter **Einstellungen → Automationen & Szenen → Skripte** ein neues Skript an, wähle im Drei-Punkte-Menü **Als YAML bearbeiten** und füge die Datei ein. Speichere es als „Play radio“, damit seine Entität `script.play_radio` heißt.
2. **Automationen:** Lege für jede Datei auf demselben Weg eine neue Automation an.
3. **Platzhalter ersetzen:** alle Entitäten mit `your_` im Namen, dazu Räume und Sender. Oben in jeder Datei steht, was zu ändern ist.
4. **Für ein Sprachmodell:** Gib nur das Skript für Assist frei, unter **Einstellungen → Sprachassistenten → Verfügbar machen**, und ergänze die [Anweisungen](#anweisungen-für-ein-sprachmodell).

Ein Neustart ist nicht nötig. Jeder Teil funktioniert auch einzeln, nur die Radio-Automation braucht das Skript.

## Radio
- **Reihenfolge:** Zuerst die Favoriten des Sonos-Lautsprechers (`source_list`), sie starten direkt. Sonst sucht Music Assistant, und das Skript nimmt den Sender mit demselben Namen oder sonst den ersten Treffer.
- **Raum:** Der genannte Raum, sonst der Bereich des Sprachgeräts, sonst `default_room`. Die Schlüssel unter `rooms` sind Bereichs-IDs, zum Beispiel `kuche` für „Küche“. Auch ein Raum, der dort fehlt, führt zu `default_room`.
- **Feste Senderliste:** Die Automation reagiert nur auf die Sender in ihrem Satz. Ein Platzhalter wie `{station}` würde auch Filme, Serien und Musiktitel abfangen. Alle anderen Sender kann ein Sprachmodell über das Skript starten.
- **Ohne Sonos:** Entferne die beiden Schritte für den Favoriten. Dann genügt Music Assistant.
- **Wörter vor dem Befehl:** Die Spracherkennung versteht manchmal „Und spiele …“ oder „Ich spiele …“. Die Sätze erlauben deshalb ein solches Wort am Anfang.
- **Antwort:** Still, wenn es geklappt hat, denn du hörst die Musik. Wird der Sender nicht gefunden, sagt die Antwort das.

## Einkaufsliste
**Warum:** Der eingebaute Befehl von Home Assistant schreibt immer auf die interne Einkaufsliste, auch wenn sie nicht für Assist freigegeben ist. Nutzt du eine andere Liste, zum Beispiel von Alexa oder einer anderen To-do-Integration, kommt eine Bestätigung, aber der Artikel fehlt auf deiner Liste. Satzauslöser kommen vor den eingebauten Befehlen, deshalb übernehmen diese Automationen.

- **Abhaken statt löschen:** Auch „lösche“ und „entferne“ markieren den Artikel nur als erledigt. So kannst du ihn zurückholen.
- **Ähnliche Namen:** „Zwiebel“ findet auch „Zwiebeln“, aber „Eis“ findet nicht „Reis“. Passen mehrere verschiedene Artikel, ändert sich nichts, und die Antwort bittet um den genauen Namen.
- **Geprüfte Antwort:** Die Automationen lesen die Liste noch einmal und antworten erst dann „Milch hinzugefügt.“ oder „Milch gestrichen.“ Sonst melden sie den Fehler.
- **Immer gesprochen:** Den Erfolg siehst du nicht, deshalb wird der Artikel genannt. Die Option **Nach einem ausgeführten Befehl** von VoicePort verkürzt diese Antworten nicht.

## Bestätigungston
Ist eine Antwort leer, wechselt das Sprachgerät direkt von `processing` nach `idle`. Die Automation spielt dann mit `assist_satellite.announce` einen kurzen Ton aus Home Assistant. Mit VoicePort kommt er aus dem gewählten Player, wie jede Ansage.

- **Wann er kommt:** nach der Radio-Automation und nach Befehlen eines Sprachmodells, das nichts antwortet, siehe unten.
- **Befehle ohne Sprachmodell:** Erledigt Home Assistant einen Befehl selbst, antwortet es wie bisher. Dafür wählst du Ton oder Stille in den [Optionen von VoicePort](../../README.de.md#gesprochen-ton-oder-still).
- **Grenze:** Der Ton kommt auch, wenn ein Durchlauf nach dem Erkennen des Satzes mit einem Fehler endet und es keine Antwort gibt.

## Anweisungen für ein Sprachmodell
Ergänze das in den Anweisungen deines Konversationsagenten. Die Wirkung hängt vom Modell ab, probiere es also aus. Ein freier Satz wie „Wir brauchen noch Milch“ geht an das Modell, dafür muss deine To-do-Liste für Assist freigegeben sein. Anders als die Automation kann es Artikel ganz löschen.

```text
Radio stations: To play a radio station, always call the script tool "Play radio" (play_radio) with station = station name and room = the room of the voice device or the room the user named. Never use the media search for radio stations, even if it was used earlier in this conversation. Speech recognition may garble station names; pass the most likely real station name.

Confirmations after commands:
- Lights and sound (lights, music, radio, TV, media playback, volume): When the command was clearly understood and the tools carried it out successfully, your final reply must be completely empty (no text at all). The voice device then plays a short confirmation tone.
- Everything else (for example shopping list, timers, covers, climate, scenes, switches, appliances): After success, confirm in German in a few words and name what was changed, for example "Milch hinzugefügt.", "Milch gestrichen." or "Rollladen geschlossen."
- If you had to guess what the user meant, never reply empty: say briefly what you did, or ask a follow-up question before acting.
- Always speak to answer a question or to report that something failed or was not understood. Never confirm a change that no tool carried out.
```

Ohne den Bestätigungston entfernst du den Satz dazu.

## Andere Sprachen
Übersetze die Sätze unter `command`, die Antworten unter `set_conversation_response` und `speech` und die Wörter, die die Schritte „Clean up …“ und „Read the station and the room“ entfernen. `[...]` ist optional, `(a|b)` eine Auswahl, `{item}` ein Platzhalter. Die Schreibweise steht in der [Dokumentation von Home Assistant](https://www.home-assistant.io/docs/automation/trigger/#sentence-trigger).

## Was geprüft ist
Stand 2026-12-22:
- **Die ursprünglichen Automationen** laufen in einem Haushalt mit Voice PE, Sonos und Music Assistant. Am Gerät gesprochen: Radiosender starten und Artikel auf die Einkaufsliste setzen. Nur als Text geprüft: das Abhaken und die Anweisungen für das Sprachmodell. Der Ton wurde nur von Hand gestartet.
- **Diese neutralen Fassungen** liefen in einem isolierten Home Assistant 2026.12.2 mit simulierten Playern und Listen: Sätze, Räume, Fehler und der Ton. `tests/test_examples.py` prüft bei jeder Änderung ihren Aufbau und das Radio-Skript, aber nicht die Sätze.
- **Nicht geprüft:** der Ton nach einem gesprochenen Befehl und Radio in einem anderen Raum als dem des Voice PE.
