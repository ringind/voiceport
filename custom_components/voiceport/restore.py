"""Return a player to its state before a response, see docs/checks.md "Restore"."""

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_SEEK_POSITION,
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_PLAY_MEDIA,
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_PLAY,
    SERVICE_MEDIA_SEEK,
    SERVICE_MEDIA_STOP,
    SERVICE_TURN_OFF,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
)
from homeassistant.core import HomeAssistant

from .journal import async_get_journal
from .output import Changes, async_play_response, async_wait_for_player
from .playback import Outcome
from .player_state import PlayerSnapshot, async_capture_player
from .strategy import ACTIVE_STATES, RUNNING_STATES, Strategy
from .user_change import VolumeWatch

_LOGGER = logging.getLogger(__name__)

# Seconds for one action, so a player that does not answer does not block the queue.
ACTION_TIMEOUT = 10
# Seconds to wait until the old media is loaded and accepts a position.
LOAD_TIMEOUT = 5


async def async_play_and_restore(
    hass: HomeAssistant,
    before: PlayerSnapshot,
    strategy: Strategy,
    url: str,
    speech_volume: int | None,
    on_start: Callable[[], None],
    duration: asyncio.Future[float | None] | None = None,
    late_level: float | None = None,
) -> Outcome:
    """Play the response and undo the own changes, also after an error or a stop.

    What the user changed in the meantime stays.

    Returns or raises like async_play_response, but only after the restoration.
    It may be cancelled once, also during the restoration, which still completes.
    Errors of the restoration are logged and do not replace the result.
    """
    changes = Changes()
    watch = VolumeWatch(hass, before, changes, late_level)
    outcome: Outcome | None = None
    try:
        outcome = await async_play_response(
            hass, before, strategy, url, speech_volume, changes, on_start, duration
        )
        return outcome
    finally:
        try:
            if changes != Changes():
                restoration = hass.async_create_background_task(
                    _async_restore(hass, before, changes, outcome, watch),
                    f"voiceport restore {before.entity_id}",
                )
                try:
                    await asyncio.shield(restoration)
                except asyncio.CancelledError:
                    await restoration
                    raise
        finally:
            watch.stop()


async def _async_restore(
    hass: HomeAssistant,
    before: PlayerSnapshot,
    changes: Changes,
    outcome: Outcome | None,
    watch: VolumeWatch,
) -> None:
    """Undo the changes. The outcome is None after an error or a stop."""
    features = before.supported_features
    if async_capture_player(hass, before.entity_id) is None:
        # Home Assistant silently ignores actions for unavailable players.
        _LOGGER.warning("Cannot restore %s: player is unavailable", before.entity_id)
        return

    async def _call(service: str, **data: Any) -> bool:
        """Call an action. If it fails, the next steps are still worth trying."""
        try:
            async with asyncio.timeout(ACTION_TIMEOUT):
                await hass.services.async_call(
                    MEDIA_PLAYER_DOMAIN,
                    service,
                    {ATTR_ENTITY_ID: before.entity_id, **data},
                    blocking=True,
                )
        except Exception as err:  # noqa: BLE001
            # The message could contain the URL of the media with its token.
            _LOGGER.warning(
                "Restoring %s failed at %s: %s",
                before.entity_id,
                service,
                type(err).__name__,
            )
            return False
        return True

    if changes.played and outcome not in (
        Outcome.FINISHED,
        Outcome.INTERRUPTED,
        Outcome.STOPPED,
    ):
        # The response can still be playing, or start late. Stop it first, so it
        # is not heard at the old volume. The state can lag, so do not check it.
        if Feature.STOP in features:
            await _call(SERVICE_MEDIA_STOP)
        elif Feature.PAUSE in features:
            await _call(SERVICE_MEDIA_PAUSE)

    set_volume = changes.volume_level is not None and not watch.is_volume_chosen()
    if changes.unmuted:
        mute = not watch.is_unmute_chosen()
    else:
        # Setting the volume can unmute a player that was muted before or by the
        # user. At volume 0, players can report muted without anybody's choice.
        mute = set_volume and (
            before.is_volume_muted is True
            or (changes.speech_level != 0 and watch.is_muted())
        )
        if mute and Feature.VOLUME_MUTE not in features:
            # Could not be muted again, so the choice of the user comes first.
            set_volume = mute = False
    is_restored = not set_volume or await _call(
        SERVICE_VOLUME_SET, **{ATTR_MEDIA_VOLUME_LEVEL: changes.volume_level}
    )
    # After the volume, because setting it can unmute the player.
    if mute:
        await _call(SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: True})
    if is_restored and changes.speech_level is not None:
        async_get_journal(hass).async_forget(before.entity_id, changes.speech_level)

    if _is_taken_over(hass, before, changes, outcome):
        return
    if before.state in RUNNING_STATES:
        if changes.played:
            await _async_replay(hass, before, _call)
        elif changes.interrupted:
            if Feature.PAUSE in features and Feature.PLAY in features:
                # The old media is still loaded and only paused.
                await _call(SERVICE_MEDIA_PLAY)
            else:
                await _async_replay(hass, before, _call)
    elif (
        before.state == MediaPlayerState.OFF
        and changes.played
        and Feature.TURN_OFF in features
    ):
        await _call(SERVICE_TURN_OFF)


def _is_taken_over(
    hass: HomeAssistant,
    before: PlayerSnapshot,
    changes: Changes,
    outcome: Outcome | None,
) -> bool:
    """Return whether somebody else used the player, so its media must stay."""
    if outcome is Outcome.INTERRUPTED:
        return True
    current = async_capture_player(hass, before.entity_id)
    if current is None:
        return True
    if outcome is Outcome.STOPPED and before.state in RUNNING_STATES:
        # Who stops the player does not want to hear the old media either.
        return True
    if outcome in (Outcome.FINISHED, Outcome.STOPPED):
        # The player was idle after the response, or stayed paused.
        return current.state not in (MediaPlayerState.IDLE, MediaPlayerState.PAUSED)
    if changes.played:
        # The response itself can be reported here.
        return False
    if current.source not in (None, before.source):
        return True
    return current.state == MediaPlayerState.OFF or (
        current.state in ACTIVE_STATES
        and current.media_content_id not in (None, before.media_content_id)
    )


async def _async_replay(
    hass: HomeAssistant, before: PlayerSnapshot, call: Callable[..., Any]
) -> None:
    """Start the old media again and return to its position."""
    await call(
        SERVICE_PLAY_MEDIA,
        **{
            ATTR_MEDIA_CONTENT_ID: before.media_content_id,
            ATTR_MEDIA_CONTENT_TYPE: before.media_content_type,
        },
    )
    # Live streams have no duration and no position to return to.
    if (
        not before.media_duration
        or not before.media_position
        or Feature.SEEK not in before.supported_features
    ):
        return
    # Many players ignore or reject a position until the media is loaded. If that
    # is never reported, try it anyway.
    await async_wait_for_player(
        hass,
        before.entity_id,
        lambda current: (
            current.state == MediaPlayerState.PLAYING
            and current.media_content_id == before.media_content_id
        ),
        LOAD_TIMEOUT,
    )
    await call(SERVICE_MEDIA_SEEK, **{ATTR_MEDIA_SEEK_POSITION: before.media_position})
