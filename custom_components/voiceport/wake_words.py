"""Make the wake word selects of ESPHome work, see firmware/audio.md "Aktivierungswörter".

The ESPHome integration reads the wake words only from devices that can play
announcements. With the VoicePort firmware a Voice PE cannot, so both selects
would stay unavailable. Asking once after every connection is all they need.
ESPHome then handles them itself, including the second assistant.
"""

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .const import ESPHOME_DOMAIN

_LOGGER = logging.getLogger(__name__)

# Not a public interface of Home Assistant. Check it after updates.
REFRESH_METHOD = "_update_satellite_config"
# The selects can be added later than the satellite. Seconds between the attempts.
RETRY_DELAY = 5
ATTEMPTS = 5
# Seconds for one attempt. ESPHome itself gives up after 5.
REFRESH_TIMEOUT = 15


@callback
def async_offer_wake_words(
    hass: HomeAssistant, entry: ConfigEntry, satellite: str, mac: str
) -> None:
    """Fill the selects whenever the satellite connects, until the entry is unloaded."""
    task: asyncio.Task[None] | None = None

    @callback
    def _async_cancel() -> None:
        if task is not None:
            task.cancel()

    @callback
    def _async_refresh() -> None:
        nonlocal task
        _async_cancel()
        task = hass.async_create_background_task(
            _async_fill_selects(hass, satellite, mac),
            f"voiceport wake words {satellite}",
        )

    @callback
    def _async_changed(event: Event[EventStateChangedData]) -> None:
        new, old = event.data["new_state"], event.data["old_state"]
        if new is None or new.state == STATE_UNAVAILABLE:
            _async_cancel()
        elif old is None or old.state == STATE_UNAVAILABLE:
            _async_refresh()

    entry.async_on_unload(_async_cancel)
    entry.async_on_unload(
        async_track_state_change_event(hass, satellite, _async_changed)
    )
    state = hass.states.get(satellite)
    if state is not None and state.state != STATE_UNAVAILABLE:
        _async_refresh()


async def _async_fill_selects(hass: HomeAssistant, satellite: str, mac: str) -> None:
    """Let ESPHome read the wake words until its first select is available."""
    for attempt in range(ATTEMPTS):
        if attempt:
            await asyncio.sleep(RETRY_DELAY)
        if _is_select_available(hass, mac):
            return
        component: Any = hass.data.get(Platform.ASSIST_SATELLITE)
        entity = component.get_entity(satellite) if component is not None else None
        if entity is None:
            return
        if (refresh := getattr(entity, REFRESH_METHOD, None)) is None:
            _LOGGER.warning(
                "This Home Assistant version does not let VoicePort read the wake "
                "words. The Voice PE keeps the ones it uses now"
            )
            return
        try:
            async with asyncio.timeout(REFRESH_TIMEOUT):
                await refresh()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Reading the wake words failed: %s", type(err).__name__)
    if not _is_select_available(hass, mac):
        _LOGGER.warning("The wake words of %s cannot be selected", satellite)


@callback
def _is_select_available(hass: HomeAssistant, mac: str) -> bool:
    """Return whether the first wake word select of ESPHome has options."""
    entity_id = er.async_get(hass).async_get_entity_id(
        Platform.SELECT, ESPHOME_DOMAIN, f"{mac.upper()}-wake_word"
    )
    if entity_id is None or (state := hass.states.get(entity_id)) is None:
        return False
    return state.state != STATE_UNAVAILABLE
