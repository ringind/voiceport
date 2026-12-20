"""Checks the duration of a response (card 22)."""

import logging

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import duration
from custom_components.voiceport.duration import async_measure_duration, parse_duration

from test_incoming import INTERNAL, LOGGER, PATH, TOKEN, _own_logs

URL = INTERNAL + PATH
# 128 kbit/s, 44.1 kHz: 417 bytes, with padding byte 418.
FRAME = b"\xff\xfb\x90\x00" + bytes(413)
PADDED = b"\xff\xfb\x92\x00" + bytes(414)
# Version 2, 64 kbit/s, 24 kHz: 192 bytes for 24 ms.
FRAME_V2 = b"\xff\xf3\x84\x00" + bytes(188)


def wav(size: int | None, data: int, extra: bytes = b"") -> bytes:
    """16 kHz, 16 bit, mono. Without a size, as when streaming."""
    fmt = b"\x01\x00\x01\x00" + (16000).to_bytes(4, "little")
    fmt += (32000).to_bytes(4, "little") + b"\x02\x00\x10\x00"
    stated = (0xFFFFFFFF if size is None else size).to_bytes(4, "little")
    head = b"RIFF\xff\xff\xff\xffWAVEfmt \x10\x00\x00\x00"
    return head + fmt + extra + b"data" + stated + bytes(data)


@pytest.mark.parametrize(
    ("data", "seconds"),
    [
        (FRAME * 100, 2.612),
        (PADDED * 100, 2.612),
        (FRAME_V2 * 100, 2.4),
        # ID3 in front with 200 bytes, ID3v1 at the end.
        (b"ID3\x04\x00\x00\x00\x00\x01\x48" + bytes(200) + FRAME * 100, 2.612),
        (FRAME * 100 + b"TAG" + bytes(125), 2.612),
        # Something unknown follows, the sum would be too small.
        (FRAME * 100 + bytes(5000), None),
        (wav(64000, 64000), 2.0),
        (wav(None, 64000), 2.0),
        (wav(0, 64000), 2.0),
        # Odd blocks are padded, appended data does not count.
        (wav(64000, 70000, b"LIST\x03\x00\x00\x00abc\x00"), 2.0),
        (wav(0, 0), None),
        (b"RIFF\x00\x00\x00\x00WAVEdata\x04\x00\x00\x00abcd", None),
        (b"RIFF\x00\x00\x00\x00WAVE", None),
        (b"fLaC" + bytes(5000), None),
        # Not layer III, reserved version, bitrate and sample rate.
        (b"\xff\xfd\x90\x00", None),
        (b"\xff\xeb\x90\x00", None),
        (b"\xff\xfb\x00\x00", None),
        (b"\xff\xfb\xf0\x00", None),
        (b"\xff\xfb\x9c\x00", None),
        (b"", None),
    ],
)
def test_parse(data: bytes, seconds: float | None) -> None:
    assert parse_duration(data) == (
        None if seconds is None else pytest.approx(seconds, abs=0.001)
    )


async def test_measure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, content=wav(None, 64000))
    assert await async_measure_duration(hass, URL) == 2.0


@pytest.mark.parametrize(("size", "calls"), [(64000, 1), (200, 0)])
async def test_first_audio(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, size: int, calls: int
) -> None:
    """The first audio is reported once, not the file header."""
    aioclient_mock.get(URL, content=wav(None, size))
    heard: list[None] = []
    await async_measure_duration(hass, URL, lambda: heard.append(None))
    assert len(heard) == calls


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({"status": 404}, "HTTP status 404"),
        ({"content": bytes(200)}, "too large"),
        ({"content": b"fLaC"}, "neither MP3 nor WAV"),
        ({"exc": aiohttp.ClientError(URL)}, "ClientError"),
        ({"exc": TimeoutError()}, "TimeoutError"),
    ],
)
async def test_unknown(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    answer: dict,
    reason: str,
) -> None:
    """Every error only gives an unknown duration, without revealing the URL."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    monkeypatch.setattr(duration, "MAX_BYTES", 100)
    aioclient_mock.get(URL, **answer)
    assert await async_measure_duration(hass, URL) is None
    (message,) = _own_logs(caplog)
    assert message.startswith("Length unknown: ")
    assert message.endswith(reason)
    assert TOKEN not in message
