"""Output player of a Voice PE, which automations can switch."""

from typing import override

from homeassistant.components.select import DOMAIN as SELECT_DOMAIN, SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VoicePortConfigEntry
from .const import CONF_SELECTED_PLAYER, DOMAIN
from .selection import get_players, get_selected_player


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoicePortConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the entity if there is more than one player to choose from."""
    unique_id = f"{entry.unique_id}-output_player"
    if len(get_players(entry.options)) > 1:
        async_add_entities([OutputPlayerSelect(hass, entry, unique_id)])
        return
    # Otherwise it would stay behind as unavailable.
    registry = er.async_get(hass)
    if entity_id := registry.async_get_entity_id(SELECT_DOMAIN, DOMAIN, unique_id):
        registry.async_remove(entity_id)


class OutputPlayerSelect(SelectEntity):
    """The player for the next question, stored in the options of the config entry.

    The choices are entity IDs. Names are not unique, for example if the same speaker
    is also available through Music Assistant.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "output_player"

    def __init__(
        self, hass: HomeAssistant, entry: VoicePortConfigEntry, unique_id: str
    ) -> None:
        """Attach the entity to the device of the Voice PE."""
        self._entry = entry
        self._attr_unique_id = unique_id
        self._attr_options = get_players(entry.options)
        self.device_entry = dr.async_get(hass).async_get(entry.runtime_data.device_id)

    @property
    @override
    def current_option(self) -> str | None:
        """Return the player for the next question."""
        return get_selected_player(self._entry.options)

    @override
    async def async_select_option(self, option: str) -> None:
        """Store the player. This does not reload the entry."""
        self.hass.config_entries.async_update_entry(
            self._entry,
            options={**self._entry.options, CONF_SELECTED_PLAYER: option},
        )
        self.async_write_ha_state()
