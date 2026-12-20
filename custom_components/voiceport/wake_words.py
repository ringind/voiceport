"""Make the wake word selects of ESPHome work, see firmware/audio.md "Aktivierungswörter".

The ESPHome integration reads the wake words only from devices that can play
announcements. With a VoicePort firmware up to 0.7.0 a Voice PE cannot, so both
selects would stay unavailable. Asking once after every connection is all they need.
ESPHome then handles them itself, including the second assistant. Newer firmware
supports announcements, then this module does nothing.
"""

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_SUPPORTED_FEATURES, STATE_UNAVAILABLE, Platform
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .const import ESPHOME_DOMAIN

_LOGGER = logging.getLogger(__name__)

# Not a public interface of Home Assistant. Check it after updates.
REFRESH_METHOD = "_update_satellite_config"
# The selects can be added later than the satellite. Seconds between the attempts.
RETRY_DELAY = 5
# Option of the selects for "none".
NO_WAKE_WORD = "no_wake_word"
# AssistSatelliteEntityFeature.ANNOUNCE. With it ESPHome asks by itself.
FEATURE_ANNOUNCE = 1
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
    def _async_start() -> None:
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
            _async_start()

    entry.async_on_unload(_async_cancel)
    entry.async_on_unload(
        async_track_state_change_event(hass, satellite, _async_changed)
    )
    state = hass.states.get(satellite)
    if state is not None and state.state != STATE_UNAVAILABLE:
        _async_start()


async def _async_fill_selects(hass: HomeAssistant, satellite: str, mac: str) -> None:
    """Let ESPHome read the wake words until its first select is available."""
    state = hass.states.get(satellite)
    if state and state.attributes.get(ATTR_SUPPORTED_FEATURES, 0) & FEATURE_ANNOUNCE:
        return
    for attempt in range(ATTEMPTS):
        if attempt:
            await asyncio.sleep(RETRY_DELAY)
        was_available = _get_first_select(hass, mac) is not None
        if not await _async_refresh(hass, satellite):
            return
        if (option := _get_first_select(hass, mac)) is None:
            continue
        if option == NO_WAKE_WORD and not was_available:
            # ESPHome takes over the active word of the device only if the select
            # was on "none" before, not if it was unavailable.
            await _async_refresh(hass, satellite)
        return
    _LOGGER.warning("The wake words of %s cannot be selected", satellite)


async def _async_refresh(hass: HomeAssistant, satellite: str) -> bool:
    """Let ESPHome read the wake words. Return whether another attempt makes sense."""
    component: Any = hass.data.get(Platform.ASSIST_SATELLITE)
    entity = component.get_entity(satellite) if component is not None else None
    if entity is None:
        return False
    if (refresh := getattr(entity, REFRESH_METHOD, None)) is None:
        _LOGGER.warning(
            "This Home Assistant version does not let VoicePort read the wake "
            "words. The Voice PE keeps the ones it uses now"
        )
        return False
    try:
        async with asyncio.timeout(REFRESH_TIMEOUT):
            await refresh()
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Reading the wake words failed: %s", type(err).__name__)
    return True


@callback
def _get_first_select(hass: HomeAssistant, mac: str) -> str | None:
    """Return the option of the first wake word select, None if it is unavailable."""
    entity_id = er.async_get(hass).async_get_entity_id(
        Platform.SELECT, ESPHOME_DOMAIN, f"{mac.upper()}-wake_word"
    )
    if entity_id is None or (state := hass.states.get(entity_id)) is None:
        return None
    return None if state.state == STATE_UNAVAILABLE else state.state
