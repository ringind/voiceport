# VoicePort
„weitermachen“ (auch mit abschließendem Apostroph) startet genau eine Arbeitseinheit. Ziel ist externe Assist-Ausgabe ohne interne Sprache mit wählbarem Player, eigener HA-Sprachlautstärke und Wiederaufnahme bei alter Lautstärke. Bestehende Sitzungen schützen.

1. Im Projektstamm python next.py ausführen oder STATUS.md und nur die dort genannte Karte unter steps/ lesen. Bei ENDE stoppen. Vorhandene Änderungen prüfen und bewahren.
2. Nur relevante Symbole, kurze Ausschnitte und gezielte Tests laden. Keine komplette Roadmap, Chat-Historie, Buildlogs oder Upstream-Bäume einlesen. Richtwert je Runde 3000 Eingabetokens für Projektkontext, 1 Änderung plus Test. Bei größerem Umfang kleinsten prüfbaren Teil erledigen, Rest unter gleicher ID festhalten.
3. Änderungen direkt umsetzen. Keine echten Zugangsdaten, Audiodaten oder signierten URLs speichern. Geräte nur mit Freigabe flashen. HA-Regeln bei Integration gemäß docs/HA.md beachten.
4. STATUS.md vor Ende überschreiben, maximal 8 Zeilen. Erste Zeile nur zweistellige nächste ID laut Karte, bei Blockade oder Teilabschluss aktuelle ID behalten. Darunter Ergebnis, relevante Pfade/Symbole, Testbefehl und Ergebnis, offene Punkte und präziser Wiedereinstieg. Dauerhafte Entscheidungen beim zugehörigen Modul festhalten. Nur bei bestandener Abnahme vorrücken. Nach Abbruch vorhandene Arbeit überprüfen, nichts doppelt anlegen.
5. python next.py zur Kontrolle ausführen. In höchstens 4 Zeilen auf Deutsch Ergebnis, Test, nächste ID oder Blocker melden. Stoppen.
