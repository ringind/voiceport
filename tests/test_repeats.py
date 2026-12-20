"""Checks that several Voice PEs speak the same announcement once."""

import asyncio

import pytest
from homeassistant.components.media_player import MediaPlayerState as S
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import repeats

from test_duration import wav
from test_incoming import INTERNAL
from test_init import OTHER_MAC, _add_voice_pe
from test_restore import (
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

# Every satellite gets its own address for the same text.
SECOND_URL = f"{INTERNAL}/api/tts_proxy/zweites.mp3"
TWO = "b" * 16


@pytest.fixture
async def other(hass: HomeAssistant, device: Device) -> Device:
    """Return a second Voice PE on the same player."""
    device_id, _ = _add_voice_pe(hass, OTHER_MAC)
    second = MockConfigEntry(
        domain="voiceport",
        unique_id=OTHER_MAC,
        data={"device_id": device_id},
        options={"media_player": PLAYER, "speech_volume": 45},
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    result = Device(hass, device_id)
    hass.services.async_register(
        "esphome", "voice_pe_02_voiceport_status", result._status
    )
    device.register()
    return result


def _starts(player: FakePlayer) -> int:
    return sum(
        call[0] == "play_media" and "tts_proxy" in call[1] for call in player.calls
    )


async def _both(player: FakePlayer, device: Device, other: Device) -> None:
    device.send()
    other.send(TWO, SECOND_URL)
    await device.until("playing")
    await asyncio.sleep(0.02)
    player.change(state=S.IDLE)
    await device.until("finished")


async def test_played_once(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Acceptance: heard once, both devices get a final report."""
    aioclient_mock.get(SECOND_URL, content=wav(None, 3200))
    await _both(player, device, other)
    await other.until("finished", TWO)
    assert _starts(player) == 1
    assert [status for _, status in other.statuses] == ["accepted", "finished"]


async def test_different_text(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(SECOND_URL, content=wav(None, 6400))
    await _both(player, device, other)
    await other.until("playing", TWO)
    assert _starts(player) == 2
    player.change(state=S.IDLE)
    await other.until("finished", TWO)


async def test_later_repeat_is_played(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same reminder some time later is meant to be heard."""
    monkeypatch.setattr(repeats, "REPEAT_WINDOW", 0.001)
    aioclient_mock.get(SECOND_URL, content=wav(None, 3200))
    device.send()
    await device.until("playing")
    other.send(TWO, SECOND_URL)
    player.change(state=S.IDLE)
    await other.until("playing", TWO)
    assert _starts(player) == 2
    player.change(state=S.IDLE)
    await other.until("finished", TWO)


async def test_same_device_repeats(
    player: FakePlayer, device: Device, aioclient_mock: AiohttpClientMocker
) -> None:
    """Two announcements to one Voice PE are two announcements."""
    aioclient_mock.get(SECOND_URL, content=wav(None, 3200))
    device.send()
    device.send(TWO, SECOND_URL)
    await device.until("playing")
    player.change(state=S.IDLE)
    await device.until("playing", TWO)
    assert _starts(player) == 2
    player.change(state=S.IDLE)
    await device.settled()


async def test_stop_stops_both(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Who stops an announcement does not want to hear it again from the next room."""
    aioclient_mock.get(SECOND_URL, content=wav(None, 3200))
    device.send()
    other.send(TWO, SECOND_URL)
    await device.until("playing")
    await asyncio.sleep(0.02)
    device.stop()
    await other.until("stopped", TWO)
    assert _starts(player) == 1


async def test_failed_is_tried_again(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """If the first one was not heard, the second one is."""
    aioclient_mock.get(SECOND_URL, content=wav(None, 3200))
    player.fail["play_media"] = 1
    device.send()
    other.send(TWO, SECOND_URL)
    await device.until("error")
    await other.until("playing", TWO)
    player.change(state=S.IDLE)
    await other.until("finished", TWO)


async def test_second_cannot_be_compared(
    player: FakePlayer,
    device: Device,
    other: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In doubt, it is played."""
    aioclient_mock.get(SECOND_URL, status=500)
    await _both(player, device, other)
    await other.until("playing", TWO)
    player.change(state=S.IDLE)
    await other.until("finished", TWO)
    assert _starts(player) == 2
