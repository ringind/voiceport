# VoicePort · Verbesserungskonzept

Stand 2026-12-20, Basis: Release 0.7.0 (Integration), Firmware auf Voice-PE-Basis 26.12.0 (Vorabversion), HA 2026.12.2.
Nur gelesen und konzipiert. Grundlage sind STATUS.md, docs/checks.md (vor allem „Performance“, „Gerätetest“, „Musik beim Zuhören“, „Release 0.7.0“), docs/protocol.md, firmware/audio.md und README.md. Nichts davon ist umgesetzt oder freigegeben.

**Bewertung:** Nutzen, Aufwand und Risiko jeweils hoch, mittel oder niedrig. Aufwand grob in Karten (eine Karte ist ein Durchlauf mit Test). „Wo“ nennt, ob Integration (I), Firmware (F), HA-Konfiguration (HA) oder Repository (R) betroffen sind. Firmware-Punkte brauchen Flashen mit Daniels Ja, Integrations-Punkte ein Update in HA mit Neustart durch Daniel.

## Zuerst abschließen (kein neuer Punkt, aber Voraussetzung)
- **Karte 40 abnehmen:** 0.7.0 in HA installieren, `audio_since` und `async_release` am Gerät prüfen (Rückfrage bei Musik, `finished` nicht mehr zu früh), langsame Prüfung des Aktivierungsworts mit 5 s Wartezeit beobachten.
- **Karte 37 (Freigabe):** Prüfliste gegen aktuelle Vorgaben, ist durch die Releases weitgehend erledigt.

Alle folgenden Punkte setzen darauf auf und sollten als neue Karten (41 ff.) einzeln laufen.

## 1. Performance
Messbasis: Der Agent ist mit Abstand der größte Anteil (Text erkannt bis erstes Textstück 1,4 bis 3,8 s). Danach kommt der Start an der Sonos (`play_media` bis Ton 0,5 bis 1,9 s). VoicePort selbst liegt unter 0,1 s.

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| P1 | **Agent beschleunigen:** schnelleres Modell für „EnhancedGPT schnell“, kürzerer Systemprompt, weniger Werkzeugrunden (Uhrzeit brauchte zwei Runden), mehr lokale Sätze/Intents für häufige Fragen (Lichter, Zustände) | HA | hoch, 1 bis 3 s je Frage | niedrig, 1 Karte | niedrig, rein Konfiguration, jederzeit zurück |
| P2 | **Start an der Sonos verkürzen:** TTS-Format und -Rate prüfen (MP3 statt WAV, 22/24 kHz), interne URL statt externer für den Abruf, Messung je Variante | HA, ggf. I | mittel, bis etwa 1 s, vor allem bei „Lichter“ (1,3 bis 1,9 s) | niedrig bis mittel, 1 Karte | niedrig |
| P3 | **Ende der Sprache messen:** Zeit vom letzten Wort bis Soniox-Ende ist nie gemessen. Erst messen, dann entscheiden, ob es sich lohnt | – | unbekannt, Messung | niedrig | keins |
| P4 | **Kurze Antworten früher übergeben:** URL schon bei `RUN_START` an die Box, damit sie die Verbindung aufbaut, während der Agent schreibt. Vorher prüfen, ob HAs TTS-Stream bei kurzen Antworten (unter 60 Zeichen) wartet oder abbricht | F, I | niedrig bis mittel, 0,2 bis 0,5 s | mittel, 1 bis 2 Karten | mittel, Sonos-Zeitgrenzen und Fehlerfälle (Abbruch vor Text) |
| P5 | **Messung automatisieren:** Skript `tools/messung.py`, das `pipeline_debug` und protokollierte Aktionen ausliest und die Tabelle aus „Performance“ erzeugt | R | mittel, jede spätere Änderung wird belegbar | niedrig bis mittel, 1 Karte | keins |

Empfehlung: P1 sofort (größter Gewinn ohne Code), P5 und P3 als Grundlage, dann P2. P4 nur, wenn die Messung danach noch Luft zeigt.

