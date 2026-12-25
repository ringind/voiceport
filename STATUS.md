37
0.12.2 (Daniel, 2026-12-25), stable: 0.12.0 (fast path) and 0.12.1 (one place for the volume) after the device test, functions unchanged. No new firmware after 0.12.0.
Results: docs/checks.md, "Device test of 0.12.1". Known: `warm_start` can play a response twice and is not noticeably faster, off by default, cause not examined (Daniel).
Tests: `.venv/bin/python -m pytest -n 4`. T6 is done. Not done on the device: restart of HA while the music is lowered (Daniel: not important), time to the first word.
0.12.2 is the stable release. For a release: raise the version in manifest.json and firmware/core.yaml, README "Version", name the section "Unreleased" in both changelogs. D3 waits for HACS: https://github.com/hacs/default/pull/16859. The workflow "Home Assistant beta" still has to be started once by hand.
Only Daniel restarts HA. Flashing, push and release only with Daniel's yes. HA changes go in the local change log (`ha-config-docs/CHANGELOG.md`). Public Git repo: no MAC addresses, IP addresses or credentials. Device values are local in `firmware/build/rueckweg/GERAET.md`.
Open from card 40, unchecked: "No wake word" in the second field, "Assistant 2" through the second word, failure of HA, speakers other than Sonos. A bare "Stopp" stays as it is (Daniel).
Re-entry: steps/37.md (release approval).
