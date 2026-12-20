# Music Assistant (Karte 42, 2026-12-20)
Quellen: Code `music_assistant` in HA Core 2026.12.2, [music-assistant/server](https://github.com/music-assistant/server) 2.11.1 (`controllers/players/announcements.py`, `providers/sonos/player.py`), [music-assistant/client](https://github.com/music-assistant/client) 1.8.1. Nur gelesen und mit nachgebildeter Aktion getestet, noch an keinem echten Player geprüft. Bei Updates von Music Assistant erneut prüfen.

- **Ort:** `async_announce_music_assistant` in announce.py, `async_play_reported_announcement` in playback.py. Die Strategie ist `ANNOUNCE` wie bei Sonos, speech.py unterscheidet nach `platform`.
- **Aktion:** `music_assistant.play_announcement` mit `url`, `announce_volume` und `use_pre_announce: false`. Ohne das letzte Feld spielt Music Assistant bei TTS-URLs von sich aus einen Hinweiston.
- **Zwei Wege in Music Assistant:** Kann der Player Durchsagen selbst (zum Beispiel Sonos), mischt er sie in die Musik. Sonst hält Music Assistant die Musik an, setzt den Pegel, spielt die Durchsage und stellt Pegel und Wiedergabe wieder her. HA erfährt nicht, welcher Weg gilt.
- **Pegel:** Music Assistant begrenzt ihn je Player, ab Werk auf 15 bis 75. Eine Sprachlautstärke von 10 % wird also 15 %. Pegel 0 wäre hörbar, deshalb `SKIP` in der Strategie und `ValueError` im Adapter. Ohne Sprachlautstärke gilt die Einstellung in Music Assistant, ab Werk 85 % lauter als die Musik.
- **Ende:** Die Aktion kehrt erst zurück, wenn die Durchsage zu Ende und der Player wiederhergestellt ist. Das ergibt `FINISHED`, anders als bei Sonos. Auf dem zweiten Weg wartet Music Assistant mindestens 2 s länger als die Durchsage dauert, eine Rückfrage öffnet dort entsprechend später. Kehrt die Aktion mehr als 2 s vor der frühestmöglichen Dauer zurück, gilt `STOPPED`.
- **Start:** Wird nicht gemeldet. `playing` geht an das Gerät, sobald der erste Ton der Antwort vorliegt, spätestens nach 20 s.
- **Fehler:** Bei Verbindungsverlust bricht der Client offene Befehle mit `CancelledError` ab. Das wird zu einem Fehler, sonst sähe es wie ein Stopp am Gerät aus.
- **Stopp am Voice PE:** Music Assistant hat keinen Befehl zum Abbrechen. `media_stop` wartet dort auf das Ende der Durchsage und würde danach die Musik beenden, deshalb wird es nicht gesendet. Die Durchsage spricht zu Ende, das Gerät meldet sofort `stopped`. Eine neue Antwort wartet in Music Assistant, bis die alte vorbei ist (dort höchstens 120 s).
- **Musik leiser beim Zuhören:** Vor der Durchsage wartet VoicePort, bis HA den alten Pegel meldet (`wait_for_report`). Sonst könnte Music Assistant sich den gesenkten Pegel merken und ihn danach wiederherstellen.
- **Ausgeschalteter Player:** Music Assistant schaltet ihn für die Durchsage ein und lässt ihn an.
- **Nichts läuft:** Auch dann Durchsage statt `play_media`, weil sie die Warteschlange nicht ersetzt.

## Offen: Abnahme am Gerät
Player aus Music Assistant wählen, dann: Antwort ohne Musik, Antwort mit Musik aus Music Assistant, Lautstärke der Sprache, Musik läuft danach im alten Pegel weiter, Rückfrage, Stopp.
