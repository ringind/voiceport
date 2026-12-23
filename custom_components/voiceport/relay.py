"""Pass the sound of a response on to the player, see docs/fast_path.md.

The player gets an address of VoicePort instead of the one of Home Assistant. So VoicePort
loads the sound only once, knows whether the player has fetched it, and can withdraw it
as long as nobody has. Only then may the Voice PE speak itself without being heard twice.

With a warm start, the player already fetches silence while the assistant is thinking.
The speech follows in the same stream.
"""

import asyncio
import logging
import secrets
from collections import defaultdict, deque
from collections.abc import Callable
from http import HTTPStatus

from aiohttp import web
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.util.hass_dict import HassKey
from yarl import URL

from .duration import (
    DEFAULT_FORMAT,
    async_measure_duration,
    create_silent_frame,
    find_mp3_format,
    skip_id3,
)
from .speaker import async_get_speaker_key

_LOGGER = logging.getLogger(__name__)

URL_PATH = "/api/voiceport/audio/"
CONTENT_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".flac": "audio/flac"}

# Seconds a player may take to fetch a response. After some responses, three times the
# slowest one, within the limits. A busy host has already needed more than 7 s.
FETCH_DEFAULT = 10
FETCH_MIN = 5
FETCH_MAX = 15
FETCH_FACTOR = 3
FETCH_SAMPLES = 3

# Seconds of silence sent at once at a warm start, and between the later pieces. The
# player stays only this far ahead, so the speech is not stuck behind a full buffer.
SILENCE_LEAD = 0.5
SILENCE_STEP = 0.1

# Seconds in which a player may still load the rest of a closed sound.
KEEP_CLOSED = 60

DATA_RELAYS: HassKey[dict[str, AudioRelay]] = HassKey("voiceport_relays")
# Format of the last speech.
DATA_FORMAT: HassKey[bytes] = HassKey("voiceport_mp3_format")
DATA_FETCH_TIMES: HassKey[defaultdict[str, deque[float]]] = HassKey(
    "voiceport_fetch_times"
)


