# Prüfliste HA-Integration
Grundlage: [HA.md](HA.md). Status: `offen` bis ein Nachweis (Pfad, Test oder CI-Lauf) eingetragen ist. Vor einem Release Quellen neu abgleichen.

## Quellen (Karte 01, abgerufen 2026-12-19)
Referenz ist HA Core 2026.12.2 (stabil laut PyPI, Python >=3.14.2). Das ist der Prüfstand, noch nicht die festgelegte Mindestversion.

| Kürzel | Quelle | Stand |
| --- | --- | --- |
| M | [Integration manifest](https://contributors.home-assistant.io/core/integrations/manifest/) | Commit caffaaadf4, 2026-10-06 |
| S | [File structure](https://contributors.home-assistant.io/core/integrations/file-structure/) | Commit 739dfebc99, 2026-06-15 |
| I | [Creating your first integration](https://contributors.home-assistant.io/core/integrations/create/) | Commit 64b4ca7d5a, 2026-06-16 |
| B | [Brand images](https://developers.home-assistant.io/docs/core/integration/brand_images/) | abgerufen 2026-12-19 |
| H | [hassfest manifest.py](https://github.com/home-assistant/core/blob/2026.12.2/script/hassfest/manifest.py) | Tag 2026.12.2 |
| L | [loader.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/loader.py) | Tag 2026.12.2 |

Karte 08, 2026-12-19: M, S, I und H erneut geprüft, Commits unverändert. Die Doku liegt jetzt unter contributors.home-assistant.io, alte Links leiten dorthin um.

## Manifest: Pflicht
Datei `custom_components/voiceport/manifest.json`.

| Feld | Regel | Geplanter Wert | Quelle | Status |
| --- | --- | --- | --- | --- |
| `domain` | Gleich Ordnername, eindeutig, später nicht änderbar | `voiceport` (in Core 2026.12.2 nicht vorhanden) | M, H | `tests/test_manifest.py` |
| `name` | Text, Produktname ohne Zusatz „Local“ | `VoicePort` | M, H | `tests/test_manifest.py` |
| `version` | Bei Custom Integrationen Pflicht, gültig für AwesomeVersion (z. B. SemVer). Ohne gültige Version lädt HA die Integration nicht | SemVer, Schema siehe „Pakete“ | M, H, L | `tests/test_manifest.py` |
| `documentation` | https-URL, nicht unter www.home-assistant.io/integrations | `https://github.com/ringind/voiceport` | H | gesetzt, Repo öffentlich |
| `codeowners` | Liste, laut hassfest vorhanden. Eigener GitHub-Name empfohlen | `["@ringind"]` | M, H | `tests/test_manifest.py` |
| `iot_class` | Einer der sechs Werte aus M, fehlt er, meldet hassfest einen Fehler | `local_push`, siehe unten | M, H | `tests/test_manifest.py` |

Entscheidungen (Karte 08):
- `iot_class: local_push`: Das Gerät meldet Antworten als Ereignis über die lokale ESPHome-Verbindung ([protocol.md](protocol.md)), VoicePort fragt nichts ab. `calculated` passt nicht, weil VoicePort keinen Wert berechnet, sondern mit dem Gerät kommuniziert. Nach Karte 18 erneut prüfen.
- `integration_type: service`: Ein Eintrag gehört zu genau einem Voice PE, also kein `hub`. Das Gerät selbst stellt ESPHome bereit, VoicePort ergänzt den Ausgabedienst, also nicht `device`.

Zusätzlich verlangt hassfest die Schlüsselreihenfolge `domain`, `name`, danach alphabetisch. Unbekannte Schlüssel sind ungültig.

## Manifest: bedingt Pflicht
| Feld | Wann | Quelle | Status |
| --- | --- | --- | --- |
| `config_flow: true` | Sobald es UI-Einrichtung gibt (Projektziel). Dann muss `config_flow.py` existieren | M | gesetzt, `tests/test_manifest.py` verlangt Feld und Datei gemeinsam |
| `dependencies` | Für HA-Integrationen, die vor VoicePort geladen sein müssen. Garantiert nicht, dass deren Config Entries fertig sind | M | bewusst nicht gesetzt, siehe „Eingang“ (Karte 13) |
| `requirements` | Nur für eigene Python-Pakete, die nicht schon in Core `requirements.txt` stehen | M | entfällt, `tests/test_manifest.py` |

## Manifest: Empfehlung
| Feld | Hinweis | Quelle |
| --- | --- | --- |
| `integration_type` | Ohne Angabe gilt `hub`. Für Custom ausdrücklich setzen empfohlen | M |
| `issue_tracker` | Laut HA für Custom optional, für HACS Pflicht (siehe unten) | M, H |
| `after_dependencies` | Für optionale Integrationen | M |
| `single_config_entry` | Nur falls genau ein Eintrag vorgesehen ist | M |
| `loggers` | Nur mit eigenen `requirements` sinnvoll | M |
| `categories`, `connectivity` | Für Custom optional. In H geprüft, in M nicht beschrieben | H |

`quality_scale` nicht setzen: Es wird keine offizielle Einstufung behauptet (HA.md). Der Loader behandelt Custom Integrationen ohnehin als `custom`.

## Struktur
| Prüfung | Art | Quelle | Status |
| --- | --- | --- | --- |
| Alles unter `custom_components/voiceport/`, Ordnername gleich Domain | Pflicht | S, H | bisher erfüllt, `tests/test_manifest.py` |
| `manifest.json` und `__init__.py` vorhanden | Pflicht | S | `tests/test_manifest.py` |
| `DOMAIN` definiert, Setup meldet Erfolg als Boolean | Pflicht | I | `const.py`, `async_setup_entry` in `__init__.py`. Laden eines Eintrags: `tests/test_config_flow.py` |
| `config_flow.py` | Pflicht bei `config_flow: true` | M | `tests/test_config_flow.py` |
| `services.yaml` | Pflicht nur bei eigenen Aktionen | S | offen |
| Plattformdateien wie `select.py` oder `number.py` | Nur bei eigenen Entitäten | S | `number.py`, `tests/test_number.py` |
| `coordinator.py` | Empfehlung, nur bei eigener Coordinator-Klasse | S | offen |
| `brand/` in der Integration | Für HA optional, ab 2026.3 unterstützt. Für HACS siehe unten | S, B | `icon.png` und `icon@2x.png`, `tests/test_hacs.py` |

## HACS: Quellen (Karte 02, abgerufen 2026-12-19)
Ziel ist ein benutzerdefiniertes HACS-Repository vom Typ `integration`, das auch `firmware/` enthält. Die Aufnahme in den HACS-Standardkatalog ist ein eigener, späterer Schritt.

| Kürzel | Quelle | Stand |
| --- | --- | --- |
| G | [Publish: General](https://www.hacs.xyz/docs/publish/start/) | Commit 9b85de35ac, 2026-10-17 |
| P | [Publish: Integrations](https://www.hacs.xyz/docs/publish/integration/) | Commit 0cde9495ac, 2026-02-28 |
| D | [Include default repositories](https://www.hacs.xyz/docs/publish/include/) | Commit b712a540c2, 2026-10-17 |
| A | [HACS Action, Doku](https://www.hacs.xyz/docs/publish/action/) und [action.yml](https://github.com/hacs/action/blob/1ebf01c408/action.yml) | Doku b712a540c2, Action 1ebf01c408, 2026-06-08 |
| V | [HACS-Prüfcode](https://github.com/hacs/integration/tree/79c9f2a436/custom_components/hacs) (`validate/`, `utils/validate.py`, `repositories/`) | Commit 79c9f2a436, 2026-11-30 (neuer als Release 2.0.5) |
| F | [hassfest Action](https://github.com/home-assistant/actions/tree/26d56ed1a1/hassfest) | Commit 26d56ed1a1, 2024-08-28 |

## HACS: Pflicht im Repository
| Prüfung | Regel | Quelle | Status |
| --- | --- | --- | --- |
| Genau eine Integration | Nur `custom_components/voiceport/`. Bei mehreren verwaltet HACS nur die erste | P, V | `tests/test_hacs.py` |
| Laufzeitdateien | Alle in `custom_components/voiceport/`. HACS installiert nur diesen Ordner, `firmware/` daneben stört nicht | P, V | erfüllt, Sichtprüfung 2026-12-19 |
| `hacs.json` im Stamm | `name` ist Pflicht, unbekannte Schlüssel sind ungültig. `content_in_root` nicht setzen | G, V | `tests/test_hacs.py` |
| `manifest.json` | `domain`, `documentation`, `issue_tracker`, `codeowners`, `name`, `version`. `documentation` und `issue_tracker` müssen gültige URLs sein | P, V | `tests/test_manifest.py`. Die URLs sind gültig, das Repo ist seit 0.5.0 öffentlich |
| `README.md` im Stamm | Mit Anleitung zur Nutzung | G, V | erfüllt, `tests/test_readme.py` |
| Branding | Mindestens `custom_components/voiceport/brand/icon.png`. Der Prüfcode akzeptiert ersatzweise einen Eintrag in home-assistant/brands (dort kein `voiceport`) | P, V | `tests/test_hacs.py` |
| `categories` im Manifest | 1 bis 3 bekannte Werte ohne Doppelte, für den Marketplace. Bekannte Werte: `integration_category` in `homeassistant/strings.json` | V, H | gesetzt, `tests/test_manifest.py` |

## HACS: Empfehlung
| Punkt | Hinweis | Quelle |
| --- | --- | --- |
| `homeassistant` in `hacs.json` | Gesetzt auf 2026.12.2, siehe „CI: HACS“ | G |
| GitHub-Releases | Bevorzugt, für benutzerdefinierte Repos nicht Pflicht. Ein Tag allein reicht nicht | G, P |
| Gemeinsame Versionierung | HACS nimmt das neueste Nicht-Vorabrelease des ganzen Repos als Version. Ein reines Firmware-Release erschiene so als Integrationsupdate. Entscheidung: ein Release je Version, siehe „Pakete“ | V, eigene Ableitung |
| `zip_release` | Nicht gesetzt, siehe „Pakete“. Falls doch, ist `filename` Pflicht | G, V |
| CI | `hacs/action` mit `category: integration` und hassfest bei Push, PR und täglich. Kein `ignore` | A, F |
| CI-Versionen | Auch der Tag 22.5.0 der HACS Action lädt das Image `main`, hassfest lädt sein Image ohne Tag. Ein fester Action-Stand friert die Prüfungen also nicht ein | A, F |
| My-Link | Link zum Hinzufügen des Repos in die README | G |

## HACS: externe Schritte
Nicht durch Dateien im Projekt erfüllbar. Nachweis jeweils über GitHub, Ausführung nur durch Daniel oder mit Freigabe.

| Schritt | Nötig für | Quelle | Status |
| --- | --- | --- | --- |
| Repo auf GitHub öffentlich. Privat kann HACS es nicht nutzen und die HACS Action bricht sofort ab | Pflicht | G | erfüllt 2026-12-19 |
| Beschreibung und Topics gesetzt | Pflicht | G, V | erfüllt 2026-12-19 |
| Issues aktiviert, Repo nicht archiviert | Pflicht für bestandene HACS Action | D, V | erfüllt 2026-12-19 |
| Lizenz gewählt, von GitHub erkannt und OSI-anerkannt. Auswahl trifft der Eigentümer | Pflicht für bestandene HACS Action | D, V | erfüllt 2026-12-19: MIT, siehe „Releases“ |
| hassfest auf GitHub grün (`.github/workflows/hassfest.yml`) | Nachweis | F | [neueste Läufe](https://github.com/ringind/voiceport/actions/workflows/hassfest.yml) |
| Tests auf GitHub grün (`.github/workflows/tests.yml`) | Nachweis | eigene Vorgabe | [neueste Läufe](https://github.com/ringind/voiceport/actions/workflows/tests.yml) |
| HACS Action auf GitHub grün | Nachweis | A | [neueste Läufe](https://github.com/ringind/voiceport/actions/workflows/hacs.yml), alle Prüfungen ohne `ignore` |
| Installation über HACS in sauberem HA | Nachweis laut HA.md | eigene Vorgabe | in Daniels HA über den Marketplace installiert. In leerem HA offen |

Nur für den Standardkatalog zusätzlich (D): beide Actions ohne Fehler und ohne `ignore`, danach ein vollständiges GitHub-Release, Domain nicht in HA Core (auch nicht im nächsten Release), PR an `hacs/default` durch Eigentümer oder Hauptmitwirkende, alphabetisch einsortiert, von eigenem Branch und nicht von einem Organisationskonto. Die Prüfung dauert laut HACS Monate. Stand 2026-12-19 ist `voiceport` weder in HA Core (dev) noch in home-assistant/brands vergeben. Die Core-Aufnahme ist davon unabhängig.

## Bronze: Quellen und Geltung (Karte 03, abgerufen 2026-12-19)
Bronze ist internes Qualitätsziel, keine offizielle Einstufung. Es umfasst 20 Regeln.

| Kürzel | Quelle | Stand |
| --- | --- | --- |
| Q | [Regelübersicht](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/), Regeltext je ID unter `rules/<id>` ([Quelltext](https://github.com/home-assistant/developers.home-assistant/tree/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration-quality-scale)) | Commit 50b5188989, 2026-10-16 |
| K | [hassfest quality_scale.py](https://github.com/home-assistant/core/blob/2026.12.2/script/hassfest/quality_scale.py) | Tag 2026.12.2 |
| T | [Custom integration localization](https://developers.home-assistant.io/docs/internationalization/custom_integration/) | Commit wie Q |

- Laut K prüft hassfest die Quality Scale nur bei Core-Integrationen. Ein grüner hassfest-Lauf belegt Bronze hier also nicht, Nachweise kommen aus eigenen Tests und Sichtprüfung.
- Keine `quality_scale.yaml` anlegen, diese Tabelle ersetzt sie.
- Laut T gilt für Custom Integrationen `translations/en.json` statt `strings.json`, ohne Platzhalter wie `[%key:...%]`. Das betrifft auch `data_description`.

## Bronze: anwendbare Regeln
Testnamen sind Vorschläge für `tests/`. „Karte“ nennt, wo der Nachweis voraussichtlich entsteht.

| Regel | Prüfmethode und Testidee für VoicePort | Karte | Status |
| --- | --- | --- | --- |
| `brands` | Dateitest: `custom_components/voiceport/brand/icon.png` existiert und ist ein lesbares PNG. Für Custom ersetzt der lokale Ordner das Brands-Repo (B) | 31 | erfüllt: `tests/test_hacs.py` |
| `common-modules` | Sichtprüfung: Coordinator nur in `coordinator.py`, gemeinsame Basisentität nur in `entity.py`. Ohne Coordinator oder Basisklasse nichts anlegen | 12, 15 | erfüllt, Sichtprüfung 2026-12-19: kein Coordinator (VoicePort fragt nichts ab) und nur eine Entität in number.py, daher weder `coordinator.py` noch `entity.py`. Bei neuen Entitäten erneut prüfen |
| `config-flow` | Flow startet über die UI (`SOURCE_USER`). Test vergleicht Formularfelder mit `data` und `data_description` in `translations/en.json`. Satellit liegt in `entry.data`, Zielplayer in `entry.options` | 09, 11 | erfüllt: Einrichtung in `tests/test_config_flow.py`, Zielplayer in `tests/test_options.py` |
| `config-flow-test-coverage` | `pytest --cov=custom_components/voiceport --cov-fail-under=100`. Fälle: Erfolg mit geprüfter `unique_id`, Duplikat, jeder Fehler mit anschließend erfolgreichem Abschluss, Options-Flow. Reauth und Reconfigure nur, falls vorhanden | 09, 11 | erfüllt: 100 % am 2026-12-19 mit Options-Flow. Pfad statt Modulname angeben, sonst lädt Coverage HA doppelt und Tests scheitern |
| `docs-high-level-description` | Sichtprüfung README: Zweck, Grenzen und Link zum Voice PE | 33 | erfüllt: README, Sichtprüfung 2026-12-19 |
| `docs-installation-instructions` | README Schritt für Schritt in leerem HA nachvollziehen, einschließlich Voraussetzungen und Firmware | 33, 35 | Anleitung geschrieben (33), Durchlauf offen (35, Firmware 36) |
| `docs-removal-instructions` | README-Anleitung zum Entfernen von Eintrag, HACS-Paket und Firmware ausführen, danach keine Reste in der Registry | 33, 35 | Anleitung geschrieben (33), Durchlauf offen (35, Firmware 36) |
| `entity-unique-id` | Registry-Test: Jede Entität hat eine `unique_id`, sie bleibt nach Reload gleich und ist bei zwei Satelliten verschieden | 12 | erfüllt: `tests/test_number.py` |
| `has-entity-name` | Test: `has_entity_name` ist bei jeder Entität wahr, der Anzeigename kommt aus der Übersetzung | 12, 28 | erfüllt: `tests/test_number.py` und `tests/test_translations.py`. In 28 kam keine Entität dazu |
| `runtime-data` | Test: Nach Setup ist `entry.runtime_data` typisiert gesetzt, zwei Einträge teilen keinen Zustand. Suche nach `hass.data[DOMAIN]` zeigt keinen Eintragsstatus | 10 | `tests/test_init.py`, Typ `VoicePortConfigEntry` in `__init__.py` |
| `test-before-configure` | Flow prüft, ob der gewählte Satellit existiert und geeignet ist. Test: fehlender oder ungeeigneter Satellit ergibt Formularfehler und keinen Eintrag | 09 | `tests/test_config_flow.py` |
| `test-before-setup` | Test: vorübergehend fehlender Satellit ergibt `SETUP_RETRY` (`ConfigEntryNotReady`), dauerhaft ungültige Konfiguration `SETUP_ERROR` (`ConfigEntryError`). Alternative laut Q: Setup fortsetzen und Entitäten als nicht verfügbar melden | 10 | `tests/test_init.py`, `SETUP_ERROR` entfällt, siehe „Lebenszyklus“ |
| `unique-config-entry` | Test: Zweite Einrichtung desselben Voice PE bricht mit `already_configured` ab, ein anderer Voice PE ist möglich | 09 | `tests/test_config_flow.py` |

## Bronze: bedingte Regeln und Ausnahmen
Jede Ausnahme ist im Regeltext (Q) vorgesehen. Entfällt die Begründung, gilt die Prüfmethode.

| Regel | Derzeitige Begründung | Prüfmethode, falls sie greift | Status |
| --- | --- | --- | --- |
| `action-setup` | Noch keine eigene Aktion beschlossen, hängt vom Transport ab (Karte 06) | Test: Aktion ist nach `async_setup` ohne geladenen Eintrag registriert und meldet dann `ServiceValidationError` | bedingt |
| `docs-actions` | Wie `action-setup` | Abgleich: jede Aktion und jeder Parameter aus `services.yaml` steht in der README | bedingt |
| `entity-event-setup` | Gilt nur, wenn Entitäten selbst Ereignisse abonnieren. Die Sprachpegel-Entität braucht das nach jetzigem Plan nicht | Test: Abo erst in `async_added_to_hass`, nach Entfernen und Reload keine verbliebenen Listener (Karte 10) | bedingt |
| `appropriate-polling` | Geplant sind Zustandsereignisse statt Abfragen | Suche nach `update_interval`, `SCAN_INTERVAL` und `should_poll`. Bei Treffern Intervall begründen und testen | Ausnahme, nach Karte 18 erneut prüfen |
| `dependency-transparency` | Keine externen Python-Pakete geplant | Test: `requirements` im Manifest fehlt oder ist leer. Sonst je Paket OSI-Lizenz, PyPI, öffentliche CI und Release-Tag belegen | Ausnahme, ab Karte 08 prüfen |
| `docs-triggers` | Keine eigenen Auslöser geplant | Test: keine `trigger.py` und keine `triggers.yaml`. Sonst je Auslöser eine Seite | Ausnahme |
| `docs-conditions` | Keine eigenen Bedingungen geplant | Test: keine `condition.py` und keine `conditions.yaml`. Sonst je Bedingung eine Seite | Ausnahme |

Über Bronze hinaus verlangt HA.md sauberes Entladen (Silber-Regel `config-entry-unloading`): `test_reload_keeps_one_listener` in `tests/test_init.py` zeigt, dass Reload und Unload keine doppelten oder verwaisten Listener hinterlassen. Gegenprobe am 2026-12-19: Ohne `async_on_unload` scheitert der Test.

## Lebenszyklus (Karte 10, 2026-12-19)
- **Gerät nicht erreichbar:** Der Eintrag lädt trotzdem. Das Gerät steht weiter in der Registry, VoicePort wartet nur auf dessen Ereignisse und muss zum Laden nichts abfragen.
- **Gerät fehlt, ist kein Voice PE oder der Satellit ist deaktiviert:** `ConfigEntryNotReady`, HA versucht es selbst erneut, höchstens etwa alle 10 Minuten. Sofort geht es über „Neu laden“.
- **Kein `ConfigEntryError`:** Jeder dieser Zustände kann sich ohne neue Einrichtung beheben, etwa durch erneutes Hinzufügen in ESPHome. Beim Hinzufügen entsteht das Gerät vor der Satelliten-Entität, ein endgültiger Fehler bliebe dann hängen.
- **Neue Geräte-ID:** Maßgeblich ist die MAC (`unique_id`). Beim Laden wird `entry.data["device_id"]` auf das aktuelle Gerät gesetzt. Nur das Gerät mit ESPHome-Satellit zählt, andere Integrationen können dieselbe MAC führen.
- **Änderung im Betrieb:** Wird die Satelliten-Entität entfernt, umbenannt, verschoben oder deaktiviert, lädt der Eintrag neu.
- **Regel für neue Listener:** Immer über `entry.async_on_unload` anmelden. Zustand nur in `entry.runtime_data`.

## Zielplayer (Karte 11, 2026-12-19)
- **Speicherort:** `entry.options["media_player"]` als Entitäts-ID, zur Laufzeit `entry.runtime_data.media_player_entity_id`. `None` heißt: noch nichts gewählt, dann nichts umleiten.
- **Auswahl:** Alle `media_player` in HA außer denen des Voice PE selbst, die über den internen Lautsprecher spielen. Gruppen, die den Voice PE enthalten, werden nicht erkannt. Mehrere Einträge dürfen denselben Player nutzen.
- **Reload:** `OptionsFlowWithReload` lädt nach geänderter Auswahl neu. Deshalb keinen `add_update_listener` verwenden, HA wirft sonst einen Fehler.
- **Fehlendes Ziel:** Gelöscht, deaktiviert oder ohne Zustand und Registry-Eintrag (`async_target_exists` in target.py). Der Eintrag bleibt geladen, HA zeigt den Reparaturhinweis `media_player_missing`, der von selbst verschwindet. Nicht verfügbar (`unavailable`) gilt nicht als fehlend, das muss die Wiedergabe selbst behandeln.
- **HA-Start:** Geurteilt wird erst bei `CoreState.running`. `hass.is_running` reicht nicht, es gilt schon während des Starts.
- **Umbenennen:** Die Auswahl folgt der neuen Entitäts-ID, solange der Eintrag geladen ist. Sonst erscheint der Hinweis.

## Sprachlautstärke (Karte 12, 2026-12-19)
- **Entität:** `SpeechVolumeNumber` in number.py, am Gerät des Voice PE, 0 bis 100 % in ganzen Schritten, `unique_id` ist `<MAC>-speech_volume`.
- **Speicherort:** `entry.options["speech_volume"]` (`CONF_SPEECH_VOLUME`), einzige Quelle auch für die Wiedergabe. Nicht `RestoreNumber`: HA verwirft wiederhergestellte Zustände nach 7 Tagen ohne Entität und sichert sie nur alle 15 Minuten.
- **Nie gesetzt:** Schlüssel fehlt, Zustand `unknown`. Es gibt keinen erfundenen Standardwert. Immer auf `None` prüfen, nie auf Wahrheitswert, denn 0 ist gültig. Vorschlag für 16 und 19: ohne Wert die Lautstärke des Players nicht ändern.
- **Änderung:** Gilt sofort und ohne Reload, laufende Ausgaben werden nicht unterbrochen. Wert daher erst bei der Wiedergabe lesen, nicht in `runtime_data` kopieren.

## Eingang (Karte 13, 2026-12-19)
- **Ort:** `async_listen` in incoming.py prüft beide Ereignisse aus protocol.md und gibt `SpeechRequest` (Geräte-ID, ID, URL) oder die Stopp-ID weiter. Doppelte IDs erkennt erst die Warteschlange.
- **Fremde Satelliten:** Still übergangen, denn jeder Eintrag hört nur auf sein Gerät.
- **URL:** Ursprung über `is_hass_url` von HA (intern, extern, Cloud, lokale IP, Supervisor), also Schema, Host und Port. Pfad genau `/api/tts_proxy/<Token>.<Endung>`, ohne Query und Fragment.
- **Protokoll:** Eine Warnung mit Eintragstitel und festem Grund, nie mit Feldinhalten. Die URL fehlt auch in `repr(SpeechRequest)`. HA selbst schreibt Busereignisse auf DEBUG vollständig mit, das kann VoicePort nicht verhindern (Hinweis in README, Karte 33).
- **Abgelehnte Antwort:** Mit gültiger ID, aber unbrauchbarer URL erhält das Gerät `error` (seit 22). Ohne gültige ID ist keine Meldung möglich, das Gerät endet nach 5 s selbst.
- **Keine `dependencies: esphome`:** VoicePort importiert nichts aus ESPHome und braucht keine Ladereihenfolge, Geräte und Entitäten stehen in den Registries. Neu prüfen, falls Code `homeassistant.components.esphome` importiert.

## Warteschlange (Karte 14, 2026-12-19)
- **Ort:** `SpeechQueue` in queue.py, eine Instanz für alle Einträge in `hass.data[DATA_QUEUE]`. Das ist bewusst kein Eintragsstatus: Nur so teilen sich zwei Satelliten ein Ziel, und nach einem Reload wartet Neues, bis der alte Auftrag den Player wiederhergestellt hat.
- **Ablauf:** Je Auftrag eine Hintergrundaufgabe, je Zielplayer (Entitäts-ID) ein `asyncio.Lock`, Reihenfolge nach Eingang. Verschiedene Player laufen parallel. Gruppen mit gemeinsamen Lautsprechern gelten als verschiedene Player und werden nicht erkannt.
- **Wiedergabe:** `async_play_speech` in speech.py (seit 22). Sie kehrt erst zurück, wenn der Player wiederhergestellt ist, denn danach ist er für den nächsten Auftrag frei.
- **Abbruch:** Stopp und Entladen des Eintrags brechen die Aufgabe genau einmal ab, die Wiederherstellung in `finally` läuft dadurch durch. Nur das Beenden von HA kann zusätzlich abbrechen. Ein Stopp gilt nur für das eigene Gerät.
- **Grenzen:** 60 s Wartezeit (`MAX_WAIT`), höchstens 4 offene Aufträge je Gerät (`MAX_OPEN`), 32 gemerkte IDs je Gerät (`MAX_KNOWN_IDS`). Die IDs überstehen einen Reload, aber keinen Neustart von HA. Die 300 s für die Wiedergabe stehen in playback.py (18).
- **Fehler:** Protokolliert wird nur der Typ der Ausnahme, Text und Traceback könnten die URL enthalten. Statusmeldungen siehe „Orchestrierung“.
- **Ohne Zielplayer:** Die Antwort wird nicht eingereiht, das Gerät erhält `error` (seit 22).

## Player-Zustand (Karte 15, 2026-12-19)
- **Ort:** `async_capture_player` in player_state.py liefert einen unveränderlichen `PlayerSnapshot` aus dem HA-Zustand. Er ruft keine Aktion auf.
- **Zeitpunkt:** Erst erfassen, wenn der Player für den Auftrag frei ist (in `async_play_speech`), nicht beim Einreihen. Sonst würde der Stand während einer anderen Ansage gesichert.
- **Kein Ergebnis:** `None`, wenn der Player fehlt oder `unavailable` ist. Bei `unknown` gibt es einen Stand mit diesem Status, Karte 16 muss ihn als unsicher behandeln.
- **Fehlende Werte:** Bleiben `None`, ebenso unbrauchbare (Text statt Zahl, negativ, NaN). Auf `None` prüfen, nie auf Wahrheitswert: Pegel 0, Position 0 und `False` bei Mute sind gültig. Ausgeschaltete Player melden in HA fast nichts.
- **Position:** HA speichert nur die letzte Meldung und deren Zeitpunkt. Nur bei `playing` kommt die Zeit seither hinzu, höchstens bis zur Dauer. Fehlt bei `playing` der Zeitpunkt, ist die Position `None`, denn sie könnte Minuten alt sein. Abweichendes Wiedergabetempo wird nicht berücksichtigt, HA meldet es nicht.
- **Medium:** ID und Typ. Die ID kann eine URL mit Token sein, fehlt deshalb in `repr` und darf nicht ins Protokoll. Eine vorhandene ID heißt nicht, dass sich das Medium damit wieder starten lässt, das entscheidet Karte 16.

## Strategie (Karte 16, 2026-12-19)
- **Ort:** `choose_strategy(snapshot, speech_volume)` in strategy.py, reine Funktion ohne Aktionen. `PlayerSnapshot` enthält dafür zusätzlich `supported_features`, `platform`, `is_group` und `assumed_state`.
- **`ANNOUNCE`:** Nur Integrationen mit eigenem Adapter (`announces` in player_types.py: Sonos, Music Assistant, Squeezebox) und unter Bedingungen ESPHome, siehe „Weitere Player“. Das Merkmal `MEDIA_ANNOUNCE` allein genügt nicht: OwnTone (`forked_daapd`) nimmt keinen Pegel an, Gruppen melden es schon, wenn nur ein Mitglied es kann. Bei Sprachlautstärke 0 gilt `SKIP`.
- **`PLAY`:** `idle` oder `off`, es läuft nichts. Ausgeschaltete Player melden keinen Pegel, er ist dann erst nach dem Start lesbar (19, 20). Ein vorher ausgeschalteter Player wird danach wieder ausgeschaltet (20).
- **`RESTORE`:** Laufendes Audio mit erneut abspielbarer ID (http, https oder `media-source`). Mit Dauer sind `SEEK` und eine Position nötig, ohne Dauer gilt es als Livestream und beginnt neu. Pausiertes ist seit Karte 20 `SKIP`.
- **`SKIP`:** Alles andere, der Player bleibt unverändert: nicht verfügbar, `unknown`, unklares `on`, App-eigene IDs wie `spotify:`, von HA signierte URLs, Playlists, Video, HA-Gruppen, angenommener Zustand (`assumed_state`). Ebenso jeder aktive Player, der eine Warteschlange haben kann (`QUEUE_FEATURES`), denn HA meldet deren Inhalt nicht und die Antwort würde sie ersetzen.
- **Folge:** Während Musik auf einem Player ohne native Ansage läuft, entfällt die Antwort oft. Das ist gewollt und gehört in die README (33).
- **Sprachlautstärke `None`:** Pegel nicht ändern. Ist ein Wert gesetzt, lässt er sich aber nicht setzen oder bei aktiver Wiedergabe nicht wiederherstellen, gilt `SKIP`.

## Native Ansage (Karte 17, 2026-12-19)
Quellen: [HA-Doku Sonos](https://www.home-assistant.io/integrations/sonos/), Code `sonos/media_player.py` in Core 2026.12.2, [sonos-websocket](https://github.com/jjlawren/sonos-websocket) (Stand `main`, HA nutzt 0.2.0). Nur gelesen, nicht an einem echten Lautsprecher geprüft.
- **Ort:** `async_announce_sonos(hass, entity_id, url, speech_volume)` in announce.py.
- **Aktion:** Nur `media_player.play_media` mit `announce: true` und `extra.volume` (1 bis 100). Sonos senkt die Musik selbst ab und stellt sie wieder her. Kein `volume_set`. Bei Sprachlautstärke `None` fehlt `extra`, dann wählt Sonos den Pegel.
- **Medientyp `url`, nicht `music`:** Für Ansagen wertet Sonos den Typ nicht aus. Lehnt der Lautsprecher die Ansage mit `globalError` ab, versucht HA eine normale Wiedergabe. Mit `music` würde sie die Musik ersetzen, mit `url` bricht HA mit `invalid_content_type` ab. Bei HA-Updates erneut prüfen.
- **Pegel 0:** sonos-websocket lässt ihn weg, die Antwort wäre hörbar. Deshalb `SKIP` in der Strategie und zusätzlich `ValueError` im Adapter.
- **Rückkehr:** Bedeutet nur, dass der Lautsprecher die Ansage angenommen hat, nicht ihr Ende (18).
- **Fehler:** Werden weitergereicht. Die Meldung von Sonos kann die TTS-URL enthalten, daher nie protokollieren (queue.py nennt nur den Typ).
- **Audioformat (23 bis 26):** Sonos nimmt für Ansagen nur MP3 und WAV an. HA richtet das TTS-Format nach dem Ansageformat, das der Voice PE meldet. Bei FLAC versucht HA es trotzdem und schreibt dabei die URL als Warnung ins Protokoll. Die Firmware sollte deshalb MP3 oder WAV melden.
- **Abbruch (seit 27):** `async_cancel_sonos` drückt bei Stopp am Voice PE oder beim Entladen die HA-Taste „cancel announcement“ (Button-Entität am selben Gerät, `translation_key` `cancel_announcement`). Sie ist in HA standardmäßig deaktiviert. Ohne sie spricht Sonos zu Ende, VoicePort bietet an, sie zu aktivieren, siehe „Stopp bei Sonos“. Nur mit nachgebildeter Taste getestet.
- **Weiterer Adapter, nicht umgesetzt:** Bang & Olufsen `overlay_absolute_volume` (0 wird ignoriert). Dieser Player fällt bis dahin unter die übrigen Regeln, bei laufender Warteschlange also `SKIP`. Music Assistant: [music_assistant.md](music_assistant.md), Squeezebox und ESPHome: „Weitere Player“. In Daniels HA gibt es Sonos und Music Assistant.

## Wiedergabeende (Karte 18, 2026-12-19)
Quellen: `sonos/media_player.py` in Core 2026.12.2, [sonos-websocket](https://github.com/jjlawren/sonos-websocket) (Stand `main`), [Sonos `audioClipStatus`](https://docs.sonos.com/reference/audioclipstatus). Nur gelesen und mit nachgebildeten Zuständen getestet, kein echter Player.
- **Ort:** playback.py, zwei Funktionen mit Ergebnis `Outcome`. Nur `FINISHED` ist belegter Erfolg.
- **Sonos, `async_play_announcement(play, duration)`:** Sonos selbst meldet das Ende (`audioClipStatus`), HA abonniert das aber nicht, und der Zustand beschreibt nur die Musik. Daher nie `FINISHED`. Mit bekannter Dauer bleibt der Player für Dauer plus 1 s belegt (bis 36: 3 s), dann `UNCONFIRMED`. Ohne Dauer 300 s, dann `TIMEOUT`. Eine eigene Verbindung zum Lautsprecher wäre ein Eingriff in HA-Interna und ist nicht umgesetzt.
- **Echtes Ende von Sonos (Z3, geprüft 2026-12-20, keine Änderung):** Gelesen in Core 2026.12.2, Core `dev` und sonos-websocket 0.2.0 (neueste, gleich mit `main`), nichts an einem Lautsprecher probiert.
  - HA meldet das Ende nicht. Es merkt sich nur die ID der Durchsage (`last_announce_id`) für die Taste zum Abbrechen, dafür gibt es kein Ereignis, keinen Zustand und kein Attribut.
  - Die Verbindung von HA lässt sich nicht mitnutzen: `send_command` nimmt die nächste Nachricht als Antwort auf seinen Befehl. Abonnierte Ereignisse würden für Antworten gehalten und Durchsagen und Abbruch stören.
  - Eine eigene zweite Verbindung könnte `audioClipStatus` empfangen. Sie bräuchte die Adresse des Lautsprechers, den festen API-Schlüssel aus der Bibliothek und die ID der Durchsage aus HA-Interna, dazu den Umgang mit Verbindungsabbrüchen. Zu viel für höchstens etwa 1 s, deshalb nicht gebaut.
  - Es bleibt bei `audio_since` plus `ANNOUNCE_MARGIN`. Wie nah das am echten Ende liegt, ist nicht gemessen. Über Music Assistant gibt es das Problem nicht, dessen Aktion kehrt erst am Ende zurück ([music_assistant.md](music_assistant.md)).
  - Neu abwägen, falls HA `audioClipStatus` weitergibt oder Rückfragen an einem direkt verbundenen Sonos zu früh öffnen.
- **Übrige Player, `async_play_media(hass, before, play, on_start)`:** Hört schon vor der Aktion zu, damit kurzes Audio nicht verloren geht. `before` ist der Stand vor der Antwort, `play` darf die Musik selbst pausieren.
- **Start:** `playing`. War vorher Musik aktiv, zusätzlich eine andere Medien-ID, denn verspätete Meldungen der Musik sehen sonst gleich aus. `buffering` zählt nicht. `on_start` läuft höchstens einmal.
- **Ende:** `idle` nach dem Start ist `FINISHED`. `off`, `unavailable`, entfernter Player oder fremdes Medium sind `INTERRUPTED`. `paused` beendet nur mit bekannter Dauer, siehe „Orchestrierung“.
- **Grenzen:** 20 s bis zum Start (`START_TIMEOUT`, mit 60 s Warteschlange unter den 90 s des Geräts), danach 300 s (`MAX_PLAYBACK`). Bei `TIMEOUT` kann die Antwort noch laufen, der Aufrufer muss sie stoppen.
- **Nicht erkennbar:** Stoppt jemand die Antwort, melden viele Player ebenfalls `idle`. Das ist seit 22 an der Dauer erkennbar, ohne sie gilt es als `FINISHED`. Player, die nur abgefragt werden, können kurzes Audio ganz übersehen, oder eine unveränderte Medien-ID melden. Dann `TIMEOUT`, nie falscher Erfolg.
- **Fehler und Abbruch:** Fehler der Aktion werden weitergereicht, der Listener wird immer entfernt.

## Generische Ausgabe (Karte 19, 2026-12-19)
Nur gegen eine nachgebildete `MediaPlayerEntity` in Test-HA geprüft, kein echter Player.
- **Ort:** `async_play_response(hass, before, strategy, url, speech_volume, changes, on_start)` in output.py, Ergebnis `Outcome` aus Karte 18. Nur `PLAY` und `RESTORE`, sonst `ValueError` ohne Aktion.
- **Reihenfolge:** Pause, `volume_set`, Stummschaltung aufheben, `play_media`. So ist die Musik nicht mit dem neuen Pegel zu hören.
- **Pause:** Nur bei `playing` oder `buffering`. Ohne `PAUSE` wird `STOP` genutzt (viele Radios). Fehlt beides, ersetzt die Antwort das Medium direkt, der neue Pegel ist dann kurz mit der Musik hörbar.
- **Stummschaltung:** War der Player stumm, wird er für die Antwort hörbar, außer bei Sprachlautstärke 0 oder `None`. Ist er stumm, kann aber `VOLUME_MUTE` nicht, gilt in der Strategie `SKIP`: Ein Pegelwechsel kann die Stummschaltung aufheben, und sie ließe sich nicht wiederherstellen. Unbekannt (`None`) zählt als nicht stumm.
- **Pegel:** Stimmt er gerundet schon, entfällt `volume_set`. Ist er vorher unbekannt (meist `off`), wird zuerst gespielt und der Pegel danach gesichert und gesetzt, höchstens 5 s lang (`VOLUME_TIMEOUT`) und nur bei aktivem Player. Der Anfang der Antwort ist dann im alten Pegel zu hören. Wird er nicht gemeldet, bleibt er unverändert, und der Player bleibt bei kurzen Antworten bis zu 5 s belegt.
- **`Changes`:** Vom Aufrufer angelegt und vor jeder Aktion gefüllt, gilt deshalb auch nach Fehler oder Abbruch. `interrupted`, `played` (Antwort kann laufen), `volume_level` (alter Pegel, `None` heißt nicht geändert), `speech_level` (gesetzter Pegel, seit 21), `unmuted`. Karte 20 nimmt nur das zurück, was darin steht.
- **`play_media`:** Typ `music`, ohne `announce`, da Pegel und Rückkehr hier selbst gesteuert werden.

## Rückkehr (Karte 20, 2026-12-19)
Nur gegen eine nachgebildete `MediaPlayerEntity` in Test-HA geprüft, kein echter Player.
- **Ort:** `async_play_and_restore(hass, before, strategy, url, speech_volume, on_start)` in restore.py umschließt `async_play_response` mit `finally` und legt `Changes` selbst an. Karte 22 ruft für `PLAY` und `RESTORE` nur diese Funktion auf. Ergebnis, Fehler und Abbruch bleiben die der Antwort, kommen aber erst nach der Rückkehr.
- **Reihenfolge:** Antwort stoppen (nur nach Fehler, Abbruch oder `TIMEOUT`), Pegel, Stummschaltung, Medium, Position. Die Stummschaltung folgt auf den Pegel, weil `volume_set` sie aufheben kann.
- **Pausierte Musik:** Auf Playern ohne native Ansage jetzt `SKIP`, die Antwort entfällt. Sie würde das pausierte Medium ersetzen, und HA kann es nicht laden, ohne es zu starten. Kurz starten und sofort pausieren verstößt gegen „startet nie“. Zusätzlich startet restore.py nur Medien, die vorher `playing` oder `buffering` waren. Sonos ist nicht betroffen. Gehört in die README (33).
- **Medium:** Nach einer Antwort wird das alte per `play_media` neu gestartet. Kam es nicht zur Antwort und war nur pausiert, genügt `media_play`, nach `STOP` wird neu gestartet.
- **Position:** Nur mit Dauer und Position über 0. `media_seek` wartet, bis der Player das alte Medium als `playing` meldet, höchstens 5 s (`LOAD_TIMEOUT`), und wird danach trotzdem versucht. Der Anfang des Mediums kann kurz zu hören sein.
- **Ausgeschalteter Player:** Wird nach der Antwort wieder ausgeschaltet, sofern er `TURN_OFF` kann.
- **Fremde Nutzung:** Bei `INTERRUPTED`, oder wenn nach dem Ende schon etwas anderes läuft, gehen nur Pegel und Stummschaltung zurück, sofern der Benutzer sie nicht selbst geändert hat (siehe „Benutzereingriff“).
- **Fehler:** Jeder Schritt hat 10 s (`ACTION_TIMEOUT`) und wird einzeln abgefangen, die übrigen folgen trotzdem. Scheitert der Pegel, startet die Musik also im Pegel der Sprache. Protokolliert wird nur der Typ, die Meldung könnte eine URL enthalten.
- **Grenze:** Ist der Player nicht verfügbar, ist keine Rückkehr möglich, es gibt nur eine Warnung. Kommt er später zurück, behält er den Pegel der Sprache.

## Benutzereingriff (Karte 21, 2026-12-19)
Nur gegen eine nachgebildete `MediaPlayerEntity` in Test-HA geprüft, kein echter Player.
- **Ort:** `VolumeWatch` in user_change.py hört während `async_play_and_restore` mit und entscheidet vor der Rückkehr. Den Quellenwechsel erkennt `async_play_media` in playback.py. Für Karte 22 ändert sich an den Aufrufen nichts. Sonos (native Ansage) ist nicht betroffen, dort setzt VoicePort keinen Pegel zurück.
- **Pegel:** Er geht zurück, wenn der Player zuletzt den gesetzten oder den alten Wert meldet oder gar nichts. Runden Player auf eigene Stufen, gilt der erste gemeldete Wert höchstens 5 Prozentpunkte neben dem gesetzten als der eigene (`STEP_TOLERANCE`). Jeder andere letzte Wert ist die Wahl des Benutzers und bleibt, auch für die Musik danach.
- **Stummschaltung:** War der Player vorher stumm, wird er es wieder, außer der Benutzer hat während der Antwort stumm und wieder laut geschaltet. Schaltet der Benutzer stumm, bleibt es dabei: Weil `volume_set` die Stummschaltung aufheben kann, folgt ihm `volume_mute`. Kann der Player das nicht, bleibt der Pegel der Sprache. Bei Sprachlautstärke 0 zählt eine gemeldete Stummschaltung nicht, Player melden Pegel 0 auch so.
- **Quelle:** Wechselt sie während der Antwort, ist das Ergebnis `INTERRUPTED`: keine Musik, nur der eigene Pegel geht zurück. Die Antwort kann selbst eine Quelle wählen, deshalb zählt ein erster Wechsel bis 2 s nach dem Start als ihr eigener (`SOURCE_SETTLE`). Die Rückkehr zur alten Quelle zusammen mit `idle` ist ein normales Ende. Vor der Antwort gilt jede andere Quelle als Wahl.
- **Grenzen:** Nicht erkennbar sind ein Pegel bis 5 Punkte neben dem gesetzten, wenn der Player den gesetzten nie gemeldet hat, ein Quellenwechsel in den ersten 2 s (dann droht `TIMEOUT` mit Neustart der Musik) und Änderungen, die der Player erst nach der Rückkehr meldet.
- **Stopp und Pause am Player:** Gelöst in 22, siehe „Orchestrierung“.

## Orchestrierung (Karte 22, 2026-12-19)
Nur in Test-HA geprüft, mit nachgebildetem Player und nachgebildeter ESPHome-Aktion. Kein echter Player, kein Voice PE.
- **Ort:** `async_play_speech` in speech.py erfasst den Player, wählt die Strategie und ruft den Adapter auf. status.py meldet an das Gerät, duration.py misst die Dauer. `__init__.py` verbindet alles mit der Warteschlange. Die Sprachlautstärke wird erst beim Abspielen gelesen.
- **Eine Endmeldung je ID:** Nur die Warteschlange meldet, das Ende an genau einer Stelle (`finally` in `_async_run`), also nach der Wiederherstellung. Doppelte IDs melden nichts. Abgelehntes (URL, kein Player, zu viele offen) meldet einmal `error` über `async_reject` oder `async_add`.
- **Zuordnung:** `FINISHED` und `UNCONFIRMED` ergeben `finished`: Sonos hat die Ansage angenommen und hatte Zeit, sie zu spielen, mehr ist nicht belegbar. `STOPPED`, `INTERRUPTED` und Stopp am Gerät ergeben `stopped`. `TIMEOUT`, `SKIP`, Ausnahmen und ein verschwundener Player ergeben `error`.
- **`playing`:** Bei Sonos nach Annahme der Ansage, sonst wenn der Player den Start meldet.
- **Versand:** Aktion `esphome.<name>_voiceport_status`, der Name steht als `device_name` im ESPHome-Eintrag. Gleicher Auftrag der Reihe nach, im Hintergrund, 5 s je Meldung (`SEND_TIMEOUT`), keine Wiederholung. Die Wiedergabe wartet nie darauf.
- **Dauer:** `async_measure_duration` lädt die Antwort parallel zur Wiedergabe über dieselbe geprüfte URL und zählt MP3-Frames oder WAV-Bytes. Höchstens 60 s und 32 MB, ohne Weiterleitung. Eigener kleiner Parser, weil gestreamte Dateien keine Länge nennen und so weder `tts` noch `mutagen` als Abhängigkeit nötig sind. Mit ffmpeg erzeugte MP3 (CBR, VBR) und WAV stimmten auf 0,07 s. FLAC bleibt unbekannt, die Firmware soll MP3 oder WAV melden (23 bis 26). Erreicht HA seine eigene URL nicht, bleibt die Dauer ebenfalls unbekannt.
- **Sonos:** Belegt für Dauer plus 1 s (bis 36: 3 s). Nur bei unbekannter Dauer weiter 300 s, dann `error`.
- **Stopp am Player:** `idle` mehr als 2 s (`STOP_TOLERANCE`) vor dem frühestmöglichen Ende ist `STOPPED`: Die Musik bleibt aus, nur Pegel und Stummschaltung gehen zurück. Wer am Player stoppt, will dort Ruhe. Ein Stopp am Voice PE gilt nur der Antwort, danach läuft die Musik weiter.
- **Pause am Player:** Nach 10 s (`PAUSE_LIMIT`) ebenso `STOPPED`. Begann die Pause erst am Ende, gilt sie als `FINISHED` und die Musik kommt zurück, denn manche Player bleiben dort pausiert.
- **Grenzen:** Ohne Dauer bleibt es beim alten Verhalten (Stopp gilt als Ende, Pause endet nach 300 s). Bricht ein Player die Antwort selbst früh ab, sieht das wie ein Stopp aus, die Musik bleibt dann aus. Antworten unter 2 s gelten immer als beendet.
- **Stopp während der Rückkehr:** Brach sie bisher ab, der Pegel der Sprache konnte bleiben. restore.py schirmt sie jetzt ab.
- **Stopp einer Sonos-Ansage:** Seit 27 über die Taste von HA, siehe „Native Ansage“.

## Texte (Karte 28, 2026-12-19)
Quellen: [Translations](https://contributors.home-assistant.io/core/integrations/translations/) (Nachfolger von T, alte Links leiten um) und hassfest `translations.py` (Zweig `dev`), beide abgerufen 2026-12-19.
- **Dateien:** `translations/en.json` ist Pflicht und vollständig, `de.json` freiwillig. Kein `strings.json`, keine Verweise `[%key:...%]`. Fehlt ein Schlüssel oder weichen Platzhalter ab, zeigt HA den englischen Text.
- **Nachweis:** `tests/test_translations.py` liest die verwendeten Schlüssel aus dem Code und vergleicht sie in beiden Richtungen mit beiden Sprachen, prüft gleiche Platzhalter und lädt die Texte über HA. Formularfelder prüfen `test_config_flow.py` und `test_options.py` an `en.json`, die Schlüsselgleichheit überträgt das auf `de.json`.
- **hassfest** prüft bei Custom Integrationen nur `en.json`. Wichtige Textregeln (kein HTML, keine URL, keine Platzhalter in einfachen Anführungszeichen) prüft der Test deshalb für beide Sprachen. hassfest selbst läuft erst in der CI.
- **Neue Texte:** Schlüssel im Code als feste Texte schreiben, sonst schlägt der Test fehl. Deutsch mit „du“ und „Mediaplayer“. Protokolleinträge bleiben englisch.

## Fehlerdiagnose (Karte 29, 2026-12-19)
Nur in Test-HA geprüft, nicht am Gerät und nicht mit echten Playern.
- **Grund:** `check_player` in strategy.py ergibt eine Strategie oder einen `SkipReason`. Dessen Wert ist zugleich der Text im Protokoll (INFO, „not played on“). `choose_strategy` gibt weiter nur `SKIP` zurück.
- **Optionen:** Abgelehnt wird nur, was nie geht (`UNSUPPORTED`: Gruppe, kein `PLAY_MEDIA`, `assumed_state`). Ausgeschaltete und nicht verfügbare Player bleiben wählbar, weil manche ihre Merkmale erst eingeschaltet melden.
- **Reparaturhinweis:** `async_check_support` in target.py prüft bei jeder Antwort. `media_player_unsupported` oder, falls nur die Lautstärke nicht setzbar ist, `media_player_no_volume`. Beide teilen eine Hinweis-ID. Er verschwindet bei der nächsten Antwort, die der Player grundsätzlich spielen kann, und beim Entladen. Warteschlange, Pause und Ähnliches stehen nur im Protokoll, weil sie vom Moment abhängen.
- **Verbindung:** Eigene Protokolltexte für fremde URL (Netzwerkeinstellungen), keinen Start in `START_TIMEOUT` (Player erreicht die interne URL nicht), Voice PE offline und Voice PE ohne VoicePort-Firmware. Fehler und Wartezeit nennen jetzt den Player.
- **Diagnosedaten:** diagnostics.py nimmt nur einzeln aufgezählte Werte auf, nie ganze Zustände. Von Medien nur, ob ID, Dauer und Position vorhanden sind, freie Inhaltstypen als `other`. Ohne MAC, Titel, Quelle und Namen des Geräts, die Entitäts-ID des Players ist enthalten. Neue Felder nur so ergänzen.
- **Protokoll:** Von Ausnahmen nur der Typ, nie Text oder Traceback, denn sie können die URL enthalten. HA selbst schreibt Busereignisse samt URL auf DEBUG, das kann VoicePort nicht verhindern (README, 33).
- **Grenze:** Mit Original-Firmware kommen keine Ereignisse, also auch keine Meldung. Erkennbar nur in den Diagnosedaten (`has_voiceport_firmware`).

## CI: hassfest (Karte 30, 2026-12-19)
Quellen: F (erneut geprüft, Stand unverändert) und [actions/checkout](https://github.com/actions/checkout) v7.0.1, 2026-07-20.
- **Ort:** `.github/workflows/hassfest.yml`. Läuft bei Push, PR, täglich 04:23 UTC und von Hand.
- **Rechte:** Auf oberster Ebene keine (`permissions: {}`), der Job erhält nur `contents: read` für das Auschecken. `persist-credentials: false`, keine Secrets, kein `pull_request_target`.
- **Feste Stände:** Beide Actions sind per Commit-SHA festgelegt. Das hassfest-Image lädt die Action ohne Tag, neue HA-Regeln greifen also ohne Änderung hier. Ein roter täglicher Lauf kann daher von HA kommen. Die SHAs vor einem Release von Hand abgleichen.
- **Lokal geprüft:** `tests/test_workflows.py` (Rechte, SHAs, Auslöser, gilt auch für weitere Workflows) und einmalig das [JSON-Schema für Workflows](https://json.schemastore.org/github-workflow.json), ohne Fehler.
- **Nicht geprüft:** hassfest selbst. Docker lief lokal nicht, und der Ordner ist kein Git-Repository. Der externe Lauf steht unter „HACS: externe Schritte“.

## CI: HACS (Karte 31, 2026-12-19)
Quellen: A und V, erneut geprüft, Stände unverändert.
- **Ort:** `.github/workflows/hacs.yml`, täglich 04:38 UTC, sonst Auslöser und Rechte wie hassfest. Kein `ignore`.
- **Kein Checkout:** Die Action liest das Repository über die GitHub-API, geprüft wird also der gepushte Stand. `comment: "false"`, damit die Action kein Schreibrecht auf PRs braucht.
- **Fester Stand:** SHA 1ebf01c408, neuer als Tag 22.5.0. Das Image `main` bleibt beweglich.
- **Rot, solange das Repo privat ist:** Die Action bricht dann absichtlich ab. Der Workflow überspringt das nicht. Danach fehlen noch Lizenz, Beschreibung und Topics.
- **Mindestversion 2026.12.2:** Einzige getestete HA-Version. Senken erst nach Tests mit einer älteren Version, Untergrenze 2026.3 wegen `brand/`.
- **Symbol:** Eigene Grafik, Quelle `docs/icon.svg`. Neu erzeugen: `rsvg-convert -w 256 -h 256 docs/icon.svg -o custom_components/voiceport/brand/icon.png`, ebenso mit 512 für `icon@2x.png`.
- **Nicht geprüft:** Der Original-Prüfcode von HACS lief lokal nicht, seine Regeln sind gelesen und in `tests/test_hacs.py` nachgebildet. `hacs.yml` ist seit Karte 32 auch gegen das GitHub-JSON-Schema geprüft.

## CI: Tests (Karte 32, 2026-12-19)
Quelle: [astral-sh/setup-uv](https://github.com/astral-sh/setup-uv) v10.4.2, 2026-12-03.
- **Ort:** `.github/workflows/tests.yml`, täglich 04:53 UTC, sonst Auslöser und Rechte wie hassfest.
- **Gleicher Befehl:** Der Workflow führt den ersten Befehlsblock aus `tests/README.md` wortgleich aus. `test_tests_run_like_local` schlägt fehl, sobald beide abweichen. Befehle also immer an beiden Stellen ändern.
- **HA-Version:** Nur 2026.12.2, gesperrt mit Hashes in `tests/requirements.txt`. Das ist zugleich die Mindestversion in `hacs.json`. Neue HA-Versionen prüft nur „CI: Beta von Home Assistant“, Wechsel siehe `tests/README.md`.
- **uv:** Fest auf 0.10.4, der lokal geprüften Version. Kein Cache, damit jeder Lauf leer beginnt.
- **Lokal geprüft:** Die drei Befehle in einer sauberen Kopie ohne `.venv` (macOS) und alle drei Workflows gegen das JSON-Schema von GitHub.
- **Nicht geprüft:** Lauf unter Linux. Docker lief lokal nicht, und der Ordner ist kein Git-Repository. Fehlende Systempakete würden erst auf GitHub auffallen.
- **Keine Abdeckungsschwelle in der CI:** Am 2026-12-19 fehlen zwei Zeilen (`announce.py` 61, `satellite.py` 49). `config_flow.py` steht bei 100 %.

## CI: Firmware (T2 und D1, 2026-12-20)
Quellen: [ESP Web Tools](https://esphome.github.io/esp-web-tools/) 10.5.2, Abläufe von `home-assistant-voice-pe` 26.12.0, GitHub-Aktionen mit den neuesten Releases verglichen.
- **`firmware.yml`** kompiliert vollständig, bei Änderungen an Firmware, `web/` und `tools/`, montags um 05:08 UTC und von Hand. Job `self-built`: `voiceport.yaml` mit den Beispielwerten, wie Nutzer sie bauen. Job `published`: `voiceport.factory.yaml`, danach `tools/release_firmware.py`, Ergebnis 14 Tage lang als Artefakt `firmware`. Kein Zwischenspeicher, jeder Lauf beginnt leer.
- **`release.yml`** läuft nur, wenn ein Release veröffentlicht wird. Es ruft `firmware.yml` auf (Tag muss zur Version passen), hängt Abbild, Prüfsumme, Quellen und Lizenzen an das Release und veröffentlicht danach den Web-Installer auf GitHub Pages. Vorabversionen bekommen nur die Anhänge.
- **Rechte:** Nur `release.yml` darf schreiben: `contents: write` für die Anhänge, `pages: write` und `id-token: write` für den Installer, jeweils in einem eigenen Job ohne Checkout. `tests/test_workflows.py` prüft diese Liste.
- **Einmalig vor dem ersten Release mit Abbild (Daniels Ja):** GitHub Pages mit der Quelle „GitHub Actions“ einschalten und in der Umgebung `github-pages` die Tags `*.*.*` erlauben, denn ein Release läuft auf seinem Tag, und ab Werk darf nur der Hauptbranch veröffentlichen.
- **Folge:** Ein Release zu veröffentlichen, veröffentlicht auch Abbild und Installer. Daniels Ja zu einem Release muss also beides abdecken.
- **Scheitert der Installer:** Der erste Versuch für 0.9.0 endete mit „Deployment failed, try again later“, eine Wiederholung klappte. Vor dem Wiederholen des Jobs das Artefakt `github-pages` des Laufs löschen, sonst gibt es zwei davon und der Job bricht ab.
- **Am Gerät:** siehe [Veröffentlichtes Abbild am Gerät](#veröffentlichtes-abbild-am-gerät-2026-12-20).

## Installationsanleitung (Karte 33, 2026-12-19)
Quellen: [Marketplace in HA](https://www.home-assistant.io/integrations/marketplace/), [HA 2026.11](https://www.home-assistant.io/blog/2026/11/04/release-202611/), [HACS](https://www.hacs.xyz/docs/use/repositories/dashboard/), ESPHome 2026.6.0 (Quellcode), abgerufen 2026-12-19.
- **HACS heißt jetzt Marketplace:** Seit HA 2026.11 ist HACS in HA eingebaut und lässt sich dort nicht mehr getrennt installieren. Da VoicePort 2026.12.2 verlangt, beschreibt die README nur den Marketplace. `hacs.json` und öffentliches Repo bleiben Pflicht, eigene Repos brauchen ein verbundenes GitHub-Konto.
- **Folge für 34, 35 und 37:** Die HACS-Regeln oben stammen aus der HACS-Doku. Abgleich mit dem Marketplace: siehe „Pakete“. Deutsche Menütexte seit Karte 35 in HA 2026.12.2 abgelesen („HA-Abnahme“). Laut Doku öffnet ein HACS-Link den Marketplace, mit diesem Repo erst nach Veröffentlichung prüfbar.
- **Reihenfolge:** Testansage (`tts.speak`), Integration, Firmware. Beim Entfernen umgekehrt. Ohne Integration wäre die VoicePort-Firmware stumm.
- **Kein Test über `assist_satellite.announce`:** Entfällt mit dieser Firmware (audio.md).
- **`--device SERIAL`:** Beschränkt das Flashen auf USB, damit kein anderes Gerät im Netz getroffen wird.
- **Einstellungen nach dem Flashen:** Laut Quellcode liegt `nvs` hinter den App-Partitionen und der HA-Schlüssel dort unter fester Kennung. WLAN-Daten aus der App haben eine andere Kennung als die aus `secrets.yaml`. **Am Gerät widerlegt (36):** Von 2026.9.2 kommend wird `nvs` beim ersten Start gelöscht, siehe firmware/README.md, „Rückweg“.
- **Nachweis:** `tests/test_readme.py` (Verweise, Abschnitte, Versionen, Namen, Firmware-Befehle). Nichts davon in einem leeren HA, mit Player oder am Gerät ausgeführt.

## Pakete (Karte 34, 2026-12-19)
Quelle: Marketplace-Code in HA 2026.12.2 (`homeassistant/components/marketplace`, `repositories/base.py`, `repositories/integration.py`, `utils/validate.py`), lokal gelesen.
- **Keine zusätzlichen Paketregeln gefunden:** Der Marketplace liest aus `hacs.json` dieselben Schlüssel und verlangt die Datei im Stamm. Nach dem Entpacken prüft er `manifest.json` (Domain, ladbare Version). Beides ist erfüllt.
- **Bau:** `python tools/package.py` schreibt nach `dist/` (in `.gitignore`). Veröffentlicht nichts. Gleicher Inhalt und gleiche Python-Umgebung ergeben dieselben Bytes.
- **`voiceport.zip`:** Inhalt von `custom_components/voiceport/` ohne Überordner, so wie `zip_release` ihn erwartet. Von Hand nach `custom_components/voiceport/` entpacken.
- **`voiceport-firmware.zip`:** Nur Quellen und Doku, einzeln benannt in `FIRMWARE_FILES`. Neue Firmwaredateien dort eintragen. Das fertige Abbild ist ein eigener Anhang („CI: Firmware“).
- **`zip_release` bleibt aus:** Der Marketplace lädt dann das Repository-Archiv und entnimmt nur `custom_components/voiceport/`. So hängt die Installation nicht an einem Release-Anhang, der fehlen könnte.
- **Release-Schema:** Ein GitHub-Release je Version für beide Teile, Tag gleich der Version im Manifest (ohne `v`), beide Archive als Anhang. `version` im Manifest und `voiceport_version` müssen gleich sein, sonst bricht der Bau ab. Veröffentlichen nur durch Daniel (37).
- **Secrets:** Unerwartete Dateitypen in der Integration und Funde der Mustersuche (`SECRETS`) brechen den Bau ab. Die Suche erkennt nur bekannte Muster.
- **Lizenz:** Die `LICENSE` im Stamm kommt automatisch in beide Archive.
- **Nachweis:** `tests/test_package.py`: Inhalt, Trennung, Import aller Module aus dem entpackten Archiv in eigenem Prozess, Entnahme mit dem Code des Marketplace aus einem nachgebildeten Repository-Archiv. Das entpackte Firmware-Archiv ergibt mit Beispielwerten und `esphome config` (2026.6.0) „Configuration is valid!“, nicht kompiliert und nicht geflasht.
- **Nicht geprüft:** Installation über die Marketplace-Oberfläche und von GitHub, erst mit öffentlichem Repo möglich.

## HA-Abnahme (Karte 35, 2026-12-19)
Echtes HA Core 2026.12.2 (Python 3.14.3, macOS) in eigener Umgebung mit leerer Konfiguration, nur auf 127.0.0.1 und ohne Netzwerksuche. Weder Daniels HA noch der Voice PE waren beteiligt, nichts geflasht.
- **Aufbau:** VoicePort 0.1.0 aus `dist/voiceport.zip`, inhaltsgleich mit dem Quellordner. Das Gerät war die Dialogprobe (`firmware/probe/dialog.yaml`, ESPHome 2026.6.0) als Programm auf dem Rechner mit echten Fristen und `project.name` des Voice PE, eingebunden über die echte ESPHome-Integration. STT, TTS und Player waren Testattrappen. Der Player lud die Antwort per HTTP und spielte sie 5 s zum Schein ab, kein Ton.
- **Listener-Messung:** Eine Hilfsintegration zählte direkt in HA die VoicePort-Listener auf dem Ereignisbus, die Beobachter für Zustand und Registry sowie Tasks und Timer.

| Prüfung | Ergebnis |
| --- | --- |
| Installation von Hand, Neustart | geladen, keine Fehler, nur der übliche Hinweis auf eine eigene Integration |
| Einrichten | Eintrag angelegt. Falsches Gerät: `not_voice_pe`, zweiter Versuch: `already_configured`, unbekannter Player: `media_player_not_found` |
| Listener mit Player | 2 am Bus, 3 Beobachter, 0 Tasks, 0 Timer |
| Frage ohne Musik | Antwort bei 45 %, danach 22 %, Satellit bereit, Gerät meldet `finished` |
| Frage mit Musik | Pause, Antwort bei 45 %, dasselbe Medium an alter Stelle bei 22 % |
| Stopp am Gerät | Musik zurück, Gerät meldet `stopped` |
| Neu laden während der Antwort, danach 20-mal | Player wiederhergestellt, Listener unverändert |
| Deaktivieren | alles 0 |
| HA beenden während der Antwort | Player vor dem Ende wiederhergestellt. Das Gerät wurde dabei ebenfalls beendet, die Endmeldung ist hier daher nicht belegt |
| Neustart, Gerät aus | Eintrag geladen, Player und 45 % erhalten, Gerät verbindet sich später wieder |
| Player umbenannt, deaktiviert, wieder da | Eintrag folgt, Reparaturhinweis erscheint und verschwindet |
| Entfernen während der Antwort | Player wiederhergestellt, alles 0, Entität und Hinweise weg, ESPHome-Gerät bleibt |
| Frage ohne Integration | keine Wiedergabe, Gerät nach Ablauf der Frist wieder bereit |
| Voice PE in ESPHome entfernt und neu hinzugefügt | `setup_retry` mit 0 Listenern, nach „Neu laden“ antwortet er wieder |
| Entfernen über die Oberfläche, Ordner gelöscht, Neustart | alles 0, keine Meldung zu VoicePort im Protokoll |

- **Verbleibt absichtlich:** Nach dem Entfernen bleibt bis zum Neustart ein leeres Warteschlangenobjekt (`voiceport_queue`) ohne Listener. HA selbst merkt sich gelöschte Entitäten.
- **Datenschutz:** Im geprüften HA-Protokoll (VoicePort auf DEBUG, Rest INFO) stand keine TTS-Adresse. Der `recorder:`-Ausschluss aus der README wirkt: `esphome.voiceport_tts` fehlt in der Datenbank, `esphome.voiceport_stop` steht darin.
- **README korrigiert:** „Einstellungen > Werkzeuge > Aktionen“ statt „Entwicklerwerkzeuge“, „Über Link hinzufügen“, „Diagnosedaten herunterladen“. Am Code war keine Änderung nötig.
- **Nicht geprüft:** Installation über den Marketplace (nur Menü und Risikohinweis gesehen), echter Player, Ton, Sonos, HA OS.

## Releases
Was sich in welcher Version geändert hat, steht im [Änderungsverlauf](CHANGELOG.md).
- **Lizenz MIT:** Daniel hat die Wahl überlassen. Verträglich mit HA (Apache 2.0) und beiden ESPHome-Teilen (GPLv3, MIT), von GitHub erkannt und OSI-anerkannt. VoicePort enthält keinen Code dieser Projekte (Sichtprüfung). Pflichten für gebaute Firmware: firmware/README.md, „Lizenz“.
- **SHA-256:** Das GitHub-Repository nutzt SHA-256 als Git-Format. Klonen mit aktuellem Git geht ohne Zutun, ein neues lokales Repo braucht `git init --object-format=sha256`. Der Marketplace erkennt nur 40-stellige Commit-Kennungen als Commit (`utils/url.py`, `GIT_SHA`). Installation per Release-Tag ist davon nicht betroffen, die Auswahl eines einzelnen Commits vermutlich schon.
- **Nächstes Release:** Version in manifest.json und firmware/core.yaml heben, pushen, CI abwarten (samt „Firmware“), `python tools/package.py`, `gh release create <Version> dist/voiceport.zip dist/voiceport-firmware.zip`. Der Release-Ablauf ergänzt danach Abbild, Quellen und Lizenzen. Release-Texte sind auf Englisch.

## Gerätetest (Karte 36, 2026-12-19)
Voice PE mit VoicePort 0.1.0 (ESPHome 2026.6.0), HA 2026.12.2, Sonos One („C Büro 2“), Sprachlautstärke 20 %, HA-Cloud für STT und TTS. Gehört hat Daniel, Zeiten aus HA-Protokoll und Pipeline-Läufen.

| Fall | Ergebnis | Messung |
|---|---|---|
| Ohne Musik | in Ordnung | Antwort 14:12:06 bis 14:12:13, laut genug |
| Mit Musik | in Ordnung, Musik läuft weiter | Player bleibt `playing`. Ende der Frage erst nach 9,3 s Audio erkannt, ohne Musik 1,7 s |
| Pausierte Musik | in Ordnung, bleibt pausiert | Player bleibt `paused` |
| Abbruch per Taste | in Ordnung | Durchsage und Satellit enden 14:14:37 |
| Folgefrage, erster Versuch | fehlgeschlagen | siehe unten |
| Folgefrage, nach Änderung | in Ordnung | Antwort auf die Rückfrage erkannt (15:17:09), gleiche Konversation, Folgeantwort gespielt |
| Ausfall: VoicePort-Eintrag deaktiviert | in Ordnung, still, rote LED | Frage 15:18:37, keine Durchsage am Lautsprecher, Gerät nach 5,0 s wieder bereit. Eintrag seit 15:19:42 wieder aktiv |

- **Folgefrage:** Das Mikrofon öffnete von selbst mit derselben Konversation. Sprache kam erst nach 5,4 s, dann `stt-stream-failed`, rote LED. Vermutung, nicht belegt: Die Cloud-Erkennung bricht nach rund 5 s Stille am Anfang ab.
- **Ende einer Sonos-Ansage:** Mit `audioClipStatus` direkt am Lautsprecher gemessen: `DONE` 0,1 s nach der Länge der Datei (drei Läufe, WAV 2,89 s). Neu erzeugte TTS beginnt bis 0,9 s später. Die Zugabe von 3 s war also zu lang, jetzt 1 s. Im Nachtest schwankte das: Einmal meldete VoicePort das Ende 0,8 s vor `DONE`, einmal 0,4 s danach. Das Mikrofon kann also kurz vor dem Ende der Durchsage aufgehen. Im Test störte das nicht. Sicher wäre nur die Endmeldung des Lautsprechers.
- **Nicht geprüft:** Ausfall von Home Assistant oder des Players selbst, andere Player als Sonos, Rückweg zur Original-Firmware, ob die Stimme gezielt Stopp-Wort oder Wake Word auslösen kann (in den Testläufen kam es nicht vor).
- **Wake Word:** Nach dem Flashen gilt „Okay Nabu“, damals in HA nicht wählbar (firmware/audio.md, „Folgen ohne Player“, 2). Lösung: Karte 39.
- **Musik beim Zuhören:** VoicePort senkt oder pausiert die Musik nach dem Aktivierungswort nicht, das ist nicht vorgesehen. Folge ist das späte Ende der Frage. Daniel möchte sie beim Zuhören leiser, optional schaltbar: Karte 38, siehe unten.

## Musik beim Zuhören (Karte 38, 2026-12-19)
In Test-HA mit nachgebildetem Player und am Gerät mit Daniel geprüft (Messung am Ende des Abschnitts).
- **Ort:** ducking.py. `async_duck_while_listening` beobachtet die Satelliten-Entität, `PlayerDucking` ändert den Pegel. Eine Instanz je Player in `hass.data[DATA_DUCKING]`, gemeinsam für alle Einträge: Sonst hielte ein zweiter Satellit den gesenkten Pegel für den alten.
- **Schalter:** `entry.options["duck_music"]` (`CONF_DUCK_MUSIC`), bei neuen Einträgen an (Wunsch von Daniel, 2026-12-20). Einträge mit gewähltem Player behalten ihren Wert, ohne Wert gilt aus. Ändern lädt den Eintrag neu.
- **Auslöser:** Zustand `listening` des Satelliten, von HA ab Beginn der Spracherkennung bis zur Verarbeitung gemeldet. Jeder andere Zustand stellt zurück, auch Abbruch, Fehler und `unavailable`. Rückfragen sind ein neues `listening`. Spätestens nach 60 s kommt der Pegel zurück (`MAX_LISTENING`).
- **Pegel:** 30 % des alten Werts (`DUCK_FACTOR`), mindestens 1 %. Beispiel: 22 % wird 7 %. Auch bei Sonos per `volume_set`.
- **Unberührt:** Player spielt nicht, ist stumm, meldet keinen Pegel oder ist schon bei 1 %, kann `VOLUME_SET` nicht, ist eine HA-Gruppe oder hat einen angenommenen Zustand.
- **Vor der Antwort:** `async_release` läuft vor dem Erfassen des Players und wartet höchstens 10 s auf den alten Pegel, auch wenn ihn ein anderer Eintrag gesenkt hat. Gesenkt wird nur mit dem Lock der Warteschlange, also nie während einer Antwort. Hört danach noch ein zweiter Satellit zu, bleibt die Musik für ihn laut.
- **Benutzereingriff:** `VolumeWatch` wie bei der Rückkehr. Eine gewählte Lautstärke bleibt, eine Stummschaltung auch.
- **Fehler:** Zurückgestellt wird bis zu zweimal, jeweils mit 5 s Warten auf die Meldung des Players. Fällt der Player leise aus, folgt der Pegel nach seiner Rückkehr, höchstens 10 Minuten lang. Beim Beenden von HA wird ebenfalls zurückgestellt.
- **Grenzen:** Stürzt HA beim Zuhören ab, bleibt die Musik leise. Ebenso, wenn beide Versuche scheitern (Warnung im Protokoll). Musik, die erst während des Zuhörens startet, wird nicht gesenkt.
- **Nachweis:** `tests/test_ducking.py` (35 Fälle) für an, aus, keine Musik, Abbruch, Fehler, Benutzereingriff, Rückfrage, Antwort und zwei Satelliten.
- **Gerätetest (15:40 bis 15:42):** Sonos One, HA 2026.12.2, kurz nach einem Neustart von HA. Daniel: alles in Ordnung. Zeiten aus HA-Verlauf und Pipeline-Läufen, sie zeigen, wann HA den neuen Pegel meldet:

| Fall | Pegel | leiser nach `listening` | zurück nach dessen Ende |
|---|---|---|---|
| Erste Frage, Spracherkennung fehlgeschlagen (`stt-stream-failed`) | 10 → 3 → 10 % | 5,8 s | 3,1 s |
| Frage mit Musik, beantwortet | 23 → 7 → 23 % | 2,7 s | 1,5 s, 3,0 s vor dem Ende der Verarbeitung |
| Abbruch beim Zuhören | 10 → 3 → 10 % | 0,6 s | 0,5 s |
| Musik pausiert, zwei Läufe | unverändert 10 %, bleibt pausiert | | |

- **Ende der Frage:** Mit leiser Musik nach 5,5 s Audio erkannt (Karte 36 mit lauter Musik: 9,3 s). Je ein Lauf, andere Sätze, also nur ein Anhaltspunkt.
- **Am Gerät nicht belegt:** Rückfrage. In den ausgewerteten Läufen mit Musik gab es keine (`continue_conversation` war `false`). Sie löst dasselbe `listening` aus und ist automatisch getestet.
- **Offen für Karte 40:** Das Absenken war anfangs langsam und wurde mit jedem Lauf schneller. Ursache nicht untersucht, HA war gerade erst neu gestartet.

## Aktivierungswörter (Karte 39, 2026-12-19)
Beide Felder der ESPHome-Integration über `wake_words.py`, Erklärung in firmware/audio.md, „Aktivierungswörter“. Daniel wollte zwei Wörter wie im Original.
- **Vorversuch:** Ein eigenes Auswahlfeld in der Firmware war gebaut, geflasht, in HA wählbar und überstand einen Neustart des Geräts. Es ist verworfen und nicht mehr in der Firmware.
- **Eingespielt:** 16:55 HA neu gestartet, Voice PE mit der Firmware ohne das Feld geflasht. Beide Felder sind verfügbar („keins“ und drei Wörter), das Zusatzfeld ist aus HA verschwunden.
- **Zwei Wörter:** „Hey Jarvis“ und „Okay Nabu“ gewählt, das Gerät meldet beide als aktiv (`assist_satellite/get_configuration`).
- **Befund:** Waren die Felder vorher nie verfügbar, zeigte das erste „keins“, obwohl „Hey Jarvis“ aktiv war. `wake_words.py` fragt in diesem Fall jetzt ein zweites Mal, dann übernimmt ESPHome das aktive Wort. Nur automatisch getestet, in Daniels HA ab dem nächsten Neustart geladen.
- **Sprachtest (17:27 bis 17:28):** Nach dem Neustart des Geräts reagierten laut Daniel beide Wörter. HA zeigt dazu zwei beantwortete Anfragen am Voice PE. Die erste Frage verstand die Cloud-Erkennung falsch („This is“), die zweite richtig. Dazwischen öffnete das Gerät wegen der Rückfrage des Assistenten das Mikrofon, nach 2 s endete dieser Lauf.
- **Nicht am Gerät geprüft:** „keins“ im zweiten Feld und ob das zweite Wort „Assistent 2“ startet. Bei Daniel sind beide derzeit derselbe Assistent (EnhancedGPT, „Bevorzugt“), und HA protokolliert das gesprochene Wort nicht.

## Performance (Karte 40, 2026-12-19)
Vor den Änderungen: HA 2026.12.2, Assistent „EnhancedGPT“ (eigener Agent, leitet an OpenAI weiter), HA-Cloud für STT und TTS, Sonos One. Zeiten aus HA-Verlauf und protokollierten Aktionen, 12 beantwortete Anfragen von 14:11 bis 17:28.

| Abschnitt | Werte in s |
|---|---|
| Erkannte Frage bis fertiger Antworttext (`processing` bis `responding`) | 2,3 bis 9,4, Median 4,4 |
| `responding` bis Aufruf von `play_media` (11 Anfragen, einmal war VoicePort deaktiviert) | 0,08 bis 0,63 |
| `play_media` bis Annahme durch Sonos (dieselben 11) | 0,02 bis 0,85, zweimal 1,6 und 2,7 |
| Musik leiser: `listening` bis Aufruf von `volume_set` (3 Läufe) | unter 0,02 |
| Musik leiser: Aufruf bis Meldung des neuen Pegels in HA | 5,8, 2,7, 0,6 |

- **Engpass:** Der Agent. VoicePort wartet auf `TTS_END`, also auf den ganzen Text.
- **Streaming in HA:** Ab mehr als 60 Zeichen Antworttext meldet HA `tts_start_streaming` und die URL aus `RUN_START` liefert Ton, während der Text entsteht (`assist_pipeline/default_pipeline.py`, `STREAM_RESPONSE_CHARS`). HA-Cloud-TTS kann das. Das Original startet damit den internen Player, die VoicePort-Firmware wertet das Ereignis nicht aus. Aus dem Quellcode abgeleitet.
- **Musik leiser:** VoicePort ruft die Aktion sofort auf. Die Verzögerung liegt dahinter, bei Sonos oder bei der Rückmeldung an HA. Wann es hörbar leiser wird, ist noch nicht gemessen.
- **Folge für schnelleres Antworten:** `async_release` wartet vor jeder Antwort, bis HA den alten Pegel meldet (bis 10 s). Das fiel bisher nicht auf, weil der Agent länger brauchte.

**Messrunde vorher** (Daniel, 17:53 bis 17:56, sechs Fragen ohne Auffälligkeit). Quellen: `assist_pipeline/pipeline_debug`, protokollierte Aktionen, `audioClipStatus` und `playerVolume` direkt am Lautsprecher (nur gelesen). Sekunden, Uhren von Mac und HA auf etwa 0,2 s gleich.

| Frage | Text erkannt bis erstes Textstück | bis `tts_start_streaming` | bis Text fertig | `play_media` bis Ton an der Box | Text erkannt bis Ton |
|---|---|---|---|---|---|
| Uhrzeit, ohne Musik | 3,29 | entfällt (17 Zeichen) | 3,55 | 1,16 | 4,86 |
| Himmel, ohne Musik | 1,42 | 1,49 | 2,01 | 0,53 | 2,59 |
| Lichter, ohne Musik | 2,48 | 2,61 | 3,53 | 1,50 | 5,27 |
| Uhrzeit, mit Musik | 3,03 | entfällt | 3,27 | 0,58 | 4,05 |
| Himmel, mit Musik | 1,68 | 1,71 | 2,52 | 0,57 | 3,25 |
| Lichter, mit Musik | 2,70 | 2,78 | 3,02 | 1,85 | 5,08 |

- **Größter Anteil:** der Agent. Selbst die Uhrzeit braucht über 3 s, weil er dafür zwei Runden dreht.
- **Früher Start:** spart bei diesen kurzen Antworten rechnerisch höchstens 0,2 bis 1 s, bei langen mehr.
- **Musik leiser:** Die Box ändert den Pegel 24 bis 52 ms nach `volume_set`. HA meldet ihn erst 0,3 bis 1,0 s später. Die 5,8 s oben waren die Meldung, nicht der Ton.
- **Ende der Sprache:** In HA ist unter „Labs“ die neue Spracherkennung eingeschaltet (`stt_v2`, Soniox über Home Assistant Link, deckt Deutsch ab). Sie erkennt das Ende selbst (`requires_external_vad: false`). In allen sieben Läufen vom 2026-12-20 kam das Ende zusammen mit ihrem Text, nicht aus der „Sprechpausen-Erkennung“ (0,7 s bei „default“). Die frühere Schätzung, „aggressive“ spare 0,45 s, ist damit hinfällig. Daniel hat „aggressive“ abgelehnt. Wie lange nach dem letzten Wort das Ende erkannt wird, ist nicht gemessen.
- **`finished`** kam zwischen 0,89 s zu früh und 0,56 s zu spät gegenüber dem echten Ende an der Box.

**Maßnahmen**

| Maßnahme | Ort | Aktiv |
|---|---|---|
| Antwort schon bei `tts_start_streaming` übergeben (firmware/audio.md, „Früher Start“) | Firmware | seit 2026-12-19, 18:10 |
| Einfache Befehle beantwortet HA selbst: Assistent „EnhancedGPT schnell“ mit `prefer_local_intents`, sonst gleich | HA, nur Voice PE | seit 2026-12-19, 18:10 |
| Vor einer Ansage nicht mehr auf die Meldung des alten Pegels warten, nur auf die Annahme (`async_release`) | Integration | erst nach Installation und HA-Neustart |
| Ende der Antwort ab dem ersten Ton aus HA zählen statt ab der Annahme (`audio_since`) | Integration | erst nach Installation und HA-Neustart |

- **Bis dahin:** Bei langen Antworten kann `finished` durch den frühen Start etwas früher kommen als vorher. Bei einer Rückfrage könnte das Mikrofon öffnen, während die Box noch spricht.
- **Grenze von `prefer_local_intents`:** Zustandsfragen und „Spiele …“ gehen weiter an den Agenten.
- **Nicht geprüft:** Verhalten der Sonos, wenn der Ton mitten in der Antwort stockt.
- **Nachweis am Rechner:** 479 Tests, Dialogprobe ohne Fehler. Sie fand einen verlorenen Stopp kurz vor dem Ende des Agenten, behoben.

**Messrunde nachher, Teil 1** (Daniel, 2026-12-20, 08:25 bis 08:27, ohne Musik, je eine Messung). Verglichen wird „Text erkannt bis Aufruf von `play_media`“. Den Ton an der Box hat der Mitschnitt nicht erfasst, er lief nicht mehr.

| Frage | vorher | nachher | Grund |
|---|---|---|---|
| Uhrzeit | 3,70 s | 1,43 s | HA antwortet selbst |
| Himmel | 2,06 s | 1,89 s | Übergabe 0,49 s vor `TTS_END`, der Agent brauchte bis zum ersten Text 0,25 s länger als vorher |

- **Früher Start am Gerät:** ein Auftrag, `finished` nach 14,5 s, danach bereit.
- **Echo Show 8 als zweiter Satellit:** Beide Geräte hören dasselbe Aktivierungswort. Einmal gewann der Echo Show und beantwortete die Frage, HA verwarf die Anfrage der Voice PE (`duplicate_wake_up_detected`).

**Messrunde nachher, Teil 2** (Daniel, 2026-12-20, 08:27 bis 08:31, je eine Messung, Lichter und Himmel mit Werten von 2026-12-19 verglichen). Sekunden, mit Ton an der Box.

| Frage | Text erkannt bis Ton, vorher | nachher | Übergabe vor `TTS_END` | `play_media` bis Ton |
|---|---|---|---|---|
| Lange Geschichte (4129 Zeichen), ohne Musik | nicht gemessen | 1,60 | 5,47 | 0,66 |
| Lichter, ohne Musik | 5,27 | 5,14 | 0,26 | 1,25 |
| Himmel, mit Musik | 3,25 | 2,16 | 0,22 | 0,77 |
| Lichter, mit Musik | 5,08 | 4,69 | 0,23 | 1,91 |

- **Früher Start:** lohnt sich bei langen Antworten (über 5 s), bei kurzen 0,2 bis 0,5 s. Der Rest der Unterschiede schwankt mit dem Agenten.
- **Lichter:** weiter am langsamsten, der Agent braucht 2,6 bis 3,8 s bis zum ersten Text.
- **Stopp:** Aktivierungswort stoppte drei Antworten, darunter die Geschichte. Die Box verstummte 16 bis 53 ms nach dem Abbruch durch VoicePort.
- **Musik leiser:** 13 bis 20 ms nach `volume_set`, lauter 44 bis 295 ms.
- **`finished`** kam mit der alten Integration 0,32 und 0,97 s zu früh. Das behebt `audio_since`, sobald die neue Integration läuft.
- **Uhrzeit mit Musik:** nicht gemessen, einmal wurde „Spätestens.“ erkannt.
- **Protokoll:** keine Meldungen von VoicePort.

**Ohne Pause nach dem Aktivierungswort sprechen** (Frage von Daniel, 2026-12-20, nur geprüft, nichts geändert)
- Dafür sorgt nicht Soniox, sondern „Next-generation voice“ in HA Labs. Bei Daniel eingeschaltet, `voice_support` ist geladen. Die Funktion braucht die Beta-Firmware des Voice PE.
- VoicePort baut auf 26.9.0 und ESPHome 2026.6.0 auf. Dort spielt das Gerät den Aktivierungston, wartet 300 ms und nimmt erst dann auf. Was vorher gesagt wird, fehlt.
- Ab ESPHome 2026.12.0 hält `wake_word_audio` (in der Basis 26.12.0, Vorabversion: 1500 ms Puffer) den Ton rund um das Wort vor. Aktivierungston und Wartezeit entfallen dann.
- **Nötig:** Basis 26.12.0 und ESPHome 2026.12.1 übernehmen, `dialog.h` (geschützte Felder), `wake_words.py` und die Proben prüfen, flashen.
- **Risiko:** Vorabversion. Laut home-assistant/core, Issue 197655, wird ein echtes „Okay Nabu“ mit 26.11.0 gelegentlich abgelehnt.

**Umgesetzt am 2026-12-20** (mit Daniels Ja): Basis 26.12.0, ESPHome 2026.12.1, um 08:45 geflasht.
- **Am Rechner:** Dialogprobe 54 von 54, davon fünf neue für Antworten, die beim Schließen des Mikrofons eintreffen. Protokollprobe ohne Fehler, 479 Tests.
- **Am Gerät:** verbunden, Aktivierungswörter, Assistenten und Empfindlichkeit erhalten. Geräteprotokoll: „Wake word audio requested“ und „Buffering wake word audio“. Sprachtest siehe unten.
- **Nebenwirkung:** Music Assistant führt den Voice PE zusätzlich als neuen Player (`media_player.wz_ha_voice_pe_2`), der bisherige besteht weiter.
- **Zurück:** Die vorige Firmware liegt auf Daniels Mac in `firmware/build/vor-26.12/`, der Quellstand ist Commit 353db96.

**Sprachtest mit Daniel, 2026-12-20, 08:47 bis 08:49:** Die ersten zwei bis drei Versuche blieben ohne Antwort, danach funktionierte alles.
- **Ursache:** Bei den ersten beiden Versuchen lag nach 3,0 und 2,0 s noch kein Prüfergebnis von „Voice Support“ vor, das Gerät brach ab (`satellite_aborted`). Es waren die ersten Prüfungen überhaupt, vorher meldete die App immer „not checked“. Danach dauerte die Prüfung 0,69 bis 1,31 s. Vermutlich braucht die App beim ersten Mal länger, belegt ist das nicht. Zum dritten Versuch (08:47:42) gibt es keine Ereignisse, seine Ursache ist offen. Abgelehnt wurde kein Aktivierungswort.
- **Gemessen:** fünf Dialoge, alle Fragen richtig erkannt. Uhrzeit: Text erkannt bis `play_media` 0,04 bis 0,07 s, mit „Okay Nabu“ zur leisen Musik 0,80 s. Stopp der Geschichte per Aktivierungswort funktioniert.
- **Behoben:** Das Gerät wartet jetzt 5 s statt 2 s, HA antwortet dann auch ohne Prüfergebnis. Gebaut und am selben Tag geflasht. Der Fall einer langsamen Prüfung ist mit der neuen Firmware noch nicht vorgekommen.

## Assistent schneller (P1, 2026-12-20)
Nur Home Assistant, keine Firmware. Gemessen ohne Sprache mit `conversation.process`, Zeit bis zum fertigen Text in s, beide Agenten abwechselnd. Details und Rückweg im lokalen Änderungslog.

| Frage | bisheriger Agent | neu |
|---|---|---|
| Lichter | 4,25 bis 5,94 | 0,11 bis 1,17, HA antwortet selbst (Satzauslöser) |
| Himmel | 2,16 bis 3,56 | 2,01 bis 2,76, „OpenAI schnell“ ohne Websuche; mit Websuche 1,94 bis 10,4, kein belegter Vorteil |
| Temperatur | 2,84 bis 3,97 | 2,37 bis 2,98, „OpenAI schnell“ ohne Websuche |

- **Aktiv:** nur der Satzauslöser. „OpenAI schnell“ ist angelegt, aber nicht zugeordnet. Der Assistent des Voice PE läuft über Video Assist, dessen Ersatz-Agent für alle Assistenten gilt. Direkt zugeordnet gingen Video-Befehle verloren.
- **„Priority“ bei OpenAI:** kein Vorteil in einem Durchlauf, wieder aus.
- **Störgröße:** Der Server war ab etwa 09:59 ausgelastet, HA reagierte bis zu 2,5 s verzögert. Agentenvergleich bei freiem Server wiederholen.
- **Sprachtest mit Daniel, 10:37 und 10:38, Server zu 96 bis 99 % ausgelastet:** „langsam“.
  - Versuch 1: richtig erkannt, HA antwortete selbst in 0,66 s. Text erkannt bis `play_media` 1,02 s. Davor: Prüfung des Aktivierungsworts 3,5 s ohne Ergebnis (`timed_out`), Text erst 7,9 s nach dem Start.
  - Versuch 2: nur „Lichter sind an.“ erkannt, ging deshalb an OpenAI, 13,9 s bis zum Text. Prüfung wieder `timed_out` (2,9 s). Der Satzauslöser nimmt „welche“ seit 10:42 als optional.
  - Versuch 3: nach 3,8 s abgebrochen, der Start allein brauchte 3,6 s.
  - Vergleich: Am Morgen dauerte die Prüfung 0,69 bis 1,31 s. Start des Tons an der Box nicht gemessen.
- **Offen:** Sprachtest bei freiem Server.

## Rückweg zur Original-Firmware (Z5, 2026-12-20)
An Daniels Voice PE, von VoicePort (Abbild aus Karte 41, mit eigenen WLAN-Daten gebaut) auf 26.9.0, mit dem offiziellen Installationsprogramm im Browser. Daniel hat geflasht, danach wurde Home Assistant über seine Schnittstelle geprüft. Kein Neustart von Home Assistant.
- **Klappt:** Version 26.9.0 (ESPHome 2026.6.0) gemeldet, Gerät und bisherige Entitäten erhalten, der Voice PE antwortet selbst (Daniel), der Player von VoicePort blieb still.
- **WLAN:** im Browser eingegeben. „Erase User Data“ ist nur ein Angebot nach der Installation und wurde nicht benutzt.
- **Verschlüsselung:** Home Assistant ließ bestätigen, dass die Verschlüsselung entfernt wurde. Danach stand wieder ein Schlüssel im Konfigurationseintrag, und das Gerät meldete nicht mehr, dass es auf einen wartet.
- **Auf Standard:** Aktivierungswort „Okay Nabu“, Empfindlichkeit „Slightly sensitive“, Lautstärke 50 %. Erhalten: Assistenten, Name, Bereich, Sprachlautstärke und Player von VoicePort.
- **Nicht geprüft:** Rückweg vom veröffentlichten Abbild, 2026.9.2 mit `esptool` zurückspielen, Installation mit gelöschtem Speicher.

## Veröffentlichtes Abbild am Gerät (2026-12-20)
An Daniels Voice PE, direkt nach dem Rückweg, ausgehend von 26.9.0. Daniel hat die Integration über den Marketplace auf 0.9.0 aktualisiert, Home Assistant neu gestartet und nach Anleitung geflasht.
- **Klappt:** Der Voice PE meldet 0.9.0 (ESPHome 2026.12.1) mit der Bauzeit des veröffentlichten Abbilds, es ist also kein selbst gebautes. VoicePort erkennt die Firmware, die Verbindung hat wieder einen Schlüssel, Player und Sprachlautstärke sind unverändert. Daniel: funktioniert wie es soll.
- **Einstellungen:** Empfindlichkeit und Lautstärke standen noch auf den Standardwerten der Original-Firmware und wurden von Hand neu gesetzt.
- **Nicht geprüft:** WLAN-Einrichtung über Bluetooth, Installation mit gelöschtem Speicher, Windows und Linux. Ob das WLAN bei diesem Schritt erneut einzugeben war, ist nicht festgehalten.

## Vergleich mit hass-tts-relay (R1 bis R10, 2026-12-20)
Daniel: alles aus dem Vergleich umsetzen außer R11 (ein Modus ohne unsere Firmware). [hass-tts-relay](https://github.com/charludo/hass-tts-relay) steht unter der AGPL-3.0, deshalb wurden nur Ideen und kein Code verwendet. Die folgenden Abschnitte gehören dazu.
- **Quellen:** Code von HA Core 2026.12.2, ESPHome 2026.12.1 und pysqueezebox 0.14.0.
- **Keine Änderung der Firmware:** Das Gerät erfährt von HA nicht, was der Assistent getan hat, nur den Text. Die Integration kann es lesen, siehe „Antwortregeln“.
- **Geprüft:** automatische Tests, hassfest aus Core 2026.12.2 ohne Befund und ein Test-HA mit den echten Teilen `assist_pipeline`, `conversation` und `intent_script` (englische Sätze). Nichts davon an einem echten Player oder am Voice PE.

## Stopp bei Sonos (R4, 2026-12-20)
- **Ort:** `async_watch_cancel_button` in target.py, der Dialog in repairs.py. Hinweis `sonos_cancel_disabled_<entry_id>`, behebbar.
- **Wann:** Der gewählte Player gehört zur Integration `sonos`, und seine Taste zum Abbrechen wurde von der Integration deaktiviert. Hat der Benutzer sie deaktiviert, gibt es keinen Hinweis.
- **Wirkung:** Nach der Bestätigung wird die Taste im Entitätsregister aktiviert. HA lädt den Sonos-Eintrag nach 30 s selbst neu.
- **Ignorierte Hinweise:** Der Hinweis wird beim Entladen nicht gelöscht, sonst käme ein ignorierter mit jedem Neuladen wieder. Er verschwindet mit dem Eintrag, mit einem anderen Player oder sobald die Taste aktiv ist.
- **Manifest:** `repairs` und `http` sind Abhängigkeiten, weil hassfest sie nicht zu denen zählt, die man ohne Angabe nutzen darf.

## Aktion Stopp (R5, 2026-12-20)
- **Ort:** `voiceport.stop` in services.py, registriert in `async_setup`. Automationen bleiben so gültig, während ein Eintrag nicht geladen ist.
- **Wirkung:** Bricht laufende und wartende Aufträge ab wie ein Stopp am Gerät und kehrt zurück, wenn die Player wiederhergestellt sind, spätestens nach 30 s (`STOP_TIMEOUT`). Das Gerät erhält `stopped`, es hört nach einer Frage also nicht wieder zu.
- **`device_id`:** Optional, ein oder mehrere Voice PE. Ein unbekannter oder nicht geladener ist ein Fehler, dann wird nichts gestoppt.

## Gleiche Ansage (R6, 2026-12-20)
- **Ort:** `async_play_once` in repeats.py, aufgerufen, während der Player reserviert ist.
- **Erkennung:** Jeder Voice PE bekommt eine eigene Adresse, deshalb wird der SHA-256 des Tons verglichen. HA erzeugt denselben Text nur einmal und liefert beide aus dem Zwischenspeicher. Geladen wird der Ton ohnehin, um die Länge zu messen.
- **Bedingungen:** anderes Gerät, derselbe Player, beide innerhalb von 5 s eingegangen, und die erste wurde gespielt oder gestoppt. Nach einem Fehler wird die zweite gespielt. Gelingt der Vergleich nicht innerhalb von 5 s, ebenfalls.
- **Meldung:** Das zweite Gerät erhält die Endmeldung des ersten, ohne `playing`. Verglichen werden nie Antworten auf Fragen, nur Ansagen, die keinen Pipeline-Lauf haben.
- **Grenze:** Eigene Medien, die HA je Gerät umwandelt, können sich in den Bytes unterscheiden. Dann sind sie zweimal zu hören.

## Antwortregeln (R1 und R2, 2026-12-20)
- **Ort:** `async_find_run` und `async_choose_reply` in rules.py. Optionen `not_understood` und `confirmation` mit `speak` (Standard), `sound` oder `silent`.
- **Quelle des Ergebnisses:** `hass.data["assist_pipeline"].pipeline_debug`, die letzten 10 Läufe je Pipeline, dieselben Daten wie in der Debug-Ansicht von HA. Den Lauf findet der Pfad der Antwort-Adresse in `run-start`, das Ergebnis steht in `intent-end`. Es wird nur gelesen, und zwar beim Eintreffen des Ereignisses. Fehlt etwas oder sieht es anders aus, wird gesprochen.
- **Nicht erkannt:** nur `no_intent_match`. Andere Fehler nennen einen Grund, den der Benutzer hören soll.
- **Bestätigung:** `action_done` mit mindestens einem Ziel und keinem fehlgeschlagenen. Ohne Ziel ist der Text das Ergebnis (Uhrzeit, Timer).
- **Nur was HA selbst erledigt hat** (`processed_locally`), und keine Rückfrage. Ein Sprachmodell meldet jede Antwort als erledigt. Mit so einem Agenten gehen nicht erkannte Sätze an ihn, `no_intent_match` kommt dort also nie vor.
- **Karte:** `type: voiceport`, `title: silent` hält eine Antwort still, auch ohne Option.
- **Lange Antworten,** die früh beginnen, haben noch kein Ergebnis und werden gesprochen.
- **Meldung:** Eine stille Antwort erhält `stopped`, nicht `finished`, damit das Gerät nicht wieder zuhört. Die LED wird nicht rot.
- **Nachweis mit dem echten Agenten:** „turn on ...“ und „set ... volume to 40%“ ergaben eine Bestätigung, Unsinn `no_intent_match`, ein unbekanntes Gerät `no_valid_targets`, die Uhrzeit kein Ziel, „is ... on“ `query_answer` und eine Karte aus `intent_script` Stille.

## Töne (R3, 2026-12-20)
- **Ort:** sounds.py. `SoundView` liefert `/api/voiceport/sounds/<name>` aus, `async_get_sound_url` nimmt den Host der ersetzten Antwort, weil der Player ihn erreicht.
- **Eigene Dateien:** `<config>/voiceport/sounds/confirm` und `error`, als `.mp3` oder `.wav`, MP3 zuerst. Nur diese Formate spielt Sonos als Ansage. Gesucht wird bei jeder Verwendung, Neuladen ist also nicht nötig.
- **Eingebaut:** je zwei erzeugte Töne (0,28 s, WAV mit 24 kHz). Keine fremden Tondateien, also keine Lizenzfrage.
- **Ohne Anmeldung:** Der Player kann sich nicht anmelden. Ausgeliefert werden nur die festen Namen, andere Dateien oder Pfade außerhalb des Ordners sind nicht erreichbar.

## Lautstärkebefehle (R7, 2026-12-20)
- **Befund:** Es gab ein Rennen. Der Zustand wechselt auf `processing`, VoicePort setzt den alten Pegel, und HA führt den Befehl etwa 20 ms später aus. Der Player meldet den alten Pegel aber erst nach 0,5 bis 3 s (Karte 38, Karte 40). „10 % leiser“ wurde deshalb vom gesenkten Pegel aus berechnet, oder der alte Pegel kam nach dem Befehl an und überschrieb ihn.
- **Lösung:** `async_listen_for_commands` in volume_command.py liest `HassSetVolume` und `HassSetVolumeRelative` mit ihrem Ergebnis aus dem Chatprotokoll von `conversation`, das HA und Sprachmodelle füllen. `PlayerDucking.async_repeat` wendet den Befehl noch einmal an, auf den alten Pegel.
- **Wann:** solange der Pegel gesenkt ist oder bis 2 s nach seiner Rückkehr (`COMMAND_WINDOW`), nur für diesen Player und einmal je Befehl. Eine zweite Entität desselben Lautsprechers zählt auch, wenn eine der beiden zu Music Assistant gehört und beide dieselbe eindeutige ID haben (`async_is_same_speaker`). In Daniels HA ist nur die Sonos-Entität für den Assistenten freigegeben, während Music Assistant spielt. Sonst stimmt der Befehl von HA.
- **Schritte („up“, „down“):** erst der alte Pegel, dann `volume_up` oder `volume_down`, denn nur der Player kennt seine Schrittweite.
- **Verworfen:** früher aus der Firmware zurückstellen. Das Ende erkennt meist die Spracherkennung selbst, es gäbe also kaum Vorsprung. Methoden des Players zu verändern war von Anfang an ausgeschlossen.
- **Nachweis:** `tests/test_volume_command.py` mit später Meldung, und der echte Agent, dessen Chatprotokoll alle drei Arten von Befehlen lieferte. Nicht geprüft: andere Wege zur Lautstärke, etwa eigene Skripte.

## Sonos senkt die Musik selbst (R8, 2026-12-20)
- **Ort:** `_async_start_clip` in ducking.py, Option `duck_with_announcement`, ab Werk aus.
- **Ablauf:** 15 s Stille als Ansage, sobald das Zuhören beginnt, beendet mit der Taste zum Abbrechen. Die Lautstärke des Lautsprechers wird nie verändert.
- **Bedingungen:** Nur Sonos und nur mit aktivierter Taste. Ohne sie, oder wenn Sonos die Ansage ablehnt, wird wie üblich die Lautstärke gesenkt.
- **Offen:** Wie schnell die Taste die Stille beendet und ob die Antwort danach ohne Lücke beginnt. Davon hängt ab, ob sich die Option lohnt. Das braucht einen echten Sonos-Lautsprecher, direkt gewählt und nicht über Music Assistant.

## Weitere Player (R9, 2026-12-20)
Nur gelesen und mit nachgebildeten Playern getestet. Der Vergleich verlangte vorher einen Test von Lautstärke und Fortsetzung. Er fehlt noch, die README sagt das.
- **Squeezebox:** `play_media` mit `announce: true`, Typ `music`, `extra.announce_volume` über 0 bis 1. pysqueezebox sichert Playlist, Position, Lautstärke und Einschaltzustand, wartet auf `stop` und stellt alles wieder her. Erst dann kehrt die Aktion zurück, `finished` wird also wie bei Music Assistant gemeldet. Eine pausierte Playlist bleibt pausiert.
- **Stopp bei Squeezebox:** Ein Abbruch der Aktion würde die Wiederherstellung auslassen. VoicePort sendet deshalb `media_stop`, wartet auf die Aktion (höchstens 30 s) und meldet erst dann `stopped`.
- **ESPHome:** Nur bei aktivem Medium und mit `PAUSE` zusammen mit `MEDIA_ANNOUNCE`. ESPHome meldet `PAUSE` beim Player `speaker` nur mit getrennten Pipelines für Medien und Ansagen. Mit einer einzigen würde die Ansage das Medium ersetzen.
- **ESPHome, Grenzen:** keine Lautstärke für eine einzelne Ansage und kein Abbruch. Ist der Player stumm, entfällt die Antwort. Ohne aktives Medium gilt `PLAY`, mit der Sprachlautstärke.
- **Vor jeder Ansage** muss der alte Pegel gemeldet sein, sonst stellte Squeezebox den gesenkten wieder her und ESPHome spräche in ihm.

## Gerätetest von 0.10.0 (2026-12-20, ab 19:29)
HA 2026.12.3, Firmware 0.9.0, Player: Music Assistant auf einem Sonos-Lautsprecher, Sprachlautstärke 20 %. Aus den aufgezeichneten Aktionen von HA und dem, was Daniel gehört hat.
- **Ton statt Bestätigung:** Licht eingeschaltet, `confirm.wav` gespielt, `finished` nach 0,8 s.
- **„Leiser“ bei laufender Musik:** von 36 auf 11 % gesenkt, danach 26 %. Die Antwort kam gesprochen, vermutlich weil ein Sprachmodell geantwortet hat.
- **`voiceport.stop` während einer langen Antwort:** Das Gerät erhielt nach 2 ms `stopped`, der Lautsprecher sprach aber weiter. Music Assistant kann eine Ansage nicht abbrechen, und die Sonos-Taste beendet nur Ansagen, die Home Assistant selbst gestartet hat. Mit der Sonos-Entität als Player verstummte die Antwort sofort: `voiceport.stop`, die Taste und `stopped` innerhalb von 25 ms (19:33, Musik pausiert).
- **Grenzen dieses Tests:** Das Sprachmodell brauchte für „leiser“ 3 s, die alte Lautstärke war also längst gemeldet und der wiederholte Befehl nicht nötig. Nicht geprüft: Absenken per Ansage, Aktivieren der Taste über den Reparaturhinweis (sie war schon aktiv), dieselbe Ansage auf mehreren Geräten.

## Update im Marketplace (D4, 2026-12-20)
Quellen: `components/marketplace` in HA 2026.12.2 (`base.py`, `update.py`, `repositories/integration.py`) und die Texte von `home-assistant-frontend` 20261125.5, das diese Version festlegt, in beiden Sprachen.
- **Neue Version finden:** Installierte Repositorys außerhalb des Katalogs werden beim Start und dann alle 48 Stunden geprüft, und nur mit verbundenem GitHub-Konto. „Informationen aktualisieren“ im Dreipunktmenü prüft sofort. Ohne diesen Hinweis scheint ein Update nach einem Release bis zu zwei Tage lang zu fehlen.
- **Nach dem Update:** Der Marketplace legt den Reparaturhinweis „Neustart für VoicePort erforderlich“ an, weil der geladene Code bis zum Neustart weiterläuft.
- **Vorabversionen** werden nur nach „Vorabversionen einschließen“ im selben Menü angeboten.
- **In Daniels HA:** Das Update auf 0.9.0 lief über den Marketplace ([Veröffentlichtes Abbild am Gerät](#veröffentlichtes-abbild-am-gerät-2026-12-20)). Am 2026-12-20 um 20:12, 8 Minuten nach dem Release von 0.10.1, nannte die Update-Entität noch 0.9.0 als neueste Version, installiert war die Vorabversion 0.10.0. Das entspricht dem Code.
- **Nicht geprüft:** der beschriebene Weg Klick für Klick in der Oberfläche. Das Update auf 0.10.1 ist die Gelegenheit dafür.

## Standardkatalog von HACS (D3, 2026-12-20)
Quellen: [Include default repositories](https://www.hacs.xyz/docs/publish/include/), die Vorlage für Pull Requests und die Prüfungen (`scripts/check/`) von [hacs/default](https://github.com/hacs/default), alles gelesen am 2026-12-20. Der Katalog speist auch den Marketplace.

| Voraussetzung | Status |
| --- | --- |
| Lässt sich als eigenes Repository hinzufügen | erfüllt, in Daniels HA so installiert |
| Öffentlich, nicht archiviert, Beschreibung, Topics, Issues | erfüllt, über die GitHub-API gelesen |
| Lizenz von GitHub erkannt und OSI-anerkannt | erfüllt, MIT |
| HACS Action ohne Fehler und ohne `ignore` | erfüllt für 0.10.1: [Lauf](https://github.com/ringind/voiceport/actions/runs/50667118754) |
| hassfest ohne Fehler | erfüllt für 0.10.1: [Lauf](https://github.com/ringind/voiceport/actions/runs/50667119402) |
| Vollständiges Release nach bestandenen Actions | erfüllt, [0.10.1](https://github.com/ringind/voiceport/releases/tag/0.10.1). Derselbe Inhalt hatte vorher im Pull Request beide Actions bestanden |
| Symbol in `brand/`, gültiges Manifest und `hacs.json` | erfüllt, `tests/test_hacs.py` und `tests/test_manifest.py` |
| Domain nicht in HA Core | erfüllt, `voiceport` gibt es im Entwicklungszweig nicht |
| Eingereicht vom Eigentümer, nicht von einer Organisation, aus einem eigenen Branch eines Forks | erfüllt, dort automatisch geprüft |

- **Änderung in `hacs/default`:** eine Zeile in der Datei `integration`, `"ringind/voiceport"` zwischen `rine77/homeassistantedupage` und `rinyakok/homeassistant_idokep`. Die Liste ist ohne Rücksicht auf Groß- und Kleinschreibung sortiert.
- **Pull Request:** Titel „Adds new integration [ringind/voiceport]“. Die Vorlage vollständig ausfüllen, sonst wird er geschlossen. Kein Review anfordern.
- **Wartezeit:** HACS spricht von Monaten. 682 Pull Requests waren offen und bereit zur Prüfung, der älteste vom 2026-10-02. Einige vom 2026-12-13 wurden nach fünf Tagen übernommen.
- **SHA-256 als Git-Format** ist im Code kein Hindernis: Der Katalog nutzt den Release-Tag, der Commit wird nur gekürzt angezeigt. Ein anderer Fall ist nicht bekannt, bewiesen ist es also nicht.
- **Eingereicht** am 2026-12-20 mit Daniels Ja: [hacs/default 16859](https://github.com/hacs/default/pull/16859). Alle automatischen Prüfungen dort bestehen, die Durchsicht steht aus.

## CI: Beta von Home Assistant (T1, 2026-12-20)
- **Ort:** `.github/workflows/beta.yml`, täglich 05:23 UTC und von Hand, Befehle wie in `tests/README.md`. Läuft auf GitHub erst, wenn er im Hauptbranch liegt.
- **Version:** Die neueste auf PyPI. `>=0b0` erlaubt Vorabversionen nur für diese beiden Pakete. Geprüft mit dem Stand von PyPI kurz vor 2026.12.0 (`--exclude-newer`): 2026.12.0b7 wird gewählt, alle anderen Pakete sind stabil. Zwischen den Betas läuft die neueste stabile Version.
- **Extra `bluetooth` (2026-12-21):** Der erste geplante Lauf schlug in jedem Test fehl: habluetooth 10.0.1 hat kein `recover_adapter` mehr, das die Bluetooth-Fixture von `pytest-homeassistant` ersetzt. Ohne das Extra legt nichts habluetooth fest, also kam die neueste Version. Das Extra legt die Versionen fest, die HA selbst nutzt (2026.12.3: habluetooth 7.2.1). Damit bestehen am Rechner alle 828 Tests.
- **Blockiert nichts:** kein Lauf bei Push, Pull Request oder Release. Schlägt er fehl, schickt GitHub eine E-Mail.
- **Interna:** Die Tests für `rules.py` und `volume_command.py` nutzen Nachbildungen und würden eine Änderung in HA nicht bemerken. `tests/test_ha_internals.py` sucht deshalb die Namen, die sie lesen, im Quellcode von HA, wie es `test_method_of_home_assistant` für `wake_words.py` schon tut. Er bemerkt umbenannte oder entfernte Namen, keine geänderte Bedeutung.
- **Nachweis:** Am 2026-12-20 bestehen am Rechner alle Tests mit 2026.12.3, bis auf den für die festgelegte Version, der ausgelassen wird. Auf GitHub noch nicht gelaufen.

## CI: Dialogprobe (T3, 2026-12-20)
- **Ort:** `.github/workflows/probe.yml`, bei Änderungen an `firmware/` oder am Workflow, montags 05:41 UTC und von Hand. Befehle wie in [firmware/audio.md](firmware/audio.md), ein Test vergleicht sie.
- **Nicht Teil von `firmware.yml`:** Den ruft `release.yml` auf. Die Probe hängt an echten Zeitgrenzen von 1,5 bis 3 s, ein langsamer Rechner bei GitHub könnte sonst ein Release aufhalten.
- **Änderungen an der Probe:** Sie wartet bis zu 10 s auf den Start des Programms und auf die LED beim frühen Start. Auf GitHub kam deren Meldung manchmal knapp nach der Prüfung an, die ersten Läufe schlugen deshalb fehl, obwohl das Gerät alles richtig machte. Schlägt die Probe fehl, zeigt der Job das Ende des Programmprotokolls. Die Firmware selbst ist unverändert.
- **Nachweis:** Die Befehle des Workflows in einer sauberen Kopie am Rechner (macOS): 70 von 70 Prüfungen, 48 s mit Kompilieren. Ohne laufendes Programm schlägt sie wie gewünscht fehl.
- **Linux:** läuft auf GitHub seit dem Pull Request zu dieser Änderung. Die Protokollprobe (`check.py`) besteht ebenfalls, läuft aber weiter nur am Rechner.

## Ausgabe-Player (N3, 2026-12-20)
- **Ort:** selection.py und select.py. Optionen `more_media_players` (Liste) und `selected_media_player`, das die Entität ohne Neuladen schreibt, wie die Sprachlautstärke. Wird der gewählte Player nicht mehr angeboten, gilt `media_player`. Ein anderer `media_player` in den Optionen setzt die Auswahl zurück.
- **Entität:** nur ab zwei Playern, sonst wird sie aus dem Register entfernt. Zur Auswahl stehen Entitäts-IDs, weil Namen nicht eindeutig sind (Sonos und Music Assistant).
- **Fest während einer Frage:** von `listening`, bis der Satellit `idle`, `unavailable` oder `unknown` ist. So spricht auch der Player, dessen Musik gesenkt wurde. Ansagen ohne Frage davor nehmen sofort die Auswahl.
- **Umbenannte oder fehlende Player:** Einer Umbenennung wird in allen Optionen gefolgt. Jeder wählbare Player hat einen eigenen Reparaturhinweis, wenn er fehlt. Die Sonos-Taste wird für einen Lautsprecher nach dem anderen angeboten.

## Weitere Player beim Zuhören (N4, 2026-12-20)
- **Ort:** Option `duck_media_players`, unabhängig von `duck_music`. Je Player derselbe Code wie beim Ausgabe-Player. Wiederherstellen, Änderungen des Nutzers und mehrere Voice PE gehen deshalb genauso.
- **Zustand `on`:** zählt auch als hörbar, weil viele Fernseher nichts anderes melden.
- **Derselbe Lautsprecher doppelt:** Gehören zwei Entitäten zu einem Lautsprecher (`async_is_same_speaker`), wird nur die erste gesenkt. Die zweite würde sonst die gesenkte Lautstärke für die alte halten.
- **Bis zum Ende der Antwort (N4b, Daniel, 2026-12-21):** Nur beim Zuhören war zu kurz: Am Gerät hatte der Sonos-Lautsprecher nach 2 bis 4 Sekunden wieder seine alte Lautstärke und meldete die gesenkte nicht einmal. Jetzt bleiben sie leise, bis der Satellit `idle`, `unavailable` oder `unknown` ist, höchstens 5 Minuten (`MAX_HOLD`). Der Ausgabe-Player kehrt weiter zurück, wenn das Zuhören endet, weil seine Lautstärke für die Antwort zählt.
- **Lautstärkebefehle:** Ein Befehl wie „Fernseher leiser“ während der Frage trifft auf die gesenkte Lautstärke. VoicePort beendet dann das Absenken dieses Players und wendet den Befehl auf seine alte Lautstärke an (`async_repeat`), wie beim Ausgabe-Player. Auch wenn in dem Moment ein anderer Satellit zuhört.
- **Nach einem Absturz von HA beim Zuhören** bleiben alle gesenkten Player leise, bis HA wieder gestartet ist ([fast_path.md](fast_path.md)).

## Ausgabe testen (N5, 2026-12-20)
- **Ort:** button.py und output_check.py. Nutzt Warteschlange, Leiserstellen, Strategie und Wiedergabe einer Antwort, aber nicht den Voice PE, geht also auch mit der Original-Firmware, und nie den Ersatz.
- **Nachweis, dass der Player HA erreicht hat:** Sonos nimmt eine Ansage auch an, wenn es sie nicht laden kann. Deshalb hat jeder Test eine eigene Adresse, und VoicePort zählt, wie oft sie geladen wird, abgesehen von der eigenen Messung. Lädt sie bis 5 s nach dem berechneten Ende niemand, ist das ein Fehler. Bei Music Assistant und ESPHome lädt deren Server oder HA den Ton, das beweist also nicht, dass der Lautsprecher ihn abspielt.
- **Meldungen:** ein Text für jeden Grund in `SkipReason`, in beiden Sprachen. Ein Stopp durch den Nutzer ist kein Fehler.

## Voice PE als Ersatz (N2, 2026-12-20)
Option `voice_pe_fallback`, ab Werk an, auch für Einträge ohne gespeicherten Wert (Daniel, 2026-12-20). Im Code von ESPHome 2026.12.1 und HA 2026.12.2 gelesen und mit einem nachgebildeten Player geprüft, nicht am Gerät.
- **Wann:** `check_player` nennt einen Grund, nicht zu spielen, geprüft direkt vor der Wiedergabe. Nicht bei Sprachlautstärke 0, denn dann will jemand Stille. Nicht nach einem Fehler oder fehlendem Start, weil der Player die Antwort dann haben kann.
- **Ansage statt Medium:** Die Firmware senkt ihre Medien um 20 dB, bis der Dialog beendet ist, normale Wiedergabe wäre also kaum zu hören. Über den Ansagekanal spielt auch die Original-Firmware Antworten. Er spricht in der Lautstärke des Voice PE.
- **Keine zweite Umwandlung:** Sprache und Ansagen haben schon das Format des Voice PE (MP3), deshalb ist `bypass_proxy` gesetzt. Die Töne sind WAV-Dateien, die HA umwandelt.
- **Stopp:** Die Stopp-Aktion von HA erreicht nur den Medienkanal. Eine neue Ansage ersetzt die laufende, deshalb beenden 0,2 s Stille (`pause.wav`) sie.
- **Ende:** aus der Länge plus 1 s berechnet, wie bei Sonos. Erst dann folgt `finished`, und nach einer Frage hört das Gerät wieder zu.
- **Mehrere Voice PE:** Bei ausgefallenem Player ist dieselbe Ansage auf jedem zu hören. Spricht der Player des Voice PE gerade für einen anderen, entfällt die Antwort, statt zu warten. Das könnte beide blockieren.
- **Offen:** nichts über den [Gerätetest von 0.11.0](#gerätetest-von-0110-2026-12-21) hinaus.

## Gerätetest von 0.11.0 (2026-12-21)
Vorabversion 0.11.0 über den Marketplace, HA 2026.12.2, ein Voice PE, Sonos One „C Büro 2“ als Ausgabe-Player, Sonos Port „C Büro“ als zweiter. Daniel hörte zu und meldete je Fall OK oder nicht, Einzelheiten aus Logbuch und Verlauf von HA.

| Fall | Ergebnis |
| --- | --- |
| Taste „Ausgabe testen“ (N5) | OK, Testton am gewählten Player |
| Voice PE als Ersatz (N2) | OK: Bei nicht verfügbarem Player antwortete der Voice PE, in passender Lautstärke. Stopp per Taste und per „Stop“ und die Rückfrage gingen |
| Ausgabe-Player umschalten (N3) | OK. Die Entität geht dem Feld in den Optionen vor, bis sie wieder umgeschaltet oder das Feld geändert wird. Das sah im Test einmal wie ein Fehler aus, ist aber so gewollt |
| Weiterer Player beim Zuhören (N4) | Nicht hörbar. VoicePort setzte bei jeder Frage 0,22 statt 0,75 und 2 bis 4 s später, als das Zuhören endete, wieder die alte Lautstärke. Sonos meldete die gesenkte nicht. Geändert zu N4b, siehe [Weitere Player beim Zuhören](#weitere-player-beim-zuhören-n4-2026-12-20) |

Nach der Änderung zu N4b, 0.11.1 im selben Aufbau: „C Büro“ ging zu Beginn des Zuhörens von 0,75 auf 0,22 und erst in dem Moment zurück, in dem der Satellit `idle` war, beide Male 35 bis 40 s später, nach der Antwort. Daniel hörte es wie gewollt. Nicht geprüft: eine Rückfrage und „C Büro lauter“ während der Frage.

## Schneller Weg (2026-12-23)
Was er tut und warum: [fast_path.md](fast_path.md). Die Tabelle ist auf dem Rechner geprüft.

| Geprüft | Wie |
| --- | --- |
| Nur eine Stimme: Player lädt nie, lädt, aber meldet nichts, Gerät hat aufgegeben, keine Bestätigung, kein Player | `tests/test_fast_path.py` |
| Vorbereitung, Lease, verlorenes Gerät, Lautstärke ohne Warten, ein Lautsprecher mit zwei Entitäten, Lautstärke nach einem Absturz | `tests/test_fast_path.py` |
| Ton stückweise weitergereicht, zurückgezogene Adresse, Stille mit anschließender Sprache | `tests/test_fast_path.py`, über den Webserver von HA |
| Stille und Übergang | Mit ffmpeg und minimp3 dekodiert für 48, 24, 22,05 kHz mono und 44,1 kHz stereo: Pegel während der Stille genau 0, danach der vollständige Ton |
| Firmware | `check.py` 40 von 40, `check_dialog.py` 84 von 84, `esphome config voiceport.yaml` ohne Fehler |

Am Gerät: [Gerätetest von 0.12.1](#gerätetest-von-0121-2026-12-25).

## Ein Ort für die Lautstärke (2026-12-23)
Ein Umbau ohne neue Funktionen, siehe [Architektur](ARCHITECTURE.md#lautstärke). Nur auf dem Rechner geprüft, mit simulierten Playern.

- **Ort:** `SpeakerVolume` in volume.py ändert, `PlayerType` in player_types.py beschreibt. ducking.py, output.py, restore.py und journal.py rufen keine Lautstärkeaktionen mehr auf.
- **Nachweis:** Die vorhandenen Tests bestehen. Angepasst wurden darin nur ersetzte Namen, Zeitgrenzen und ein unbenutzter Parameter, kein erwarteter Aufruf und keine erwartete Lautstärke. Neu: `tests/test_volume.py`.
- **Drei gewollte Unterschiede:**
  1. Meldet der Player zwischen dem Ende des Zuhörens und der Antwort eine dritte Lautstärke, gilt sie als Wahl des Benutzers. Bisher kehrte die alte zurück.
  2. Ein stummer Player, der Lautstärke 0 meldet, gilt nur dann als „auf 0 gerundet“, wenn VoicePort höchstens 5 % gesetzt hatte. Sonst bleibt die Stummschaltung des Benutzers, auch beim Zuhören.
  3. Verschwindet der Player am Ende einer Antwort, bleibt seine Lautstärke vermerkt und kehrt nach dem nächsten Start von HA zurück.

Am Gerät: [Gerätetest von 0.12.1](#gerätetest-von-0121-2026-12-25).

## Gerätetest von 0.12.1 (2026-12-25)
HA 2026.12.3, Integration 0.12.1, Firmware 0.12.0, ein Voice PE. Ausgabe-Player Sonos „C Büro 2“, weiterer Player „C Büro“. Die Fragen kamen aus dem Lautsprecher eines Macs. Nachweis ist der Verlauf von HA, „gehört“ heißt, dass Daniel es mit dem Ohr bestätigt hat.

| Fall | Ergebnis |
| --- | --- |
| Musik beim Zuhören leiser, danach alte Lautstärke | OK: 10, 3, 10 % |
| Lautstärkebefehl, Ausgabe-Player und weiterer Player (T6) | OK: 14 % und 16 % wie gesprochen, beide blieben |
| Lautstärke beim Zuhören über HA geändert | OK: Die neuen 15 % blieben |
| Während der Antwort am Lautsprecher gedreht | OK (Daniel) |
| Beim Zuhören stummgeschaltet | OK: blieb stumm, auch während der Antwort |
| Rückfrage mit weiterem Player (T6) | OK: zweites Zuhören ohne Aktivierungswort. Zwischen den beiden Runden kehrte der weitere Player für etwa 0,3 s zur alten Lautstärke zurück |
| Ansage | OK, Text über den Player, Hinweiston vom Voice PE |
| Stopp auf Sonos | OK: Taste „Durchsage abbrechen“ gedrückt und Dialog in derselben Sekunde beendet |
| Player nicht verfügbar | OK, gehört: Der Voice PE sprach einmal, in passender Lautstärke. Das erste „Stop“ wirkte nicht, ein lauteres schon |
| Player ohne Netzwerk | OK (Daniel) |
| Integration deaktiviert | OK: Der Voice PE sprach 2,7 s nach Eintreffen der Antwort |
| Denkton | OK, gehört: etwa 1,2 s nach der Frage, nicht bei einer schnellen Antwort |
| Music Assistant: Antwort bei Musik, Rückfrage, Ansage, „leiser“ | OK: 10, 3, 10 %, nach „leiser“ 8 % |
| **Sonos schon vor der Antwort starten** | **Nicht bestanden, gehört:** erste Silbe vollständig, aber nicht spürbar früher. Eine von drei Antworten kam zweimal: Eine zweite Runde begann 0,07 s nach dem Ende der ersten, ohne Aktivierungswort. Ursache offen, nicht untersucht (Daniel) |

**Nicht ausgeführt:** HA neu starten, während die Musik abgesenkt ist (Daniel: nicht wichtig), und die Zeit bis zum ersten Wort messen, je fünfmal.

## Ins Wort fallen (2026-12-25)
Gerätetest mit der noch unveröffentlichten Firmware (`firmware/audio.md`, „Ins Wort fallen“), HA 2026.12.3, Integration 0.12.1, Ausgabe-Player Sonos „C Büro 2“. Alles über den Lautsprecher eines Macs gesprochen, „Hey Jarvis“ und die Frage in einer Aufnahme. Nachweis ist das Protokoll des Geräts über USB, nicht das Gehör. Unterbrochen etwa 5 s nach Beginn einer langen Antwort.

| Fall | Ergebnis |
| --- | --- |
| Erste Fassung: sofort alles ab dem Wake Word geschickt | **Nicht bestanden:** 0 von 4 Fragen verstanden. Auch ganz ohne Frage hielt HA das Ende der Antwort für eine („Mach es.“, „Ist.“). Pegel: Antwort -88 bis -76 dB, Wake Word bis -57 dB, Rest der Antwort -82 bis -74 dB, still nach 0,5 s |
| Mit dem Pegel, Grenze 10 dB | 11 von 12 beantwortet. Einmal lehnte HA das Wake Word ab |
| Endfassung, Grenze 12 dB, Frage sofort | 5 von 5 vollständig verstanden, 1 weitere ohne die ersten Wörter, aber beantwortet |
| Endfassung, Pause von 0,6 und 1 s | 2 von 2 |
| Endfassung bei laufender Musik | 3 von 3, danach Musik mit der alten Lautstärke von 11 % |
| „Stop“ | Beendet nur die Antwort, kein Zuhören |
| Denkton | Nach dem Flashen an, obwohl „aus“ gespeichert war |
| Einstellungen | Aktivierungswörter, Empfindlichkeit und Sprachlautstärke nach dem Flashen unverändert |

Bei 11 der 13 Fragen, die ab dem Wake Word verstanden wurden (letzte zwei Fassungen), stand ein falsches Wort davor („Was?“, „Service.“). Das Sprachmodell überging es oder erwähnte es. Ein lokaler Befehl von HA wird dann vielleicht nicht erkannt, nicht geprüft.

**Nicht am Gerät geprüft:** eine echte Stimme, „Okay Nabu“, andere Player, ein lauter Player, Ansagen, der ausgeschaltete Schalter. Die letzten beiden deckt die Dialogprobe ab.

## Einfach weiterreden (2026-12-25)
Gerätetest mit der noch unveröffentlichten Firmware (`firmware/audio.md`, „Einfach weiterreden“) und ESPHome 2026.12.2, HA 2026.12.3, Integration 0.12.1, Ausgabe-Player Sonos „C Büro 2“. Alles über den Lautsprecher eines Macs gesprochen. Nachweis ist das Protokoll des Geräts über USB, nicht das Gehör. Die Zeiten zählen ab dem Ende der Antwort, wie VoicePort es meldet (`finished`).

| Fall | Ergebnis |
| --- | --- |
| Frage ohne Aktivierungswort, 0,6 bis 0,8 s nach der Antwort | OK: wörtlich verstanden |
| Frage 0,05 s nach der Antwort | Beantwortet, aber aus „Mont Blanc“ wurde „Mörbler“ |
| „Und morgen?“ nach einer Frage zum Wetter | OK: mit dem Zusammenhang verstanden |
| Fünf Fragen hintereinander ohne Aktivierungswort | OK: alle verstanden, danach hört das Gerät wie vorgesehen nicht mehr zu |
| Niemand spricht | OK: endet nach etwa 5,8 s, HA startet nichts |
| Kurzes Geräusch | OK: startet nichts, eine Frage 2 s später wird verstanden. Eine frühere Fassung hörte nach dem Geräusch nicht mehr zu |
| Aktivierungswort, während das Gerät wartet | OK: eine normale Frage |
| Laufende Musik | OK: Frage verstanden, die Musik selbst startete nichts |
| Endgültige Firmware: Frage ohne Aktivierungswort, Stille | OK |
| Endgültige Firmware: ins Wort fallen, „Stop“ | OK: nächste Frage beantwortet (davor ein falsches Wort, „Service.“), „Stop“ beendet nur die Antwort |

Eine Frage mit Aktivierungswort scheiterte mit `stt-stream-failed` von HA, bevor das Gerät weiter zuhörte. Ursache offen, nicht wieder aufgetreten.

**Nicht am Gerät geprüft:** eine echte Stimme, ein Fernseher oder andere Menschen, die im Raum reden (leise Sprache vom Mac wurde übergangen, kam am Mikrofon aber kaum an), Ansagen, der ausgeschaltete Schalter, ein stummgeschaltetes Mikrofon, ein klingelnder Timer. Die letzten vier deckt die Dialogprobe ab, ohne Ton.

## Wie bitte? (N8, 2026-12-25)
`pardon.py`, Option `pardon`, ab Werk an (Daniel). Geprüft im Quellcode von HA 2026.12.2.

- **Satzauslöser statt Ansage:** Satzauslöser kommen in jeder Pipeline vor dem Assistenten, und ihr Text wird zur Antwort desselben Laufs. Stimme, Stopp, LED und „Einfach weiterreden“ gehen deshalb wie immer, und keine Adresse kann verfallen. Eine Aktion `voiceport.repeat` mit `assist_satellite.announce` hätte all das noch einmal gebraucht.
- **Nur bei Bedarf angemeldet:** Ein Auslöser gilt für alle Geräte und kann eine Frage nicht weiterreichen. VoicePort meldet seine Sätze deshalb nur an, solange der eigene Voice PE zuhört oder nachdenkt und es etwas zu wiederholen gibt. Sonst bekommt sie wie bisher der Assistent. Fragt in dem Moment ein anderes Gerät, bekommt es nur die Bestätigung von HA, nie den Text.
- **Text:** Aus den Debug-Ereignissen des Laufs, wie bei den Antwortregeln. HA ergänzt dieselbe Liste, der Text einer gestreamten Antwort ist also später vollständig. Vergessen nach 10 Minuten und nach einer Ansage, deren Text unbekannt ist.
- **Lauter:** Ein Viertel mehr als die Sprachlautstärke, mindestens 5 Punkte, nur für diese Antwort. Ohne Sprachlautstärke ausgehend von der Lautstärke des Players. Kann der Player das nicht, so laut wie vorher.
- **Kürzer:** Der Agent der Pipeline bekommt den Text in einem eigenen Gespräch, höchstens 10 s. Bei Antworten von HA selbst, einem Fehler oder einem Agenten ohne Sprachmodell gilt der erste Satz. Bis 60 Zeichen bleibt der Text, wie er ist.
- **Nicht abgedeckt:** Hat ein Sprachmodell etwas gefragt, schickt HA die nächste Frage nur an das Modell, ohne Auslöser (`_intent_agent_only`). Es wiederholt seine Frage dann selbst.
- **Nachweis:** `tests/test_pardon.py`, die Sätze geprüft mit `hassil`, dem Parser von HA.

**Gerätetest (2026-12-25):** 0.13.0, HA 2026.12.3, Ausgabe-Player Sonos „C Büro 2“, Musik pausiert, Sprachlautstärke 30 %, Sprachmodell als Assistent. Über den Lautsprecher eines Macs gesprochen. Nachweis ist das Protokoll des Geräts über USB und bei den ersten neun Fragen die Lautstärke in den Aktionen von HA. Nicht mit dem Ohr geprüft.

| Fall | Ergebnis |
| --- | --- |
| „Wie bitte?“ direkt nach der Antwort, ohne Aktivierungswort | OK, 3 von 3: wortgleicher Text, etwa 0,1 s nach der erkannten Frage. Zweimal geprüft: mit 38 statt 30 % |
| „Geht das auch kürzer?“, „Fass das bitte zusammen.“ | OK: ein Satz nach 1,3 und 1,5 s, im ersten Fall mit 30 %. „Wie bitte?“ wiederholt danach die kurze Fassung |
| Antwort von HA selbst („Es ist 18:07“): wiederholen, kürzen | OK: gleicher Text |
| „Can you say that again, please?“, „Shorter, please.“ | OK, mit Aktivierungswort |
| „Kürzer, bitte.“ | **Zweimal falsch erkannt:** „Nutzer: Bitte.“ und „Kurzer, bitte.“ Das Sprachmodell hat geantwortet, beim zweiten Mal kürzer. „Kurzer“ gilt seitdem auch |
| „Wie bitte?“, während die Antwort noch läuft | Antwort gestoppt, aber als „Was? Wie bitte?“ erkannt. Das Sprachmodell hat mit eigenen Worten geantwortet. Auch das gilt seitdem |
| Lautstärke des Players, Sprachlautstärke | Unverändert: 11 %, 30 % |

**Nicht am Gerät geprüft:** eine echte Stimme, laufende Musik, die Option ausgeschaltet, andere Player, die zwei nach dem Test ergänzten Sätze.

**Gerätetest von 0.13.1 (2026-12-25):** gleicher Aufbau. „Wie bitte?“, während die Antwort läuft, zwei Versuche: einmal richtig erkannt und wortgleich wiederholt, einmal als „Es, wie bitte?“ erkannt und vom Sprachmodell beantwortet. Seitdem darf vor „wie bitte“ alles stehen (`{before}`), am Rechner geprüft. „Kürzer, bitte.“ wurde richtig erkannt und mit einem Satz beantwortet. „Kurzer“ und „Was? Wie bitte?“ kamen nicht vor.
