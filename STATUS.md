37
Unreleased (Daniel, 2026-12-23): volume.py is the only place that changes volumes, player_types.py describes the integrations, prompt guide in docs/fast_path.md. No new firmware. 0.12.0 (pre-release) contains the fast path.
New: relay.py, responses.py, warm.py, journal.py, speaker.py, protocol version 2 in status.py and firmware/uebergabe.yaml. Evidence and the open device tests: docs/checks.md, "Fast path".
Tests: `.venv/bin/python -m pytest -n 4`. Next: one device test with Daniel for both, docs/checks.md, "Fast path" and "One place for the volume".
0.11.2 is the last stable release, 0.12.0 becomes stable after the device test. Open also T6: follow-up question and volume command with a further player. For a release: raise the version in manifest.json and firmware/core.yaml, README "Version", name the section "Unreleased" in both changelogs. D3 waits for HACS: https://github.com/hacs/default/pull/16859. The workflow "Home Assistant beta" still has to be started once by hand.
Only Daniel restarts HA. Flashing, push and release only with Daniel's yes. HA changes go in the local change log (`ha-config-docs/CHANGELOG.md`). Public Git repo: no MAC addresses, IP addresses or credentials. Device values are local in `firmware/build/rueckweg/GERAET.md`.
Open from card 40, unchecked: "No wake word" in the second field, "Assistant 2" through the second word, failure of HA or player, speakers other than Sonos. A bare "Stopp" stays as it is (Daniel).
Re-entry: device tests in docs/checks.md, "Fast path" and "One place for the volume", then T6, steps/37.md (release approval).
