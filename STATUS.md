37
Branch `claude/funny-hamilton-br4i3p` (Daniel, 2026-12-23): fast path to the response, not merged, not released. Firmware changed, so flashing is needed for the device test. Overview: docs/fast_path.md.
New: relay.py, responses.py, warm.py, journal.py, speaker.py, protocol version 2 in status.py and firmware/uebergabe.yaml. Evidence and the open device tests: docs/checks.md, "Fast path".
Tests: `.venv/bin/python -m pytest -n 4`. Next: the device tests in docs/checks.md, "Fast path", with Daniel.
0.11.2 is the stable release. Device test of 0.11.0 and 0.11.1 done, open only follow-up question and volume command with a further player (T6). For a release: raise the version in manifest.json and firmware/core.yaml, README "Version", name the section "Unreleased" in both changelogs. D3 waits for HACS: https://github.com/hacs/default/pull/16859. The workflow "Home Assistant beta" still has to be started once by hand.
Only Daniel restarts HA. Flashing, push and release only with Daniel's yes. HA changes go in the local change log (`ha-config-docs/CHANGELOG.md`). Public Git repo: no MAC addresses, IP addresses or credentials. Device values are local in `firmware/build/rueckweg/GERAET.md`.
Open from card 40, unchecked: "No wake word" in the second field, "Assistant 2" through the second word, failure of HA or player, speakers other than Sonos. A bare "Stopp" stays as it is (Daniel).
Re-entry: Daniel's yes for push and pull request, then T6 on the device, steps/37.md (release approval).
