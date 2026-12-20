# Ideas for improvement
As of 2026-12-20. Only open items. What is done is in the [changelog](../CHANGELOG.md), measurements are in [performance.md](performance.md). Nothing here is decided or approved. Each item becomes its own card under `steps/`.

Benefit, effort and risk: high, medium or low. Effort in cards, one card is one run with a test. "Where": integration (I), firmware (F), Home Assistant settings (HA) or repository (R). Firmware needs flashing with Daniel's yes, the integration an update with a restart of Home Assistant by Daniel.

| No. | Measure | Where | Benefit | Effort | Risk |
|---|---|---|---|---|---|
| Z1 | **Emergency output on the Voice PE:** If no `accepted` arrives within a short time after the handover, the Voice PE plays the response itself (optional, can be switched in Home Assistant). If only the player fails, the option [Voice PE speaks if the player fails](checks.md#voice-pe-as-the-fallback-n2-2026-12-20) already helps. If Home Assistant or the integration fails, only the red LED shows it | F, I | high, the response always arrives | medium to high, 2 cards | medium, must not play twice |
| Z2 | **Restore lowered music after a crash of Home Assistant:** store the old volume when lowering, check it at the start and restore it. At present the music then stays quiet, and with further players to lower also the TV | I | medium | low, 1 card | low |
| Z4 | **Away from the pre-release:** switch as soon as a stable base of the Voice PE firmware with speaking without a pause appears, and repeat the device test. Known risk: rejected "Okay Nabu" (Core, issue 197655) | F | medium | low to medium, 1 card | medium, flashing |
| Z6 | **Same wake word as an Echo Show:** use different words or separate the devices by room, note on `duplicate_wake_up_detected` in the README | HA, R | medium, no lost questions | low | none |
| Z7 | **Work off unchecked cases on the device:** "No wake word" in the second field, "Assistant 2" through the second word, failure of Home Assistant or the player, slow verification | – | medium | low, 1 card with Daniel | low |
| B3 | **Status in Home Assistant:** sensor "Last response" (time to the sound, result, reason for an error) on the VoicePort device | I | medium, errors visible without a log | medium, 1 card | low |
| D3 | **Inclusion in the default catalog of HACS:** The requirements are [checked and fulfilled](checks.md#default-catalog-of-hacs-d3-2026-12-20). The [pull request](https://github.com/hacs/default/pull/16859) is submitted and waits for the review. After the inclusion, simplify step 2 of the README | R | medium, easier to find, no GitHub account needed | low | low, review by third parties |
| D6 | **Firmware updates through Home Assistant:** own `update` entity that reads the manifest of the installer page | F, R | medium to high, no USB cable needed | medium, 1 to 2 cards | medium, a faulty image reaches all devices |
| T5 | **Test the rest of 0.10 on the device:** lowering by announcement with a directly selected Sonos speaker (time until the silence ends), the one-click button, the same announcement on several devices. The rest is [checked](checks.md#device-test-of-0100-2026-12-20-from-1929) | – | medium, only tested on a computer | low, 1 card with Daniel | low |
| T4 | **Real test with another type of player,** for example a DLNA device, Squeezebox or ESPHome. So far Sonos, directly and through Music Assistant | – | medium | low, with Daniel | low |
| T6 | **Test N2 to N5 on the device:** the Voice PE as the fallback (sound, stop, follow-up question), switching the player, lowering a real TV, the test button. Only tested on a computer | – | high, before a stable release | low, 1 card with Daniel | low |
| N4b | **Keep further players quiet during the response too.** At present the TV returns to its volume when listening ends. Needs a solution for commands such as "TV quieter", which would then meet the lowered volume | I | medium | low to medium, 1 card | medium |

The [comparison with hass-tts-relay](comparison_hass_tts_relay.md) (R1 to R10) is implemented, see [checks.md](checks.md#comparison-with-hass-tts-relay-r1-to-r10-2026-12-20). R11, a mode without our firmware, is not implemented (Daniel, 2026-12-20).

## Recommended order
1. **T6, T5 and Z7:** test what is new and the rest of 0.10 and work off the unchecked cases on the device.
2. **Z2:** a small card that protects against a silent error.
3. **Z1:** the largest remaining gap for users.
4. The rest as needed. D3 waits for HACS.
