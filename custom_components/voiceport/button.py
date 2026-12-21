"""Button that plays a test sound on the output player of a Voice PE."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VoicePortConfigEntry
from .output_check import async_test_output


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoicePortConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button of one Voice PE."""
    async_add_entities([OutputTestButton(hass, entry)])


class OutputTestButton(ButtonEntity):
    """Plays a test sound like a response. Home Assistant shows what went wrong."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "test_output"

    def __init__(self, hass: HomeAssistant, entry: VoicePortConfigEntry) -> None:
        """Attach the entity to the device of the Voice PE."""
        self._entry = entry
        self._attr_unique_id = f"{entry.unique_id}-test_output"
        self.device_entry = dr.async_get(hass).async_get(entry.runtime_data.device_id)

    @override
    async def async_press(self) -> None:
        """Play the sound and wait for its end."""
        await async_test_output(self.hass, self._entry)
