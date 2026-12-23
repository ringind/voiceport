"""Play one response on the selected player, see docs/checks.md "Orchestration"."""

import asyncio
import logging
from collections.abc import Callable, Coroutine
from dataclasses import replace
from pathlib import PurePosixPath
from typing import Any

from homeassistant.core import HomeAssistant, callback
from yarl import URL

from .announce import (
    async_announce_esphome,
    async_announce_music_assistant,
    async_announce_sonos,
    async_announce_squeezebox,
    async_cancel_sonos,
    async_cancel_voice_pe,
)
from .ducking import Handover
from .duration import async_measure_duration
from .incoming import SpeechRequest
from .playback import (
    START_TIMEOUT,
    Outcome,
    async_play_announcement,
    async_play_reported_announcement,
)
from .player_state import async_capture_player
from .relay import AudioRelay, async_get_fetch_limit, async_learn_fetch
from .restore import async_play_and_restore
from .sounds import URL_PATH
from .status import Status
from .strategy import (
    ESPHOME,
    MUSIC_ASSISTANT,
    REPORTED_PLATFORMS,
    SONOS,
    SQUEEZEBOX,
    SkipReason,
    Strategy,
    check_player,
    check_voice_pe,
)

_LOGGER = logging.getLogger(__name__)

# Ends that nobody has asked for. Without a fetch, the Voice PE can speak instead.
SILENT_OUTCOMES = frozenset({Outcome.FINISHED, Outcome.UNCONFIRMED, Outcome.TIMEOUT})

# Seconds to measure the media of an announcement before it is played. Longer media
# is played without a known length.
MEDIA_TIMEOUT = 10


class NotFetchedError(Exception):
    """The player never asked for the sound, and now it cannot get it any more.

    So nothing was heard, and the Voice PE can speak itself. The player is restored.
    """


