"""Capture a media player before a response, see docs/checks.md "Player state"."""

import asyncio
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_DURATION,
    ATTR_MEDIA_POSITION,
    ATTR_MEDIA_POSITION_UPDATED_AT,
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.const import (
    ATTR_ASSUMED_STATE,
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    STATE_UNAVAILABLE,
)
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    """State of a media player at one moment. None means not reported.

    Check for None, because volume 0, position 0 and "not muted" are valid.
    """

    entity_id: str
    # A MediaPlayerState, or "unknown" if the player does not report its state.
    state: str
    volume_level: float | None
    is_volume_muted: bool | None
    source: str | None
    # Can be a URL with a token, so it is kept out of logs.
    media_content_id: str | None = field(repr=False)
    media_content_type: str | None
    # Seconds. The position is the one at the time of the capture.
    media_duration: float | None
    media_position: float | None
    supported_features: MediaPlayerEntityFeature
    # Integration of the player. None if it is not in the entity registry.
    platform: str | None
    # A group of Home Assistant entities, not a group inside Sonos or Cast.
    is_group: bool
    # The integration guesses the state, it can differ from the device.
    assumed_state: bool


@callback
def async_capture_player(hass: HomeAssistant, entity_id: str) -> PlayerSnapshot | None:
    """Return the current state, or None if the player is missing or unavailable."""
    state = hass.states.get(entity_id)
    if state is None or state.state == STATE_UNAVAILABLE:
        return None
    attributes = state.attributes
    muted = attributes.get(ATTR_MEDIA_VOLUME_MUTED)
    registry_entry = er.async_get(hass).async_get(entity_id)
    return PlayerSnapshot(
        entity_id=entity_id,
        state=state.state,
        volume_level=_number(attributes.get(ATTR_MEDIA_VOLUME_LEVEL)),
        is_volume_muted=muted if isinstance(muted, bool) else None,
        source=attributes.get(ATTR_INPUT_SOURCE),
        media_content_id=attributes.get(ATTR_MEDIA_CONTENT_ID),
        media_content_type=attributes.get(ATTR_MEDIA_CONTENT_TYPE),
        media_duration=_number(attributes.get(ATTR_MEDIA_DURATION)),
        media_position=_position(state),
        supported_features=MediaPlayerEntityFeature(
            attributes.get(ATTR_SUPPORTED_FEATURES, 0)
        ),
        platform=registry_entry.platform if registry_entry else None,
        is_group=ATTR_ENTITY_ID in attributes,
        assumed_state=attributes.get(ATTR_ASSUMED_STATE) is True,
    )


def _number(value: Any) -> float | None:
    """Return a finite number that is not negative, otherwise None."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) and value >= 0 else None


def _position(state: State) -> float | None:
    """Return the position now.

    Home Assistant only stores the position of the last update and its time.
    While playing, the time since then has to be added.
    """
    position = _number(state.attributes.get(ATTR_MEDIA_POSITION))
    if position is None or state.state != MediaPlayerState.PLAYING:
        return position
    updated_at = state.attributes.get(ATTR_MEDIA_POSITION_UPDATED_AT)
    if not isinstance(updated_at, datetime) or updated_at.tzinfo is None:
        # The age of the position is unknown, it could be minutes old.
        return None
    # The clock of the player can be ahead.
    position += max(0.0, (dt_util.utcnow() - updated_at).total_seconds())
    # Streams without an end report no duration or 0.
    if duration := _number(state.attributes.get(ATTR_MEDIA_DURATION)):
        position = min(position, duration)
    return position


async def async_wait_for_player(
    hass: HomeAssistant,
    entity_id: str,
    is_ready: Callable[[PlayerSnapshot], bool],
    timeout: float,
) -> PlayerSnapshot | None:
    """Return the first state that is ready, or None if there is none in time."""
    reported: asyncio.Future[PlayerSnapshot] = hass.loop.create_future()

    @callback
    def _async_check(event: Event[EventStateChangedData] | None = None) -> None:
        current = async_capture_player(hass, entity_id)
        if current is not None and is_ready(current) and not reported.done():
            reported.set_result(current)

    unsubscribe = async_track_state_change_event(hass, entity_id, _async_check)
    try:
        _async_check()
        async with asyncio.timeout(timeout):
            return await reported
    except TimeoutError:
        return None
    finally:
        unsubscribe()
