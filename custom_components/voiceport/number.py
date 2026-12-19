"""Speech volume of a Voice PE, separate from the volume of the media player."""

from typing import override

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VoicePortConfigEntry
from .const import CONF_SPEECH_VOLUME


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoicePortConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the speech volume of one Voice PE."""
    async_add_entities([SpeechVolumeNumber(hass, entry)])


class SpeechVolumeNumber(NumberEntity):
    """Speech volume in percent, stored in the options of the config entry.

    Unlike a restored state, the options do not expire and are the only place
    the playback has to read. An unset volume is None, 0 is a valid volume.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True
    _attr_mode = NumberMode.SLIDER
    _attr_native_max_value = 100
    _attr_native_min_value = 0
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_should_poll = False
    _attr_translation_key = "speech_volume"

    def __init__(self, hass: HomeAssistant, entry: VoicePortConfigEntry) -> None:
        """Attach the entity to the device of the Voice PE."""
        self._entry = entry
        self._attr_unique_id = f"{entry.unique_id}-speech_volume"
        self.device_entry = dr.async_get(hass).async_get(entry.runtime_data.device_id)

    @property
    @override
    def native_value(self) -> int | None:
        """Return the stored volume, None until the user sets one."""
        return self._entry.options.get(CONF_SPEECH_VOLUME)

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Store the volume. This does not reload the entry."""
        self.hass.config_entries.async_update_entry(
            self._entry,
            options={**self._entry.options, CONF_SPEECH_VOLUME: round(value)},
        )
        self.async_write_ha_state()
