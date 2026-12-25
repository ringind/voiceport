# Audiopfad
Stand 2026-12-19 (Karte 05). Gelesen im ESPHome-Quellcode 2026.6.0 (Commit `e2157a3d26`) und in der Voice-PE-Konfiguration 26.9.0 ([README.md](README.md)). Die HA-Gegenseite stammt aus Core 2026.12.2. Zeilennummern gelten für diesen Stand. Seit Karte 40 ist die Basis 26.12.0 mit ESPHome 2026.12.2, die Änderungen stehen unter „Dialog“ und „Ohne Pause sprechen“.

## Ergebnis
**Ja, die TTS-URL ist ohne lokalen Player verfügbar.** Ohne `media_player:` unter `voice_assistant:` löst `on_tts_end` weiterhin aus und übergibt die URL als `x`. Das Gerät spielt die Antwort dann nicht ab. Belegt durch Quellcode und generierten Code, seit Karte 36 auch am Gerät bestätigt.

## Ablauf
Zeilen in [voice_assistant.cpp](https://github.com/esphome/esphome/blob/2026.6.0/esphome/components/voice_assistant/voice_assistant.cpp):

| HA-Ereignis | Mit Player (Original) | Ohne Player |
| --- | --- | --- |
| `RUN_START` (763) | URL wird in `tts_response_url_` gemerkt | ebenso, aber kein Trigger gibt sie weiter |
| `INTENT_PROGRESS` (808) | bei `tts_start_streaming` spielt der Player sofort, `on_intent_progress` erhält die URL | `on_intent_progress` erhält einen leeren Text |
| `TTS_START` (843) | `on_tts_start` mit Antworttext, ab 500 Zeichen gekürzt | gleich |
| `TTS_END` (869) | Player spielt, falls nicht schon gestartet (883), danach `on_tts_end` mit URL (892) | nur `on_tts_end` mit URL |
| Zustand nach `TTS_END` (894) | `STREAMING_RESPONSE`, bis der Player fertig ist | sofort `IDLE` |

- Auch mit Player liefert `on_tts_end` die URL, aber erst nach dem Abspielbefehl (886 vor 892). Für „keine interne Sprache“ muss die Zuordnung zum Player daher entfallen.
- `external_media_player` selbst bleibt in der Firmware, für Timer- und Hinweistöne. Nur die Zeile `media_player: external_media_player` unter `voice_assistant:` entfällt.
- `on_tts_stream_start` und `on_tts_stream_end` setzen `speaker:` voraus und liefern Rohaudio statt einer URL. `speaker:` und `media_player:` schließen sich aus. Für VoicePort ungeeignet.

## HA-Gegenseite
In [assist_satellite.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/assist_satellite.py) endet die Pipeline immer mit der TTS-Stufe (615), und `TTS_END` enthält die URL ohne Prüfung auf einen Player (448 bis 453). Die URL kennt HA schon bei `RUN_START` (485 bis 490).

## Folgen ohne Player
Aus dem Quellcode abgeleitet, für Karte 06 und 23. Alle Punkte sind gelöst: 1, 3 und 5 in „Dialog“, 4 in „Früher Start“, 2 seit Karte 41 in „Ansagen“:

1. **Keine Fertigmeldung.** `VoiceAssistantAnnounceFinished` sendet das Gerät nur über den Player-Pfad (478, 754). HA setzt den Satelliten erst damit von „antwortet“ auf „bereit“ (`handle_announcement_finished`, 774). Ohne Ersatz bleibt er bis zum nächsten Durchlauf auf „antwortet“.
2. **Keine Ansagen und keine Gespräche aus HA.** Die Funktionsmerkmale `ANNOUNCE` und `START_CONVERSATION` entfallen (`voice_assistant.h`, 168). HA fragt dann beim Verbinden auch die Wake-Word-Konfiguration nicht ab (357 bis 366). Lösung seit Karte 39: „Aktivierungswörter“.
3. **Keine automatische Rückfrage.** `continue_conversation_` wird nur in `RESPONSE_FINISHED` ausgewertet (513). Dieser Zustand wird nicht erreicht.
4. **Kein früher Start.** Die URL kommt erst mit `TTS_END`, bei langen Antworten also später als im Original.
5. **Stopp wirkt nicht.** Nach `TTS_END` ist das Gerät `IDLE`. `voice_assistant.stop` tut dann nichts, und das Stopp-Wort wird nicht scharf geschaltet, weil `activate_stop_word_once` auf den internen Player wartet. Der externe Player braucht einen eigenen Stopp-Weg.

## Dialog (Karte 27, neu gefasst in Karte 41)
`voice_assistant` hat wieder einen Player, aber einen stummen: `vp_relay` aus [components/voiceport_relay](../../../firmware/components/voiceport_relay/relay.h). Er gibt jede Adresse an VoicePort weiter und ist in HA nicht sichtbar. ESPHome durchläuft dadurch denselben Weg wie im Original. LED, Ducking, Taste, Wake Word, Rückfrage, Fertigmeldung an HA und `on_end` der Basis laufen ohne kopierten Code. [dialog.h](../../../firmware/dialog.h) meldet ESPHome nur, wann der externe Player spielt und endet. Die Automationen stehen in [dialog.yaml](../../../firmware/dialog.yaml).

| Ereignis | LED | Satellit in HA | Danach |
| --- | --- | --- | --- |
| Antwort übergeben, wartet oder spielt | antwortet | antwortet | Stopp-Wort erst ab `playing` |
| `finished` | Ruhe | bereit | bei Rückfrage des Agenten hört das Gerät ohne Wake Word zu, gleiche Gesprächs-ID, gleiches Wake Word (also gleiche Pipeline), LED ohne Ruhe dazwischen. Sonst „Einfach weiterreden“ |
| Taste oder Stopp-Wort | sofort Ruhe | sofort bereit | `voiceport_stop`, keine Rückfrage |
| Wake Word | kurz Ruhe, dann bereit für die Frage | bereit, dann hört zu | `voiceport_stop`, danach hört das Gerät zu: „Ins Wort fallen“. Ist der Schalter **Ask while speaking** aus, beendet das Wake Word wie im Original nur die Antwort |
| `stopped` vom Player | Ruhe | bereit | keine Rückfrage |
| `error` oder Frist abgelaufen | 1 s Fehler, dann Ruhe | bereit | keine Rückfrage, denn die Frage war nicht zu hören. Gilt auch, wenn VoicePort die Antwort auslässt (`SKIP`) |

- **Stopp erkennen:** ESPHome ruft beim Player STOP auf, `on_cancel` sendet `voiceport_stop` und beendet den Dialog sofort.
- **Keine Rückfrage** bei stummgeschaltetem Mikrofon oder klingelndem Timer.
- **Stopp-Wort:** `activate_stop_word_once` der Basis wird abgebrochen. Es würde das Stopp-Wort nach 6 s ein- und gleich wieder ausschalten. Ein Timer, der während der Antwort ausgeschaltet wird, schaltet es wie im Original ab, Taste und Wake Word wirken weiter.
- **Zeitgrenze von ESPHome:** `tts_playback_start_timeout` steht auf 110 s, über der Summe der VoicePort-Grenzen bis zum Start (105 s). Nach einem Fehler von HA oder einem Verbindungsabbruch löscht ESPHome die Grenze nicht, sie würde einen späteren Dialog abbrechen. `abandon` sorgt dafür.
- **Sprache auf dem Gerät:** Hat niemand sonst die Antwort, spielt `vp_speak_local` sie als Ansage auf dem internen Player ([fast_path.md](../fast_path.md)). Sie bekommt eine neue ID, die HA nicht kennt, ein verspäteter Status wirkt also nicht. LED, Stopp-Wort, Stopp und Rückfrage arbeiten wie bei einem externen Player.
- **Vorbereitung und Denkton:** Beide startet `on_stt_end`. Der Denkton ist der Tastenton der Basis, 1 s nach der Frage, außer der Schalter ist aus.
- **Bei ESPHome-Updates prüfen:** dialog.h greift auf `state_`, `desired_state_`, `set_state_after_mic_stop_`, `continue_conversation_`, `run_active_`, `media_player_response_state_`, `start_with_detection_`, `wake_word_audio_buffer_duration_`, `clear_wake_word_verdict_` und `detection_` zu. `VoiceAssistant` ist seit 2026.12 `final`, deshalb geschieht das über explizite Template-Instanziierung statt über eine abgeleitete Klasse. Fehlen sie, scheitert der Build. Ändert sich nur ihr Ablauf, fällt es erst in der Dialogprobe auf.
- **Rückfrage:** Das Mikrofon öffnet erst nach `finished`, also nach der Wiederherstellung des Players. Läuft dort wieder Musik, hört das Gerät sie mit.
- **Am Gerät (36, alte Fassung):** Rückfrage funktioniert, der Abstand ist in docs/checks.md, „Gerätetest“, gemessen. Nicht gezielt geprüft: ob die Stimme aus dem externen Lautsprecher Stopp-Wort oder Wake Word auslöst (das Gerät kennt dieses Signal nicht und kann es nicht herausrechnen). Die Fassung aus Karte 41 ist am Gerät noch nicht mit Sprache geprüft.

Nachweis: Dialogprobe am Rechner mit dem echten `voice_assistant.cpp` und der echten dialog.yaml, ohne Fehler (zuletzt 2026-12-25 mit „Einfach weiterreden“ und ESPHome 2026.12.2, 116 Prüfungen). Nachgebildet sind Mikrofon, Tonpuffer, Stopp-Wort-Modell und die übernommenen Automationen der Basis. Im Ordner `firmware/probe/` (besser in einer Kopie von `firmware/` außerhalb des Projekts):

```sh
uvx --python 3.13 --from esphome==2026.12.2 python prepare.py
uvx --python 3.13 --from esphome==2026.12.2 esphome compile dialog.yaml
.esphome/build/vpdialog/.pioenvs/vpdialog/program > probe.log 2>&1 &
uvx --python 3.13 --from esphome==2026.12.2 python check_dialog.py
kill $!
```

## Ins Wort fallen (2026-12-25)
„Okay Nabu, und morgen?“ während einer Antwort beendet sie, und die Frage gilt sofort. Das gilt für Antworten und Ansagen, auf dem Player und auf dem Voice PE. Schalter **Ask while speaking**, ab Werk an.
- **Ablauf:** Die Basis beendet beim Wake Word nur die Antwort. `Interruption::heard` läuft unmittelbar davor und merkt sich Wort und Erkennung, denn `voice_assistant.stop` löscht beides. `on_cancel` erkennt das Wake Word als Ursache und startet `vp_listen_again`. Taste und Stopp-Wort beenden weiterhin nur die Antwort.
- **Gespräch:** Die Gesprächs-ID bleibt, der Assistent weiß also, worauf sich „und morgen?“ bezieht.
- **Das Ende der Antwort darf nicht als Frage gelten:** Der Voice PE hört den Player, und Sonos ist noch etwa 0,5 s zu hören, nachdem er den Stopp gemeldet hat. Im ersten Test hielt HA diesen Rest für die Frage, sobald jemand nach dem Wake Word eine Pause machte. `Interruption` misst deshalb in Schritten von 100 ms den Pegel des Mikrofonkanals ohne automatische Verstärkung:
  - **Spricht weiter:** Nach dem Wake Word bleibt es etwa so laut wie das Wake Word (höchstens 12 dB darunter) und lauter als die Antwort davor. Das Gerät schickt alles ab dem Wake Word, von der Frage geht nichts verloren. Der Rest der Antwort ist ebenfalls in der Aufnahme, davor kann also ein falsches Wort stehen, zum Beispiel „Was? Und wie spät ist es?“.
  - **Pause:** Das Gerät wartet, bis VoicePort das Ende der Wiedergabe meldet, dann noch 0,5 s, zusammen höchstens 1,5 s, und hört ab da zu. HA prüft das Wake Word in diesem Fall nicht nach, weil dessen Ton nicht mitgeschickt wird.
- **Fordert HA den Ton rund um das Wake Word nicht an:** Das Gerät wartet auf das Ende der Wiedergabe, spielt den Aktivierungston und hört dann zu.
- **Grenzen:** Ist der Player am Voice PE etwa so laut wie du, kann das Gerät beide nicht unterscheiden. Hält es eine leise Frage für eine Pause, fehlen die ersten Wörter. Lehnt HA das Wake Word ab, ist die Antwort schon beendet und die Frage verloren.
- **Agent schreibt noch:** Das Gerät wartet auf das Ende des alten Laufs in HA, höchstens 2,5 s. Sonst würde dessen `RUN_END` die neue Frage beenden.
- **Grenze der Dialogprobe:** Sie hat weder Tonpuffer noch Pegel und prüft deshalb nur den Weg ohne den Ton. Der Rest ist am Gerät geprüft: docs/checks.md, „Ins Wort fallen“.

## Einfach weiterreden (2026-12-25)
Nach einer Antwort braucht „Und morgen?“ kein Wake Word. Schalter **Keep listening**, ab Werk an. `vp_release_satellite` startet `vp_continue`, `Continuation` in dialog.h entscheidet.
- **Nur nach einer Antwort, die zu hören war:** nicht nach Stopp, Fehler oder Ansage, nicht bei stummgeschaltetem Mikrofon oder klingelndem Timer. Fragt der Agent selbst zurück, hört ESPHome wie bisher zu.
- **Das Gerät wartet selbst, HA startet erst, wenn jemand spricht.** So senkt HA nicht nach jeder Antwort die Musik, die Spracherkennung läuft nicht auf Stille, und es wird nichts gesendet. Der Satellit ist in HA so lange bereit, nur die LED zeigt es.
- **Wer zählt:** `Interruption` misst den Pegel in Schritten von 100 ms. Jemand spricht, wenn es etwa so laut ist wie das Wake Word (höchstens 12 dB darunter) und mindestens 3 dB lauter als der Raum vor dem Wake Word. Entschieden wird 1,2 s nach dem ersten lauten Schritt, drei Schritte müssen laut sein. Ein kurzes Geräusch reicht also nicht, und ein Wake Word ist vorher erkannt und startet seinen eigenen Lauf.
- **Nichts geht verloren:** Der Lauf beginnt mit dem Tonpuffer ab 0,3 s vor dem ersten lauten Schritt, bis zu 2,4 s. Er nutzt den Weg des Wake-Word-Tons, aber ohne ID eines Wake Words, HA sucht also keines. ESPHome würde auf ein Urteil warten und nach 5 s abbrechen, `Continuation::started` löscht das.
- **Das Ende der Antwort darf nicht als Frage gelten:** VoicePort meldet `finished` etwa 1,4 s, nachdem Sonos still ist. Eine Frage in dieser Lücke zählt auch, aber nur nach 0,3 s Pause und 6 dB lauter als die Antwort. Das gilt bis 0,5 s nach der Meldung.
- **Leiser Ton** ([sounds/make.py](../../../firmware/sounds/make.py)), sobald es ruhig ist, spätestens 0,5 s nach der Meldung. Er zählt nicht als laut. Aus, wenn „Wake sound“ aus ist.
- **Keine Endlosschleife:** Höchstens fünf Fragen hintereinander ohne Wake Word (`MAX_ROUNDS`). Stille oder das Wake Word beginnen neu zu zählen.
- **Fordert HA den Ton rund um das Wake Word nicht an:** Dann gibt es keinen Puffer. Das Gerät startet den Lauf gleich nach dem Ton und beendet ihn, wenn HA 5 s lang keine Sprache hört.
- **Grenzen:** Ein Fernseher, der am Voice PE so laut ist wie du, gilt als Frage. Sprichst du viel leiser als beim Wake Word, reagiert das Gerät nicht. Begann die Antwort mit der Taste, fehlt das Wake Word zum Vergleich, dann zählt alles ab 10 dB über der Stille.
- **Grenze der Dialogprobe:** wie oben, sie prüft nur den Weg ohne den Ton. Am Gerät: docs/checks.md, „Einfach weiterreden“.

## Früher Start (Karte 40, 2026-12-19)
HA schickt `INTENT_PROGRESS` nur, wenn die Antwort länger als 60 Zeichen wird und die TTS streamen kann. Dann liefert die URL aus `RUN_START` schon Ton, während der Agent noch schreibt. `on_intent_progress` übergibt sie sofort, `on_tts_end` übergibt dann nicht noch einmal.
- **Kurze Antworten** laufen wie bisher über `on_tts_end`.
- **Ende vor `on_tts_end`** (zum Beispiel abgelehnt): `vp_early_end` merkt sich die Meldung, `on_tts_end` gibt den Dialog damit frei.
- **Stopp, während der Agent schreibt:** wie bei jeder Antwort sofort. ESPHome bricht dabei auch den Lauf in HA ab. Kommt `TTS_END` trotzdem noch, beendet `on_tts_end` den Dialog gleich wieder und HA erhält eine zweite, folgenlose Fertigmeldung.
- **Fehler des Agenten:** `vp_watch_early` stoppt die Antwort.

## Ansagen (Karte 41, 2026-12-20)
Der zugeordnete stumme Player genügt, damit ESPHome `ANNOUNCE` und `START_CONVERSATION` meldet. `on_announce` gibt ihm dann nacheinander Hinweiston und Ansage, `on_speech` schickt die Ansage über `voiceport_tts` wie eine Antwort. HA wartet, bis `finished` kommt. Bei `start_conversation` und `ask_question` hört das Gerät danach zu.
- **Hinweiston:** spielt der Voice PE selbst (`vp_chime`), nur die Sprache kommt von der Box. Zwei Aufträge nacheinander würden an der Box eine Pause erzeugen. Bei einem sehr schnellen Player können sich beide überlagern.
- **Eigene Medien (`media_id`)** leitet HA über den Umwandler von ESPHome (`/api/esphome/ffmpeg_proxy/`).
- **Ansage während einer Antwort** löst sie ab, wie im Original.
- **Aktivierungswörter** liest HA wieder selbst. `wake_words.py` bleibt für Geräte, deren Firmware `ANNOUNCE` nicht meldet.
- **Grenze:** Hört das Gerät nach `ask_question` nicht zu (Stopp, Fehler, stumm), wartet HA ohne Zeitgrenze auf die Antwort. Nach einem Stopp ist das auch im Original so.
- **Am Gerät (2026-12-20):** HA zeigte die neuen Merkmale nach dem Flashen ohne Neuladen. Eine Textansage lief mit Sonos durch, der Satellit wechselte auf „antwortet“ und nach `finished` auf „bereit“. Sonos nahm sie erst nach 7,3 s an, insgesamt dauerte sie 19,6 s. Der HA-Server war dabei zu 99 % ausgelastet, das ist die vermutete Ursache. Bei freiem Server wiederholen.
- **Gespräch am Gerät (2026-12-20, 13:51 und 13:52):** Beide Male spielte Sonos die Frage sofort, 0,2 bis 0,5 s nach `finished` hörte das Gerät ohne Wake Word zu. Beim ersten Mal erkannte HA 8 s lang keine Sprache und brach mit `stt-stream-failed` ab. Daniel hatte schon etwas gesagt, vermutlich vor dem Zuhören, nicht nachgewiesen. Beim zweiten Mal kam die Antwort an, wurde verarbeitet und die Rückmeldung lief bis `finished`.
- **Antworten sind Befehle:** HA gibt die Antwort bei `start_conversation` an den Assistenten. „Grün“ auf die Testfrage schaltete vier Lampen grün ein. Für Tests eine Frage wählen, deren Antwort nichts schaltet.
- **Weitere Läufe am Gerät (2026-12-20):** Ansage ohne Hinweiston 11,0 s (13:55). Ansage bei laufender Musik 8,2 s (13:57), Sonos meldete durchgehend `playing` mit gleichem Pegel. Danach eine normale Frage mit Rückfrage bei Musik: 0,1 s nach der Rückfrage hörte das Gerät ohne Wake Word zu, gleiche Gesprächs-ID, die Antwort kam an. Die Musik wurde nur beim Zuhören leiser (5 % auf 1 %) und danach wieder lauter.

## Ohne Pause sprechen (Karte 40, 2026-12-20)
Die Basis 26.12.0 hält mit `wake_word_audio` die letzten 1,5 s Ton vor und schickt sie beim Start mit. HA prüft das Aktivierungswort noch einmal und schneidet es ab, der Rest geht an die Spracherkennung. Aktivierungston und 300 ms Wartezeit entfallen dann.
- **Nur wenn HA den Ton anfordert** (`is_wake_word_audio_active()`): „Next-generation voice“ in HA Labs muss an sein und die App „Voice Support“ alle gewählten Aktivierungswörter prüfen können. Sonst verhält sich das Gerät wie früher, mit Ton und Wartezeit.
- **`wake_words.py` ist nur mit Firmware nötig, die `ANNOUNCE` nicht meldet:** Ohne `ANNOUNCE` fragt HA die Aktivierungswörter nicht selbst ab und weiß dann nicht, dass es den Ton anfordern soll. VoicePort stößt die Abfrage an (`_update_satellite_config`).
- **Wartezeit 5 s statt 2 s:** Gerät (Basis) und HA warten beide 2 s auf die Prüfung durch „Voice Support“. Das Gerät bricht dabei zuerst ab (`wake-word-verification-timeout`), und die Frage geht verloren. HA dagegen macht nach seiner Frist ohne Ergebnis weiter. Deshalb setzt core.yaml `wake_word_audio: timeout: 5s`, mehr als HAs höchstens 4 s (Verbindung 1 s, Start 1 s, Prüfung 2 s).
- **Schnelle Antworten:** Kommt `TTS_END`, während das Mikrofon noch schließt, steht der nächste Zustand seit 2026.12 erst in `desired_state_`. `is_held` berücksichtigt das.
- **Grenze der Dialogprobe:** Sie bildet `micro_wake_word` und den Tonpuffer nicht nach. Das Sprechen ohne Pause ist nur am Gerät prüfbar.

## Nachweis
Im vorbereiteten Ordner `build/upstream` (README.md, Abschnitt „Original bauen“, bis einschließlich `perl`) wurde in einer Kopie der Konfiguration die Player-Zeile durch Folgendes ersetzt:

```yaml
  on_tts_end:
    - logger.log:
        format: "VOICEPORT_URL %s"
        args: ["x.c_str()"]
```

`esphome compile --only-generate` mit ESPHome 2026.6.0 lief erfolgreich. In der erzeugten `main.cpp` hängt die Aktion an `va->get_tts_end_trigger()`, und `va->set_media_player(...)` fehlt. Gegenprobe mit der Originalkonfiguration: Der Aufruf ist dort vorhanden. Es wurde kein Firmware-Abbild gebaut und nichts geflasht. Die Logzeile nur zum Testen verwenden, denn die URL enthält ein Zugriffstoken.

## Aktivierungswörter (Karte 39, 2026-12-19)
Das Gerät meldet `ANNOUNCE`, HA liest die Wörter also selbst. Das Folgende gilt nur für Firmware ohne diese Meldung.

Die ESPHome-Integration legt „Aktivierungswort“ und „Aktivierungswort 2“ immer an, füllt sie aber nur bei `ANNOUNCE` (`async_added_to_hass` in `esphome/assist_satellite.py`, HA 2026.12.2). Die Firmware beantwortet die Abfrage auch ohne `ANNOUNCE` und speichert die aktiven Wörter selbst (`WakeWordModel::enable`).
- **Lösung:** `custom_components/voiceport/wake_words.py` stößt die Abfrage nach jeder Verbindung an (`_update_satellite_config`). Alles Weitere macht ESPHome wie im Original: Auswahl, „keins“, zweites Wort startet „Assistent 2“. Die Firmware bleibt unverändert.
- **Verworfen:** eigene Auswahlfelder in der Firmware. HA ordnet das gesprochene Wort nur über die eigenen Felder einem Assistenten zu, das zweite Wort hätte immer „Assistent 1“ gestartet. `ANNOUNCE` zu melden würde Ansagen erlauben, die das Gerät nicht ausführt.
- **Bei HA-Updates prüfen:** Die Methode ist nicht öffentlich. `tests/test_wake_words.py` prüft sie in der gepinnten HA-Version. Fehlt sie, warnt VoicePort im Protokoll und die Wörter bleiben, wie sie sind.
- **Am Gerät:** Beide Wörter reagieren. Nicht geprüft sind „keins“ im zweiten Feld und ob das zweite Wort „Assistent 2“ startet.
