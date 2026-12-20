"""Play one response on the selected player, see docs/checks.md "Orchestration"."""

import asyncio
import logging
from collections.abc import Callable

from homeassistant.core import HomeAssistant, callback

from .announce import (
    async_announce_esphome,
    async_announce_music_assistant,
    async_announce_sonos,
    async_announce_squeezebox,
    async_cancel_sonos,
    async_cancel_voice_pe,
)
from .duration import async_measure_duration
from .incoming import SpeechRequest
from .playback import (
    START_TIMEOUT,
    Outcome,
    async_play_announcement,
    async_play_reported_announcement,
)
from .player_state import async_capture_player
from .restore import async_play_and_restore
from .sounds import URL_PATH
from .status import Status
from .strategy import (
    ESPHOME,
    MUSIC_ASSISTANT,
    REPORTED_PLATFORMS,
    SQUEEZEBOX,
    SkipReason,
    Strategy,
    check_player,
    check_voice_pe,
)

_LOGGER = logging.getLogger(__name__)

# Seconds to measure the media of an announcement before it is played. Longer media
# is played without a known length.
MEDIA_TIMEOUT = 10


async def async_play_speech(
    hass: HomeAssistant,
    player: str,
    speech_volume: int | None,
    request: SpeechRequest,
    on_start: Callable[[], None],
    on_loaded: Callable[[str], None] | None = None,
    on_voice_pe: bool = False,
) -> Status:
    """Play the response and return its final status once the player is restored.

    The last option is for the player of the Voice PE itself, which then speaks at its
    own volume.

    Must only be called when the player is free, because its state is captured
    here. Errors can contain the URL and must not be logged.
    """
    before = async_capture_player(hass, player)
    strategy = (
        check_voice_pe(before) if on_voice_pe else check_player(before, speech_volume)
    )
    if before is None or isinstance(strategy, SkipReason):
        _LOGGER.info(
            "Response %s not played on %s: %s", request.request_id, player, strategy
        )
        return Status.ERROR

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
            await async_announce_esphome(hass, player, request.url)
        else:
            await async_announce_sonos(hass, player, request.url, speech_volume)
        announced = True
        _async_started()

    async def _announce_reported() -> None:
        announce = (
            async_announce_squeezebox
            if before.platform == SQUEEZEBOX
            else async_announce_music_assistant
        )
        await announce(hass, player, request.url, speech_volume)

    audio = asyncio.Event()
    audio_since: float | None = None

    @callback
    def _async_audio() -> None:
        nonlocal audio_since
        audio_since = hass.loop.time()
        audio.set()

    # In parallel, so that measuring does not delay the response.
    duration: asyncio.Future[float | None] = hass.async_create_background_task(
        async_measure_duration(hass, request.url, _async_audio, on_loaded),
        f"voiceport length {request.request_id}",
    )
    try:
        if request.is_media:
            # Not in parallel, see SpeechRequest.
            await asyncio.wait([duration], timeout=MEDIA_TIMEOUT)
            if not duration.done():
                duration.cancel()
                await asyncio.wait([duration])
                duration = hass.loop.create_future()
                duration.set_result(None)
        if strategy is Strategy.ANNOUNCE and before.platform in REPORTED_PLATFORMS:
            outcome = await async_play_reported_announcement(
                _announce_reported,
                duration,
                audio,
                _async_started,
                restores_on_cancel=before.platform == SQUEEZEBOX,
            )
        elif strategy is Strategy.ANNOUNCE:
            outcome = await async_play_announcement(
                _announce, duration, lambda: audio_since
            )
        else:
            outcome = await async_play_and_restore(
                hass,
                before,
                strategy,
                request.url,
                speech_volume,
                _async_started,
                duration,
            )
    except asyncio.CancelledError:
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
    finally:
        duration.cancel()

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
