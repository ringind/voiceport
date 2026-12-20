"""Checks the button "Test output" (N5)."""

import asyncio
import json
import logging
import re
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.voiceport import output_check, queue
from custom_components.voiceport.const import DOMAIN
from custom_components.voiceport.sounds import (
    DATA_TEST_SOUNDS,
    async_add_test_sound,
    create_sound,
)

from test_ducking import short_ducking as short_ducking  # noqa: PLC0414
from test_incoming import LOGGER, _own_logs
from test_init import MAC, _add_voice_pe, _setup
from test_restore import (
    FULL,
    PLAY_MUSIC,
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import (
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)

TEXTS = Path(__file__).parents[1] / "custom_components/voiceport/translations/en.json"


@pytest.fixture(autouse=True)
def short_grace(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the wait. The tests below count every load themselves."""
    monkeypatch.setattr(output_check, "LOAD_GRACE", 0.05)


def _press(hass: HomeAssistant) -> asyncio.Task[Any]:
    button = er.async_get(hass).async_get_entity_id(
        "button", DOMAIN, f"{MAC}-test_output"
    )
    return hass.async_create_task(
        hass.services.async_call(
            "button", "press", {"entity_id": button}, blocking=True
        )
    )


async def _until_test_plays(player: FakePlayer) -> str:
    async with asyncio.timeout(3):
        while not (
            urls := [c[1] for c in player.calls if "/test-" in str(c[-1])]
        ):
            await asyncio.sleep(0.001)
    return urls[0]


async def _error(task: asyncio.Task[Any]) -> str | None:
    with pytest.raises(HomeAssistantError) as error:
        async with asyncio.timeout(3):
            await task
    texts = json.loads(TEXTS.read_text(encoding="utf-8"))["exceptions"]
    assert error.value.translation_key in texts
    return error.value.translation_key


@pytest.mark.usefixtures("entry")
@pytest.mark.parametrize("loads", [0, 1])
async def test_player_loads(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    aioclient_mock: AiohttpClientMocker,
    loads: int,
) -> None:
    """Acceptance: success only if the player has loaded the sound, then all is as before."""
    aioclient_mock.get(re.compile("/test-"), content=create_sound("test"))
    task = _press(hass)
    url = await _until_test_plays(player)
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.45
    # Once by VoicePort to measure it, which the simulated request does not count.
    for _ in range(1 + loads):
        await hass.data[DATA_TEST_SOUNDS][url.rpartition("/")[2]].async_count()
    player.change(state=S.IDLE)
    if loads:
        await task
    else:
        assert await _error(task) == "test_not_loaded"
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]
    assert hass.data[DATA_TEST_SOUNDS] == {}
    # The Voice PE has nothing to do with it.
    assert await device.settled() == []


@pytest.mark.usefixtures("entry")
@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"available": False}, "skip_unavailable"),
        ({"state": S.PAUSED}, "skip_paused"),
        ({"supported_features": FULL | Feature.NEXT_TRACK}, "skip_queue"),
    ],
)
async def test_reason_as_message(
    hass: HomeAssistant, player: FakePlayer, changes: dict[str, Any], key: str
) -> None:
    """Acceptance: the reason is a clear message, and the player stays untouched."""
    player.change(**changes)
    assert await _error(_press(hass)) == key
    assert player.calls == []


@pytest.mark.usefixtures("entry")
async def test_failures(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    player.fail["play_media"] = 1
    assert await _error(_press(hass)) == "test_failed"
    assert "/test-" not in "".join(_own_logs(caplog))
    player.fail.clear()

    # The player accepts the sound but never starts.
    async def _ignore(*_args: Any, **_kwargs: Any) -> None:
        return None

    with monkeypatch.context() as patch:
        patch.setattr(player, "async_play_media", _ignore)
        assert await _error(_press(hass)) == "test_not_loaded"

    player.change(state=S.PLAYING)
    monkeypatch.setattr(queue, "MAX_WAIT", 0.02)
    device.send()
    await device.until("playing")
    assert await _error(_press(hass)) == "test_busy"
    player.change(state=S.IDLE)
    await device.until("finished")


@pytest.mark.usefixtures("entry")
async def test_stopped_is_no_error(hass: HomeAssistant, player: FakePlayer) -> None:
    task = _press(hass)
    await _until_test_plays(player)
    await hass.services.async_call(DOMAIN, "stop", blocking=True)
    await task
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]


async def test_not_set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Without an address or a player, the message says what to do."""
    hass.config.internal_url = None
    hass.config.external_url = None
    hass.config.api = None
    assert await _error(_press(hass)) == "test_no_url"
    hass.config_entries.async_update_entry(entry, options={})
    assert await _error(_press(hass)) == "test_no_player"


async def test_sound(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> None:
    """The sound is only available during its test, and loads are counted."""
    await _setup(hass, _add_voice_pe(hass)[0])
    client = await hass_client_no_auth()
    with async_add_test_sound(hass, "a" * 16) as sound:
        assert not await sound.async_wait_for_loads(1, 0.01)
        response = await client.get(sound.path)
        assert response.status == HTTPStatus.OK
        assert await response.read() == create_sound("test")
        assert await sound.async_wait_for_loads(1, 0.01)
        assert not await sound.async_wait_for_loads(2, 0.01)
    assert (await client.get(sound.path)).status == HTTPStatus.NOT_FOUND
