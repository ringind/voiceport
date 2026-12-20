37
N2 to N5 from the ideas analysis (Daniel, 2026-12-20) are committed locally on `claude/project-thread-ghicky`, based on main after pull request 4. Not pushed, not released. Firmware unchanged, so no flashing.
New: selection.py and select.py (N3), `duck_media_players` (N4), button.py and output_check.py (N5), `voice_pe_fallback` in `__init__.py` and speech.py (N2, on by default, Daniel). Evidence and limits: the last four sections of docs/checks.md.
Tests: `.venv/bin/python -m pytest -n 4`, only simulated players. Nothing has been checked on the device (T6 in docs/improvements.md), above all the Voice PE as the fallback.
0.10.1 is the stable release, 0.11.0 the pre-release for the device test (T6). For a release: raise the version in manifest.json and firmware/core.yaml, README "Version", name the section "Unreleased" in both changelogs. D3 waits for HACS: https://github.com/hacs/default/pull/16859. The workflow "Home Assistant beta" still has to be started once by hand.
Only Daniel restarts HA. Flashing, push and release only with Daniel's yes. HA changes go in the local change log (`ha-config-docs/CHANGELOG.md`). Public Git repo: no MAC addresses, IP addresses or credentials. Device values are local in `firmware/build/rueckweg/GERAET.md`.
Open from card 40, unchecked: "No wake word" in the second field, "Assistant 2" through the second word, failure of HA or player, speakers other than Sonos. A bare "Stopp" stays as it is (Daniel).
Re-entry: Daniel's yes for push and pull request, then T6 on the device, steps/37.md (release approval).
