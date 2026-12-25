# HA integration checklist
Based on: [HA.md](HA.md). Status: `open` until evidence (path, test or CI run) is entered. Compare the sources again before a release.

## Sources (card 01, retrieved 2026-12-19)
The reference is HA Core 2026.12.2 (stable according to PyPI, Python >=3.14.2). This is the tested state, not yet the fixed minimum version.

| Code | Source | As of |
| --- | --- | --- |
| M | [Integration manifest](https://contributors.home-assistant.io/core/integrations/manifest/) | Commit caffaaadf4, 2026-10-06 |
| S | [File structure](https://contributors.home-assistant.io/core/integrations/file-structure/) | Commit 739dfebc99, 2026-06-15 |
| I | [Creating your first integration](https://contributors.home-assistant.io/core/integrations/create/) | Commit 64b4ca7d5a, 2026-06-16 |
| B | [Brand images](https://developers.home-assistant.io/docs/core/integration/brand_images/) | retrieved 2026-12-19 |
| H | [hassfest manifest.py](https://github.com/home-assistant/core/blob/2026.12.2/script/hassfest/manifest.py) | Tag 2026.12.2 |
| L | [loader.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/loader.py) | Tag 2026.12.2 |

Card 08, 2026-12-19: M, S, I and H checked again, commits unchanged. The docs are now at contributors.home-assistant.io, old links redirect there.

## Manifest: required
File `custom_components/voiceport/manifest.json`.

| Field | Rule | Planned value | Source | Status |
| --- | --- | --- | --- | --- |
| `domain` | Same as the folder name, unique, cannot be changed later | `voiceport` (not present in Core 2026.12.2) | M, H | `tests/test_manifest.py` |
| `name` | Text, product name without the suffix "Local" | `VoicePort` | M, H | `tests/test_manifest.py` |
| `version` | Required for custom integrations, valid for AwesomeVersion (e.g. SemVer). Without a valid version HA does not load the integration | SemVer, scheme see "Packages" | M, H, L | `tests/test_manifest.py` |
| `documentation` | https URL, not under www.home-assistant.io/integrations | `https://github.com/ringind/voiceport` | H | set, repo public |
| `codeowners` | List, present according to hassfest. Own GitHub name recommended | `["@ringind"]` | M, H | `tests/test_manifest.py` |
| `iot_class` | One of the six values from M, if missing hassfest reports an error | `local_push`, see below | M, H | `tests/test_manifest.py` |

Decisions (card 08):
- `iot_class: local_push`: The device reports responses as an event over the local ESPHome connection ([protocol.md](protocol.md)), VoicePort polls nothing. `calculated` does not fit, because VoicePort does not calculate a value but communicates with the device. Check again after card 18.
- `integration_type: service`: An entry belongs to exactly one Voice PE, so not a `hub`. ESPHome already provides the device itself, VoicePort adds the output service, so not `device`.

hassfest also requires the key order `domain`, `name`, then alphabetical. Unknown keys are invalid.

## Manifest: conditionally required
| Field | When | Source | Status |
| --- | --- | --- | --- |
| `config_flow: true` | As soon as there is UI setup (project goal). Then `config_flow.py` must exist | M | set, `tests/test_manifest.py` requires field and file together |
| `dependencies` | For HA integrations that must be loaded before VoicePort. Does not guarantee that their config entries are ready | M | deliberately not set, see "Input" (card 13) |
| `requirements` | Only for own Python packages that are not already in Core `requirements.txt` | M | not applicable, `tests/test_manifest.py` |

## Manifest: recommended
| Field | Note | Source |
| --- | --- | --- |
| `integration_type` | Without it, `hub` applies. Setting it explicitly is recommended for custom integrations | M |
| `issue_tracker` | Optional for custom integrations according to HA, required for HACS (see below) | M, H |
| `after_dependencies` | For optional integrations | M |
| `single_config_entry` | Only if exactly one entry is intended | M |
| `loggers` | Only useful with own `requirements` | M |
| `categories`, `connectivity` | Optional for custom integrations. Checked in H, not described in M | H |

Do not set `quality_scale`: no official rating is claimed (HA.md). The loader treats custom integrations as `custom` anyway.

## Structure
| Check | Type | Source | Status |
| --- | --- | --- | --- |
| Everything under `custom_components/voiceport/`, folder name same as domain | Required | S, H | fulfilled so far, `tests/test_manifest.py` |
| `manifest.json` and `__init__.py` present | Required | S | `tests/test_manifest.py` |
| `DOMAIN` defined, setup reports success as a boolean | Required | I | `const.py`, `async_setup_entry` in `__init__.py`. Loading an entry: `tests/test_config_flow.py` |
| `config_flow.py` | Required with `config_flow: true` | M | `tests/test_config_flow.py` |
| `services.yaml` | Required only with own actions | S | open |
| Platform files such as `select.py` or `number.py` | Only with own entities | S | `number.py`, `tests/test_number.py` |
| `coordinator.py` | Recommended, only with an own coordinator class | S | open |
| `brand/` in the integration | Optional for HA, supported from 2026.3. For HACS see below | S, B | `icon.png` and `icon@2x.png`, `tests/test_hacs.py` |

## HACS: sources (card 02, retrieved 2026-12-19)
The goal is a custom HACS repository of type `integration` that also contains `firmware/`. Inclusion in the HACS default catalog is a separate, later step.

| Code | Source | As of |
| --- | --- | --- |
| G | [Publish: General](https://www.hacs.xyz/docs/publish/start/) | Commit 9b85de35ac, 2026-10-17 |
| P | [Publish: Integrations](https://www.hacs.xyz/docs/publish/integration/) | Commit 0cde9495ac, 2026-02-28 |
| D | [Include default repositories](https://www.hacs.xyz/docs/publish/include/) | Commit b712a540c2, 2026-10-17 |
| A | [HACS Action, docs](https://www.hacs.xyz/docs/publish/action/) and [action.yml](https://github.com/hacs/action/blob/1ebf01c408/action.yml) | Docs b712a540c2, action 1ebf01c408, 2026-06-08 |
| V | [HACS validation code](https://github.com/hacs/integration/tree/79c9f2a436/custom_components/hacs) (`validate/`, `utils/validate.py`, `repositories/`) | Commit 79c9f2a436, 2026-11-30 (newer than release 2.0.5) |
| F | [hassfest Action](https://github.com/home-assistant/actions/tree/26d56ed1a1/hassfest) | Commit 26d56ed1a1, 2024-08-28 |

## HACS: required in the repository
| Check | Rule | Source | Status |
| --- | --- | --- | --- |
| Exactly one integration | Only `custom_components/voiceport/`. With several, HACS manages only the first | P, V | `tests/test_hacs.py` |
| Runtime files | All in `custom_components/voiceport/`. HACS only installs this folder, `firmware/` next to it does no harm | P, V | fulfilled, visual check 2026-12-19 |
| `hacs.json` in the root | `name` is required, unknown keys are invalid. Do not set `content_in_root` | G, V | `tests/test_hacs.py` |
| `manifest.json` | `domain`, `documentation`, `issue_tracker`, `codeowners`, `name`, `version`. `documentation` and `issue_tracker` must be valid URLs | P, V | `tests/test_manifest.py`. The URLs are valid, the repo has been public since 0.5.0 |
| `README.md` in the root | With instructions for use | G, V | fulfilled, `tests/test_readme.py` |
| Branding | At least `custom_components/voiceport/brand/icon.png`. The validation code alternatively accepts an entry in home-assistant/brands (no `voiceport` there) | P, V | `tests/test_hacs.py` |
| `categories` in the manifest | 1 to 3 known values without duplicates, for the Marketplace. Known values: `integration_category` in `homeassistant/strings.json` | V, H | set, `tests/test_manifest.py` |

## HACS: recommended
| Item | Note | Source |
| --- | --- | --- |
| `homeassistant` in `hacs.json` | Set to 2026.12.2, see "CI: HACS" | G |
| GitHub releases | Preferred, not required for custom repos. A tag alone is not enough | G, P |
| Shared versioning | HACS takes the latest non-pre-release of the whole repo as the version. A firmware-only release would therefore appear as an integration update. Decision: one release per version, see "Packages" | V, own conclusion |
| `zip_release` | Not set, see "Packages". If set, `filename` is required | G, V |
| CI | `hacs/action` with `category: integration` and hassfest on push, PR and daily. No `ignore` | A, F |
| CI versions | Even tag 22.5.0 of the HACS Action loads the image `main`, hassfest loads its image without a tag. A pinned action version therefore does not freeze the checks | A, F |
| My link | Link for adding the repo in the README | G |

## HACS: external steps
Cannot be fulfilled by files in the project. Evidence through GitHub in each case, carried out only by Daniel or with approval.

| Step | Needed for | Source | Status |
| --- | --- | --- | --- |
| Repo public on GitHub. HACS cannot use a private one and the HACS Action aborts immediately | Required | G | fulfilled 2026-12-19 |
| Description and topics set | Required | G, V | fulfilled 2026-12-19 |
| Issues enabled, repo not archived | Required for a passing HACS Action | D, V | fulfilled 2026-12-19 |
| License chosen, recognized by GitHub and OSI-approved. The owner makes the choice | Required for a passing HACS Action | D, V | fulfilled 2026-12-19: MIT, see "Releases" |
| hassfest green on GitHub (`.github/workflows/hassfest.yml`) | Evidence | F | [latest runs](https://github.com/ringind/voiceport/actions/workflows/hassfest.yml) |
| Tests green on GitHub (`.github/workflows/tests.yml`) | Evidence | own rule | [latest runs](https://github.com/ringind/voiceport/actions/workflows/tests.yml) |
| HACS Action green on GitHub | Evidence | A | [latest runs](https://github.com/ringind/voiceport/actions/workflows/hacs.yml), all checks without `ignore` |
| Installation through HACS in a clean HA | Evidence according to HA.md | own rule | installed in Daniel's HA through the Marketplace. Open in an empty HA |

Additionally, only for the default catalog (D): both actions without errors and without `ignore`, then a full GitHub release, domain not in HA Core (nor in the next release), PR to `hacs/default` by the owner or a main contributor, sorted alphabetically, from an own branch and not from an organization account. According to HACS the review takes months. As of 2026-12-19, `voiceport` is taken neither in HA Core (dev) nor in home-assistant/brands. Inclusion in Core is independent of this.

## Bronze: sources and scope (card 03, retrieved 2026-12-19)
Bronze is an internal quality target, not an official rating. It comprises 20 rules.

| Code | Source | As of |
| --- | --- | --- |
| Q | [Rule overview](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/), rule text per ID under `rules/<id>` ([source text](https://github.com/home-assistant/developers.home-assistant/tree/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration-quality-scale)) | Commit 50b5188989, 2026-10-16 |
| K | [hassfest quality_scale.py](https://github.com/home-assistant/core/blob/2026.12.2/script/hassfest/quality_scale.py) | Tag 2026.12.2 |
| T | [Custom integration localization](https://developers.home-assistant.io/docs/internationalization/custom_integration/) | Commit as Q |

- According to K, hassfest only checks the quality scale for Core integrations. A green hassfest run therefore does not prove Bronze here, evidence comes from own tests and visual checks.
- Do not create a `quality_scale.yaml`, this table replaces it.
- According to T, custom integrations use `translations/en.json` instead of `strings.json`, without placeholders such as `[%key:...%]`. This also affects `data_description`.

## Bronze: applicable rules
Test names are suggestions for `tests/`. "Card" says where the evidence is expected.

| Rule | Check method and test idea for VoicePort | Card | Status |
| --- | --- | --- | --- |
| `brands` | File test: `custom_components/voiceport/brand/icon.png` exists and is a readable PNG. For custom integrations the local folder replaces the brands repo (B) | 31 | fulfilled: `tests/test_hacs.py` |
| `common-modules` | Visual check: coordinator only in `coordinator.py`, shared base entity only in `entity.py`. Without a coordinator or base class, create nothing | 12, 15 | fulfilled, visual check 2026-12-19: no coordinator (VoicePort polls nothing) and only one entity in number.py, so neither `coordinator.py` nor `entity.py`. Check again with new entities |
| `config-flow` | Flow starts through the UI (`SOURCE_USER`). A test compares form fields with `data` and `data_description` in `translations/en.json`. The satellite is in `entry.data`, the target player in `entry.options` | 09, 11 | fulfilled: setup in `tests/test_config_flow.py`, target player in `tests/test_options.py` |
| `config-flow-test-coverage` | `pytest --cov=custom_components/voiceport --cov-fail-under=100`. Cases: success with checked `unique_id`, duplicate, every error followed by successful completion, options flow. Reauth and reconfigure only if present | 09, 11 | fulfilled: 100% on 2026-12-19 with options flow. Give the path instead of the module name, otherwise coverage loads HA twice and tests fail |
| `docs-high-level-description` | Visual check of the README: purpose, limits and link to the Voice PE | 33 | fulfilled: README, visual check 2026-12-19 |
| `docs-installation-instructions` | Follow the README step by step in an empty HA, including requirements and firmware | 33, 35 | guide written (33), run-through open (35, firmware 36) |
| `docs-removal-instructions` | Carry out the README instructions for removing the entry, HACS package and firmware, then no remains in the registry | 33, 35 | guide written (33), run-through open (35, firmware 36) |
| `entity-unique-id` | Registry test: every entity has a `unique_id`, it stays the same after a reload and differs between two satellites | 12 | fulfilled: `tests/test_number.py` |
| `has-entity-name` | Test: `has_entity_name` is true for every entity, the display name comes from the translation | 12, 28 | fulfilled: `tests/test_number.py` and `tests/test_translations.py`. No entity was added in 28 |
| `runtime-data` | Test: after setup `entry.runtime_data` is set and typed, two entries share no state. A search for `hass.data[DOMAIN]` shows no entry state | 10 | `tests/test_init.py`, type `VoicePortConfigEntry` in `__init__.py` |
| `test-before-configure` | The flow checks whether the selected satellite exists and is suitable. Test: a missing or unsuitable satellite gives a form error and no entry | 09 | `tests/test_config_flow.py` |
| `test-before-setup` | Test: a temporarily missing satellite gives `SETUP_RETRY` (`ConfigEntryNotReady`), a permanently invalid configuration `SETUP_ERROR` (`ConfigEntryError`). Alternative according to Q: continue setup and report entities as unavailable | 10 | `tests/test_init.py`, `SETUP_ERROR` not applicable, see "Lifecycle" |
| `unique-config-entry` | Test: a second setup of the same Voice PE aborts with `already_configured`, another Voice PE is possible | 09 | `tests/test_config_flow.py` |

## Bronze: conditional rules and exceptions
Every exception is provided for in the rule text (Q). If the reason no longer applies, the check method does.

| Rule | Current reason | Check method if it applies | Status |
| --- | --- | --- | --- |
| `action-setup` | No own action decided yet, depends on the transport (card 06) | Test: the action is registered after `async_setup` without a loaded entry and then raises `ServiceValidationError` | conditional |
| `docs-actions` | As `action-setup` | Comparison: every action and every parameter from `services.yaml` is in the README | conditional |
| `entity-event-setup` | Only applies if entities subscribe to events themselves. According to the current plan the speech volume entity does not need this | Test: subscription only in `async_added_to_hass`, no remaining listeners after removal and reload (card 10) | conditional |
| `appropriate-polling` | State events are planned instead of polling | Search for `update_interval`, `SCAN_INTERVAL` and `should_poll`. Justify and test the interval if found | Exception, check again after card 18 |
| `dependency-transparency` | No external Python packages planned | Test: `requirements` in the manifest is missing or empty. Otherwise document OSI license, PyPI, public CI and release tag per package | Exception, check from card 08 |
| `docs-triggers` | No own triggers planned | Test: no `trigger.py` and no `triggers.yaml`. Otherwise one page per trigger | Exception |
| `docs-conditions` | No own conditions planned | Test: no `condition.py` and no `conditions.yaml`. Otherwise one page per condition | Exception |

Beyond Bronze, HA.md requires clean unloading (Silver rule `config-entry-unloading`): `test_reload_keeps_one_listener` in `tests/test_init.py` shows that reload and unload leave no duplicate or orphaned listeners. Cross-check on 2026-12-19: without `async_on_unload` the test fails.

## Lifecycle (card 10, 2026-12-19)
- **Device unreachable:** The entry loads anyway. The device is still in the registry, VoicePort only waits for its events and does not need to query anything to load.
- **Device missing, not a Voice PE or the satellite is disabled:** `ConfigEntryNotReady`, HA retries by itself, at most about every 10 minutes. "Reload" does it immediately.
- **No `ConfigEntryError`:** Each of these states can be resolved without a new setup, for example by adding the device in ESPHome again. When adding, the device is created before the satellite entity, and a final error would then get stuck.
- **New device ID:** The MAC (`unique_id`) is decisive. On loading, `entry.data["device_id"]` is set to the current device. Only the device with an ESPHome satellite counts, other integrations can have the same MAC.
- **Change during operation:** If the satellite entity is removed, renamed, moved or disabled, the entry reloads.
- **Rule for new listeners:** Always register through `entry.async_on_unload`. State only in `entry.runtime_data`.

## Target player (card 11, 2026-12-19)
- **Storage:** `entry.options["media_player"]` as entity ID, at runtime `entry.runtime_data.media_player_entity_id`. `None` means: nothing selected yet, so redirect nothing.
- **Selection:** All `media_player` entities in HA except those of the Voice PE itself, which play through the internal speaker. Groups containing the Voice PE are not detected. Several entries may use the same player.
- **Reload:** `OptionsFlowWithReload` reloads after a changed selection. So do not use `add_update_listener`, HA would raise an error.
- **Missing target:** Deleted, disabled or without state and registry entry (`async_target_exists` in target.py). The entry stays loaded, HA shows the repair issue `media_player_missing`, which disappears by itself. Not available (`unavailable`) does not count as missing, playback has to handle that itself.
- **HA start:** Judged only at `CoreState.running`. `hass.is_running` is not enough, it is already true during startup.
- **Renaming:** The selection follows the new entity ID as long as the entry is loaded. Otherwise the issue appears.

## Speech volume (card 12, 2026-12-19)
- **Entity:** `SpeechVolumeNumber` in number.py, on the device of the Voice PE, 0 to 100% in whole steps, `unique_id` is `<MAC>-speech_volume`.
- **Storage:** `entry.options["speech_volume"]` (`CONF_SPEECH_VOLUME`), the only source, also for playback. Not `RestoreNumber`: HA discards restored states after 7 days without an entity and only saves them every 15 minutes.
- **Never set:** Key missing, state `unknown`. There is no invented default. Always check for `None`, never for truthiness, because 0 is valid. Suggestion for 16 and 19: without a value, do not change the volume of the player.
- **Change:** Applies immediately and without a reload, running output is not interrupted. So only read the value at playback, do not copy it to `runtime_data`.

## Input (card 13, 2026-12-19)
- **Location:** `async_listen` in incoming.py checks both events from protocol.md and passes on `SpeechRequest` (device ID, ID, URL) or the stop ID. Only the queue detects duplicate IDs.
- **Foreign satellites:** Silently skipped, because every entry only listens to its device.
- **URL:** Origin through `is_hass_url` of HA (internal, external, cloud, local IP, supervisor), so scheme, host and port. Path exactly `/api/tts_proxy/<token>.<extension>`, without query and fragment.
- **Log:** One warning with the entry title and a fixed reason, never with field contents. The URL is also missing in `repr(SpeechRequest)`. HA itself logs bus events completely at DEBUG, which VoicePort cannot prevent (note in the README, card 33).
- **Rejected response:** With a valid ID but an unusable URL the device receives `error` (since 22). Without a valid ID no report is possible, the device ends by itself after 5 s.
- **No `dependencies: esphome`:** VoicePort imports nothing from ESPHome and needs no loading order, devices and entities are in the registries. Check again if code imports `homeassistant.components.esphome`.

## Queue (card 14, 2026-12-19)
- **Location:** `SpeechQueue` in queue.py, one instance for all entries in `hass.data[DATA_QUEUE]`. This is deliberately not entry state: only this way do two satellites share a target, and after a reload new jobs wait until the old one has restored the player.
- **Sequence:** One background task per job, one `asyncio.Lock` per target player (entity ID), in order of arrival. Different players run in parallel. Groups with shared speakers count as different players and are not detected.
- **Playback:** `async_play_speech` in speech.py (since 22). It only returns once the player is restored, because then it is free for the next job.
- **Cancellation:** Stop and unloading the entry cancel the task exactly once, so the restore in `finally` runs through. Only shutting down HA can cancel in addition. A stop only applies to the own device.
- **Limits:** 60 s waiting time (`MAX_WAIT`), at most 4 open jobs per device (`MAX_OPEN`), 32 remembered IDs per device (`MAX_KNOWN_IDS`). The IDs survive a reload but not a restart of HA. The 300 s for playback are in playback.py (18).
- **Errors:** Only the type of the exception is logged, text and traceback could contain the URL. Status reports see "Orchestration".
- **Without a target player:** The response is not queued, the device receives `error` (since 22).

## Player state (card 15, 2026-12-19)
- **Location:** `async_capture_player` in player_state.py returns an immutable `PlayerSnapshot` from the HA state. It calls no action.
- **Time:** Only capture when the player is free for the job (in `async_play_speech`), not when queuing. Otherwise the state during another announcement would be saved.
- **No result:** `None` if the player is missing or `unavailable`. With `unknown` there is a snapshot with this state, card 16 must treat it as uncertain.
- **Missing values:** Stay `None`, as do unusable ones (text instead of number, negative, NaN). Check for `None`, never for truthiness: volume 0, position 0 and `False` for mute are valid. Players that are off report almost nothing in HA.
- **Position:** HA only stores the last report and its time. Only with `playing` is the time since then added, at most up to the duration. If the time is missing with `playing`, the position is `None`, because it could be minutes old. A different playback speed is not considered, HA does not report it.
- **Media:** ID and type. The ID can be a URL with a token, so it is missing in `repr` and must not go into the log. An existing ID does not mean that the media can be started again with it, card 16 decides that.

## Strategy (card 16, 2026-12-19)
- **Location:** `choose_strategy(snapshot, speech_volume)` in strategy.py, a pure function without actions. For this `PlayerSnapshot` additionally contains `supported_features`, `platform`, `is_group` and `assumed_state`.
- **`ANNOUNCE`:** Only integrations with an own adapter (`announces` in player_types.py: Sonos, Music Assistant, Squeezebox), and ESPHome under conditions, see "Further players". The feature `MEDIA_ANNOUNCE` alone is not enough: OwnTone (`forked_daapd`) accepts no volume, groups report it even if only one member supports it. With speech volume 0, `SKIP` applies.
- **`PLAY`:** `idle` or `off`, nothing is playing. Players that are off report no volume, it can then only be read after the start (19, 20). A player that was off before is turned off again afterwards (20).
- **`RESTORE`:** Playing audio with an ID that can be played again (http, https or `media-source`). With a duration, `SEEK` and a position are needed, without a duration it counts as a live stream and starts anew. Paused media has been `SKIP` since card 20.
- **`SKIP`:** Everything else, the player stays unchanged: unavailable, `unknown`, unclear `on`, app-specific IDs such as `spotify:`, URLs signed by HA, playlists, video, HA groups, assumed state (`assumed_state`). Also every active player that can have a queue (`QUEUE_FEATURES`), because HA does not report its content and the response would replace it.
- **Consequence:** While music plays on a player without native announcements, the response is often skipped. This is intended and belongs in the README (33).
- **Speech volume `None`:** Do not change the volume. If a value is set but cannot be applied, or cannot be restored during active playback, `SKIP` applies.

## Native announcement (card 17, 2026-12-19)
Sources: [HA docs for Sonos](https://www.home-assistant.io/integrations/sonos/), code `sonos/media_player.py` in Core 2026.12.2, [sonos-websocket](https://github.com/jjlawren/sonos-websocket) (as of `main`, HA uses 0.2.0). Only read, not checked on a real speaker.
- **Location:** `async_announce_sonos(hass, entity_id, url, speech_volume)` in announce.py.
- **Action:** Only `media_player.play_media` with `announce: true` and `extra.volume` (1 to 100). Sonos lowers the music itself and restores it. No `volume_set`. With speech volume `None`, `extra` is missing and Sonos chooses the volume.
- **Media type `url`, not `music`:** Sonos does not evaluate the type for announcements. If the speaker rejects the announcement with `globalError`, HA tries normal playback. With `music` it would replace the music, with `url` HA aborts with `invalid_content_type`. Check again with HA updates.
- **Volume 0:** sonos-websocket leaves it out, and the response would be audible. Hence `SKIP` in the strategy and additionally `ValueError` in the adapter.
- **Return:** Only means that the speaker has accepted the announcement, not its end (18).
- **Errors:** Are passed on. The message from Sonos can contain the TTS URL, so never log it (queue.py only names the type).
- **Audio format (23 to 26):** Sonos only accepts MP3 and WAV for announcements. HA chooses the TTS format by the announcement format that the Voice PE reports. With FLAC, HA tries anyway and writes the URL to the log as a warning. The firmware should therefore report MP3 or WAV.
- **Cancellation (since 27):** On a stop on the Voice PE or when unloading, `async_cancel_sonos` presses the HA button "cancel announcement" (button entity on the same device, `translation_key` `cancel_announcement`). It is disabled in HA by default. Without it Sonos speaks to the end, VoicePort offers to enable it, see "Stop on Sonos". Only tested with a simulated button.
- **Other adapter, not implemented:** Bang & Olufsen `overlay_absolute_volume` (0 is ignored). Until then this player falls under the other rules, so `SKIP` with a running queue. Music Assistant: [music_assistant.md](music_assistant.md), Squeezebox and ESPHome: "Further players". Daniel's HA has Sonos and Music Assistant.

## End of playback (card 18, 2026-12-19)
Sources: `sonos/media_player.py` in Core 2026.12.2, [sonos-websocket](https://github.com/jjlawren/sonos-websocket) (as of `main`), [Sonos `audioClipStatus`](https://docs.sonos.com/reference/audioclipstatus). Only read and tested with simulated states, no real player.
- **Location:** playback.py, two functions with the result `Outcome`. Only `FINISHED` is proven success.
- **Sonos, `async_play_announcement(play, duration)`:** Sonos itself reports the end (`audioClipStatus`), but HA does not subscribe to it, and the state only describes the music. So never `FINISHED`. With a known duration the player stays occupied for the duration plus 1 s (until 36: 3 s), then `UNCONFIRMED`. Without a duration 300 s, then `TIMEOUT`. An own connection to the speaker would interfere with HA internals and is not implemented.
- **Real end from Sonos (Z3, checked 2026-12-20, no change):** Read in Core 2026.12.2, Core `dev` and sonos-websocket 0.2.0 (latest, same as `main`), nothing tried on a speaker.
  - HA does not report the end. It only keeps the ID of the announcement (`last_announce_id`) for the cancel button, there is no event, state or attribute for it.
  - The connection of HA cannot be shared: `send_command` takes the next message as the answer to its command. Subscribed events would be mistaken for answers and break announcements and cancellation.
  - An own second connection could receive `audioClipStatus`. It would need the address of the speaker, the fixed API key from the library and the ID of the announcement from HA internals, plus handling of lost connections. Too much for at most about 1 s, so not built.
  - It stays at `audio_since` plus `ANNOUNCE_MARGIN`. How close this comes to the real end has not been measured. Through Music Assistant the problem does not exist, its action only returns at the end ([music_assistant.md](music_assistant.md)).
  - Reconsider if HA passes on `audioClipStatus`, or if follow-up questions on a directly connected Sonos open too early.
- **Other players, `async_play_media(hass, before, play, on_start)`:** Listens even before the action so that short audio is not missed. `before` is the state before the response, `play` may pause the music itself.
- **Start:** `playing`. If music was active before, also a different media ID, because late reports of the music otherwise look the same. `buffering` does not count. `on_start` runs at most once.
- **End:** `idle` after the start is `FINISHED`. `off`, `unavailable`, a removed player or foreign media are `INTERRUPTED`. `paused` only ends with a known duration, see "Orchestration".
- **Limits:** 20 s until the start (`START_TIMEOUT`, with the 60 s queue below the 90 s of the device), then 300 s (`MAX_PLAYBACK`). With `TIMEOUT` the response may still be playing, the caller must stop it.
- **Not detectable:** If someone stops the response, many players also report `idle`. Since 22 this can be detected by the duration, without it counts as `FINISHED`. Players that are only polled can miss short audio completely or report an unchanged media ID. Then `TIMEOUT`, never false success.
- **Errors and cancellation:** Errors of the action are passed on, the listener is always removed.

## Generic output (card 19, 2026-12-19)
Only checked against a simulated `MediaPlayerEntity` in a test HA, no real player.
- **Location:** `async_play_response(hass, before, strategy, url, speech_volume, changes, on_start)` in output.py, result `Outcome` from card 18. Only `PLAY` and `RESTORE`, otherwise `ValueError` without an action.
- **Order:** Pause, `volume_set`, unmute, `play_media`. This way the music is not heard at the new volume.
- **Pause:** Only with `playing` or `buffering`. Without `PAUSE`, `STOP` is used (many radios). If both are missing, the response replaces the media directly, and the new volume is then briefly audible with the music.
- **Mute:** If the player was muted, it becomes audible for the response, except with speech volume 0 or `None`. If it is muted but cannot do `VOLUME_MUTE`, `SKIP` applies in the strategy: a volume change can unmute it, and the mute could not be restored. Unknown (`None`) counts as not muted.
- **Volume:** If it already matches after rounding, `volume_set` is dropped. If it is unknown before (usually `off`), playback comes first and the volume is then saved and set, for at most 5 s (`VOLUME_TIMEOUT`) and only with an active player. The beginning of the response is then heard at the old volume. If it is not reported, it stays unchanged, and with short responses the player stays occupied for up to 5 s.
- **`Changes`:** Created by the caller and filled before every action, so it also applies after an error or cancellation. `interrupted`, `played` (response may be playing), `volume_level` (old volume, `None` means not changed), `speech_level` (volume set, since 21), `unmuted`. Card 20 only undoes what is in it.
- **`play_media`:** Type `music`, without `announce`, because volume and restore are controlled here.

## Restore (card 20, 2026-12-19)
Only checked against a simulated `MediaPlayerEntity` in a test HA, no real player.
- **Location:** `async_play_and_restore(hass, before, strategy, url, speech_volume, on_start)` in restore.py wraps `async_play_response` with `finally` and creates `Changes` itself. For `PLAY` and `RESTORE`, card 22 only calls this function. Result, errors and cancellation stay those of the response but only arrive after the restore.
- **Order:** Stop the response (only after an error, cancellation or `TIMEOUT`), volume, mute, media, position. Mute follows the volume because `volume_set` can unmute.
- **Paused music:** Now `SKIP` on players without native announcements, the response is dropped. It would replace the paused media, and HA cannot load it without starting it. Starting briefly and pausing immediately violates "never starts". In addition, restore.py only starts media that were `playing` or `buffering` before. Sonos is not affected. Belongs in the README (33).
- **Media:** After a response the old one is restarted with `play_media`. If the response did not happen and it was only paused, `media_play` is enough, after `STOP` it is restarted.
- **Position:** Only with a duration and a position above 0. `media_seek` waits until the player reports the old media as `playing`, at most 5 s (`LOAD_TIMEOUT`), and is then tried anyway. The beginning of the media may be heard briefly.
- **Player that was off:** Is turned off again after the response if it supports `TURN_OFF`.
- **Use by others:** With `INTERRUPTED`, or if something else is already playing after the end, only volume and mute are restored, unless the user has changed them (see "User changes").
- **Errors:** Every step has 10 s (`ACTION_TIMEOUT`) and is caught individually, the others follow anyway. If the volume fails, the music therefore starts at the speech volume. Only the type is logged, the message could contain a URL.
- **Limit:** If the player is unavailable, no restore is possible, there is only a warning. If it comes back later, it keeps the speech volume.

## User changes (card 21, 2026-12-19)
Only checked against a simulated `MediaPlayerEntity` in a test HA, no real player.
- **Location:** `VolumeWatch` in user_change.py listens during `async_play_and_restore` and decides before the restore. `async_play_media` in playback.py detects the source change. For card 22 nothing changes in the calls. Sonos (native announcement) is not affected, VoicePort resets no volume there.
- **Volume:** It is restored if the player last reports the set value, the old value or nothing at all. If players round to their own steps, the first reported value at most 5 percentage points away from the set one counts as our own (`STEP_TOLERANCE`). Any other last value is the user's choice and stays, also for the music afterwards.
- **Mute:** If the player was muted before, it is muted again, unless the user muted and unmuted it during the response. If the user mutes, it stays that way: because `volume_set` can unmute, `volume_mute` follows it. If the player cannot do this, the speech volume stays. With speech volume 0 a reported mute does not count, players also report volume 0 that way.
- **Source:** If it changes during the response, the result is `INTERRUPTED`: no music, only our own volume is restored. The response can select a source itself, so a first change up to 2 s after the start counts as its own (`SOURCE_SETTLE`). The return to the old source together with `idle` is a normal end. Before the response, any other source counts as a choice.
- **Limits:** Not detectable are a volume up to 5 points away from the set one if the player never reported the set one, a source change in the first 2 s (then `TIMEOUT` with a restart of the music is likely) and changes that the player only reports after the restore.
- **Stop and pause on the player:** Solved in 22, see "Orchestration".

## Orchestration (card 22, 2026-12-19)
Only checked in a test HA, with a simulated player and a simulated ESPHome action. No real player, no Voice PE.
- **Location:** `async_play_speech` in speech.py captures the player, chooses the strategy and calls the adapter. status.py reports to the device, duration.py measures the duration. `__init__.py` connects everything with the queue. The speech volume is only read at playback.
- **One final report per ID:** Only the queue reports, the end in exactly one place (`finally` in `_async_run`), so after the restore. Duplicate IDs report nothing. Rejected jobs (URL, no player, too many open) report `error` once through `async_reject` or `async_add`.
- **Mapping:** `FINISHED` and `UNCONFIRMED` give `finished`: Sonos accepted the announcement and had time to play it, more cannot be proven. `STOPPED`, `INTERRUPTED` and a stop on the device give `stopped`. `TIMEOUT`, `SKIP`, exceptions and a vanished player give `error`.
- **`playing`:** On Sonos after the announcement is accepted, otherwise when the player reports the start.
- **Sending:** Action `esphome.<name>_voiceport_status`, the name is `device_name` in the ESPHome entry. Same job in order, in the background, 5 s per report (`SEND_TIMEOUT`), no repetition. Playback never waits for it.
- **Duration:** `async_measure_duration` loads the response in parallel with playback through the same checked URL and counts MP3 frames or WAV bytes. At most 60 s and 32 MB, without redirects. A small own parser, because streamed files state no length and neither `tts` nor `mutagen` is then needed as a dependency. MP3 (CBR, VBR) and WAV created with ffmpeg matched to within 0.07 s. FLAC stays unknown, the firmware should report MP3 or WAV (23 to 26). If HA cannot reach its own URL, the duration also stays unknown.
- **Sonos:** Occupied for the duration plus 1 s (until 36: 3 s). Only with an unknown duration still 300 s, then `error`.
- **Stop on the player:** `idle` more than 2 s (`STOP_TOLERANCE`) before the earliest possible end is `STOPPED`: the music stays off, only volume and mute are restored. Whoever stops on the player wants silence there. A stop on the Voice PE only applies to the response, then the music continues.
- **Pause on the player:** After 10 s (`PAUSE_LIMIT`) also `STOPPED`. If the pause only began at the end, it counts as `FINISHED` and the music returns, because some players stay paused there.
- **Limits:** Without a duration the old behavior stays (a stop counts as the end, a pause ends after 300 s). If a player aborts the response early itself, this looks like a stop, and the music then stays off. Responses under 2 s always count as finished.
- **Stop during the restore:** Until now it aborted the restore, and the speech volume could stay. restore.py now shields it.
- **Stop of a Sonos announcement:** Since 27 through the button of HA, see "Native announcement".

## Texts (card 28, 2026-12-19)
Sources: [Translations](https://contributors.home-assistant.io/core/integrations/translations/) (successor of T, old links redirect) and hassfest `translations.py` (branch `dev`), both retrieved 2026-12-19.
- **Files:** `translations/en.json` is required and complete, `de.json` voluntary. No `strings.json`, no references `[%key:...%]`. If a key is missing or placeholders differ, HA shows the English text.
- **Evidence:** `tests/test_translations.py` reads the used keys from the code and compares them in both directions with both languages, checks for equal placeholders and loads the texts through HA. `test_config_flow.py` and `test_options.py` check form fields against `en.json`, the equality of keys transfers this to `de.json`.
- **hassfest** only checks `en.json` for custom integrations. The test therefore checks important text rules (no HTML, no URL, no placeholders in single quotes) for both languages. hassfest itself only runs in CI.
- **New texts:** Write keys in the code as fixed strings, otherwise the test fails. Write `en.json` first, then `de.json`. German uses "du" and "Mediaplayer". Log entries stay English.

## Troubleshooting (card 29, 2026-12-19)
Only checked in a test HA, not on the device and not with real players.
- **Reason:** `check_player` in strategy.py returns a strategy or a `SkipReason`. Its value is also the text in the log (INFO, "not played on"). `choose_strategy` still only returns `SKIP`.
- **Options:** Only what never works is rejected (`UNSUPPORTED`: group, no `PLAY_MEDIA`, `assumed_state`). Players that are off or unavailable stay selectable, because some only report their features when on.
- **Repair issue:** `async_check_support` in target.py checks with every response. `media_player_unsupported` or, if only the volume cannot be set, `media_player_no_volume`. Both share one issue ID. It disappears with the next response that the player can play in principle, and when unloading. Queue, pause and similar are only in the log because they depend on the moment.
- **Connection:** Own log texts for a foreign URL (network settings), no start within `START_TIMEOUT` (player cannot reach the internal URL), Voice PE offline and Voice PE without VoicePort firmware. Errors and waiting time now name the player.
- **Diagnostics:** diagnostics.py only includes individually listed values, never whole states. For media only whether ID, duration and position are present, free content types as `other`. Without MAC, title, source and device name, the entity ID of the player is included. Only add new fields this way.
- **Log:** Only the type of exceptions, never text or traceback, because they can contain the URL. HA itself writes bus events including the URL at DEBUG, which VoicePort cannot prevent (README, 33).
- **Limit:** With the original firmware no events arrive, so no message either. Only visible in the diagnostics (`has_voiceport_firmware`).

## CI: hassfest (card 30, 2026-12-19)
Sources: F (checked again, unchanged) and [actions/checkout](https://github.com/actions/checkout) v7.0.1, 2026-07-20.
- **Location:** `.github/workflows/hassfest.yml`. Runs on push, PR, daily at 04:23 UTC and by hand.
- **Permissions:** None at the top level (`permissions: {}`), the job only gets `contents: read` for the checkout. `persist-credentials: false`, no secrets, no `pull_request_target`.
- **Pinned versions:** Both actions are pinned by commit SHA. The action loads the hassfest image without a tag, so new HA rules apply without a change here. A red daily run can therefore come from HA. Compare the SHAs by hand before a release.
- **Checked locally:** `tests/test_workflows.py` (permissions, SHAs, triggers, also applies to further workflows) and once the [JSON schema for workflows](https://json.schemastore.org/github-workflow.json), without errors.
- **Not checked:** hassfest itself. Docker was not running locally, and the folder is not a Git repository. The external run is under "HACS: external steps".

## CI: HACS (card 31, 2026-12-19)
Sources: A and V, checked again, unchanged.
- **Location:** `.github/workflows/hacs.yml`, daily at 04:38 UTC, otherwise triggers and permissions as hassfest. No `ignore`.
- **No checkout:** The action reads the repository through the GitHub API, so the pushed state is checked. `comment: "false"`, so that the action needs no write permission for PRs.
- **Pinned version:** SHA 1ebf01c408, newer than tag 22.5.0. The image `main` stays movable.
- **Red as long as the repo is private:** The action then aborts on purpose. The workflow does not skip this. After that, license, description and topics are still missing.
- **Minimum version 2026.12.2:** The only tested HA version. Only lower it after tests with an older version, lower limit 2026.3 because of `brand/`.
- **Icon:** Own graphic, source `docs/icon.svg`. Generate again: `rsvg-convert -w 256 -h 256 docs/icon.svg -o custom_components/voiceport/brand/icon.png`, likewise with 512 for `icon@2x.png`.
- **Not checked:** The original validation code of HACS did not run locally, its rules were read and reproduced in `tests/test_hacs.py`. Since card 32 `hacs.yml` is also checked against the GitHub JSON schema.

## CI: tests (card 32, 2026-12-19)
Source: [astral-sh/setup-uv](https://github.com/astral-sh/setup-uv) v10.4.2, 2026-12-03.
- **Location:** `.github/workflows/tests.yml`, daily at 04:53 UTC, otherwise triggers and permissions as hassfest.
- **Same command:** The workflow runs the first command block from `tests/README.md` word for word. `test_tests_run_like_local` fails as soon as they differ. So always change commands in both places.
- **HA version:** Only 2026.12.2, locked with hashes in `tests/requirements.txt`. This is also the minimum version in `hacs.json`. New HA versions are only checked by "CI: beta of Home Assistant", for changing see `tests/README.md`.
- **uv:** Fixed to 0.10.4, the locally checked version. No cache, so that every run starts empty.
- **Checked locally:** The three commands in a clean copy without `.venv` (macOS) and all three workflows against the JSON schema of GitHub.
- **Not checked:** Run on Linux. Docker was not running locally, and the folder is not a Git repository. Missing system packages would only show on GitHub.
- **No coverage threshold in CI:** On 2026-12-19 two lines are missing (`announce.py` 61, `satellite.py` 49). `config_flow.py` is at 100%.

## CI: firmware (T2 and D1, 2026-12-20)
Sources: [ESP Web Tools](https://esphome.github.io/esp-web-tools/) 10.5.2, workflows of `home-assistant-voice-pe` 26.12.0, GitHub actions compared with their latest releases.
- **`firmware.yml`** compiles completely, on changes to firmware, `web/` and `tools/`, on Mondays at 05:08 UTC and by hand. Job `self-built`: `voiceport.yaml` with the example values, as users build it. Job `published`: `voiceport.factory.yaml`, then `tools/release_firmware.py`, result as artifact `firmware` for 14 days. No cache, so that every run starts empty.
- **`release.yml`** only runs when a release is published. It calls `firmware.yml` (tag must match the version), attaches image, checksum, sources and licenses to the release and then publishes the web installer on GitHub Pages. Pre-releases only get the attachments.
- **Permissions:** Only `release.yml` may write: `contents: write` for the attachments, `pages: write` and `id-token: write` for the installer, each in its own job without a checkout. `tests/test_workflows.py` checks this list.
- **Once before the first release with an image (Daniel's yes):** turn on GitHub Pages with the source "GitHub Actions", and allow tags `*.*.*` in the environment `github-pages`, because a release runs on its tag and by default only the main branch may publish.
- **Consequence:** Publishing a release also publishes the image and the installer. Daniel's yes to a release must therefore cover both.
- **If publishing the installer fails:** The first attempt for 0.9.0 ended with "Deployment failed, try again later", a repeat worked. Before repeating the failed job, delete the artifact `github-pages` of the run, otherwise there are two of them and the job stops.
- **On the device:** see [Published image on the device](#published-image-on-the-device-2026-12-20).

## Installation guide (card 33, 2026-12-19)
Sources: [Marketplace in HA](https://www.home-assistant.io/integrations/marketplace/), [HA 2026.11](https://www.home-assistant.io/blog/2026/11/04/release-202611/), [HACS](https://www.hacs.xyz/docs/use/repositories/dashboard/), ESPHome 2026.6.0 (source code), retrieved 2026-12-19.
- **HACS is now called Marketplace:** Since HA 2026.11 HACS is built into HA and can no longer be installed separately there. Since VoicePort requires 2026.12.2, the README only describes the Marketplace. `hacs.json` and a public repo remain required, custom repos need a connected GitHub account.
- **Consequence for 34, 35 and 37:** The HACS rules above are from the HACS docs. Comparison with the Marketplace: see "Packages". German menu texts read in HA 2026.12.2 since card 35 ("HA acceptance"). According to the docs a HACS link opens the Marketplace, with this repo this can only be checked after publication.
- **Order:** Test announcement (`tts.speak`), integration, firmware. Reversed when removing. Without the integration the VoicePort firmware would be silent.
- **No test through `assist_satellite.announce`:** Not available with this firmware (audio.md).
- **`--device SERIAL`:** Limits flashing to USB so that no other device on the network is hit.
- **Settings after flashing:** According to the source code `nvs` is behind the app partitions and the HA key is there under a fixed identifier. Wi-Fi credentials from the app have a different identifier than those from `secrets.yaml`. **Disproved on the device (36):** Coming from 2026.9.2, `nvs` is erased on the first start, see firmware/README.md, "Back to the original firmware".
- **Evidence:** `tests/test_readme.py` (links, sections, versions, names, firmware commands). Nothing of this was carried out in an empty HA, with a player or on the device.

## Packages (card 34, 2026-12-19)
Source: Marketplace code in HA 2026.12.2 (`homeassistant/components/marketplace`, `repositories/base.py`, `repositories/integration.py`, `utils/validate.py`), read locally.
- **No additional package rules found:** The Marketplace reads the same keys from `hacs.json` and requires the file in the root. After unpacking it checks `manifest.json` (domain, loadable version). Both are fulfilled.
- **Build:** `python tools/package.py` writes to `dist/` (in `.gitignore`). Publishes nothing. The same content and the same Python environment give the same bytes.
- **`voiceport.zip`:** Content of `custom_components/voiceport/` without a parent folder, as `zip_release` expects it. Unpack by hand to `custom_components/voiceport/`.
- **`voiceport-firmware.zip`:** Only sources and docs, named individually in `FIRMWARE_FILES`. Add new firmware files there. The finished image is a separate attachment ("CI: firmware").
- **`zip_release` stays off:** The Marketplace then loads the repository archive and only takes `custom_components/voiceport/`. So the installation does not depend on a release attachment that could be missing.
- **Release scheme:** One GitHub release per version for both parts, tag same as the version in the manifest (without `v`), both archives attached. `version` in the manifest and `voiceport_version` must be equal, otherwise the build aborts. Publishing only by Daniel (37).
- **Secrets:** Unexpected file types in the integration and hits of the pattern search (`SECRETS`) abort the build. The search only detects known patterns.
- **License:** The `LICENSE` in the root is automatically included in both archives.
- **Evidence:** `tests/test_package.py`: content, separation, import of all modules from the unpacked archive in an own process, extraction with the Marketplace code from a simulated repository archive. With example values and `esphome config` (2026.6.0) the unpacked firmware archive gives "Configuration is valid!", not compiled and not flashed.
- **Not checked:** Installation through the Marketplace UI and from GitHub, only possible with a public repo.

## HA acceptance (card 35, 2026-12-19)
Real HA Core 2026.12.2 (Python 3.14.3, macOS) in an own environment with an empty configuration, only on 127.0.0.1 and without network discovery. Neither Daniel's HA nor the Voice PE was involved, nothing flashed.
- **Structure:** VoicePort 0.1.0 from `dist/voiceport.zip`, same content as the source folder. The device was the dialog probe (`firmware/probe/dialog.yaml`, ESPHome 2026.6.0) as a program on the computer with real time limits and the `project.name` of the Voice PE, integrated through the real ESPHome integration. STT, TTS and player were test dummies. The player loaded the response by HTTP and pretended to play it for 5 s, no sound.
- **Listener measurement:** A helper integration counted the VoicePort listeners on the event bus, the observers for state and registry, and tasks and timers directly in HA.

| Check | Result |
| --- | --- |
| Installation by hand, restart | loaded, no errors, only the usual notice about a custom integration |
| Setup | entry created. Wrong device: `not_voice_pe`, second attempt: `already_configured`, unknown player: `media_player_not_found` |
| Listeners with player | 2 on the bus, 3 observers, 0 tasks, 0 timers |
| Question without music | response at 45%, then 22%, satellite idle, device reports `finished` |
| Question with music | pause, response at 45%, same media at the old position at 22% |
| Stop on the device | music back, device reports `stopped` |
| Reload during the response, then 20 times | player restored, listeners unchanged |
| Disable | all 0 |
| Shut down HA during the response | player restored before the end. The device was also shut down, so the final report is not proven here |
| Restart, device off | entry loaded, player and 45% kept, device reconnects later |
| Player renamed, disabled, back again | entry follows, repair issue appears and disappears |
| Remove during the response | player restored, all 0, entity and issues gone, ESPHome device stays |
| Question without the integration | no playback, device idle again after the limit |
| Voice PE removed in ESPHome and added again | `setup_retry` with 0 listeners, after "Reload" it answers again |
| Removal through the UI, folder deleted, restart | all 0, no message about VoicePort in the log |

- **Stays on purpose:** After removal an empty queue object (`voiceport_queue`) without listeners stays until the restart. HA itself remembers deleted entities.
- **Privacy:** The checked HA log (VoicePort at DEBUG, rest INFO) contained no TTS address. The `recorder:` exclusion from the README works: `esphome.voiceport_tts` is missing in the database, `esphome.voiceport_stop` is in it.
- **German README corrected:** "Einstellungen > Werkzeuge > Aktionen" instead of "Entwicklerwerkzeuge", "Über Link hinzufügen", "Diagnosedaten herunterladen". No change to the code was needed.
- **Not checked:** Installation through the Marketplace (only menu and warning seen), real player, sound, Sonos, HA OS.

## Releases
What changed in which version is in the [changelog](../CHANGELOG.md).
- **MIT license:** Daniel left the choice open. Compatible with HA (Apache 2.0) and both ESPHome parts (GPLv3, MIT), recognized by GitHub and OSI-approved. VoicePort contains no code from these projects (visual check). Obligations for built firmware: firmware/README.md, "License".
- **SHA-256:** The GitHub repository uses SHA-256 as its Git format. Cloning with a current Git works without further steps, a new local repo needs `git init --object-format=sha256`. The Marketplace only recognizes 40-digit commit IDs as a commit (`utils/url.py`, `GIT_SHA`). Installation by release tag is not affected, selecting a single commit probably is.
- **Next release:** Raise the version in manifest.json and firmware/core.yaml, push, wait for CI (including "Firmware"), `python tools/package.py`, `gh release create <version> dist/voiceport.zip dist/voiceport-firmware.zip`. The release workflow then adds image, sources and licenses. Release texts are in English.

## Device test (card 36, 2026-12-19)
Voice PE with VoicePort 0.1.0 (ESPHome 2026.6.0), HA 2026.12.2, Sonos One ("C Büro 2"), speech volume 20%, HA Cloud for STT and TTS. Daniel listened, times from the HA log and pipeline runs.

| Case | Result | Measurement |
|---|---|---|
| Without music | fine | response 14:12:06 to 14:12:13, loud enough |
| With music | fine, music continues | player stays `playing`. End of the question only detected after 9.3 s of audio, without music 1.7 s |
| Paused music | fine, stays paused | player stays `paused` |
| Cancel with the button | fine | announcement and satellite end 14:14:37 |
| Follow-up question, first attempt | failed | see below |
| Follow-up question, after the change | fine | answer to the follow-up question recognized (15:17:09), same conversation, follow-up response played |
| Failure: VoicePort entry disabled | fine, silent, red LED | question 15:18:37, no announcement on the speaker, device idle again after 5.0 s. Entry active again since 15:19:42 |

- **Follow-up question:** The microphone opened by itself with the same conversation. Speech only came after 5.4 s, then `stt-stream-failed`, red LED. Assumption, not proven: cloud recognition aborts after about 5 s of silence at the beginning.
- **End of a Sonos announcement:** Measured directly on the speaker with `audioClipStatus`: `DONE` 0.1 s after the length of the file (three runs, WAV 2.89 s). Newly generated TTS starts up to 0.9 s later. The margin of 3 s was therefore too long, now 1 s. In the follow-up test this varied: once VoicePort reported the end 0.8 s before `DONE`, once 0.4 s after. So the microphone can open shortly before the end of the announcement. It did not cause problems in the test. Only the final report of the speaker would be certain.
- **Not checked:** Failure of Home Assistant or the player itself, players other than Sonos, way back to the original firmware, whether the voice can specifically trigger the stop word or wake word (it did not happen in the test runs).
- **Wake word:** After flashing it is "Okay Nabu", at that time not selectable in HA (firmware/audio.md, "Consequences without a player", 2). Solution: card 39.
- **Music while listening:** VoicePort does not lower or pause the music after the wake word, this is not provided for. The consequence is the late end of the question. Daniel wants it quieter while listening, optionally switchable: card 38, see below.

## Music while listening (card 38, 2026-12-19)
Checked in a test HA with a simulated player and on the device with Daniel (measurement at the end of the section).
- **Location:** ducking.py. `async_duck_while_listening` observes the satellite entity, `PlayerDucking` changes the volume. One instance per player in `hass.data[DATA_DUCKING]`, shared by all entries: otherwise a second satellite would take the lowered volume for the old one.
- **Switch:** `entry.options["duck_music"]` (`CONF_DUCK_MUSIC`), on for new entries (Daniel's request, 2026-12-20). Entries with a selected player keep their value, without a value it is off. Changing it reloads the entry.
- **Trigger:** State `listening` of the satellite, reported by HA from the start of speech recognition until processing. Any other state restores, including cancellation, errors and `unavailable`. Follow-up questions are a new `listening`. The volume returns after 60 s at the latest (`MAX_LISTENING`).
- **Volume:** 30% of the old value (`DUCK_FACTOR`), at least 1%. Example: 22% becomes 7%. With Sonos too through `volume_set`.
- **Untouched:** The player is not playing, is muted, reports no volume or is already at 1%, cannot do `VOLUME_SET`, is an HA group or has an assumed state.
- **Before the response:** `async_release` runs before the player is captured and waits at most 10 s for the old volume, even if another entry lowered it. Lowering only happens with the lock of the queue, so never during a response. If a second satellite is still listening afterwards, the music stays loud for it.
- **User changes:** `VolumeWatch` as with the restore. A chosen volume stays, a mute too.
- **Errors:** Restoring is tried up to twice, each time waiting 5 s for the player's report. If the player fails while quiet, the volume follows after its return, for at most 10 minutes. It is also restored when HA shuts down.
- **Limits:** If HA crashes while listening, the music stays quiet. Likewise if both attempts fail (warning in the log). Music that only starts while listening is not lowered.
- **Evidence:** `tests/test_ducking.py` (35 cases) for on, off, no music, cancellation, errors, user changes, follow-up question, response and two satellites.
- **Device test (15:40 to 15:42):** Sonos One, HA 2026.12.2, shortly after a restart of HA. Daniel: everything fine. Times from HA history and pipeline runs, they show when HA reports the new volume:

| Case | Volume | quieter after `listening` | back after its end |
|---|---|---|---|
| First question, speech recognition failed (`stt-stream-failed`) | 10 → 3 → 10% | 5.8 s | 3.1 s |
| Question with music, answered | 23 → 7 → 23% | 2.7 s | 1.5 s, 3.0 s before the end of processing |
| Canceled while listening | 10 → 3 → 10% | 0.6 s | 0.5 s |
| Music paused, two runs | unchanged 10%, stays paused | | |

- **End of the question:** Detected after 5.5 s of audio with quiet music (card 36 with loud music: 9.3 s). One run each, different sentences, so only an indication.
- **Not proven on the device:** Follow-up question. There was none in the evaluated runs with music (`continue_conversation` was `false`). It triggers the same `listening` and is tested automatically.
- **Open for card 40:** Lowering was slow at first and got faster with every run. Cause not investigated, HA had only just been restarted.

## Wake words (card 39, 2026-12-19)
Both fields of the ESPHome integration through `wake_words.py`, explanation in firmware/audio.md, "Wake words". Daniel wanted two words as in the original.
- **Preliminary attempt:** An own select field in the firmware was built, flashed, selectable in HA and survived a restart of the device. It was rejected and is no longer in the firmware.
- **Installed:** 16:55 HA restarted, Voice PE flashed with the firmware without the field. Both fields are available ("No wake word" and three words), the additional field has disappeared from HA.
- **Two words:** "Hey Jarvis" and "Okay Nabu" selected, the device reports both as active (`assist_satellite/get_configuration`).
- **Finding:** If the fields had never been available before, the first one showed "No wake word" although "Hey Jarvis" was active. In this case `wake_words.py` now asks a second time, then ESPHome adopts the active word. Only tested automatically, loaded in Daniel's HA from the next restart.
- **Speech test (17:27 to 17:28):** After the restart of the device both words responded according to Daniel. HA shows two answered requests on the Voice PE for this. Cloud recognition misunderstood the first question ("This is"), the second correctly. In between, the device opened the microphone because of the assistant's follow-up question, this run ended after 2 s.
- **Not checked on the device:** "No wake word" in the second field and whether the second word starts "Assistant 2". With Daniel both are currently the same assistant (EnhancedGPT, "Preferred"), and HA does not log the spoken word.

## Performance (card 40, 2026-12-19)
Before the changes: HA 2026.12.2, assistant "EnhancedGPT" (own agent, forwards to OpenAI), HA Cloud for STT and TTS, Sonos One. Times from HA history and logged actions, 12 answered requests from 14:11 to 17:28.

| Section | Values in s |
|---|---|
| Recognized question to finished response text (`processing` to `responding`) | 2.3 to 9.4, median 4.4 |
| `responding` to call of `play_media` (11 requests, once VoicePort was disabled) | 0.08 to 0.63 |
| `play_media` to acceptance by Sonos (the same 11) | 0.02 to 0.85, twice 1.6 and 2.7 |
| Music quieter: `listening` to call of `volume_set` (3 runs) | under 0.02 |
| Music quieter: call to report of the new volume in HA | 5.8, 2.7, 0.6 |

- **Bottleneck:** The agent. VoicePort waits for `TTS_END`, so for the whole text.
- **Streaming in HA:** From more than 60 characters of response text HA reports `tts_start_streaming` and the URL from `RUN_START` delivers audio while the text is being created (`assist_pipeline/default_pipeline.py`, `STREAM_RESPONSE_CHARS`). HA Cloud TTS can do this. The original starts the internal player with it, the VoicePort firmware does not evaluate the event. Derived from the source code.
- **Music quieter:** VoicePort calls the action immediately. The delay is behind it, at Sonos or in the report to HA. When it gets audibly quieter has not been measured yet.
- **Consequence for faster responses:** Before every response `async_release` waits until HA reports the old volume (up to 10 s). This was not noticeable so far because the agent took longer.

**Measurement round before** (Daniel, 17:53 to 17:56, six questions without anything unusual). Sources: `assist_pipeline/pipeline_debug`, logged actions, `audioClipStatus` and `playerVolume` directly on the speaker (only read). Seconds, clocks of the Mac and HA equal to about 0.2 s.

| Question | Text recognized to first piece of text | to `tts_start_streaming` | to text finished | `play_media` to sound on the speaker | Text recognized to sound |
|---|---|---|---|---|---|
| Time, without music | 3.29 | not applicable (17 characters) | 3.55 | 1.16 | 4.86 |
| Sky, without music | 1.42 | 1.49 | 2.01 | 0.53 | 2.59 |
| Lights, without music | 2.48 | 2.61 | 3.53 | 1.50 | 5.27 |
| Time, with music | 3.03 | not applicable | 3.27 | 0.58 | 4.05 |
| Sky, with music | 1.68 | 1.71 | 2.52 | 0.57 | 3.25 |
| Lights, with music | 2.70 | 2.78 | 3.02 | 1.85 | 5.08 |

- **Largest share:** the agent. Even the time takes over 3 s because it makes two rounds for it.
- **Early start:** With these short responses it saves at most 0.2 to 1 s by calculation, more with long ones.
- **Music quieter:** The speaker changes the volume 24 to 52 ms after `volume_set`. HA only reports it 0.3 to 1.0 s later. The 5.8 s above were the report, not the sound.
- **End of speech:** In HA the new speech recognition is turned on under "Labs" (`stt_v2`, Soniox through Home Assistant Link, covers German). It detects the end itself (`requires_external_vad: false`). In all seven runs of 2026-12-20 the end came together with its text, not from the detection of finished speech (0.7 s with "default"). The earlier estimate that "aggressive" saves 0.45 s is therefore obsolete. Daniel rejected "aggressive". How long after the last word the end is detected has not been measured.
- **`finished`** came between 0.89 s too early and 0.56 s too late compared with the real end on the speaker.

**Measures**

| Measure | Where | Active |
|---|---|---|
| Hand over the response already at `tts_start_streaming` (firmware/audio.md, "Early start") | Firmware | since 2026-12-19, 18:10 |
| HA answers simple commands itself: assistant "EnhancedGPT schnell" with `prefer_local_intents`, otherwise the same | HA, only Voice PE | since 2026-12-19, 18:10 |
| Before an announcement no longer wait for the report of the old volume, only for the acceptance (`async_release`) | Integration | only after installation and HA restart |
| Count the end of the response from the first audio from HA instead of from the acceptance (`audio_since`) | Integration | only after installation and HA restart |

- **Until then:** With long responses `finished` can come slightly earlier than before because of the early start. With a follow-up question the microphone could open while the speaker is still talking.
- **Limit of `prefer_local_intents`:** State questions and "Play …" still go to the agent.
- **Not checked:** Behavior of Sonos if the audio stalls in the middle of the response.
- **Evidence on the computer:** 479 tests, dialog probe without errors. It found a lost stop shortly before the end of the agent, fixed.

**Measurement round after, part 1** (Daniel, 2026-12-20, 08:25 to 08:27, without music, one measurement each). Compared is "text recognized to call of `play_media`". The recording did not capture the sound on the speaker, it was no longer running.

| Question | before | after | Reason |
|---|---|---|---|
| Time | 3.70 s | 1.43 s | HA answers itself |
| Sky | 2.06 s | 1.89 s | handover 0.49 s before `TTS_END`, the agent took 0.25 s longer than before until the first text |

- **Early start on the device:** one job, `finished` after 14.5 s, then idle.
- **Echo Show 8 as a second satellite:** Both devices listen to the same wake word. Once the Echo Show won and answered the question, HA discarded the request of the Voice PE (`duplicate_wake_up_detected`).

**Measurement round after, part 2** (Daniel, 2026-12-20, 08:27 to 08:31, one measurement each, lights and sky compared with values from 2026-12-19). Seconds, with sound on the speaker.

| Question | Text recognized to sound, before | after | Handover before `TTS_END` | `play_media` to sound |
|---|---|---|---|---|
| Long story (4129 characters), without music | not measured | 1.60 | 5.47 | 0.66 |
| Lights, without music | 5.27 | 5.14 | 0.26 | 1.25 |
| Sky, with music | 3.25 | 2.16 | 0.22 | 0.77 |
| Lights, with music | 5.08 | 4.69 | 0.23 | 1.91 |

- **Early start:** worthwhile for long responses (over 5 s), for short ones 0.2 to 0.5 s. The rest of the differences varies with the agent.
- **Lights:** still the slowest, the agent takes 2.6 to 3.8 s until the first text.
- **Stop:** The wake word stopped three responses, including the story. The speaker fell silent 16 to 53 ms after the cancellation by VoicePort.
- **Music quieter:** 13 to 20 ms after `volume_set`, louder 44 to 295 ms.
- **`finished`** came 0.32 and 0.97 s too early with the old integration. `audio_since` fixes this as soon as the new integration is running.
- **Time with music:** not measured, once "Spätestens." was recognized.
- **Log:** no messages from VoicePort.

**Speaking without a pause after the wake word** (Daniel's question, 2026-12-20, only checked, nothing changed)
- This is not done by Soniox but by "Next-generation voice" in HA Labs. Turned on in Daniel's HA, `voice_support` is loaded. The function needs the beta firmware of the Voice PE.
- VoicePort is based on 26.9.0 and ESPHome 2026.6.0. There the device plays the wake sound, waits 300 ms and only then records. What is said before is missing.
- From ESPHome 2026.12.0, `wake_word_audio` (in the base 26.12.0, pre-release: 1500 ms buffer) keeps the audio around the word. The wake sound and waiting time are then dropped.
- **Needed:** Adopt base 26.12.0 and ESPHome 2026.12.1, check `dialog.h` (protected fields), `wake_words.py` and the probes, flash.
- **Risk:** Pre-release. According to home-assistant/core, issue 197655, a real "Okay Nabu" is occasionally rejected with 26.11.0.

**Implemented on 2026-12-20** (with Daniel's yes): base 26.12.0, ESPHome 2026.12.1, flashed at 08:45.
- **On the computer:** Dialog probe 54 of 54, including five new ones for responses that arrive while the microphone is closing. Protocol probe without errors, 479 tests.
- **On the device:** connected, wake words, assistants and sensitivity kept. Device log: "Wake word audio requested" and "Buffering wake word audio". Speech test see below.
- **Side effect:** Music Assistant additionally lists the Voice PE as a new player (`media_player.wz_ha_voice_pe_2`), the previous one still exists.
- **Back:** The previous firmware is on Daniel's Mac in `firmware/build/vor-26.12/`, the source state is commit 353db96.

**Speech test with Daniel, 2026-12-20, 08:47 to 08:49:** The first two to three attempts had no response, then everything worked.
- **Cause:** In the first two attempts there was still no verification result from "Voice Support" after 3.0 and 2.0 s, and the device aborted (`satellite_aborted`). They were the first verifications ever, before that the app always reported "not checked". After that the verification took 0.69 to 1.31 s. The app probably takes longer the first time, this is not proven. There are no events for the third attempt (08:47:42), its cause is open. No wake word was rejected.
- **Measured:** five dialogs, all questions recognized correctly. Time: text recognized to `play_media` 0.04 to 0.07 s, with "Okay Nabu" to quiet music 0.80 s. Stopping the story with the wake word works.
- **Fixed:** The device now waits 5 s instead of 2 s, HA then responds even without a verification result. Built and flashed on the same day. The case of a slow verification has not yet occurred with the new firmware.

## Faster assistant (P1, 2026-12-20)
Home Assistant only, no firmware. Measured without speech with `conversation.process`, time to the finished text in s, both agents alternating. Details and way back in the local change log.

| Question | previous agent | new |
|---|---|---|
| Lights | 4.25 to 5.94 | 0.11 to 1.17, HA answers itself (sentence trigger) |
| Sky | 2.16 to 3.56 | 2.01 to 2.76, "OpenAI schnell" without web search; with web search 1.94 to 10.4, no proven advantage |
| Temperature | 2.84 to 3.97 | 2.37 to 2.98, "OpenAI schnell" without web search |

- **Active:** only the sentence trigger. "OpenAI schnell" is created but not assigned. The assistant of the Voice PE runs through Video Assist, whose fallback agent applies to all assistants. Assigned directly, video commands would be lost.
- **"Priority" at OpenAI:** no advantage in one run, off again.
- **Disturbance:** The server was at full load from about 09:59, HA responded with a delay of up to 2.5 s. Repeat the agent comparison with a free server.
- **Speech test with Daniel, 10:37 and 10:38, server at 96 to 99% load:** "slow".
  - Attempt 1: recognized correctly, HA answered itself in 0.66 s. Text recognized to `play_media` 1.02 s. Before that: verification of the wake word 3.5 s without a result (`timed_out`), text only 7.9 s after the start.
  - Attempt 2: only "Lichter sind an." recognized, so it went to OpenAI, 13.9 s to the text. Verification again `timed_out` (2.9 s). Since 10:42 the sentence trigger treats "welche" as optional.
  - Attempt 3: canceled after 3.8 s, the start alone took 3.6 s.
  - Comparison: In the morning the verification took 0.69 to 1.31 s. Start of the sound on the speaker not measured.
- **Open:** Speech test with a free server.

## Way back to the original firmware (Z5, 2026-12-20)
On Daniel's Voice PE, from VoicePort (image of card 41, built with own Wi-Fi credentials) to 26.9.0, with the official installer in the browser. Daniel flashed, Home Assistant was checked afterwards through its interface. No restart of Home Assistant.
- **Works:** Version 26.9.0 (ESPHome 2026.6.0) reported, existing device and entities kept, the Voice PE answers itself (Daniel), the player of VoicePort stayed silent.
- **Wi-Fi:** entered in the browser. "Erase User Data" is only an offer after the installation and was not used.
- **Encryption:** Home Assistant asked to confirm that encryption was removed. After that the config entry contained a key again and the device no longer reported that it was waiting for one.
- **Back to default:** wake word "Okay Nabu", sensitivity "Slightly sensitive", volume 50%. Kept: assistants, name, area, speech volume and player of VoicePort.
- **Not checked:** way back from the published image, restoring 2026.9.2 with `esptool`, installation with erased storage.

## Published image on the device (2026-12-20)
On Daniel's Voice PE, directly after the way back, starting from 26.9.0. Daniel updated the integration to 0.9.0 through the Marketplace, restarted Home Assistant and flashed following the guide.
- **Works:** The Voice PE reports 0.9.0 (ESPHome 2026.12.1) with the build time of the published image, so it is not a self-built one. VoicePort recognizes the firmware, the connection has a key again, player and speech volume are unchanged. Daniel: works as it should.
- **Settings:** Sensitivity and volume were still at the defaults of the original firmware and were set again by hand.
- **Not checked:** Wi-Fi setup through Bluetooth, installation with erased storage, Windows and Linux. Whether Wi-Fi had to be entered again for this step was not recorded.

## Comparison with hass-tts-relay (R1 to R10, 2026-12-20)
Daniel: implement everything from the comparison except R11 (a mode without our firmware). [hass-tts-relay](https://github.com/charludo/hass-tts-relay) is under the AGPL-3.0, so only ideas were used and no code. The following sections belong to it.
- **Sources:** code of HA Core 2026.12.2, ESPHome 2026.12.1 and pysqueezebox 0.14.0.
- **No firmware change:** The device does not learn from HA what the assistant did, only the text. The integration can read it, see "Response rules".
- **Checked:** automated tests, hassfest from Core 2026.12.2 without findings, and a test HA with the real `assist_pipeline`, `conversation` and `intent_script` (English sentences). Nothing of it on a real player or the Voice PE.

## Stop on Sonos (R4, 2026-12-20)
- **Location:** `async_watch_cancel_button` in target.py, the dialog in repairs.py. Issue `sonos_cancel_disabled_<entry_id>`, fixable.
- **When:** The selected player belongs to the `sonos` integration and its cancel button was disabled by the integration. If the user disabled it, there is no issue.
- **Effect:** After the confirmation the button is enabled in the entity registry. HA reloads the Sonos entry itself after 30 s.
- **Ignored issues:** The issue is not deleted on unload, otherwise one the user ignored would return with every reload. It goes with the entry, with another player or once the button is enabled.
- **Manifest:** `repairs` and `http` are dependencies, because hassfest does not list them among those that may be used without it.

## Action stop (R5, 2026-12-20)
- **Location:** `voiceport.stop` in services.py, registered in `async_setup`, so automations stay valid while an entry is not loaded.
- **Effect:** Cancels running and waiting jobs like a stop on the device and returns once the players are restored, after 30 s at the latest (`STOP_TIMEOUT`). The device receives `stopped`, so it does not listen again after a question.
- **`device_id`:** Optional, one or more Voice PEs. An unknown or unloaded one is an error, and then nothing is stopped.

## Same announcement (R6, 2026-12-20)
- **Location:** `async_play_once` in repeats.py, called while the player is reserved.
- **Recognition:** Every Voice PE gets its own address, so the SHA-256 of the sound is compared. HA generates the same text only once and serves both from its cache. The sound is loaded anyway to measure the length.
- **Conditions:** other device, same player, both received within 5 s, and the first one was played or stopped. After an error the second one is played. If the comparison does not succeed within 5 s, too.
- **Report:** The second device receives the final status of the first one, without `playing`. Responses to questions are never compared, only announcements, which have no pipeline run.
- **Limit:** Custom media that HA converts for each device can differ in its bytes. It is then heard twice.

## Response rules (R1 and R2, 2026-12-20)
- **Location:** `async_find_run` and `async_choose_reply` in rules.py. Options `not_understood` and `confirmation` with `speak` (default), `sound` or `silent`.
- **Source of the result:** `hass.data["assist_pipeline"].pipeline_debug`, the last 10 runs per pipeline, the same data as the debug view of HA. The run is found by the path of the response address in `run-start`, the result is in `intent-end`. It is only read, and read when the event arrives. If something is missing or looks different, the response is spoken.
- **Not recognized:** only `no_intent_match`. Other errors name a reason that the user should hear.
- **Confirmation:** `action_done` with at least one target and none that failed. Without a target, the text is the result (time, timer).
- **Only what HA handled itself** (`processed_locally`), and no follow-up question. A language model reports every answer as done. With such an agent, unrecognized sentences go to it, so `no_intent_match` never occurs there.
- **Card:** `type: voiceport`, `title: silent` keeps a response silent, without any option.
- **Long responses** that start early have no result yet and are spoken.
- **Report:** A silent response receives `stopped`, not `finished`, so the device does not listen again. The LED does not turn red.
- **Evidence with the real agent:** "turn on ..." and "set ... volume to 40%" gave a confirmation, nonsense `no_intent_match`, an unknown device `no_valid_targets`, the time no target, "is ... on" `query_answer`, and a card from `intent_script` silence.

## Sounds (R3, 2026-12-20)
- **Location:** sounds.py. `SoundView` serves `/api/voiceport/sounds/<name>`, `async_get_sound_url` uses the host of the response that is replaced, because the player can reach it.
- **Own files:** `<config>/voiceport/sounds/confirm` and `error`, as `.mp3` or `.wav`, MP3 first. Sonos plays only these formats as an announcement. Looked up on every use, so no reload is needed.
- **Built in:** two generated notes each (0.28 s, 24 kHz WAV). No foreign sound files, so no license question.
- **No login:** The player cannot log in. Only the fixed names are served, so neither other files nor paths outside the folder can be reached.

## Volume commands (R7, 2026-12-20)
- **Finding:** There was a race. The state changes to `processing`, VoicePort sets the old volume, and HA carries out the command about 20 ms later. The player reports the old volume only 0.5 to 3 s later (card 38, card 40). "10% quieter" was therefore calculated from the lowered volume, or the old volume arrived after the command and overwrote it.
- **Solution:** `async_listen_for_commands` in volume_command.py reads `HassSetVolume` and `HassSetVolumeRelative` with their result from the chat log of `conversation`, which both HA and language models fill. `PlayerDucking.async_repeat` applies the command once more, to the old volume.
- **When:** while the volume is lowered or up to 2 s after its return (`COMMAND_WINDOW`), only for this player and once per command. A second entity of the same speaker also counts, if one of the two belongs to Music Assistant and both have the same unique ID (`async_is_same_speaker`). In Daniel's HA only the Sonos entity is exposed to the assistant, while Music Assistant plays. Otherwise the command of HA is right.
- **Steps ("up", "down"):** first the old volume, then `volume_up` or `volume_down`, because only the player knows its step.
- **Rejected:** restoring earlier from the firmware. The speech engine usually detects the end itself, so there is hardly any lead. Changing methods of the player was ruled out from the start.
- **Evidence:** `tests/test_volume_command.py` with a late report, and the real agent, whose chat log gave all three kinds of command. Not checked: other ways to change the volume, such as scripts of the user.

## Sonos lowers the music itself (R8, 2026-12-20)
- **Location:** `_async_start_clip` in ducking.py, option `duck_with_announcement`, off by default.
- **Sequence:** 15 s of silence as an announcement when listening starts, ended with the cancel button. The volume of the speaker is never changed.
- **Conditions:** Only Sonos and only with the button enabled. Without it, or if Sonos rejects the announcement, the volume is lowered as usual.
- **Open:** How fast the button ends the silence, and whether the response then starts without a gap. This decides whether the option is worth it and needs a real Sonos speaker, selected directly and not through Music Assistant.

## Further players (R9, 2026-12-20)
Only read and tested with simulated players. The comparison asked for a test of volume and continuation first. It is still missing, the README says so.
- **Squeezebox:** `play_media` with `announce: true`, type `music`, `extra.announce_volume` from above 0 to 1. pysqueezebox saves playlist, position, volume and power state, waits for `stop` and restores everything. The action only returns then, so `finished` is reported as for Music Assistant. A paused playlist stays paused.
- **Stop on Squeezebox:** Canceling the action would skip the restoration. VoicePort therefore sends `media_stop`, waits for the action (at most 30 s) and only then reports `stopped`.
- **ESPHome:** Only with active media and `PAUSE` together with `MEDIA_ANNOUNCE`. ESPHome reports `PAUSE` for the `speaker` player only with separate pipelines for media and announcements. With a single one, the announcement would replace the media.
- **ESPHome, limits:** no volume for a single announcement and no canceling. If the player is muted, the response is skipped. Without active media `PLAY` applies, with the speech volume.
- **Before every announcement** the old volume must have been reported, because Squeezebox would restore the lowered one and ESPHome would speak at it.

## Device test of 0.10.0 (2026-12-20, from 19:29)
HA 2026.12.3, firmware 0.9.0, player: Music Assistant on a Sonos speaker, speech volume 20%. From the recorded actions of HA and what Daniel heard.
- **Sound instead of a confirmation:** light switched on, `confirm.wav` played, `finished` after 0.8 s.
- **"Quieter" while music plays:** lowered from 36 to 11%, afterwards 26%. The response came as speech, presumably because a language model answered.
- **`voiceport.stop` during a long response:** the device received `stopped` within 2 ms, but the speaker kept talking. Music Assistant cannot cancel an announcement, and the Sonos button only cancels those that Home Assistant started itself. With the Sonos entity selected, the response fell silent at once: `voiceport.stop`, the button and `stopped` within 25 ms (19:33, music paused).
- **Limits of this test:** The language model took 3 s for "quieter", so the old volume had long been reported and the repeated command was not needed. Not tested: lowering by announcement, enabling the button through the repair message (it was already enabled), the same announcement on several devices.

## Update in the Marketplace (D4, 2026-12-20)
Sources: `components/marketplace` in HA 2026.12.2 (`base.py`, `update.py`, `repositories/integration.py`) and the texts of `home-assistant-frontend` 20261125.5, which this version pins, in both languages.
- **Finding a new version:** Installed repositories outside the catalog are checked at the start and then every 48 hours, and only with a connected GitHub account. "Refresh information" in the three dots menu checks at once. Without this hint, an update seems to be missing for up to two days after a release.
- **After the update:** The Marketplace creates the repair message "Restart required for VoicePort", because the loaded code keeps running until the restart.
- **Pre-releases** are only offered after "Include pre-releases" in the same menu.
- **On Daniel's HA:** The update to 0.9.0 ran through the Marketplace ([Published image on the device](#published-image-on-the-device-2026-12-20)). On 2026-12-20 at 20:12, 8 minutes after the release of 0.10.1, the update entity still named 0.9.0 as the latest version, while the pre-release 0.10.0 was installed. This is as expected from the code.
- **Not checked:** the described path click by click in the interface. The update to 0.10.1 is the opportunity.

## Default catalog of HACS (D3, 2026-12-20)
Sources: [Include default repositories](https://www.hacs.xyz/docs/publish/include/), the pull request template and the checks (`scripts/check/`) of [hacs/default](https://github.com/hacs/default), all read on 2026-12-20. The catalog also feeds the Marketplace.

| Requirement | Status |
| --- | --- |
| Can be added as a custom repository | fulfilled, installed that way in Daniel's HA |
| Public, not archived, description, topics, issues | fulfilled, read through the GitHub API |
| License recognized by GitHub and OSI-approved | fulfilled, MIT |
| HACS Action without errors and without `ignore` | fulfilled for 0.10.1: [run](https://github.com/ringind/voiceport/actions/runs/50667118754) |
| hassfest without errors | fulfilled for 0.10.1: [run](https://github.com/ringind/voiceport/actions/runs/50667119402) |
| Full release after the actions passed | fulfilled, [0.10.1](https://github.com/ringind/voiceport/releases/tag/0.10.1). The same content had passed both actions in the pull request before |
| Icon in `brand/`, valid manifest and `hacs.json` | fulfilled, `tests/test_hacs.py` and `tests/test_manifest.py` |
| Domain not in HA Core | fulfilled, `voiceport` is not in the development branch |
| Submitted by the owner, not by an organization, from an own branch of a fork | fulfilled, checked there automatically |

- **Change in `hacs/default`:** one line in the file `integration`, `"ringind/voiceport"` between `rine77/homeassistantedupage` and `rinyakok/homeassistant_idokep`. The list is sorted without regard to upper and lower case.
- **Pull request:** title "Adds new integration [ringind/voiceport]". Fill in the template completely, otherwise it is closed. Do not request a review.
- **Waiting time:** HACS speaks of months. 682 pull requests were open and ready for review, the oldest from 2026-10-02. Some from 2026-12-13 were merged after five days.
- **SHA-256 as the Git format** is no obstacle in the code: the catalog uses the release tag, and the commit is only shown in short form. No other case is known, so this is not proven.
- **Submitted** on 2026-12-20 with Daniel's yes: [hacs/default 16859](https://github.com/hacs/default/pull/16859). All automatic checks there pass, the review is pending.

## CI: beta of Home Assistant (T1, 2026-12-20)
- **Location:** `.github/workflows/beta.yml`, daily at 05:23 UTC and by hand, commands as in `tests/README.md`. Runs on GitHub only once it is on the main branch.
- **Version:** The newest one on PyPI. `>=0b0` allows pre-releases for these two packages only. Checked with the state of PyPI shortly before 2026.12.0 (`--exclude-newer`): 2026.12.0b7 is chosen, all other packages are stable. Between the betas, the newest stable version runs.
- **Extra `bluetooth` (2026-12-21):** The first scheduled run failed in every test: habluetooth 10.0.1 has no `recover_adapter` any more, which the bluetooth fixture of `pytest-homeassistant` patches. Without the extra nothing pins habluetooth, so the newest one came in. The extra pins the versions HA itself uses (2026.12.3: habluetooth 7.2.1). With it all 828 tests pass on the computer.
- **Blocks nothing:** no run on a push, pull request or release. If it fails, GitHub sends an email.
- **Internals:** The tests for `rules.py` and `volume_command.py` use fakes and would not notice a change in HA. `tests/test_ha_internals.py` therefore looks for the names they read in the source of HA, as `test_method_of_home_assistant` already does for `wake_words.py`. It notices renamed or removed names, not a changed meaning.
- **Evidence:** On 2026-12-20 all tests pass on the computer with 2026.12.3, apart from the one for the pinned version, which is left out. Not yet run on GitHub.

## CI: dialog probe (T3, 2026-12-20)
- **Location:** `.github/workflows/probe.yml`, on changes to `firmware/` or the workflow, on Mondays at 05:41 UTC and by hand. Commands as in [firmware/audio.md](../firmware/audio.md), a test compares them.
- **Not part of `firmware.yml`:** `release.yml` calls that one. The probe depends on real time limits of 1.5 to 3 s, so a slow runner could otherwise hold up a release.
- **Changes to the probe:** It waits up to 10 s for the program to start, and for the LED of an early start. On GitHub its message sometimes arrived just after the check, so the first runs failed although the device did everything right. If the probe fails, the job shows the end of the program's log. The firmware itself is unchanged.
- **Evidence:** The commands of the workflow in a clean copy on the computer (macOS): 70 of 70 checks, 48 s including compiling. Without a running program it fails as it should.
- **Linux:** runs on GitHub since the pull request for this change. The protocol probe (`check.py`) also passes, but still only runs on the computer.

## Output player (N3, 2026-12-20)
- **Location:** selection.py and select.py. Options `more_media_players` (list) and `selected_media_player`, which the entity writes without a reload, like the speech volume. If the selected player is no longer offered, `media_player` applies. Another `media_player` in the options resets the selection.
- **Entity:** only with at least two players, otherwise it is removed from the registry. Its choices are entity IDs, because names are not unique (Sonos and Music Assistant).
- **Fixed during a question:** from `listening` until the satellite is `idle`, `unavailable` or `unknown`. So the player whose music was lowered is also the one that speaks. Announcements without a question before them use the selection at once.
- **Renamed or missing players:** A rename is followed in all options. Every selectable player has its own repair issue if it is missing. The Sonos button is offered for one speaker after the other.

## Further players while listening (N4, 2026-12-20)
- **Location:** option `duck_media_players`, independent of `duck_music`. Same code per player as for the output player, so restoring, user changes and several Voice PEs work the same way.
- **State `on`:** also counts as audible, because many TVs report nothing else.
- **Same speaker twice:** If two entities belong to one speaker (`async_is_same_speaker`), only the first one is lowered. Otherwise the second one would take the lowered volume for the old one.
- **Until the end of the response (N4b, Daniel, 2026-12-21):** Only while listening was too short: on the device the Sonos speaker got its old volume back after 2 to 4 seconds and did not even report the lowered one. Now they stay low until the satellite is `idle`, `unavailable` or `unknown`, at most 5 minutes (`MAX_HOLD`). The output player still returns when listening ends, because its volume matters for the response.
- **Volume commands:** A command such as "TV quieter" during the question meets the lowered volume. VoicePort then ends the lowering of this player and applies the command to its old volume (`async_repeat`), the same as for the output player. Also if another satellite is listening at that moment.
- **After a crash of HA while listening,** all lowered players stay quiet until HA has started again ([fast_path.md](fast_path.md)).

## Test output (N5, 2026-12-20)
- **Location:** button.py and output_check.py. Uses the queue, ducking, strategy and playback of a response, but not the Voice PE, so it also works with the original firmware, and never the fallback.
- **Proof that the player reached HA:** Sonos accepts an announcement even if it cannot load it. So every test has its own address, and VoicePort counts how often it is loaded, apart from its own measurement. If nobody loads it up to 5 s after the calculated end, this is an error. With Music Assistant and ESPHome, their server or HA loads the sound, so this does not prove that the speaker plays it.
- **Messages:** one text for every reason in `SkipReason`, in both languages. A stop by the user is not an error.

## Voice PE as the fallback (N2, 2026-12-20)
Option `voice_pe_fallback`, on by default, also for entries without a stored value (Daniel, 2026-12-20). Read in the code of ESPHome 2026.12.1 and HA 2026.12.2 and tested with a simulated player, not on the device.
- **When:** `check_player` gives a reason not to play, checked right before the playback. Not at speech volume 0, because somebody wants silence then. Not after an error or a missing start, because the player can have the response.
- **Announcement instead of media:** The firmware lowers its media by 20 dB until the dialog has ended, so normal playback would hardly be heard. The announcement pipeline is also the one the original firmware uses for responses. It speaks at the volume of the Voice PE.
- **No second conversion:** Speech and announcements already have the format of the Voice PE (MP3), so `bypass_proxy` is set. The sounds are WAV files, which HA converts.
- **Stop:** The stop action of HA only reaches the media pipeline. A new announcement replaces the running one, so 0.2 s of silence (`pause.wav`) ends it.
- **End:** calculated from the length plus 1 s, as for Sonos. Only then `finished` follows, and after a question the device listens again.
- **Several Voice PEs:** With a failed player, the same announcement is heard on each of them. If the player of the Voice PE is speaking for another one, the response is skipped instead of waiting, which could block both.
- **Open:** nothing beyond the [device test of 0.11.0](#device-test-of-0110-2026-12-21).

## Device test of 0.11.0 (2026-12-21)
Pre-release 0.11.0 through the Marketplace, HA 2026.12.2, one Voice PE, Sonos One "C Büro 2" as the output player, Sonos Port "C Büro" as the second one. Daniel listened and reported each case as OK or not, details from the logbook and the history of HA.

| Case | Result |
| --- | --- |
| Button "Test output" (N5) | OK, test sound on the selected player |
| Voice PE as the fallback (N2) | OK: with the player unavailable the Voice PE answered, at a suitable volume. Stop by button and by "Stop" and the follow-up question worked |
| Switching the output player (N3) | OK. The entity takes precedence over the field in the options until it is switched again or the field is changed. That once looked like an error during the test, but it is as intended |
| Further player while listening (N4) | Not audible. VoicePort set 0.22 instead of 0.75 at each question and the old volume 2 to 4 s later, when listening ended. Sonos did not report the lowered volume. Changed to N4b, see [Further players while listening](#further-players-while-listening-n4-2026-12-20) |

After the change to N4b, 0.11.1 on the same setup: "C Büro" went from 0.75 to 0.22 when listening started and back at the moment the satellite was `idle`, both times 35 to 40 s later, after the response. Daniel heard it as intended. Not tested: a follow-up question and "C Büro louder" during the question.

## Fast path (2026-12-23)
What it does and why: [fast_path.md](fast_path.md). The table was checked on a computer.

| Checked | How |
| --- | --- |
| One voice only: player never loads, loads but does not report, device has given up, no confirmation, no player | `tests/test_fast_path.py` |
| Preparation, lease, lost device, volume without waiting, one speaker with two entities, volume after a crash | `tests/test_fast_path.py` |
| Sound passed on in pieces, withdrawn address, silence followed by speech | `tests/test_fast_path.py`, through the web server of HA |
| Silence and transition | Decoded with ffmpeg and minimp3 for 48, 24, 22.05 kHz mono and 44.1 kHz stereo: level exactly 0 during the silence, then the complete tone |
| Firmware | `check.py` 40 of 40, `check_dialog.py` 84 of 84, `esphome config voiceport.yaml` without errors |

On the device: [Device test of 0.12.1](#device-test-of-0121-2026-12-25).

## One place for the volume (2026-12-23)
A rebuild without new functions, see [architecture](../ARCHITECTURE.md#volume). Checked on a computer only, with simulated players.

- **Location:** `SpeakerVolume` in volume.py changes, `PlayerType` in player_types.py describes. ducking.py, output.py, restore.py and journal.py no longer call volume actions.
- **Evidence:** The existing tests pass. Only replaced names, time limits and one unused parameter were adapted in them, no expected call and no expected volume. New: `tests/test_volume.py`.
- **Three deliberate differences:**
  1. If the player reports a third volume between the end of listening and the response, that one counts as the choice of the user. Until now the old one returned.
  2. A muted player that reports volume 0 is only seen as "rounded to 0" if VoicePort had set at most 5%. Otherwise the mute of the user stays, also while listening.
  3. If the player disappears while a response ends, its volume stays noted and returns after the next start of HA.

On the device: [Device test of 0.12.1](#device-test-of-0121-2026-12-25).

## Device test of 0.12.1 (2026-12-25)
HA 2026.12.3, integration 0.12.1, firmware 0.12.0, one Voice PE. Output player Sonos "C Büro 2", further player "C Büro". Questions spoken through the speaker of a Mac. Evidence is the history of HA, "heard" means that Daniel confirmed it by ear.

| Case | Result |
| --- | --- |
| Music lowered while listening, old volume afterwards | OK: 10, 3, 10% |
| Volume command, output player and further player (T6) | OK: 14% and 16% as spoken, both stayed |
| Volume changed through HA while listening | OK: the new 15% stayed |
| Turned on the speaker during the response | OK (Daniel) |
| Muted while listening | OK: stayed muted, also during the response |
| Follow-up question with a further player (T6) | OK: second listening without a wake word. Between the two rounds the further player returned to its old volume for about 0.3 s |
| Announcement | OK, text by the player, chime by the Voice PE |
| Stop on Sonos | OK: button "Cancel announcement" pressed and dialog ended in the same second |
| Player unavailable | OK, heard: the Voice PE spoke once, at a suitable volume. The first "Stop" had no effect, a louder one did |
| Player without a network connection | OK (Daniel) |
| Integration disabled | OK: the Voice PE spoke 2.7 s after the response had arrived |
| Thinking sound | OK, heard: about 1.2 s after the question, not with a fast response |
| Music Assistant: response with music, follow-up question, announcement, "quieter" | OK: 10, 3, 10%, after "quieter" 8% |
| **Let Sonos start before the response** | **Failed, heard:** first syllable complete, but not noticeably sooner. One of three responses came twice: a second round started 0.07 s after the first had ended, without a wake word. Cause open, not examined (Daniel) |

**Not done:** restarting HA while the music is lowered (Daniel: not important) and measuring the time to the first word, five times each.

## Interrupting (2026-12-25)
Device test with the unreleased firmware (`firmware/audio.md`, "Interrupting"), HA 2026.12.3, integration 0.12.1, output player Sonos "C Büro 2". Everything spoken through the speaker of a Mac, "Hey Jarvis" and the question in one recording. Evidence is the log of the device through USB, not checked by ear. Interrupted about 5 s into a long response.

| Case | Result |
| --- | --- |
| First version: sent everything since the wake word at once | **Failed:** 0 of 4 questions understood. Also without any question, HA took the end of the response for one ("Mach es.", "Ist."). Levels: response -88 to -76 dB, wake word up to -57 dB, rest of the response -82 to -74 dB, silent after 0.5 s |
| With the level, limit 10 dB | 11 of 12 answered. Once HA rejected the wake word |
| Final version, limit 12 dB, question at once | 5 of 5 understood completely, 1 more without its first words, but answered |
| Final version, pause of 0.6 and 1 s | 2 of 2 |
| Final version while music plays | 3 of 3, afterwards music at the old volume of 11% |
| "Stop" | Only ends the response, no listening |
| Thinking sound | On after flashing, although "off" was saved |
| Settings | Wake words, sensitivity and speech volume unchanged after flashing |

In 11 of the 13 questions understood from the wake word on (last two versions), a wrong word came first ("Was?", "Service."). The language model ignored it or mentioned it. A local command of HA may not be recognized then, not tested.

**Not tested on the device:** a real voice, "Okay Nabu", other players, a loud player, announcements, the switch turned off. The dialog probe covers the last two.

## Keep listening (2026-12-25)
Device test with the unreleased firmware (`firmware/audio.md`, "Keep listening") and ESPHome 2026.12.2, HA 2026.12.3, integration 0.12.1, output player Sonos "C Büro 2". Everything spoken through the speaker of a Mac. Evidence is the log of the device through USB, not checked by ear. The times count from the end of the response as VoicePort reports it (`finished`).

| Case | Result |
| --- | --- |
| Question without a wake word, 0.6 to 0.8 s after the response | OK: understood word for word |
| Question 0.05 s after the response | Answered, but "Mont Blanc" was recognized as "Mörbler" |
| "And tomorrow?" after a question about the weather | OK: understood with the context |
| Five questions in a row without a wake word | OK: all understood, then the device stops listening as intended |
| Nobody speaks | OK: ends after about 5.8 s, HA starts nothing |
| Short noise | OK: starts nothing, a question 2 s later is understood. An earlier version stopped listening after the noise |
| Wake word while the device waits | OK: one normal question |
| Music playing | OK: question understood, the music itself started nothing |
| Final firmware: question without a wake word, silence | OK |
| Final firmware: interrupting, "Stop" | OK: next question answered (with a wrong word first, "Service."), "Stop" only ends the response |

One question with a wake word failed with `stt-stream-failed` from HA, before the device kept listening. Cause open, not seen again.

**Not tested on the device:** a real voice, a television or other people talking in the room (quiet speech from the Mac was ignored, but hardly reached the microphone), announcements, the switch turned off, a muted microphone, a ringing timer. The dialog probe covers the last four, without audio.

## Pardon? (N8, 2026-12-25)
`pardon.py`, option `pardon`, on by default (Daniel). Checked in the source of HA 2026.12.2.

- **A sentence trigger instead of an announcement:** Sentence triggers come before the assistant in every pipeline, and their text becomes the response of the same run. So the voice, stop, LED and "Keep listening" work as always, and no address can expire. An action `voiceport.repeat` with `assist_satellite.announce` would have needed all of that again.
- **Only registered while needed:** A trigger applies to all devices and cannot pass a question on. VoicePort therefore only registers its sentences while its own Voice PE listens or thinks and there is something to repeat. Otherwise the assistant gets them as before. If another device asks at that moment, it only gets the confirmation of HA, never the text.
- **Text:** From the debug events of the run, as for the response rules. HA adds to the same list, so the text of a streamed response is complete later. Forgotten after 10 minutes and after an announcement, whose text is unknown.
- **Louder:** A quarter more than the speech volume, at least 5 points, only for this response. Without a speech volume, from the volume of the player. If the player cannot do that, as loud as before.
- **Shorter:** The agent of the pipeline gets the text in a conversation of its own, at most 10 s. For responses of HA itself, an error or an agent without a language model, the first sentence counts. Up to 60 characters stay as they are.
- **Not covered:** If a language model has asked something, HA sends the next question only to it, without triggers (`_intent_agent_only`). It then repeats its question itself.
- **Evidence:** `tests/test_pardon.py`, with the sentences checked by `hassil`, the parser of HA.

**Device test (2026-12-25):** 0.13.0, HA 2026.12.3, output player Sonos "C Büro 2", music paused, speech volume 30%, language model as the assistant. Spoken through the speaker of a Mac. Evidence is the log of the device through USB and, for the first nine questions, the volume in the actions of HA. Not checked by ear.

| Case | Result |
| --- | --- |
| "Wie bitte?" right after the response, without a wake word | OK, 3 of 3: same text word for word, about 0.1 s after the question was recognized. Twice checked: at 38% instead of 30% |
| "Geht das auch kürzer?", "Fass das bitte zusammen." | OK: one sentence after 1.3 and 1.5 s, at 30% in the first case. "Wie bitte?" then repeats the short one |
| Response of HA itself ("Es ist 18:07"): repeat, shorten | OK: same text |
| "Can you say that again, please?", "Shorter, please." | OK, with a wake word |
| "Kürzer, bitte." | **Recognized wrongly twice:** "Nutzer: Bitte." and "Kurzer, bitte." The language model answered, the second time shorter. "Kurzer" counts since then |
| "Wie bitte?" while the response is still playing | Response stopped, but recognized as "Was? Wie bitte?". The language model answered in its own words. This counts since then |
| Volume of the player, speech volume | Unchanged: 11%, 30% |

**Not tested on the device:** a real voice, music playing, the option turned off, other players, the two sentences added after the test.

**Device test of 0.13.1 (2026-12-25):** same setup. "Wie bitte?" while the response is playing, two tries: once recognized correctly and repeated word for word, once recognized as "Es, wie bitte?" and answered by the language model. So since then, anything can come before "wie bitte" (`{before}`), tested on a computer. "Kürzer, bitte." was recognized correctly and answered with one sentence. "Kurzer" and "Was? Wie bitte?" did not occur.
