"""Sounds that replace a response, see docs/checks.md "Sounds".

The player loads them without logging in, like a response. So only files with the names
below are served, not the whole folder.
"""

import array
import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from functools import cache
from http import HTTPStatus
import io
import math
from pathlib import Path
import sys

import wave

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.util.hass_dict import HassKey
from yarl import URL

# Below the configuration folder of Home Assistant.
FOLDER = ("voiceport", "sounds")
URL_PATH = "/api/voiceport/sounds/"
# Formats that Sonos can play as an announcement, in order of preference.
CONTENT_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav"}

RATE = 24000
# Seconds and Hz of both notes.
NOTE = 0.14
NOTES = {
    "confirm": (659.3, 880.0),
    "error": (440.0, 329.6),
    "test": (523.3, 659.3, 784.0, 1046.5),
}
# Share of the full level.
LEVEL = 0.4
# Seconds of silence, see ducking.py. Longer than most questions.
SILENCE = 15
# Enough to replace an announcement on the Voice PE, see announce.py.
PAUSE = 0.2


class Sound(StrEnum):
    """Sounds the user can replace with an own file."""

    CONFIRM = "confirm"
    ERROR = "error"


SILENCE_NAME = "silence.wav"
PAUSE_NAME = "pause.wav"
SILENCES = {SILENCE_NAME: SILENCE, PAUSE_NAME: PAUSE}

DATA_TEST_SOUNDS: HassKey[dict[str, CountedSound]] = HassKey("voiceport_test_sounds")


class CountedSound:
    """The sound of one test. It counts how often it was loaded.

    Its own address keeps players from using a copy of an earlier test.
    """

    def __init__(self, request_id: str) -> None:
        """Start without loads."""
        self.name = f"test-{request_id}.wav"
        self.path = f"{URL_PATH}{self.name}"
        self._loads = 0
        self._loaded = asyncio.Condition()

    async def async_count(self) -> None:
        """Note that somebody loads the sound."""
        async with self._loaded:
            self._loads += 1
            self._loaded.notify_all()

    async def async_wait_for_loads(self, count: int, timeout: float) -> bool:
        """Return whether the sound was loaded this often in time."""
        try:
            async with asyncio.timeout(timeout), self._loaded:
                await self._loaded.wait_for(lambda: self._loads >= count)
        except TimeoutError:
            return False
        return True


@contextmanager
def async_add_test_sound(
    hass: HomeAssistant, request_id: str
) -> Iterator[CountedSound]:
    """Serve a test sound for the duration of the test."""
    sounds = hass.data.setdefault(DATA_TEST_SOUNDS, {})
    sound = CountedSound(request_id)
    sounds[sound.name] = sound
    try:
        yield sound
    finally:
        del sounds[sound.name]


async def async_get_sound_url(
    hass: HomeAssistant, sound: Sound, speech_url: str
) -> str:
    """Return the address of a sound on the same host as the response it replaces."""
    path = await hass.async_add_executor_job(_find_file, hass, sound)
    suffix = path.suffix if path is not None else ".wav"
    return str(URL(speech_url).with_path(f"{URL_PATH}{sound}{suffix}"))


def _find_file(hass: HomeAssistant, sound: str) -> Path | None:
    """Return the file of the user, if there is one."""
    for suffix in CONTENT_TYPES:
        path = Path(hass.config.path(*FOLDER, f"{sound}.{suffix}"))
        if path.is_file():
            return path
    return None


@cache
def create_sound(sound: str) -> bytes:
    """Return some short notes as WAV."""
    samples = array.array("h")
    count = round(RATE * NOTE)
    for note in NOTES[sound]:
        for index in range(count):
            # Fades in and out, otherwise it would click.
            fade = math.sin(math.pi * index / count)
            wave_value = math.sin(2 * math.pi * note * index / RATE)
            samples.append(round(32767 * LEVEL * fade * wave_value))
    if sys.byteorder == "big":
        samples.byteswap()
    return _wav(samples.tobytes())


def create_silence(seconds: float = SILENCE) -> bytes:
    """Return silence as WAV."""
    return _wav(bytes(2 * round(RATE * seconds)))


def _wav(samples: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(samples)
    return buffer.getvalue()


class SoundView(HomeAssistantView):
    """Serve the sounds to the player."""

    url = URL_PATH + "{name}"
    name = "api:voiceport:sounds"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        """Remember where the files are."""
        self._hass = hass

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        """Return a file of the user or the built-in sound."""
        # A changed file should be heard at once.
        headers = {"Cache-Control": "no-cache"}
        if (seconds := SILENCES.get(name)) is not None:
            data = await self._hass.async_add_executor_job(create_silence, seconds)
            return self._async_wav(data, headers)
        test_sound = self._hass.data.get(DATA_TEST_SOUNDS, {}).get(name)
        if test_sound is not None:
            await test_sound.async_count()
            data = await self._hass.async_add_executor_job(create_sound, "test")
            return self._async_wav(data, headers)
        sound, _, suffix = name.partition(".")
        if sound not in Sound or suffix not in CONTENT_TYPES:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        path = await self._hass.async_add_executor_job(_find_file, self._hass, sound)
        if path is not None and path.suffix == f".{suffix}":
            headers["Content-Type"] = CONTENT_TYPES[suffix]
            return web.FileResponse(path, headers=headers)
        if suffix != "wav":
            return web.Response(status=HTTPStatus.NOT_FOUND)
        data = await self._hass.async_add_executor_job(create_sound, sound)
        return self._async_wav(data, headers)

    @staticmethod
    def _async_wav(data: bytes, headers: dict[str, str]) -> web.Response:
        return web.Response(body=data, content_type="audio/wav", headers=headers)
