"""Play Assist responses of a Voice PE on a selected media player."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_registry import EventEntityRegistryUpdatedData
from homeassistant.helpers.event import async_track_entity_registry_updated_event
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_DUCK_ANNOUNCE,
    CONF_DUCK_MUSIC,
    CONF_DUCK_PLAYERS,
    CONF_FALLBACK,
    CONF_SPEECH_VOLUME,
    DOMAIN as DOMAIN,
)
from .ducking import async_duck_while_listening, async_restore_music
from .incoming import SpeechRequest, async_listen
from .player_state import async_capture_player
from .queue import async_get_queue
from .repeats import async_play_once
from .rules import Reply, async_choose_reply, async_find_run
from .satellite import async_find_satellite, async_get_own_players
from .selection import PlayerSelection, get_players
from .services import async_setup_services
from .sounds import SoundView, async_get_sound_url
from .speech import async_play_speech
from .status import Status, StatusReporter
from .strategy import SkipReason, check_player
from .target import (
    async_check_support,
    async_delete_cancel_issue,
    async_follow_rename,
    async_watch_cancel_button,
    async_watch_target,
)
from .wake_words import async_offer_wake_words

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [Platform.BUTTON, Platform.NUMBER, Platform.SELECT]

# Registry changes after which the satellite has to be looked up again.
RELOAD_CHANGES = {"device_id", "disabled_by", "entity_id"}


@dataclass(slots=True)
class VoicePortData:
    """Runtime state of one config entry. Home Assistant drops it on unload."""

    device_id: str
    satellite_entity_id: str
    players: PlayerSelection

    @property
    def media_player_entity_id(self) -> str | None:
        """Return the player to use now, None until the user selects one."""
        return self.players.current


type VoicePortConfigEntry = ConfigEntry[VoicePortData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register what all entries share."""
    async_setup_services(hass)
    hass.http.register_view(SoundView(hass))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: VoicePortConfigEntry) -> bool:
    """Set up one Voice PE.

    An offline Voice PE stays in the registries and does not block the setup. If
    it is missing there, Home Assistant retries, because it can be added again.
    """
    assert entry.unique_id is not None
    if (found := async_find_satellite(hass, entry.unique_id)) is None:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="voice_pe_not_found"
        )
    device, satellite = found

    # Removing and re-adding the Voice PE can change the device ID, not the MAC.
    if entry.data[CONF_DEVICE_ID] != device.id:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_DEVICE_ID: device.id}
        )

    players = get_players(entry.options)
    selection = PlayerSelection(entry)
    entry.runtime_data = VoicePortData(
        device_id=device.id,
        satellite_entity_id=satellite.entity_id,
        players=selection,
    )

    @callback
    def _async_satellite_changed(
        event: Event[EventEntityRegistryUpdatedData],
    ) -> None:
        """Reload if the satellite is removed, renamed, moved or disabled."""
        if event.data["action"] == "update" and RELOAD_CHANGES.isdisjoint(
            event.data["changes"]
        ):
            return
        hass.config_entries.async_schedule_reload(entry.entry_id)

    queue = async_get_queue(hass)

    @callback
    def _async_get_free_own_player() -> str | None:
        """Return the player of this Voice PE.

        None if it speaks for another Voice PE right now. Waiting for it while the
        own player is reserved could block both forever.
        """
        return next(
            (
                player.entity_id
                for player in async_get_own_players(hass, device.id)
                if not player.disabled
                and not queue.async_get_lock(player.entity_id).locked()
            ),
            None,
        )

    @callback
    def _async_speech(request: SpeechRequest) -> None:
        # Read now, because it can change while the response waits or plays.
        media_player = selection.current
        if media_player is None:
            _LOGGER.debug("No media player for response %s", request.request_id)
            _async_reject(request.request_id)
            return

        # Read now, because Home Assistant only keeps the last runs.
        run = async_find_run(hass, request.url)
        reply, sound = async_choose_reply(run, entry.options)
        if reply is Reply.SILENT:
            _LOGGER.debug("Response %s is not spoken", request.request_id)
            # Not "finished", after which the Voice PE could listen again.
            _async_reject(request.request_id, Status.STOPPED)
            return

        async def _async_play(
            request: SpeechRequest, on_start: Callable[[], None]
        ) -> Status:
            # First, so the lowered volume is not taken for the one to restore.
            # Another entry can have lowered it, so do not check the option.
            await async_restore_music(
                hass, media_player, entry.options.get(CONF_SPEECH_VOLUME)
            )
            # Read late, because the volume can change while the response waits.
            speech_volume = entry.options.get(CONF_SPEECH_VOLUME)
            async_check_support(hass, entry, media_player, speech_volume)
            if reply is Reply.SOUND:
                request = replace(
                    request, url=await async_get_sound_url(hass, sound, request.url)
                )

            if (
                entry.options.get(CONF_FALLBACK, True)
                # Who sets 0 wants silence.
                and speech_volume != 0
                # Only before the playback. After an unclear end, the response could
                # be heard twice.
                and isinstance(
                    check_player(
                        async_capture_player(hass, media_player), speech_volume
                    ),
                    SkipReason,
                )
                and (own := _async_get_free_own_player()) is not None
            ):
                _LOGGER.info(
                    "%s cannot play response %s, the Voice PE speaks itself",
                    media_player,
                    request.request_id,
                )
                # Not once for several Voice PEs, each one speaks in its own room.
                async with queue.async_get_lock(own):
                    return await async_play_speech(
                        hass, own, None, request, on_start, on_voice_pe=True
                    )

            async def _async_play_now(
                on_loaded: Callable[[str], None] | None = None,
            ) -> Status:
                return await async_play_speech(
                    hass, media_player, speech_volume, request, on_start, on_loaded
                )

            if run is None:
                # An announcement. The same one can go to several Voice PEs.
                return await async_play_once(
                    hass, media_player, request, _async_play_now
                )
            return await _async_play_now()

        report = StatusReporter(hass, device.id, request.request_id)
        queue.async_add(request, entry.entry_id, media_player, _async_play, report)

    @callback
    def _async_reject(request_id: str, status: Status = Status.ERROR) -> None:
        report = StatusReporter(hass, device.id, request_id)
        queue.async_reject(device.id, request_id, report, status)

    @callback
    def _async_stop(request_id: str) -> None:
        queue.async_stop(device.id, request_id)

    # Every listener goes through async_on_unload, so a reload leaves none behind.
    entry.async_on_unload(
        async_track_entity_registry_updated_event(
            hass, satellite.entity_id, _async_satellite_changed
        )
    )
    entry.async_on_unload(lambda: queue.async_stop_entry(entry.entry_id))
    # Runs before the line above on unload, so nothing is queued after the stop.
    async_listen(hass, entry, device.id, _async_speech, _async_stop, _async_reject)
    async_offer_wake_words(hass, entry, satellite.entity_id, entry.unique_id)
    selection.async_watch(hass, satellite.entity_id)
    async_watch_cancel_button(hass, entry, players)
    for player in players:
        async_watch_target(hass, entry, player)

    duck_players: list[str] = entry.options.get(CONF_DUCK_PLAYERS, [])
    for player in duck_players:
        if player not in players:
            async_follow_rename(hass, entry, player)
    duck_music = entry.options.get(CONF_DUCK_MUSIC, False)

    @callback
    def _async_players_to_lower() -> list[tuple[str, bool]]:
        player = selection.current
        # The output player first, its volume matters for the response.
        own = [(player, False)] if duck_music and player is not None else []
        return own + [(p, True) for p in duck_players]

    to_watch = list(dict.fromkeys((players if duck_music else []) + duck_players))
    if to_watch:
        async_duck_while_listening(
            hass,
            entry,
            satellite.entity_id,
            to_watch,
            _async_players_to_lower,
            entry.options.get(CONF_DUCK_ANNOUNCE, False),
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VoicePortConfigEntry) -> bool:
    """Unload one Voice PE. Listeners are removed by async_on_unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: VoicePortConfigEntry) -> None:
    """Remove what outlives an unload."""
    async_delete_cancel_issue(hass, entry.entry_id)