## 2. Zuverlässigkeit

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| Z1 | **Notfall-Ausgabe am Voice PE:** Kommt nach dem Hinweg innerhalb kurzer Zeit (z. B. 2 s) kein `accepted`, spielt der Voice PE die Antwort selbst (optional, in HA schaltbar). Heute bleibt bei Ausfall von HA-Integration oder Player nur die rote LED | F, I | hoch, Antwort kommt immer an | mittel bis hoch, 2 Karten | mittel, interne Sprache war bewusst abgeschaltet, Doppelwiedergabe vermeiden |
| Z2 | **Gesenkte Musik nach HA-Absturz zurückstellen:** alten Pegel beim Senken speichern (`Store`), beim Start prüfen und zurückstellen. Heute bleibt die Musik dann leise (bekannte Grenze) | I | mittel | niedrig, 1 Karte | niedrig |
| Z3 | **Echtes Ende der Ansage von Sonos:** `finished` schwankt um bis zu 0,9 s. Prüfen, ob die Sonos-Integration das Ende der Durchsage meldet, sonst bei `audio_since` bleiben | I | mittel, Rückfrage öffnet nicht mehr zu früh | mittel, 1 Karte (erst Analyse) | mittel, nur Sonos |
| Z4 | **Weg von der Vorabversion:** sobald Voice-PE-Basis 26.12.x als stabil erscheint, umstellen und Gerätetest wiederholen. Bekanntes Risiko: abgelehnte „Okay Nabu“ (core, Issue 197655) | F | mittel | niedrig bis mittel, 1 Karte | mittel, Flashen |
| Z5 | **Rückweg zur Original-Firmware einmal durchspielen** (inkl. `nvs`-Verlust und WLAN neu einrichten) und README danach korrigieren | F, R | mittel, Sicherheit für Nutzer | niedrig, 1 Karte | mittel, Gerät danach neu einrichten und wieder flashen |
| Z6 | **Doppeltes Aktivierungswort mit Echo Show:** Voice PE und Echo Show auf unterschiedliche Wörter setzen oder Echo Show per Raum trennen. README-Hinweis zu `duplicate_wake_up_detected` | HA, R | mittel, keine „verlorenen“ Fragen | niedrig | keins |
| Z7 | **Ungeprüfte Fälle am Gerät abarbeiten:** „keins“ im zweiten Feld, „Assistent 2“ über das zweite Wort, Ausfall von HA bzw. Player, langsame Prüfung (5 s) | – | mittel | niedrig, 1 Karte mit Daniel | niedrig |

## 3. Bedienung und Funktionen

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| B1 | **Ansagen und Gespräche aus HA wieder ermöglichen** (`assist_satellite.announce`, `start_conversation`): Die Firmware meldet die Merkmale wieder, leitet die Medien-URL aber über denselben Weg (`voiceport_tts`) an den Player; bei `start_conversation` hört sie danach zu. Heute entfallen beide, Automationen mit dem Voice PE als Ziel brechen | F, I | hoch, schließt die größte Funktionslücke gegenüber dem Original | hoch, 2 bis 3 Karten | mittel, greift in `dialog.h` ein, Wake-Word-Abfrage hängt an denselben Merkmalen (vereinfacht evtl. `wake_words.py`) |
| B2 | **Music Assistant als Player unterstützen:** heute „keine Antwort“, wenn dort Musik läuft. Weg über die Durchsage von Music Assistant (`music_assistant.play_announcement`), die selbst absenkt und fortsetzt, analog zur Sonos-Strategie | I | hoch für viele Nutzer, auch Daniel nutzt MA | mittel, 1 bis 2 Karten | mittel, MA-Versionen ändern sich schnell |
| B3 | **Statusanzeige in HA:** Sensor „Letzte Antwort“ (Zeit bis Ton, Ergebnis, Fehlergrund) am VoicePort-Gerät, zusätzlich zu den Diagnosedaten | I | mittel, Fehler sieht man ohne Protokoll, hilft P5 | mittel, 1 Karte | niedrig, `common-modules` neu prüfen (zweite Entität) |
| B4 | **Ersatzplayer:** zweiten Player wählbar machen, falls der erste nicht verfügbar ist oder die Strategie „keine Antwort“ ergibt | I | mittel | mittel, 1 bis 2 Karten | niedrig bis mittel, Optionsfluss und Tests wachsen |
| B5 | **Nachtlautstärke als Beispiel:** Automation in der README, die die Sprachlautstärke abends senkt (Entität existiert bereits) | R | niedrig bis mittel | niedrig | keins |

