# Performance: Messung und Maßnahmen (P1 bis P5)
Stand 2026-12-20, 15:20, [English](../performance.md). P1 bis P5 sind abgeschlossen. Home Assistant 2026.12.3, Sonos-Lautsprecher, seit dem Nachmittag über Music Assistant. Der Host war zu 36 bis 37 % ausgelastet. Frühere Messungen: [checks.md](checks.md), „Performance“. Einzelheiten zu den Änderungen in HA stehen im lokalen Änderungslog.

## Messskript (P5)
[tools/messung.py](../../tools/messung.py) liest die Debug-Ereignisse der Pipeline und die protokollierten Aktionen und gibt eine Tabelle aus. Es ändert nichts und gibt keine Token aus. `--hide-questions` lässt das Gesagte weg.

- **Live:** `HA_URL` und `HA_TOKEN` setzen (langlebiges Token eines Administrators), dann `.venv/bin/python tools/messung.py "EnhancedGPT schnell"`. Bisher nur gegen einen Ersatz der WebSocket-Schnittstelle getestet, nicht gegen Daniels HA.
- **Offline:** gespeicherte Antworten von `assist_pipeline/pipeline_debug/get` und `logbook/get_action_calls` als JSON-Dateien übergeben.
- **Grenzen:** HA behält nur die letzten Läufe seit dem Start. „Start“ ist der Zustand `playing`: bei Music Assistant der Moment, in dem die erste Sprache vorliegt, bei Sonos nur die Annahme des Auftrags. Der Ton an der Box kommt in beiden Fällen später.

Erste Tabelle, offline aus Läufen vom 2026-12-20:

| Frage | Ende erkannt von | Beantwortet von | Prüfung Aktivierungswort | Text erkannt bis erster Text | bis Text fertig | Fertig bis Player gerufen | Player gerufen bis Start | Text erkannt bis Start |
|---|---|---|---|---|---|---|---|---|
| Wie früh ist es? | Engine | Agent, 2 Runden | 1,06 | 4,31 | 4,44 | 0,13 | 0,09 (Sonos, nur Annahme) | 4,67 |
| Wie viel Uhr ist es? | Engine | HA | 0,55 | 0,31 | 0,31 | 0,08 | 1,04 | 1,45 |
| Wie viel frisst es? | Engine | Agent, 1 Runde | 1,69 | 2,10 | 2,38 | 0,07 | 0,36 | 2,63 |
| Stopp. (als Antwort auf eine Rückfrage) | HA | Agent, 5 Runden | – | 6,17 | 6,51 | 0,07 | 0,79 | 7,09 |

Sprachtest mit Daniel am Voice PE, 2026-12-20, 15:12 bis 15:13, Sonos über Music Assistant, Host zu 36 % ausgelastet. Daniel: OK.

| Erkannter Text | Ende erkannt von | Beantwortet von | Prüfung Aktivierungswort | Text erkannt bis erster Text | bis Text fertig | Fertig bis Player gerufen | Player gerufen bis Start | Text erkannt bis Start |
|---|---|---|---|---|---|---|---|---|
| Wenn die Fenster sind offen. | Engine | Agent, 2 Runden | 0,51 | 2,60 | 2,97 | 0,06 | 1,14 | 3,86 |
| Wie wird das Wetter morgen? | Engine | HA | 0,64 | 0,02 | 0,02 | 0,02 | 0,78 | 0,83 |
| Ist: Welche Lichter sind an? | Engine | Agent, 2 Runden | 0,59 | 2,24 | 2,83 | 0,15 | 1,52 | 4,04 |

Ein vierter Lauf endete nach 0,07 s, vom Gerät während der Prüfung des Aktivierungsworts abgebrochen (`satellite_aborted`). Die letzten beiden Antworten endeten vorzeitig mit `stopped`, die Ursache wurde nicht geprüft.

## Ende der Sprache (P3)
Zwei Erkennungen laufen gleichzeitig: die Spracherkennung (Soniox) und HA selbst, das auf 0,7 s Stille wartet („Standard“). Die erste gewinnt. Das Skript zeigt, welche es war.

- In drei von vier Läufen war Soniox schneller. Einmal war es HA („Stopp.“), der Text folgte dann nach 0,08 s.
- **Abgeleitet, nicht gemessen:** Weil die Erkennung von HA mitläuft, sollte die Wartezeit nach dem letzten Wort normalerweise unter etwa 0,8 s bleiben. Das letzte Wort selbst steht nicht in den Ereignissen. Ein genauer Wert braucht eine Aufnahme der gesprochenen Frage.
- **Entscheidung:** nichts ändern. Nur „aggressiv“ (0,25 s) würde kürzen, und das hat Daniel abgelehnt.

