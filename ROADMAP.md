# VoicePort · Roadmap

As of 2026-12-25, version 0.13.0 (pre-release). [Deutsch](docs/de/ROADMAP.md)

The current work step is in STATUS.md. Every card ends with a check, the evidence is in [checks.md](docs/checks.md). Open ideas with benefit, effort and risk are in [improvements.md](docs/improvements.md), what has been released is in the [changelog](CHANGELOG.md).

**Status:** **Done** means accepted, released and, where possible, tested on the device. **Open** is not started. **In progress** is started but not accepted. **Waiting** depends on a third party. **No change** means checked, but nothing had to be built. **Replaced** means covered by another item. **Not planned** means decided against.

## Cards

| Card | Title | Status | Evidence | Note |
|---|---|---|---|---|
| 01 | [HA rules](steps/01.md) | Done | [checks.md](docs/checks.md#sources-card-01-retrieved-2026-12-19) |  |
| 02 | [HACS rules](steps/02.md) | Done | [checks.md](docs/checks.md#hacs-sources-card-02-retrieved-2026-12-19) |  |
| 03 | [Quality target](steps/03.md) | Done | [checks.md](docs/checks.md#bronze-sources-and-scope-card-03-retrieved-2026-12-19) |  |
| 04 | [Firmware base](steps/04.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 05 | [Audio path](steps/05.md) | Done | [firmware/audio.md](firmware/audio.md) |  |
| 06 | [Transport](steps/06.md) | Done | [protocol.md](docs/protocol.md) |  |
| 07 | [Test environment](steps/07.md) | Done | [tests/README.md](tests/README.md) |  |
| 08 | [Manifest](steps/08.md) | Done | [checks.md](docs/checks.md#manifest-required) |  |
| 09 | [Setup](steps/09.md) | Done | [tests/README.md](tests/README.md) |  |
| 10 | [Lifecycle](steps/10.md) | Done | [checks.md](docs/checks.md#lifecycle-card-10-2026-12-19) |  |
| 11 | [Target selection](steps/11.md) | Done | [checks.md](docs/checks.md#target-player-card-11-2026-12-19) |  |
| 12 | [Speech volume](steps/12.md) | Done | [checks.md](docs/checks.md#speech-volume-card-12-2026-12-19) |  |
| 13 | [Input](steps/13.md) | Done | [checks.md](docs/checks.md#input-card-13-2026-12-19) |  |
| 14 | [Queue](steps/14.md) | Done | [checks.md](docs/checks.md#queue-card-14-2026-12-19) |  |
| 15 | [State](steps/15.md) | Done | [checks.md](docs/checks.md#player-state-card-15-2026-12-19) |  |
| 16 | [Strategy](steps/16.md) | Done | [checks.md](docs/checks.md#strategy-card-16-2026-12-19) |  |
| 17 | [Native announcement](steps/17.md) | Done | [checks.md](docs/checks.md#native-announcement-card-17-2026-12-19) |  |
| 18 | [End of playback](steps/18.md) | Done | [checks.md](docs/checks.md#end-of-playback-card-18-2026-12-19) |  |
| 19 | [Generic output](steps/19.md) | Done | [checks.md](docs/checks.md#generic-output-card-19-2026-12-19) |  |
| 20 | [Restore](steps/20.md) | Done | [checks.md](docs/checks.md#restore-card-20-2026-12-19) |  |
| 21 | [User changes](steps/21.md) | Done | [checks.md](docs/checks.md#user-changes-card-21-2026-12-19) |  |
| 22 | [Orchestration](steps/22.md) | Done | [checks.md](docs/checks.md#orchestration-card-22-2026-12-19) |  |
| 23 | [Firmware structure](steps/23.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 24 | [Internal speech](steps/24.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 25 | [Handover](steps/25.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 26 | [Feedback](steps/26.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 27 | [Dialog](steps/27.md) | Done | [firmware/README.md](firmware/README.md) |  |
| 28 | [Localization](steps/28.md) | Done | [checks.md](docs/checks.md#texts-card-28-2026-12-19) |  |
| 29 | [Troubleshooting](steps/29.md) | Done | [checks.md](docs/checks.md#troubleshooting-card-29-2026-12-19) |  |
| 30 | [CI for HA](steps/30.md) | Done | [checks.md](docs/checks.md#ci-hassfest-card-30-2026-12-19) |  |
| 31 | [CI for HACS](steps/31.md) | Done | [checks.md](docs/checks.md#ci-hacs-card-31-2026-12-19) |  |
| 32 | [Test automation](steps/32.md) | Done | [checks.md](docs/checks.md#ci-tests-card-32-2026-12-19) |  |
| 33 | [Installation](steps/33.md) | Done | [checks.md](docs/checks.md#installation-guide-card-33-2026-12-19) |  |
| 34 | [Package check](steps/34.md) | Done | [checks.md](docs/checks.md#packages-card-34-2026-12-19) |  |
| 35 | [HA acceptance](steps/35.md) | Done | [checks.md](docs/checks.md#ha-acceptance-card-35-2026-12-19) |  |
| 36 | [Device test](steps/36.md) | Done | [checks.md](docs/checks.md#device-test-card-36-2026-12-19) |  |
| 38 | [Music while listening](steps/38.md) | Done | [checks.md](docs/checks.md#music-while-listening-card-38-2026-12-19) | 38 to 40 before 37, so that the release approval checks the finished state |
| 39 | [Wake word](steps/39.md) | Done | [checks.md](docs/checks.md#wake-words-card-39-2026-12-19) | Two wake words since 0.6.0 |
| 40 | [Performance improvement](steps/40.md) | Done | [checks.md](docs/checks.md#performance-card-40-2026-12-19) | Cases not yet checked on the device continue as Z7 |
| 41 | [Announcements from Home Assistant](steps/41.md) | Done | [CHANGELOG.md](CHANGELOG.md#080-2026-12-20) | Started before the acceptance of 40, at Daniel's request. Released in 0.8.0, same as B1 |
| 42 | [Music Assistant](steps/42.md) | Done | [music_assistant.md](docs/music_assistant.md) | Released in 0.8.0, same as B2 |
| 37 | [Release approval](steps/37.md) | In progress | [checks.md](docs/checks.md#releases) | Next card. Waits for the rest of the device test of 0.11 (T6) |

## Improvements

All items from the [ideas](docs/improvements.md), the [comparison with hass-tts-relay](docs/comparison_hass_tts_relay.md) (R) and the analysis of further ideas of 2026-12-20 (N1 to N17). Where: integration (I), firmware (F), Home Assistant settings (HA), repository (R).

**In short:** 31 of 58 items are done. P2 and Z3 needed no change, B4 is replaced by N2 and N3, P4 and R11 are not planned, and D3 waits for HACS. 21 are open: Z4, Z6, Z7, B3, D6, T4 to T6, N1 and N6 to N17.

### Performance (P)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| P1 | Faster assistant | HA | Done | [checks.md](docs/checks.md#faster-assistant-p1-2026-12-20), [performance.md](docs/performance.md#assistant-p1) |
| P2 | Shorter start on the speaker | HA | No change, already as intended | [performance.md](docs/performance.md#start-on-the-speaker-p2) |
| P3 | Measure the end of speech | – | Done | [performance.md](docs/performance.md#end-of-speech-p3) |
| P4 | Hand over the address earlier | F, I | Not planned, too little gain | [performance.md](docs/performance.md#hand-over-the-address-earlier-p4) |
| P5 | Measurement script | R | Done | [performance.md](docs/performance.md#measurement-script-p5) |

### Reliability (Z)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| Z1 | Emergency output on the Voice PE if Home Assistant or the integration fails | F, I | In 0.12.0, tested on the device with the integration disabled | [fast_path.md](docs/fast_path.md) |
| Z2 | Restore lowered music after a crash of Home Assistant | I | In 0.12.0, not yet tested on the device | [fast_path.md](docs/fast_path.md) |
| Z3 | Real end of the announcement from Sonos | I | No change, Home Assistant does not report the end | [checks.md](docs/checks.md#end-of-playback-card-18-2026-12-19) |
| Z4 | Away from the pre-release of the Voice PE base | F | Open, waits for a stable base | [improvements.md](docs/improvements.md) |
| Z5 | Way back to the original firmware | F, R | Done | [checks.md](docs/checks.md#way-back-to-the-original-firmware-z5-2026-12-20) |
| Z6 | Same wake word as an Echo Show | HA, R | Open | [improvements.md](docs/improvements.md) |
| Z7 | Unchecked cases on the device | – | Open, needs Daniel | [improvements.md](docs/improvements.md) |

### Operation (B)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| B1 | Announcements and conversations from Home Assistant | F, I | Done, 0.8.0 | Card 41 |
| B2 | Music Assistant as the player | I | Done, 0.8.0 | Card 42 |
| B3 | Sensor "Last response" | I | Open | [improvements.md](docs/improvements.md) |
| B4 | Replacement player | I | Replaced by N2 and N3, 0.11.0 | [checks.md](docs/checks.md#voice-pe-as-the-fallback-n2-2026-12-20) |
| B5 | Night volume as an example | R | Done, pull request 4 | [README](README.md#spoken-a-sound-or-silent) |

### Docs and Marketplace (D)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| D1 | Finished firmware and installer in the browser | R, F | Done, 0.9.0 | [checks.md](docs/checks.md#ci-firmware-t2-and-d1-2026-12-20) |
| D2 | README in English, limits as a table | R | Done, 0.9.0 | [README](README.md#limits) |
| D3 | Default catalog of HACS | R | Waiting, [application](https://github.com/hacs/default/pull/16859) submitted on 2026-12-20, still open | [checks.md](docs/checks.md#default-catalog-of-hacs-d3-2026-12-20) |
| D4 | Update in the Marketplace | R | Done, pull request 4 | [checks.md](docs/checks.md#update-in-the-marketplace-d4-2026-12-20) |
| D5 | Changelog with the need to flash per version | R | Done, since 0.8.0 | [CHANGELOG.md](CHANGELOG.md) |
| D6 | Firmware updates through Home Assistant | F, R | Open | [improvements.md](docs/improvements.md) |

### Tests and CI (T)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| T1 | Nightly run against the beta of Home Assistant | R | Done, pull request 4. Still has to be started once by hand | [checks.md](docs/checks.md#ci-beta-of-home-assistant-t1-2026-12-20) |
| T2 | Build the firmware in the CI | R | Done, 0.9.0 | [checks.md](docs/checks.md#ci-firmware-t2-and-d1-2026-12-20) |
| T3 | Dialog probe in the CI | R | Done, pull request 4 | [checks.md](docs/checks.md#ci-dialog-probe-t3-2026-12-20) |
| T4 | Real test with another type of player | – | Open, needs Daniel | [improvements.md](docs/improvements.md) |
| T5 | Rest of 0.10 on the device | – | Open, needs Daniel | [checks.md](docs/checks.md#device-test-of-0100-2026-12-20-from-1929) |
| T6 | Rest of 0.11 on the device: follow-up question and "TV quieter" with a further player | – | Open, needs Daniel | [checks.md](docs/checks.md#device-test-of-0110-2026-12-21) |

### Comparison with hass-tts-relay (R)

| No. | Title | Where | Status | Evidence |
|---|---|---|---|---|
| R1 | Quiet on misses | I | Done, 0.10.0 | [checks.md](docs/checks.md#response-rules-r1-and-r2-2026-12-20) |
| R2 | Sound instead of a confirmation | I | Done, 0.10.0 | [checks.md](docs/checks.md#response-rules-r1-and-r2-2026-12-20) |
| R3 | Own sounds | I | Done, 0.10.0 | [checks.md](docs/checks.md#sounds-r3-2026-12-20) |
| R4 | Stop on Sonos without a hidden button | I | Done, 0.10.0 | [checks.md](docs/checks.md#stop-on-sonos-r4-2026-12-20) |
| R5 | Action `voiceport.stop` | I | Done, 0.10.0 | [checks.md](docs/checks.md#action-stop-r5-2026-12-20) |
| R6 | Same announcement only once | I | Done, 0.10.0 | [checks.md](docs/checks.md#same-announcement-r6-2026-12-20) |
| R7 | Volume commands while lowered | I | Done, 0.10.0 and 0.10.1 | [checks.md](docs/checks.md#volume-commands-r7-2026-12-20) |
| R8 | Sonos lowers the music itself | I | Done as an experiment, off by default, 0.10.0 | [checks.md](docs/checks.md#sonos-lowers-the-music-itself-r8-2026-12-20) |
| R9 | More announcement players | I | Done, 0.10.0, not tested on real players | [checks.md](docs/checks.md#further-players-r9-2026-12-20) |
| R10 | README section "Alternatives" | R | Done, 0.10.0 | [README](README.md#alternatives) |
| R11 | Mode without our firmware | I | Not planned (Daniel, 2026-12-20) | [comparison](docs/comparison_hass_tts_relay.md) |

### Further ideas (N)

From the analysis of 2026-12-20, compared with 0.10.1 and Home Assistant 2026.12.3. N2 to N5 were decided by Daniel on 2026-12-20, N4b on 2026-12-21. Nothing else is decided.

| No. | Title | Firmware | Status | Evidence |
|---|---|---|---|---|
| N1 | Handle the new "Mmhmm?" prompt of Home Assistant after a short silence, otherwise the external player plays it and words spoken meanwhile are lost | no | Open, recommended before the next monthly release of Home Assistant | – |
| N2 | Voice PE speaks if the player fails | no | Done, 0.11.0, on by default (Daniel) | [checks.md](docs/checks.md#voice-pe-as-the-fallback-n2-2026-12-20) |
| N3 | Output player as an entity that automations can switch | no | Done, 0.11.0 | [checks.md](docs/checks.md#output-player-n3-2026-12-20) |
| N4 | Lower further players such as a TV while listening | no | Done, 0.11.0 | [checks.md](docs/checks.md#further-players-while-listening-n4-2026-12-20) |
| N4b | Further players stay quiet until the response has ended | no | Done, 0.11.1, rest in T6 | [checks.md](docs/checks.md#device-test-of-0110-2026-12-21) |
| N5 | Button "Test output" | no | Done, 0.11.0 | [checks.md](docs/checks.md#test-output-n5-2026-12-20) |
| N6 | Blueprints: timer finished, doorbell, player by room | no | Open | – |
| N7 | Speech volume that follows the music | no | Open, only if responses are too quiet with loud music | – |
| N8 | "Pardon?" says the last response again, "shorter, please" its core | no | Done, 0.13.0, on by default (Daniel). Without the action `voiceport.repeat` | [checks.md](docs/checks.md#pardon-n8-2026-12-25) |
| N9 | Measure false triggers by the external speaker | only for a fix | Open, test card with Daniel, fits with T5 and Z7 | – |
| N10 | Sound when the microphone opens for a follow-up question | yes | Open, together with Z4 or N12 | – |
| N11 | Test assistants that hear and speak themselves, watch the move of pipelines into the app "Voice Support" | no | Open, when the next beta of Home Assistant appears | – |
| N12 | Prepare for the next ESPHome versions | yes | Open, together with Z4 | – |
| N13 | "Still thinking" sound | no | Open, only on request | – |
| N14 | Silent mode with the response as text to the phone | no | Open, only on request, privacy | – |
| N15 | Package for other ESPHome satellites | yes | Open, needs Daniel's decision, first step 1 card | – |
| N16 | Propose an official interface upstream | no | Open, public post only with Daniel's yes, after D3 | – |
| N17 | Support Linux Voice Assistant | no, other project | Open, only on request | – |