class AudioRelay:
    """The sound of one response for one player."""

    def __init__(self, hass: HomeAssistant, base_url: str, suffix: str) -> None:
        """Offer an address on the same host as the response."""
        self._hass = hass
        self.name = f"{secrets.token_urlsafe(24)}{suffix}"
        self.url = str(URL(base_url).with_path(f"{URL_PATH}{self.name}"))
        self.content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
        # Set when the player has asked for the sound.
        self.fetched = asyncio.Event()
        self.fetched_at: float | None = None
        # Set when the first speech is available, and its loop time.
        self.audio = asyncio.Event()
        self.audio_since: float | None = None
        self.duration: asyncio.Future[float | None] = hass.loop.create_future()
        # Seconds of silence that were sent before the speech.
        self.silence = 0.0
        self.is_warm = False
        # Address of the sound in Home Assistant, with its token.
        self.source: str | None = None
        self.is_spliceable = True
        self._silent_format = hass.data.get(DATA_FORMAT, DEFAULT_FORMAT)
        self._format = b""
        self._created_at = hass.loop.time()
        self._data = bytearray()
        self._loaded = False
        self._failed = False
        self._revoked = False
        self._changed = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._closed_at: float | None = None
        self._aborted = False
        relays = hass.data.setdefault(DATA_RELAYS, {})
        for name, relay in list(relays.items()):
            if relay.is_outdated:
                del relays[name]
        relays[self.name] = self

    @property
    def is_outdated(self) -> bool:
        """Return whether no player can still need the sound."""
        return (
            self._closed_at is not None
            and self._hass.loop.time() - self._closed_at > KEEP_CLOSED
        )

    @callback
    def async_load(
        self, url: str, on_loaded: Callable[[str], None] | None = None
    ) -> None:
        """Start to load the sound. It is passed on while it is still generated."""
        self.source = url
        self._task = self._hass.async_create_background_task(
            self._async_load(url, on_loaded), "voiceport audio"
        )

    async def _async_load(
        self, url: str, on_loaded: Callable[[str], None] | None
    ) -> None:
        duration = None
        try:
            duration = await async_measure_duration(
                self._hass, url, self._async_audio, on_loaded, self._async_add
            )
        finally:
            if not self.duration.done():
                self.duration.set_result(duration)
            self._loaded = True
            self._failed = not self._data
            self._async_notify()

    @callback
    def _async_audio(self) -> None:
        self.audio_since = self._hass.loop.time()
        self.audio.set()

    @callback
    def _async_add(self, chunk: bytes) -> None:
        self._data += chunk
        if not self._format and (mp3_format := find_mp3_format(self._data)) != b"":
            self._format = mp3_format or b"-"
            if self.is_warm and mp3_format != self._silent_format:
                # Cannot follow the silence. Ends the stream, the caller plays it alone.
                self.is_spliceable = False
                self._revoked = True
            if mp3_format:
                # The next silence will match.
                self._hass.data[DATA_FORMAT] = mp3_format
        self._async_notify()

    @callback
    def _async_notify(self) -> None:
        """Wake everybody who waits for data."""
        self._changed.set()
        self._changed = asyncio.Event()

    @callback
    def async_revoke(self) -> bool:
        """Withdraw the sound. False if the player has already fetched it."""
        if self.fetched.is_set():
            return False
        self._revoked = True
        return True

    @callback
    def async_close(self, abort: bool = False) -> None:
        """Let go of the sound, the response is over.

        The end is often only estimated, so a player may still load the rest. After an
        abort it gets no more, which also shortens announcements without a stop.
        """
        self._closed_at = self._hass.loop.time()
        if abort or not self.fetched.is_set():
            self._aborted = self._revoked = True
            if self._task is not None:
                self._task.cancel()
            if not self.duration.done():
                self.duration.set_result(None)
        self._async_notify()

    @callback
    def async_note_fetch(self) -> bool:
        """The player asks for the sound. False if it was withdrawn."""
        if self._revoked:
            return False
        if self.fetched_at is None:
            self.fetched_at = self._hass.loop.time()
            self.fetched.set()
        return True

    @property
    def fetch_time(self) -> float | None:
        """Return the seconds the player took to ask for the sound."""
        return None if self.fetched_at is None else self.fetched_at - self._created_at

    async def _async_wait(self, position: int) -> None:
        """Wait for data after the position, or the end."""
        while not (len(self._data) > position or self._loaded or self._revoked):
            await self._changed.wait()

    async def async_serve(self, request: web.Request) -> web.StreamResponse:
        """Send the sound to the player."""
        headers = {"Cache-Control": "no-store"}
        if request.method == "HEAD":
            # Only a look at the format, nothing is heard.
            return web.Response(content_type=self.content_type, headers=headers)
        if not self.async_note_fetch():
            return web.Response(status=HTTPStatus.GONE)
        if not self.is_warm:
            await self._async_wait(0)
            if self._failed or not self._data:
                return web.Response(status=HTTPStatus.BAD_GATEWAY)
        response = web.StreamResponse(headers=headers)
        response.content_type = self.content_type
        await response.prepare(request)
        if self.is_warm:
            await self._async_send_silence(response)
        position = 0
        if self.is_warm:
            # A tag in the middle of the stream would be heard as a gap or a click.
            position = skip_id3(self._data)
        while True:
            await self._async_wait(position)
            if self._aborted or self.is_warm and not self.is_spliceable:
                break
            if chunk := bytes(self._data[position:]):
                position += len(chunk)
                await response.write(chunk)
            elif self._loaded or self._revoked:
                break
        await response.write_eof()
        return response

    async def _async_send_silence(self, response: web.StreamResponse) -> None:
        """Send silence as fast as it is played, until the speech arrives."""
        frame, seconds = create_silent_frame(self._silent_format)
        started_at = self._hass.loop.time()
        while not (self.audio.is_set() or self._loaded or self._revoked):
            ahead = started_at + self.silence - self._hass.loop.time()
            if ahead < SILENCE_LEAD:
                count = max(1, round((SILENCE_LEAD - ahead) / seconds))
                self.silence += count * seconds
                await response.write(frame * count)
            try:
                async with asyncio.timeout(SILENCE_STEP):
                    await self.audio.wait()
            except TimeoutError:
                continue


@callback
def async_get_fetch_limit(hass: HomeAssistant, player: str) -> float:
    """Return how long this player may take to fetch a response."""
    times = _async_get_times(hass, player)
    if len(times) < FETCH_SAMPLES:
        return FETCH_DEFAULT
    return min(FETCH_MAX, max(FETCH_MIN, FETCH_FACTOR * max(times)))


@callback
def async_learn_fetch(hass: HomeAssistant, player: str, relay: AudioRelay) -> None:
    """Remember how long the player took."""
    if relay.fetch_time is not None:
        _async_get_times(hass, player).append(relay.fetch_time)


@callback
def _async_get_times(hass: HomeAssistant, player: str) -> deque[float]:
    times = hass.data.setdefault(
        DATA_FETCH_TIMES, defaultdict(lambda: deque(maxlen=10))
    )
    return times[async_get_speaker_key(hass, player)]


class AudioView(HomeAssistantView):
    """Serve the sounds to the players, which cannot log in."""

    url = URL_PATH + "{name}"
    name = "api:voiceport:audio"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        """Remember where the sounds are."""
        self._hass = hass

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        """Return the sound with this random name."""
        relay = self._hass.data.get(DATA_RELAYS, {}).get(name)
        if relay is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return await relay.async_serve(request)

    head = get
