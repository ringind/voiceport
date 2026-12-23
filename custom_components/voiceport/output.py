"""Play a response on a player without announcements, see docs/checks.md "Generic output"."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_PLAY_MEDIA,
    MediaPlayerEntityFeature as Feature,
    MediaType,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_STOP,
)
from homeassistant.core import HomeAssistant

from .playback import Outcome, async_play_media
from .player_state import PlayerSnapshot, async_wait_for_player
from .strategy import ACTIVE_STATES, RUNNING_STATES, Strategy
from .user_change import VolumeChange
from .volume import async_get_volume

# Seconds to wait for the volume of a player that does not report it before the start.
VOLUME_TIMEOUT = 5


@dataclass(slots=True)
class Changes(VolumeChange):
    """What was changed on the player and has to be undone.

    Every field is set before its action is called, because an action that fails
    can still have changed the player.
    """

    # The old media was paused or stopped.
    interrupted: bool = False
    # The response was sent, so it can be playing.
    played: bool = False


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
        await async_get_volume(hass, before.entity_id).async_borrow(
            current, speech_volume / 100, changes
        )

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
