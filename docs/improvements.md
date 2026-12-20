# Ideas for improvement
As of 2026-12-20. Only open items. What is done is in the [changelog](../CHANGELOG.md), measurements are in [performance.md](performance.md). Nothing here is decided or approved. Each item becomes its own card under `steps/`.

Benefit, effort and risk: high, medium or low. Effort in cards, one card is one run with a test. "Where": integration (I), firmware (F), Home Assistant settings (HA) or repository (R). Firmware needs flashing with Daniel's yes, the integration an update with a restart of Home Assistant by Daniel.

| No. | Measure | Where | Benefit | Effort | Risk |
|---|---|---|---|---|---|
| Z1 | **Emergency output on the Voice PE:** If no `accepted` arrives within a short time after the handover, the Voice PE plays the response itself (optional, can be switched in Home Assistant). At present only the red LED shows a failure | F, I | high, the response always arrives | medium to high, 2 cards | medium, must not play twice |
| Z2 | **Restore lowered music after a crash of Home Assistant:** store the old volume when lowering, check it at the start and restore it. At present the music then stays quiet | I | medium | low, 1 card | low |
| Z4 | **Away from the pre-release:** switch as soon as a stable base of the Voice PE firmware with speaking without a pause appears, and repeat the device test. Known risk: rejected "Okay Nabu" (Core, issue 197655) | F | medium | low to medium, 1 card | medium, flashing |
| Z5 | **Try the way back to the original firmware once,** including setting up Wi-Fi again, then correct the README | F, R | medium, safety for users | low, 1 card | medium, set up and flash the device again afterwards |
| Z6 | **Same wake word as an Echo Show:** use different words or separate the devices by room, note on `duplicate_wake_up_detected` in the README | HA, R | medium, no lost questions | low | none |
| Z7 | **Work off unchecked cases on the device:** "No wake word" in the second field, "Assistant 2" through the second word, failure of Home Assistant or the player, slow verification | – | medium | low, 1 card with Daniel | low |
| B3 | **Status in Home Assistant:** sensor "Last response" (time to the sound, result, reason for an error) on the VoicePort device | I | medium, errors visible without a log | medium, 1 card | low |
| B4 | **Replacement player:** a second player if the first one is unavailable or the strategy results in "no response" | I | medium | medium, 1 to 2 cards | low to medium |
| B5 | **Night volume as an example:** automation in the README that lowers the speech volume in the evening | R | low to medium | low | none |
| D3 | **Inclusion in the default catalog of HACS:** check and apply. External step, only with Daniel | R | medium, easier to find | medium | low, review by third parties |
| D4 | **Check the update in the Marketplace** through the interface, describe the click path | R | medium | low | none |
| D6 | **Firmware updates through Home Assistant:** own `update` entity that reads the manifest of the installer page | F, R | medium to high, no USB cable needed | medium, 1 to 2 cards | medium, a faulty image reaches all devices |
| T1 | **Nightly run against the beta of Home Assistant:** `wake_words.py` uses an internal function, at present a break would only show up for users | R | high, early warning | low to medium, 1 card | low, may turn red without blocking a release |
| T3 | **Dialog probe in the CI,** at present it only runs on the computer | R | medium | medium | low |
| T4 | **Real test with another type of player,** for example a DLNA device. So far Sonos, directly and through Music Assistant | – | medium | low, with Daniel | low |

## Recommended order
1. **Test the installer, the Wi-Fi setup and Z7 on the device,** since the published image has not been flashed yet.
2. **T1 and Z2:** small cards that protect against silent errors.
3. **Z5,** then the README can promise the way back.
4. **Z1:** the largest remaining gap for users.
5. **D4, then D3.** The rest as needed.
