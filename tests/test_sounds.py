"""Checks the built-in sounds and those of the user."""

from http import HTTPStatus
import io
from pathlib import Path
import wave

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.voiceport.const import DOMAIN
from custom_components.voiceport.sounds import (
    SILENCE,
    Sound,
    async_get_sound_url,
    create_silence,
)

from test_incoming import INTERNAL, PATH

BASE = "/api/voiceport/sounds/"


@pytest.fixture
def folder(hass: HomeAssistant, tmp_path: Path) -> Path:
    """Use an empty configuration folder."""
    hass.config.config_dir = str(tmp_path)
    result = tmp_path / "voiceport" / "sounds"
    result.mkdir(parents=True)
    return result


@pytest.mark.parametrize("name", ["confirm.wav", "error.wav"])
@pytest.mark.usefixtures("folder")
async def test_built_in(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator, name: str
) -> None:
    """Without own files there is a short sound, which starts and ends without a click."""
    assert await async_setup_component(hass, DOMAIN, {})
    response = await (await hass_client_no_auth()).get(BASE + name)
    assert response.status == HTTPStatus.OK
    assert response.content_type == "audio/wav"
    with wave.open(io.BytesIO(await response.read())) as file:
        assert 0.1 < file.getnframes() / file.getframerate() < 1
        samples = memoryview(file.readframes(file.getnframes())).cast("h")
    assert max(samples) > 8000
    assert abs(samples[0]) < 100
    assert abs(samples[-1]) < 500


async def test_own_sound(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator, folder: Path
) -> None:
    """Acceptance: an own file applies at once, MP3 before WAV."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client_no_auth()
    speech = INTERNAL + PATH
    url = await async_get_sound_url(hass, Sound.CONFIRM, speech)
    assert url == f"{INTERNAL}{BASE}confirm.wav"

    (folder / "confirm.wav").write_bytes(b"eigenes wav")
    assert await async_get_sound_url(hass, Sound.CONFIRM, speech) == url
    assert await (await client.get(f"{BASE}confirm.wav")).read() == b"eigenes wav"

    (folder / "confirm.mp3").write_bytes(b"eigenes mp3")
    url = await async_get_sound_url(hass, Sound.CONFIRM, speech)
    assert url == f"{INTERNAL}{BASE}confirm.mp3"
    response = await client.get(f"{BASE}confirm.mp3")
    assert await response.read() == b"eigenes mp3"
    assert response.content_type == "audio/mpeg"
    assert "error" in await async_get_sound_url(hass, Sound.ERROR, speech)


@pytest.mark.parametrize(
    "name",
    [
        "confirm.mp3",
        "confirm",
        "confirm.txt",
        "geheim.wav",
        "silence.mp3",
        "..%2Fsecrets.yaml",
        "%2E%2E%2Fconfirm.wav",
    ],
)
async def test_nothing_else_is_served(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    folder: Path,
    name: str,
) -> None:
    """The address needs no login, so only the known names work."""
    (folder / "geheim.wav").write_bytes(b"x")
    (folder / "confirm.txt").write_bytes(b"x")
    (folder.parent / "secrets.yaml").write_bytes(b"x")
    (folder.parent / "confirm.wav").write_bytes(b"x")
    assert await async_setup_component(hass, DOMAIN, {})
    response = await (await hass_client_no_auth()).get(BASE + name)
    # Home Assistant itself rejects paths that lead out of a folder.
    assert response.status in (HTTPStatus.NOT_FOUND, HTTPStatus.BAD_REQUEST)


@pytest.mark.usefixtures("folder")
async def test_silence(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    response = await (await hass_client_no_auth()).get(f"{BASE}silence.wav")
    data = await response.read()
    assert data == create_silence()
    with wave.open(io.BytesIO(data)) as file:
        assert file.getnframes() / file.getframerate() == SILENCE
        assert not any(file.readframes(file.getnframes()))
