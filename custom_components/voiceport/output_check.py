"""Play a test sound like a response, see docs/checks.md "Test output"."""

import asyncio
import secrets
from collections.abc import Callable
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import CONF_SPEECH_VOLUME, DOMAIN
from .ducking import async_restore_music
from .incoming import SpeechRequest
from .player_state import async_capture_player
from .queue import async_get_queue
from .selection import get_selected_player
from .sounds import async_add_test_sound
from .speech import async_play_speech
from .status import Status
from .strategy import SkipReason, check_player
from .target import async_check_support

if TYPE_CHECKING:
    from . import VoicePortConfigEntry

# Seconds after the calculated end in which the player can still load the sound.
LOAD_GRACE = 5


async def async_test_output(hass: HomeAssistant, entry: VoicePortConfigEntry) -> None:
    """Play a test sound on the selected player and raise an error if that fails.

    It takes the same way as a response, without the Voice PE and its replacement for
    a failed player. Returns when the player is restored.
    """
    player = get_selected_player(entry.options)
    if player is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="test_no_player"
        )
    placeholders = {"entity_id": player}
    try:
        base_url = get_url(hass)
    except NoURLAvailableError:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="test_no_url"
        ) from None

    device_id = entry.runtime_data.device_id
    request_id = secrets.token_hex(8)
    done: asyncio.Future[Status] = hass.loop.create_future()
    skipped: SkipReason | None = None
    called = started = failed = measured = False

    async def _async_play(
        request: SpeechRequest, on_start: Callable[[], None]
    ) -> Status:
        nonlocal called, skipped, failed
        called = True
        speech_volume = entry.options.get(CONF_SPEECH_VOLUME)
        await async_restore_music(hass, player, speech_volume)
        async_check_support(hass, entry, player, speech_volume)
        result = check_player(async_capture_player(hass, player), speech_volume)
        if isinstance(result, SkipReason):
            skipped = result
            return Status.ERROR
        try:
            return await async_play_speech(
                hass, player, speech_volume, request, on_start, _async_measured
            )
        except Exception:
            failed = True
            # The queue logs it without the address.
            raise

    @callback
    def _async_measured(_digest: str) -> None:
        nonlocal measured
        measured = True

    @callback
    def _async_report(status: Status) -> None:
        nonlocal started
        if status is Status.PLAYING:
            started = True
        elif status is not Status.ACCEPTED and not done.done():
            done.set_result(status)

    with async_add_test_sound(hass, request_id) as sound:
        async_get_queue(hass).async_add(
            SpeechRequest(device_id, request_id, f"{base_url}{sound.path}"),
            entry.entry_id,
            player,
            _async_play,
            _async_report,
        )
        status = await done
        if status is Status.FINISHED:
            # VoicePort loads the sound once itself to measure it.
            if await sound.async_wait_for_loads(2 if measured else 1, LOAD_GRACE):
                return
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="test_not_loaded",
                translation_placeholders=placeholders,
            )
    if status is Status.STOPPED:
        # Somebody stopped it or used the player for something else.
        return
    if skipped is not None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=f"skip_{skipped.name.lower()}",
            translation_placeholders=placeholders,
        )
    if not called:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="test_busy",
            translation_placeholders=placeholders,
        )
    if failed or started:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="test_failed",
            translation_placeholders=placeholders,
        )
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="test_not_loaded",
        translation_placeholders=placeholders,
    )
