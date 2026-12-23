# Schneller Weg zur Antwort
Wie VoicePort die Zeit bis zur Antwort kurz hält, was bei einem Fehler unterwegs passiert und was du selbst tun kannst. Maßgeblich ist die [englische Fassung](../fast_path.md).

Geprüft mit den nachgebildeten Playern und der Firmware-Probe auf dem Rechner, noch nicht an einem Voice PE oder einem echten Lautsprecher.

## Wo die Zeit bleibt
| Abschnitt | Wer entscheidet |
| --- | --- |
| Ende der Frage wird erkannt, Sprache wird Text | Home Assistant, Einstellung „Sprechpausen-Erkennung“ |
| Der Assistent antwortet | Ein Sprachmodell braucht am längsten, oft mehrere Sekunden |
| Text wird Sprache | Die Sprachausgabe. Mit Streaming genügt der erste Satz |
| Antwort erreicht den Player und beginnt | VoicePort und der Player |

VoicePort bestimmt nur den letzten Abschnitt. Davon verlegt es möglichst viel in die Denkzeit.

## Was VoicePort tut
- **Vorbereiten, während der Assistent nachdenkt:** Sobald die Frage verstanden ist, sendet der Voice PE `esphome.voiceport_prepare`. Die Integration antwortet `ready`. Kommt die Antwort, muss sie vor der Wiedergabe nicht mehr auf das Netzwerk warten.
- **Einmal laden:** Der Player bekommt eine Adresse von VoicePort (`/api/voiceport/audio/`), die den Ton weiterreicht, während er noch erzeugt wird. Bisher haben Player und VoicePort ihn beide geladen. Ansagen mit eigenem Audio warten nicht mehr auf das Messen ihrer Länge.
- **Sprachlautstärke direkt setzen:** Bei einfachen Playern wartet VoicePort nicht mehr, bis die alte Lautstärke gemeldet ist, bevor es die Sprachlautstärke setzt. Die alte kehrt nach der Antwort zurück. Music Assistant, Squeezebox und ESPHome brauchen das Warten, weil sie die vorgefundene Lautstärke wiederherstellen.
- **Denkton:** Der Schalter **Thinking sound** des Voice PE, ab Werk aus, spielt einen kurzen Ton auf dem Voice PE, wenn eine Sekunde nach der Frage noch keine Antwort da ist. Die Antwort kommt dadurch nicht früher, aber du merkst, dass sie kommt.
- **Sonos vor der Antwort starten:** Die Option **Sonos schon vor der Antwort starten** ist ein Versuch und ab Werk aus. Der Lautsprecher spielt schon Stille, während der Assistent nachdenkt, und die Sprache folgt im selben Datenstrom. Die Musik bleibt in dieser Zeit leiser. Nötig ist die aktivierte Taste „Durchsage abbrechen“. Ist die Antwort kein MP3 oder hat sie ein anderes Format als die Stille, wird sie wie üblich gespielt. VoicePort merkt sich das Format für das nächste Mal. Schneller als der Puffer des Lautsprechers kann die Sprache nicht sein, den Gewinn muss eine Messung am Gerät zeigen.

## Was du tun kannst
- **Das Sprachmodell mit einem kurzen Satz beginnen lassen.** Mit Streaming beginnt die Sprache nach dem ersten. Vorschlag für seine Anweisungen: „Beginne jede Antwort mit einem Satz von höchstens acht Wörtern. Keine Einleitung, keine Wiederholung der Frage.“
- **Aktionen bündeln.** Jede Runde mit Werkzeugaufrufen kostet eine weitere Anfrage an das Modell. Vorschlag: „Brauchst du mehrere Geräte oder Zustände, frage sie alle in einem Schritt ab.“
- **Einfache Befehle Home Assistant selbst überlassen.** Schalte beim Assistenten ein, dass er Befehle bevorzugt lokal verarbeitet. „Schalte das Licht ein“ braucht dann kein Sprachmodell.
- **Ein Ton statt einer Bestätigung** spart die Sprache, siehe [Gesprochen, Ton oder still](../../README.de.md#gesprochen-ton-oder-still).
- **Bei einem Sonos-Lautsprecher die Entität der Sonos-Integration wählen,** nicht die von Music Assistant.

Einmal erzeugte Sprache behält Home Assistant ohnehin. Deshalb erzeugt VoicePort häufige Sätze nicht im Voraus.

## Wenn etwas ausfällt
Es spricht genau einer: der Player oder der Voice PE.

1. **Der Player lädt den Ton nicht.** VoicePort wartet 10 s, nach einigen Antworten dreimal so lange wie bei der bisher langsamsten (5 bis 15 s). Dann zieht es die Adresse zurück, sie antwortet ab da mit „410 Gone“. Der Player kann also nicht verspätet beginnen, und der Voice PE spricht. Hat ein Player den Ton geladen, gilt er als sprechend, auch wenn er nichts meldet.
2. **Die Integration antwortet nicht.** Der Voice PE zieht die Antwort zurück und spricht selbst: nach 2 s, wenn er die Integration kennt, sonst nach 5 s. Hat sie schon `ready` gemeldet, nach 15 s ohne Meldung.
3. **Der Voice PE ist weg.** Die Integration startet den Player nur, wenn der Voice PE in den letzten 10 s eine Meldung bestätigt hat. Während der Antwort meldet sie alle 5 s `lease`. Kennt der Voice PE die Antwort nicht mehr oder gehen drei Meldungen in Folge verloren, endet die Wiedergabe und der Player wird wiederhergestellt.
4. **Kein Player ist gewählt.** Der Voice PE spricht.

Ist die Option **Voice PE spricht, wenn der Player ausfällt** aus, enden die Fälle 1 und 4 still. Fall 2 hängt nicht davon ab, denn dann ist niemand da, den der Voice PE fragen könnte.

**Nach einem Absturz:** VoicePort merkt sich jede geänderte Lautstärke im Speicher von Home Assistant (`voiceport.volumes`) und stellt sie nach dem Start wieder her, außer jemand hat sie inzwischen geändert.

**Ein Lautsprecher, zwei Entitäten:** Gibt es einen Lautsprecher über Sonos und Music Assistant, gelten beide Entitäten als ein Player. Antworten warten aufeinander, und das Leiserstellen ist gemeinsam. VoicePort erkennt das an derselben eindeutigen ID.

## Gemischte Versionen
Firmware und Integration verständigen sich über das Feld `v` auf die Version ([Protokoll](protocol.md)). Ältere Firmware arbeitet mit dieser Integration und umgekehrt. Vorbereiten, `lease` und `local` bleiben dann ungenutzt.
