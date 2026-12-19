# Testgerät
Angabe von Daniel, 2026-12-19, nicht selbst geprüft: Der Voice PE ist per USB am Rechner angeschlossen, enthält die Original-Firmware und ist bereits mit Home Assistant verbunden.

Flashen nur mit Freigabe von Daniel (AGENTS.md, Regel 3). Vorher den Rückweg zur Original-Firmware klären.

In Daniels HA gelesen (2026-12-19, nur lesend): Integration `esphome`, Hersteller `Nabu Casa`, Modell `Home Assistant Voice PE`. Daran erkennt der Config Flow das Gerät. ESPHome bildet beides aus `project.name`, siehe `const.py`.
