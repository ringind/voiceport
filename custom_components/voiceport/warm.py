"""Let Sonos load silence while the assistant is thinking, see docs/fast_path.md.

An experiment, off by default. The speech follows in the same stream, so the time the
speaker needs to start is already over when the response arrives. Only for Sonos, which
mixes announcements into the music, and only with its button to cancel them.
"""

import asyncio
import logging
from collections.abc import Callable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .announce import (
    async_announce_sonos,
    async_cancel_sonos,
    async_get_cancel_button,
)
from .ducking import async_restore_music
from .incoming import SpeechRequest
from .playback import ANNOUNCE_MARGIN, MAX_PLAYBACK
from .player_state import async_capture_player
from .player_types import get_player_type
from .queue import async_get_queue
from .relay import AudioRelay, async_get_fetch_limit, async_learn_fetch
from .speech import NotFetchedError
from .status import Status
from .strategy import Strategy, check_player

_LOGGER = logging.getLogger(__name__)

# Seconds the speaker may stay reserved for an assistant that is still thinking.
MAX_THINKING = 30


class WarmStart:
    """An announcement that has started before its speech exists."""

    def __init__(
        self,
        hass: HomeAssistant,
        player: str,
        speech_volume: int | None,
        base_url: str,
        lock: asyncio.Lock,
    ) -> None:
        """Start with the silence. The lock of the player is already held."""
        self._hass = hass
        self.player = player
        self.lock = lock
        self._relay = AudioRelay(hass, base_url, ".mp3")
        self._relay.is_warm = True
        self._started_at = hass.loop.time()
        self._is_over = False
        self._ending: asyncio.Task[None] | None = None
        self._call = hass.async_create_background_task(
            self._async_announce(speech_volume), f"voiceport warm start {player}"
        )
        self._limit = hass.loop.call_later(MAX_THINKING, self.async_cancel)

    async def _async_announce(self, speech_volume: int | None) -> None:
        await async_restore_music(self._hass, self.player, speech_volume)
        await async_announce_sonos(
            self._hass, self.player, self._relay.url, speech_volume
        )

    @callback
    def async_take(self) -> bool:
        """Use it for a response. False if it is already over."""
        self._limit.cancel()
        return not self._is_over

    @callback
    def async_cancel(self) -> None:
        """End the silence and release the player, there is no speech for it."""
        self._limit.cancel()
        if self._is_over:
            return
        self._is_over = True
        self._ending = self._hass.async_create_background_task(
            self._async_end_and_release(), f"voiceport warm end {self.player}"
        )

    async def _async_end_and_release(self) -> None:
        try:
            await self._async_end()
        finally:
            self.lock.release()

    async def _async_end(self) -> None:
        self._relay.async_close(abort=True)
        self._call.cancel()
        await asyncio.wait([self._call])
        await async_cancel_sonos(self._hass, self.player)

    async def async_play(
        self, request: SpeechRequest, on_start: Callable[[], None]
    ) -> Status:
        """Let the speech follow the silence and wait for its end.

        Raises NotFetchedError if nothing can have been heard. The announcement is then
        over, and the response can be played as usual.
        """
        self._is_over = True
        relay, loop = self._relay, self._hass.loop
        relay.async_load(request.url)
        limit = self._started_at + async_get_fetch_limit(self._hass, self.player)
        try:
            await asyncio.wait([self._call], timeout=max(0, limit - loop.time()))
            try:
                async with asyncio.timeout(max(0, limit - loop.time())):
                    await relay.fetched.wait()
            except TimeoutError:
                relay.async_revoke()
            audible = asyncio.ensure_future(relay.audio.wait())
            await asyncio.wait(
                [audible, relay.duration], return_when=asyncio.FIRST_COMPLETED
            )
            audible.cancel()
            if (
                not relay.fetched.is_set()
                or not relay.is_spliceable
                or relay.audio_since is None
                or relay.fetched_at is None
            ):
                await self._async_end()
                raise NotFetchedError
            on_start()
            async_learn_fetch(self._hass, self.player, relay)
            await asyncio.wait([relay.duration], timeout=MAX_PLAYBACK)
            seconds = relay.duration.result() if relay.duration.done() else None
            if seconds is None or seconds > MAX_PLAYBACK:
                await asyncio.sleep(MAX_PLAYBACK)
                return Status.ERROR
            # The speaker plays the silence first, and nothing before it was generated.
            speech_at = max(relay.fetched_at + relay.silence, relay.audio_since)
            await asyncio.sleep(
                max(0, speech_at + seconds - loop.time()) + ANNOUNCE_MARGIN
            )
        except asyncio.CancelledError:
            await self._async_end()
            raise
        relay.async_close()
        return Status.FINISHED


@callback
def async_start_warm(
    hass: HomeAssistant, player: str, speech_volume: int | None
) -> WarmStart | None:
    """Start the silence, or return None if this player is not suitable now."""
    before = async_capture_player(hass, player)
    if (
        before is None
        or not get_player_type(before.platform).can_start_early
        or check_player(before, speech_volume) is not Strategy.ANNOUNCE
    ):
        return None
    button = async_get_cancel_button(hass, player)
    if button is None or button.disabled:
        return None
    lock = async_get_queue(hass).async_get_lock(player)
    if lock.locked():
        return None
    try:
        base_url = get_url(hass)
    except NoURLAvailableError:
        return None
    # Free and nobody waits, so this takes it at once.
    acquired = lock.acquire()
    try:
        acquired.send(None)
    except StopIteration:
        return WarmStart(hass, player, speech_volume, base_url, lock)
    acquired.close()
    return None