async def async_play_speech(
    hass: HomeAssistant,
    player: str,
    speech_volume: int | None,
    request: SpeechRequest,
    on_start: Callable[[], None],
    on_loaded: Callable[[str], None] | None = None,
    on_voice_pe: bool = False,
    handover: Handover | None = None,
) -> Status:
    """Play the response and return its final status once the player is restored.

    On the player of the Voice PE itself, it speaks at the own volume of that. The
    handover is the volume the player is just returning to.

    Raises NotFetchedError if the player cannot have made a sound.

    Must only be called when the player is free, because its state is captured
    here. Errors can contain the URL and must not be logged.
    """
    before = async_capture_player(hass, player)
    if before is not None and handover is not None:
        before = replace(before, volume_level=handover.old_level)
    strategy = (
        check_voice_pe(before) if on_voice_pe else check_player(before, speech_volume)
    )
    if before is None or isinstance(strategy, SkipReason):
        _LOGGER.info(
            "Response %s not played on %s: %s", request.request_id, player, strategy
        )
        return Status.ERROR

    # The Voice PE gets its own format directly, and the sounds of VoicePort need no
    # second address.
    relay = (
        None
        if on_voice_pe or URL_PATH in request.url
        else AudioRelay(hass, request.url, PurePosixPath(URL(request.url).path).suffix)
    )
    url = request.url if relay is None else relay.url
    announced = False
    started = False

    @callback
    def _async_started() -> None:
        nonlocal started
        started = True
        on_start()

    async def _announce() -> None:
        nonlocal announced
        if on_voice_pe:
            # Home Assistant generates speech and announcements in the format of the
            # Voice PE. Converting media twice would also end the first conversion.
            await async_announce_esphome(
                hass, player, request.url, bypass_proxy=URL_PATH not in request.url
            )
        elif before.platform == ESPHOME:
            await async_announce_esphome(hass, player, url)
        else:
            await async_announce_sonos(hass, player, url, speech_volume)
        announced = True
        if relay is not None:
            # The player only accepts the address here and loads it later.
            await relay.fetched.wait()
        _async_started()

    async def _announce_reported() -> None:
        announce = (
            async_announce_squeezebox
            if before.platform == SQUEEZEBOX
            else async_announce_music_assistant
        )
        await announce(hass, player, url, speech_volume)

    audio = asyncio.Event()
    audio_since: float | None = None

    @callback
    def _async_audio() -> None:
        nonlocal audio_since
        audio_since = hass.loop.time()
        audio.set()

    duration: asyncio.Future[float | None]
    if relay is not None:
        # The sound is loaded once, for the player and to measure it.
        relay.async_load(request.url, on_loaded)
        duration, audio = relay.duration, relay.audio
    else:
        # In parallel, so that measuring does not delay the response.
        duration = hass.async_create_background_task(
            async_measure_duration(hass, request.url, _async_audio, on_loaded),
            f"voiceport length {request.request_id}",
        )

    async def _play() -> Outcome:
        if strategy is Strategy.ANNOUNCE and before.platform in REPORTED_PLATFORMS:
            return await async_play_reported_announcement(
                _announce_reported,
                duration,
                audio,
                _async_started,
                restores_on_cancel=before.platform == SQUEEZEBOX,
            )
        if strategy is Strategy.ANNOUNCE:
            return await async_play_announcement(
                _announce,
                duration,
                lambda: audio_since if relay is None else relay.audio_since,
            )
        return await async_play_and_restore(
            hass,
            before,
            strategy,
            url,
            speech_volume,
            _async_started,
            duration,
            None if handover is None else handover.own_level,
        )

    try:
        if request.is_media and relay is None:
            # Not in parallel, see SpeechRequest.
            await asyncio.wait([duration], timeout=MEDIA_TIMEOUT)
            if not duration.done():
                duration.cancel()
                await asyncio.wait([duration])
                duration = hass.loop.create_future()
                duration.set_result(None)
        if relay is None:
            outcome = await _play()
        else:
            outcome = await _async_play_fetched(hass, player, relay, _play)
    except asyncio.CancelledError:
        if relay is not None:
            relay.async_close(abort=True)
        if on_voice_pe:
            # Also if the action was interrupted, the Voice PE can have the address.
            await async_cancel_voice_pe(hass, player)
        elif announced and before.platform != ESPHOME:
            await async_cancel_sonos(hass, player)
        elif announced or (started and before.platform == MUSIC_ASSISTANT):
            _LOGGER.info(
                "The response on %s plays to its end, because %s cannot cancel"
                " announcements",
                player,
                before.platform,
            )
        raise
    except NotFetchedError as err:
        if err.__cause__ is None:
            _LOGGER.warning(
                "Response %s did not start on %s, because it did not load the sound."
                " Check that the player can reach the internal URL in the network"
                " settings of Home Assistant",
                request.request_id,
                player,
            )
        if announced and before.platform == SONOS:
            # It must not wait for the sound any longer.
            await async_cancel_sonos(hass, player)
        raise
    finally:
        if relay is None:
            duration.cancel()
        else:
            relay.async_close()

    _LOGGER.debug("Response %s on %s: %s", request.request_id, player, outcome)
    if outcome in (Outcome.FINISHED, Outcome.UNCONFIRMED):
        # The player accepted an unconfirmed response and had the time to play it.
        return Status.FINISHED
    if outcome is Outcome.TIMEOUT and not started:
        _LOGGER.warning(
            "Response %s did not start on %s within %s s. Check that the player can"
            " reach the internal URL in the network settings of Home Assistant",
            request.request_id,
            player,
            START_TIMEOUT,
        )
        return Status.ERROR
    if outcome is Outcome.TIMEOUT or async_capture_player(hass, player) is None:
        _LOGGER.warning(
            "Response %s on %s did not end as expected: %s",
            request.request_id,
            player,
            outcome,
        )
        return Status.ERROR
    # Somebody stopped the response or used the player for something else.
    return Status.STOPPED


async def _async_play_fetched(
    hass: HomeAssistant,
    player: str,
    relay: AudioRelay,
    play: Callable[[], Coroutine[Any, Any, Outcome]],
) -> Outcome:
    """Play and raise NotFetchedError if the player does not ask for the sound.

    The play function restores the player when it is cancelled. This only returns or
    raises afterwards.
    """
    task = hass.async_create_background_task(play(), "voiceport play")
    fetched = asyncio.ensure_future(relay.fetched.wait())
    is_cancelled = False
    try:
        await asyncio.wait(
            [task, fetched],
            timeout=async_get_fetch_limit(hass, player),
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not task.done() and relay.async_revoke():
            is_cancelled = task.cancel()
            await asyncio.wait([task])
            raise NotFetchedError
        await asyncio.wait([task])
        if (
            task.exception() is not None
            or task.result() in SILENT_OUTCOMES
            or async_capture_player(hass, player) is None
        ) and relay.async_revoke():
            raise NotFetchedError from task.exception()
        async_learn_fetch(hass, player, relay)
        return task.result()
    except asyncio.CancelledError:
        if not task.done():
            # Only once, a second time would interrupt the restoration.
            if not is_cancelled:
                task.cancel()
            await asyncio.wait([task])
        raise
    finally:
        fetched.cancel()
