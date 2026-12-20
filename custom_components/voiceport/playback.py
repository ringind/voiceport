"""Detect start and end of a response, see docs/checks.md "End of playback"."""

import asyncio
from collections.abc import Awaitable, Callable
from enum import StrEnum

from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    ATTR_MEDIA_CONTENT_ID,
    MediaPlayerState,
)
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event

from .player_state import PlayerSnapshot
from .strategy import ACTIVE_STATES

# Seconds, see docs/protocol.md "Time limits". Together with MAX_WAIT of the queue,
# the start must stay below the 90 s the device waits for "playing".
START_TIMEOUT = 20
MAX_PLAYBACK = 300
# Seconds after the start in which the response itself can still change the source.
SOURCE_SETTLE = 2
# Added to the length of an announcement, for loading. A longer margin delays
# listening after a question, a shorter one starts it before the speaker is done,
# see docs/checks.md "Device test".
ANNOUNCE_MARGIN = 1
# Seconds a response may end early, because players skip silence or stop at once
# when the last data is loaded. Earlier, somebody has stopped it.
STOP_TOLERANCE = 2
# Seconds after which a paused response counts as ended. Players can also report
# "paused" for a moment while loading.
PAUSE_LIMIT = 10


class Outcome(StrEnum):
    """How the playback of a response ended. Only FINISHED is proven success."""

    FINISHED = "finished"
    # The player accepted the response, but cannot report whether it was played.
    UNCONFIRMED = "unconfirmed"
    # Stopped or paused on the player before its end.
    STOPPED = "stopped"
    # Other media or source, switched off or unavailable.
    INTERRUPTED = "interrupted"
    # No start or no end in time. The response may still be playing.
    TIMEOUT = "timeout"


async def async_play_announcement(
    play: Callable[[], Awaitable[None]],
    duration: asyncio.Future[float | None],
    audio_since: Callable[[], float | None] = lambda: None,
) -> Outcome:
    """Play on Sonos or ESPHome and keep the player reserved while it should be speaking.

    Home Assistant does not pass on the end of an announcement, and the state
    only describes the music. So this never reports success. The duration of the
    response is in seconds and can follow later. If it is None, the longest
    playback is assumed. The last function returns the loop time at which speech was
    first available, because Sonos accepts a response before it is generated.
    """
    async with asyncio.timeout(START_TIMEOUT):
        await play()
    loop = asyncio.get_running_loop()
    accepted_at = loop.time()
    await asyncio.wait([duration], timeout=MAX_PLAYBACK)
    seconds = duration.result() if duration.done() else None
    if seconds is None or seconds + ANNOUNCE_MARGIN > MAX_PLAYBACK:
        await asyncio.sleep(accepted_at + MAX_PLAYBACK - loop.time())
        return Outcome.TIMEOUT
    # The speaker cannot have finished before the speech was generated.
    started_at = max(accepted_at, audio_since() or accepted_at)
    remaining = max(0, started_at + seconds - loop.time())
    await asyncio.sleep(remaining + ANNOUNCE_MARGIN)
    return Outcome.UNCONFIRMED


