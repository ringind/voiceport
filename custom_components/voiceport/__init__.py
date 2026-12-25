"""Play Assist responses of a Voice PE on a selected media player."""

from dataclasses import dataclass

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
    CONF_PARDON,
    DOMAIN as DOMAIN,
)
from .ducking import async_duck_while_listening
from .incoming import async_listen
from .pardon import Pardon
from .queue import async_get_queue
from .relay import AudioView
from .responses import Responses
from .satellite import async_find_satellite
from .selection import PlayerSelection, get_players
from .services import async_setup_services
from .sounds import SoundView
from .target import (
    async_delete_cancel_issue,
    async_follow_rename,
    async_watch_cancel_button,
    async_watch_target,
)
from .volume import async_recover_volumes
from .wake_words import async_offer_wake_words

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
    hass.http.register_view(AudioView(hass))
    # Before the entries, so that nobody takes a volume left by a crash for the old one.
    await async_recover_volumes(hass)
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

    pardon: Pardon | None = None
    if entry.options.get(CONF_PARDON, True):
        pardon = Pardon(hass, device.id)
        pardon.async_listen(entry, satellite.entity_id)
    responses = Responses(hass, entry, device.id, selection, pardon)

    # Every listener goes through async_on_unload, so a reload leaves none behind.
    entry.async_on_unload(
        async_track_entity_registry_updated_event(
            hass, satellite.entity_id, _async_satellite_changed
        )
    )
    entry.async_on_unload(
        lambda: async_get_queue(hass).async_stop_entry(entry.entry_id)
    )
    entry.async_on_unload(responses.async_drop_prepared)
    # Runs before the lines above on unload, so nothing is queued after the stop.
    async_listen(
        hass,
        entry,
        device.id,
        responses.async_speak,
        responses.async_stop,
        responses.async_reject,
        responses.async_prepare,
    )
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
