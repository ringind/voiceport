# Test device
Stated by Daniel, 2026-12-19, not checked independently: the Voice PE is connected to the computer by USB, runs the original firmware and is already connected to Home Assistant.

Only flash with Daniel's approval (AGENTS.md, rule 3). Clarify the way back to the original firmware first.

Read in Daniel's HA (2026-12-19, read-only): integration `esphome`, manufacturer `Nabu Casa`, model `Home Assistant Voice PE`. The config flow recognizes the device by this. ESPHome derives both from `project.name`, see `const.py`.