## Assistent (P1)
In HA mit `conversation.process` gemessen, Agenten abwechselnd, Zeit bis zum fertigen Text in s, je vier Läufe. Ein einzelner Lauf je Frage davor ist weggelassen, dessen erste Antwort dauerte beide Male 3,4 s.

| Frage | bisheriger Agent, Median (Bereich) | „OpenAI schnell“, Median (Bereich) |
|---|---|---|
| Himmel | 1,83 (1,21 bis 2,51) | 1,47 (1,28 bis 1,80) |
| Temperatur im Schlafzimmer | 2,31 (2,08 bis 2,62) | 2,01 (1,96 bis 2,39) |
| Höhe des Eiffelturms | 2,94 (2,40 bis 3,71) | 2,94 (2,72 bis 3,25) |

- **Agent unverändert:** „OpenAI schnell“ spart höchstens etwa 0,4 s, und die Bereiche überschneiden sich. Ihn zu nutzen, würde den Ersatz-Agenten von Video Assist für alle Assistenten ändern. Er bleibt ohne Zuordnung.
- **Neu:** Fragen nach offenen Fenstern, dem Wetter von morgen und der Luftfeuchtigkeit beantwortet HA selbst (Automation `voice_zustandsfragen`), in 0,01 bis 0,03 s statt 2 bis 4 s über den Agenten. Die Frage nach den Lichtern dauert 0,01 bis 0,03 s. Alle als Text getestet.
- **Gesprochen:** Nur die Wetterfrage beantwortete HA selbst, 0,83 s vom erkannten Text bis zum Start. Die Fragen nach Fenstern und Lichtern wurden mit einem falschen oder zusätzlichen Wort erkannt, passten zu keinem Satz und gingen an den Agenten (3,86 und 4,04 s). Die Frage nach den Lichtern beantwortete er, bei den Fenstern sagte er, er habe keine Fenstersensoren. Die Satzauslöser für Fenster und Lichter sind gesprochen also nicht bestätigt, nach der Luftfeuchtigkeit wurde nicht gefragt.
- **Schon lokal:** Uhrzeit, Datum, aktuelles Wetter und Raumtemperatur, über `prefer_local_intents`. Falsch verstandene Fragen wie „Wie früh ist es?“ gehen weiter an den Agenten.
- **Bleibt so:** Ein bloßes „Stopp.“ geht an den Agenten, der dann versucht, Player anzuhalten (6,5 s). Daniel hat am 2026-12-20 entschieden, das nicht zu ändern.
- **Serverlast:** Die Volllast vom Morgen ist vorbei, Jellyfin liegt unter 1 %. Die Ursache wurde nicht weiter untersucht.

## Start an der Box (P2)
- **Schon wie gewünscht:** Kurze Antworten kommen als MP3 (24 kHz, mono, etwa 40 KB für 3,4 s) ohne Umwandlung und über die interne Adresse. Einmal erzeugt, liefert HA sie in unter 0,02 s aus. WAV mit 48 kHz wäre etwa neunmal so groß.
- **Was bleibt:** das Erzeugen der Sprache, 0,4 bis 1,0 s bis zum ersten Ton. Kurze Antworten dauern länger, weil HA erst ab 60 Zeichen streamt. Das können weder VoicePort noch eine Option in HA ändern.
- **Entscheidung:** keine Änderung. Nicht gemessen: die Zeit vom ersten Ton bis zum Klang an der Box über Music Assistant sowie andere Stimmen oder Engines. Beides braucht Testansagen im Raum.

## Adresse früher übergeben (P4)
Nicht gebaut. VoicePort ruft den Player 0,07 bis 0,13 s nach der fertigen Antwort. Eine frühere Adresse könnte das und die Vorbereitung im Player sparen, die Sprache selbst kann aber erst entstehen, wenn der Text da ist. Dafür wäre die Musik während der ganzen Denkzeit unterbrochen, und bei einem Fehler des Agenten bliebe der Player wartend zurück. Außerdem wäre neue Firmware nötig. Neu abwägen, falls eine Messung mit Ton zeigt, dass der Player lange zur Vorbereitung braucht.