## 4. Doku und Marketplace

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| D1 | (umgesetzt 2026-12-20, noch nicht veröffentlicht) **Fertige Firmware zum Flashen im Browser:** gebaute Binärdatei je Release und ESPHome-Web-Installer (Improv für WLAN), Quellen wie bisher (GPLv3-Pflichten). Heute muss jeder selbst bauen | R, F | hoch für andere Nutzer, größte Einstiegshürde | mittel, 1 bis 2 Karten | mittel, WLAN-Daten dürfen nicht ins Abbild, Lizenztext |
| D2 | (umgesetzt 2026-12-20, noch nicht veröffentlicht) **README auf Englisch** (Deutsch bleibt), Kurzfassung oben, Grenzen als Tabelle | R | mittel, Marketplace-Publikum ist international | mittel, 1 Karte | niedrig, `tests/test_readme.py` anpassen |
| D3 | **Aufnahme in den HACS-Standardkatalog** prüfen und beantragen (Brands, Beschreibung, Topics, Releases). Externer Schritt, nur mit Daniel | R | mittel, Auffindbarkeit | mittel | niedrig, Prüfung durch Dritte |
| D4 | **Update-Pfad im Marketplace prüfen:** von 0.6.0 auf 0.7.0 über die Oberfläche (bisher nur über die Schnittstelle), Klickweg in README | R | mittel | niedrig, läuft ohnehin bei der Abnahme von Karte 40 mit | keins |
| D5 | **CHANGELOG.md** mit Firmware-Pflicht je Version („neu flashen nötig/empfohlen/nicht nötig“) | R | niedrig bis mittel | niedrig | keins |

## 5. Tests und CI

| Nr. | Maßnahme | Wo | Nutzen | Aufwand | Risiko |
|---|---|---|---|---|---|
| T1 | **Nächtlicher Lauf gegen HA-Beta/Dev:** `wake_words.py` nutzt eine interne HA-Funktion, ein Bruch fiele heute erst nach einem HA-Update bei Nutzern auf | R | hoch, Frühwarnung | niedrig bis mittel, 1 Karte | niedrig, Lauf darf rot werden ohne Release zu blockieren |
| T2 | (umgesetzt 2026-12-20, noch nicht veröffentlicht) **Firmware in der CI kompilieren**, nicht nur „Configuration is valid“. Voraussetzung für D1 | R | mittel bis hoch | mittel, 1 Karte, Laufzeit ca. 10 min | niedrig |
| T3 | **Dialogprobe in die CI** (läuft heute nur am Rechner) | R | mittel | mittel | niedrig |
| T4 | **Echter Test mit einem zweiten Player-Typ** (z. B. Music Assistant oder ein DLNA-Gerät), bisher nur Sonos | – | mittel | niedrig, mit Daniel | niedrig |

## Empfohlene Reihenfolge

1. **Karte 40 abnehmen, Karte 37 schließen** (laufend).
2. **P1 Agent beschleunigen** und **Z6 Echo-Show-Konflikt**: reine HA-Einstellung, größter spürbarer Gewinn, sofort umkehrbar.
3. **T1 Lauf gegen HA-Beta** und **Z2 Pegel nach Absturz**: kleine Karten, schützen vor den zwei bekannten stillen Fehlern.
4. **P5 Messskript, P3, P2**: Performance belegbar machen, dann den Start an der Box angehen.
5. **B1 Ansagen aus HA**: größte Funktionslücke, Firmware-Karte, nicht parallel zu anderer Firmware-Arbeit.
6. **B2 Music Assistant**, danach **Z1 Notfall-Ausgabe** (Firmware).
7. **T2 Firmware in CI, dann D1 Browser-Flash**, D2 bis D5 als Paket vor einer Aufnahme in den Standardkatalog (D3).
8. Z3, Z4, Z5, Z7, B3 bis B5, P4, T3, T4 nach Bedarf.

Regeln für alle Punkte wie bisher: eine Karte je Durchlauf, nie zwei Threads parallel an der Firmware, Flashen und Push nur mit Daniels Ja, HA-Neustarts nur durch Daniel.
