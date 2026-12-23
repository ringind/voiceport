"""Play a response on a player without announcements, see docs/checks.md "Generic output"."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_PLAY_MEDIA,
    MediaPlayerEntityFeature as Feature,
    MediaType,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_STOP,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .journal import async_get_journal
from .playback import Outcome, async_play_media
from .player_state import PlayerSnapshot, async_capture_player
from .strategy import ACTIVE_STATES, RUNNING_STATES, Strategy

# Seconds to wait for the volume of a player that does not report it before the start.
VOLUME_TIMEOUT = 5


@dataclass(slots=True)
class Changes:
    """What was changed on the player and has to be undone.

    Every field is set before its action is called, because an action that fails
    can still have changed the player.
    """

    # The old media was paused or stopped.
    interrupted: bool = False
    # The response was sent, so it can be playing.
    played: bool = False
    # Volume before the response. None if it was not changed.
    volume_level: float | None = None
    # Volume that was set for the response. None if it was not changed.
    speech_level: float | None = None
    # The player was muted before the response and was unmuted for it.
    unmuted: bool = False


async def async_play_response(
    hass: HomeAssistant,
    before: PlayerSnapshot,
    strategy: Strategy,
    url: str,
    speech_volume: int | None,
    changes: Changes,
    on_start: Callable[[], None],
    duration: asyncio.Future[float | None] | None = None,
) -> Outcome:
    """Interrupt the old media, set the volume and play the response.

    Nothing is undone here. The caller does that with the changes, which are also
    filled in if this raises. Errors can contain the URL and must not be logged.
    """
    if strategy not in (Strategy.PLAY, Strategy.RESTORE):
        raise ValueError(f"Strategy {strategy} does not allow normal playback")

    async def _call(service: str, **data: Any) -> None:
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            service,
            {ATTR_ENTITY_ID: before.entity_id, **data},
            blocking=True,
        )

    async def _set_volume(current: PlayerSnapshot) -> None:
        """Change the volume only if the old one is known and can be restored."""
        features = current.supported_features
        if (
            speech_volume is None
            or current.volume_level is None
            or Feature.VOLUME_SET not in features
            or (current.is_volume_muted and Feature.VOLUME_MUTE not in features)
        ):
            return
        if round(current.volume_level * 100) != speech_volume:
            changes.volume_level = current.volume_level
            changes.speech_level = speech_volume / 100
            async_get_journal(hass).async_note(
                before.entity_id,
                current.volume_level,
                changes.speech_level,
                current.is_volume_muted is True,
            )
            await _call(
                SERVICE_VOLUME_SET, **{ATTR_MEDIA_VOLUME_LEVEL: changes.speech_level}
            )
        # After the volume, so nothing is audible at the old one.
        if current.is_volume_muted and speech_volume > 0:
            changes.unmuted = True
            await _call(SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: False})

    async def _play() -> None:
        if before.state in RUNNING_STATES:
            # First, so the old media is not heard at the new volume. Radio streams
            # often only support stop. Without both, the response replaces the media.
            if Feature.PAUSE in before.supported_features:
                changes.interrupted = True
                await _call(SERVICE_MEDIA_PAUSE)
            elif Feature.STOP in before.supported_features:
                changes.interrupted = True
                await _call(SERVICE_MEDIA_STOP)
        await _set_volume(before)
        changes.played = True
        await _call(
            SERVICE_PLAY_MEDIA,
            **{
                ATTR_MEDIA_CONTENT_ID: url,
                ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC,
            },
        )
        if speech_volume is not None and before.volume_level is None:
            # Players that are off do not report their volume.
            # One that is idle again has finished, so its volume must stay as it is.
            current = await async_wait_for_player(
                hass,
                before.entity_id,
                lambda current: (
                    current.state in ACTIVE_STATES and current.volume_level is not None
                ),
                VOLUME_TIMEOUT,
            )
            if current is not None:
                await _set_volume(current)

    return await async_play_media(hass, before, _play, on_start, duration)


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