async def async_play_reported_announcement(
    play: Callable[[], Awaitable[None]],
    duration: asyncio.Future[float | None],
    audio: asyncio.Event,
    on_start: Callable[[], None],
    restores_on_cancel: bool = False,
) -> Outcome:
    """Play on a player whose action returns at the end of the response.

    It does not report the start. The response counts as started when its first speech
    is available, which the event tells, or at the latest after the start timeout.

    If play restores the player when it is cancelled, this returns only afterwards.
    """
    loop = asyncio.get_running_loop()
    called_at = loop.time()
    call = asyncio.ensure_future(play())
    heard = asyncio.ensure_future(audio.wait())

    def _raise_error() -> None:
        if call.cancelled():
            # Music Assistant cancels its open commands if the connection is lost.
            # Passed on, that would look as if this response had been stopped.
            raise HomeAssistantError("Connection to the player lost")
        call.result()

    try:
        await asyncio.wait(
            [call, heard, duration],
            timeout=START_TIMEOUT,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if call.done():
            _raise_error()
        on_start()
        await asyncio.wait([call], timeout=MAX_PLAYBACK)
        if not call.done():
            return Outcome.TIMEOUT
        _raise_error()
        ended_at = loop.time()
        # Usually known long before the end.
        await asyncio.wait([duration], timeout=STOP_TOLERANCE)
        seconds = duration.result() if duration.done() else None
        if seconds is not None and ended_at < called_at + seconds - STOP_TOLERANCE:
            # Dismissed on the speaker, or the player became unavailable.
            return Outcome.STOPPED
        return Outcome.FINISHED
    finally:
        heard.cancel()
        if not call.done():
            call.cancel()
            if restores_on_cancel:
                await asyncio.wait([call])


async def async_play_media(
    hass: HomeAssistant,
    before: PlayerSnapshot,
    play: Callable[[], Awaitable[None]],
    on_start: Callable[[], None],
    duration: asyncio.Future[float | None] | None = None,
) -> Outcome:
    """Play as normal media and follow the state of the player until the end.

    The snapshot is the one from before the response. Play may pause the old
    media first, its late updates are ignored. Errors of play are passed on.

    Without the duration in seconds, a response that was stopped by the user
    cannot be told from one that has ended, and a paused one ends in a timeout.
    """
    ended = asyncio.Event()
    outcome: Outcome | None = None
    started = False
    content_id: str | None = None
    source: str | None = None
    started_at = 0.0
    paused_at: float | None = None
    pause_timer: asyncio.TimerHandle | None = None
    loop = asyncio.get_running_loop()
    # Players can report the start late, but never play before this.
    called_at = loop.time()
    limit = asyncio.timeout(START_TIMEOUT)

    @callback
    def _async_end(result: Outcome) -> None:
        nonlocal outcome
        outcome = result
        ended.set()

    @callback
    def _known_duration() -> float | None:
        if duration is None or not duration.done() or duration.cancelled():
            return None
        return duration.result()

    @callback
    def _ended_at(moment: float) -> Outcome:
        """Return whether the response can have been complete at this moment."""
        seconds = _known_duration()
        if seconds is None or moment >= called_at + seconds - STOP_TOLERANCE:
            return Outcome.FINISHED
        return Outcome.STOPPED

    @callback
    def _async_pause_expired() -> None:
        # Some players stay paused at the end instead of becoming idle.
        if outcome is None and paused_at is not None and _known_duration() is not None:
            _async_end(_ended_at(paused_at))

    @callback
    def _async_track_pause(state: str) -> None:
        nonlocal paused_at, pause_timer
        if state == MediaPlayerState.PAUSED:
            if paused_at is None:
                paused_at = loop.time()
                pause_timer = loop.call_later(PAUSE_LIMIT, _async_pause_expired)
        elif state != MediaPlayerState.IDLE:
            paused_at = None
            if pause_timer is not None:
                pause_timer.cancel()

    @callback
    def _async_changed(event: Event[EventStateChangedData]) -> None:
        nonlocal started, content_id, source, started_at
        if outcome is not None or limit.expired():
            return
        state = event.data["new_state"]
        if state is None or state.state == STATE_UNAVAILABLE:
            _async_end(Outcome.INTERRUPTED)
            return
        new_id = state.attributes.get(ATTR_MEDIA_CONTENT_ID)
        if not started:
            if state.state != MediaPlayerState.PLAYING:
                return
            # Old media that was active can still report "playing". Only another
            # ID proves that the response has replaced it.
            if before.state in ACTIVE_STATES and new_id in (
                None,
                before.media_content_id,
            ):
                return
            started = True
            started_at = loop.time()
            source = state.attributes.get(ATTR_INPUT_SOURCE)
            limit.reschedule(started_at + MAX_PLAYBACK)
            on_start()
        new_source = state.attributes.get(ATTR_INPUT_SOURCE)
        if new_source not in (None, source):
            if (
                source in (None, before.source)
                and loop.time() - started_at < SOURCE_SETTLE
            ):
                # Playing a URL can select another source, reported a bit later.
                source = new_source
            elif state.state != MediaPlayerState.IDLE or new_source != before.source:
                # At the end, players can return to the old source themselves.
                _async_end(Outcome.INTERRUPTED)
                return
        _async_track_pause(state.state)
        if state.state == MediaPlayerState.IDLE:
            _async_end(_ended_at(loop.time() if paused_at is None else paused_at))
        elif state.state == MediaPlayerState.OFF:
            _async_end(Outcome.INTERRUPTED)
        elif new_id is not None and new_id != before.media_content_id:
            # The ID can follow after the start, and players may rewrite the URL.
            if content_id is None:
                content_id = new_id
            elif new_id != content_id:
                _async_end(Outcome.INTERRUPTED)
        elif content_id is not None and new_id is not None:
            # Somebody returned to the old media.
            _async_end(Outcome.INTERRUPTED)

    # Short responses can end before the action returns, so listen before it.
    unsubscribe = async_track_state_change_event(hass, before.entity_id, _async_changed)
    try:
        async with limit:
            await play()
            await ended.wait()
    except TimeoutError:
        # Play can raise its own TimeoutError, which is an error, not an outcome.
        if not limit.expired():
            raise
    finally:
        unsubscribe()
        if pause_timer is not None:
            pause_timer.cancel()
    return outcome or Outcome.TIMEOUT
