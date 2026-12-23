"""Measure the length of a response, see docs/checks.md "Orchestration"."""

import asyncio
from collections.abc import Callable
import hashlib
import logging

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)

# Seconds without new data. Home Assistant can still be generating the speech while it
# is loaded, and a language model can still be writing it.
LOAD_TIMEOUT = 60
# About five minutes of WAV at 48 kHz, 16 bit, mono.
MAX_BYTES = 32 * 1024 * 1024

# The limit above applies instead.
NO_TIMEOUT = aiohttp.ClientTimeout(total=None)

# A file header can come long before the first speech.
MIN_AUDIO_BYTES = 1024

# MPEG Layer III: kbit/s by index, for version 1 and for versions 2 and 2.5.
BITRATES_V1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
BITRATES_V2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
# Hz by version bits and index. Version bits 1 are reserved.
SAMPLE_RATES = {
    3: (44100, 48000, 32000),
    2: (22050, 24000, 16000),
    0: (11025, 12000, 8000),
}
# MPEG 1 Layer III, 48 kHz, mono: what Home Assistant generates for the Voice PE. In the
# form of find_mp3_format.
DEFAULT_FORMAT = bytes((0xFB, 0x04, 0xC4))
# Index of 64 or 40 kbit/s, enough for the side information of every format.
SILENT_BITRATE = 0x50
# Tags such as ID3v1 or APE can follow the last frame.
MAX_TRAILING_BYTES = 1024


async def async_measure_duration(
    hass: HomeAssistant,
    url: str,
    on_audio: Callable[[], None] | None = None,
    on_loaded: Callable[[str], None] | None = None,
    on_data: Callable[[bytes], None] | None = None,
) -> float | None:
    """Load the response from this Home Assistant and return its seconds.

    The function is called once when the first speech has arrived. The response can
    still be generated then, and the player cannot have started before. The other
    function gets a digest of the complete sound, the last one every piece of it.

    None if it cannot be loaded or has another format than MP3 or WAV. The URL
    must be validated, it is the one the player loads too.
    """
    data = bytearray()
    try:
        async with (
            asyncio.timeout(LOAD_TIMEOUT) as limit,
            async_get_clientsession(hass).get(
                url, allow_redirects=False, timeout=NO_TIMEOUT
            ) as response,
        ):
            if response.status != 200:
                _LOGGER.debug("Length unknown: HTTP status %s", response.status)
                return None
            async for chunk in response.content.iter_chunked(65536):
                limit.reschedule(asyncio.get_running_loop().time() + LOAD_TIMEOUT)
                data += chunk
                if on_data is not None:
                    on_data(chunk)
                if on_audio is not None and len(data) >= MIN_AUDIO_BYTES:
                    on_audio()
                    on_audio = None
                if len(data) > MAX_BYTES:
                    _LOGGER.debug("Length unknown: response is too large")
                    return None
    except (aiohttp.ClientError, TimeoutError) as err:
        # The message can contain the URL with its token.
        _LOGGER.debug("Length unknown: %s", type(err).__name__)
        return None
    if on_loaded is not None:
        on_loaded(hashlib.sha256(data).hexdigest())
    if (duration := parse_duration(bytes(data))) is None:
        _LOGGER.debug("Length unknown: neither MP3 nor WAV")
    return duration


def parse_duration(data: bytes) -> float | None:
    """Return the seconds of complete MP3 or WAV data."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return _wav_duration(data)
    return _mp3_duration(data)


def _wav_duration(data: bytes) -> float | None:
    byte_rate = 0
    position = 12
    while position + 8 <= len(data):
        name = data[position : position + 4]
        size = int.from_bytes(data[position + 4 : position + 8], "little")
        position += 8
        if name == b"fmt ":
            byte_rate = int.from_bytes(data[position + 8 : position + 12], "little")
        elif name == b"data":
            # Streamed files have a placeholder as size, usually the largest one.
            size = min(size or len(data), len(data) - position)
            return size / byte_rate if byte_rate and size else None
        # Chunks are padded to an even size.
        position += size + size % 2
    return None


def _mp3_duration(data: bytes) -> float | None:
    """Add up the frames, because streamed files do not state their length."""
    position = skip_id3(data)
    duration = 0.0
    while (frame := _mp3_frame(data[position : position + 4])) is not None:
        length, seconds = frame
        position += length
        duration += seconds
    if not duration or len(data) - position > MAX_TRAILING_BYTES:
        return None
    return duration


def _mp3_frame(header: bytes) -> tuple[int, float] | None:
    """Return bytes and seconds of a Layer III frame, or None if it is not one."""
    if len(header) < 4 or header[0] != 0xFF or header[1] & 0xE6 != 0xE2:
        return None
    version = header[1] >> 3 & 3
    bitrate_index = header[2] >> 4
    rate_index = header[2] >> 2 & 3
    if version not in SAMPLE_RATES or bitrate_index in (0, 15) or rate_index == 3:
        return None
    sample_rate = SAMPLE_RATES[version][rate_index]
    bitrates, samples = (BITRATES_V1, 1152) if version == 3 else (BITRATES_V2, 576)
    length = samples // 8 * bitrates[bitrate_index] * 1000 // sample_rate
    return length + (header[2] >> 1 & 1), samples / sample_rate


def skip_id3(data: bytes | bytearray) -> int:
    """Return where the sound starts after a tag at the beginning."""
    if data[:3] != b"ID3" or len(data) < 10:
        return 0
    # Four bytes with seven bits each, without the header itself.
    size = 0
    for byte in data[6:10]:
        size = size << 7 | byte & 0x7F
    return 10 + size


def find_mp3_format(data: bytes | bytearray) -> bytes | None:
    """Return the format of the first MP3 frame, without what changes between frames.

    Empty while the beginning is not complete, None if this is not MP3.
    """
    position = skip_id3(data)
    header = bytes(data[position : position + 4])
    if len(header) < 4:
        return b""
    if _mp3_frame(header) is None:
        return None
    is_mono = header[3] >> 6 == 3
    return bytes((header[1] | 1, header[2] & 0x0C, 0xC4 if is_mono else 0x04))


def create_silent_frame(mp3_format: bytes = DEFAULT_FORMAT) -> tuple[bytes, float]:
    """Return one MP3 frame of silence in this format and its seconds.

    Without any bits for the sound after the header, a decoder plays silence.
    """
    version, rate, mode = mp3_format
    header = bytes((0xFF, version, SILENT_BITRATE | rate, mode))
    frame = _mp3_frame(header)
    assert frame is not None
    length, seconds = frame
    return header + bytes(length - len(header)), seconds
