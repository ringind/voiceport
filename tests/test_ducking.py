"""Checks that music is only quieter while listening (card 38)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import ducking, playback, player_types, volume

from test_duration import wav
from test_incoming import INTERNAL
from test_init import MAC, OTHER_MAC, _add_voice_pe
from test_restore import (
    FULL,
    PLAY_MUSIC,
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import SPEECH, Device, MusicAssistant

LOW = ("volume", 0.07)
OLD = ("volume", 0.22)


@pytest.fixture(autouse=True)
def short_ducking(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ACTION_TIMEOUT", "REPORT_TIMEOUT", "RELEASE_TIMEOUT"):
        monkeypatch.setattr(ducking, name, 0.2)
    monkeypatch.setattr(volume, "ACTION_TIMEOUT", 0.2)


class Satellite:
    """A configured Voice PE whose state is set by the test."""

    def __init__(self, hass: HomeAssistant, entry: MockConfigEntry, name: str) -> None:
        self.hass, self.entry, self.name = hass, entry, name

    def to(self, state: str) -> None:
        self.hass.states.async_set(self.name, state)

    async def settle(self, state: str | None = None) -> None:
        if state is not None:
            self.to(state)
        await self.hass.async_block_till_done(wait_background_tasks=True)


async def _add(hass: HomeAssistant, mac: str = MAC, **options: Any) -> Satellite:
    device_id, name = _add_voice_pe(hass, mac)
    hass.states.async_set(name, "idle")
    entry = MockConfigEntry(
        domain="voiceport",
        unique_id=mac,
        data={"device_id": device_id},
        options={"media_player": PLAYER, "duck_music": True, **options},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return Satellite(hass, entry, name)


@pytest.fixture
async def satellite(hass: HomeAssistant, player: FakePlayer) -> Satellite:
    return await _add(hass)


def _volume(hass: HomeAssistant) -> float:
    return hass.states.get(PLAYER).attributes["volume_level"]


@pytest.mark.parametrize("end", ["processing", "idle", "responding", "unavailable"])
async def test_lowered_only_while_listening(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite, end: str
) -> None:
    """Acceptance on, cancellation: every end of listening restores the volume."""
    await satellite.settle("listening")
    assert player.calls == [LOW]
    await satellite.settle(end)
    assert player.calls == [LOW, OLD]
    # Follow-up question: quieter again, same old volume.
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert player.calls == [LOW, OLD, LOW, OLD]


@pytest.mark.parametrize("options", [{"duck_music": False}, {"duck_music": None}])
async def test_off(
    hass: HomeAssistant, player: FakePlayer, options: dict[str, Any]
) -> None:
    """Acceptance off: also for entries without the option."""
    satellite = await _add(hass, **options)
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert player.calls == []


@pytest.mark.parametrize(
    "values",
    [
        {"state": S.IDLE},
        {"state": S.PAUSED},
        {"state": S.OFF},
        {"available": False},
        {"is_volume_muted": True},
        {"volume_level": None},
        {"volume_level": 0.0},
        {"volume_level": 0.01},
        {"supported_features": FULL & ~Feature.VOLUME_SET},
        {"assumed_state": True},
    ],
)
async def test_nothing_to_lower(
    player: FakePlayer, satellite: Satellite, values: dict[str, Any]
) -> None:
    """Acceptance no music: the player stays untouched."""
    player.change(**values)
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert player.calls == []


async def test_abort_while_lowering(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """If listening ends immediately, nothing stays quieter."""
    satellite.to("listening")
    await satellite.settle("idle")
    assert _volume(hass) == 0.22
    assert player.calls in ([], [LOW, OLD])


@pytest.mark.parametrize(
    ("reports", "expected"),
    [
        ([{"volume_level": 0.4}], 0.4),
        ([{"volume_level": 0.09}], 0.09),
        ([{"volume_level": 0.4}, {"volume_level": 0.07}], 0.22),
        # Pausing is not a choice of volume.
        ([{"state": S.PAUSED}], 0.22),
    ],
)
async def test_user_changes_volume(
    hass: HomeAssistant,
    player: FakePlayer,
    satellite: Satellite,
    reports: list[dict[str, Any]],
    expected: float,
) -> None:
    """Acceptance user change: the chosen volume stays."""
    await satellite.settle("listening")
    for values in reports:
        player.change(**values)
    await satellite.settle("processing")
    assert _volume(hass) == expected


async def test_user_mutes(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    await satellite.settle("listening")
    player.change(is_volume_muted=True)
    await satellite.settle("processing")
    assert player.calls == [LOW, OLD, ("mute", True)]
    assert hass.states.get(PLAYER).attributes["is_volume_muted"] is True


async def test_user_mutes_without_mute_action(
    player: FakePlayer, satellite: Satellite
) -> None:
    """The mute would be lost, so the volume stays."""
    player._attr_supported_features = FULL & ~Feature.VOLUME_MUTE
    player.async_write_ha_state()
    await satellite.settle("listening")
    player.change(is_volume_muted=True)
    await satellite.settle("processing")
    assert player.calls == [LOW]


async def test_rounding_to_zero_is_not_muted(
    hass: HomeAssistant,
    player: FakePlayer,
    satellite: Satellite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If a player with 15 steps reports 0 and muted, that was not the user."""

    async def _set(volume: float) -> None:
        await player._record("volume", volume)
        level = round(round(volume * 15) / 15, 4)
        player.change(volume_level=level, is_volume_muted=level == 0)

    monkeypatch.setattr(player, "async_set_volume_level", _set)
    player.change(volume_level=0.0667)
    await satellite.settle("listening")
    assert _volume(hass) == 0
    await satellite.settle("processing")
    assert player.calls == [("volume", 0.02), ("volume", 0.0667)]
    assert _volume(hass) == 0.0667


@pytest.mark.parametrize("number", [1, 2])
async def test_action_fails_once(
    hass: HomeAssistant,
    player: FakePlayer,
    satellite: Satellite,
    caplog: pytest.LogCaptureFixture,
    number: int,
) -> None:
    """Acceptance errors: lowering or restoring fails, the volume is correct."""
    player.fail["volume"] = number
    await satellite.settle("listening")
    await satellite.settle("processing")
    assert _volume(hass) == 0.22
    assert player.calls[-1] == OLD
    assert "geheim" not in caplog.text


async def test_action_fails_always(
    player: FakePlayer, satellite: Satellite, caplog: pytest.LogCaptureFixture
) -> None:
    """After two attempts it is over, the next listening works again."""
    await satellite.settle("listening")
    player.fail["volume"] = 0
    await satellite.settle("idle")
    assert player.calls == [LOW, OLD, OLD]
    assert "did not return to its volume" in caplog.text
    player.fail.clear()
    player.change(volume_level=0.22)
    player.calls.clear()
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert player.calls == [LOW, OLD]


async def test_player_returns_later(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """If the player fails while quiet, the old volume follows after its return."""
    await satellite.settle("listening")
    player.change(available=False)
    satellite.to("idle")
    await asyncio.sleep(0.01)
    assert player.calls == [LOW]
    player.change(available=True)
    await satellite.settle()
    assert player.calls == [LOW, OLD]


async def test_listening_never_ends(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ducking, "MAX_LISTENING", 0.05)
    satellite = await _add(hass)
    await satellite.settle("listening")
    await asyncio.sleep(0.1)
    await satellite.settle()
    assert player.calls == [LOW, OLD]


async def test_unload_and_option_change(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """Unloading or turning off while listening restores the volume."""
    await satellite.settle("listening")
    result = await hass.config_entries.options.async_init(satellite.entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"media_player": PLAYER, "duck_music": False}
    )
    await satellite.settle()
    assert player.calls == [LOW, OLD]
    await satellite.settle("idle")
    await satellite.settle("listening")
    assert player.calls == [LOW, OLD]


async def test_home_assistant_stops(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    await satellite.settle("listening")
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert player.calls == [LOW, OLD]


async def test_two_satellites(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """Only when nobody is listening anymore does the volume from before the first one return."""
    other = await _add(hass, OTHER_MAC)
    await satellite.settle("listening")
    await other.settle("listening")
    await satellite.settle("processing")
    assert player.calls == [LOW]
    await other.settle("processing")
    assert player.calls == [LOW, OLD]


async def _respond(
    hass: HomeAssistant, satellite: Satellite, aioclient_mock: AiohttpClientMocker
) -> Device:
    hass.config.internal_url = INTERNAL
    aioclient_mock.get(SPEECH, content=wav(None, 3200))
    return Device(hass, satellite.entry.data["device_id"])


async def test_old_volume_before_response(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """Acceptance: the response saves the old volume, not the quiet one."""
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")
    # The response arrives before the volume is back.
    satellite.to("processing")
    device.send()
    await device.until("playing")
    assert player.calls[:4] == [LOW, OLD, ("pause",), ("volume", 0.45)]
    player.change(state=S.IDLE)
    await device.until("finished")
    assert player.calls[-3:] == [OLD, PLAY_MUSIC, ("seek", 50)]
    assert _volume(hass) == 0.22


async def test_announcement_does_not_wait_for_report(
    hass: HomeAssistant,
    player: FakePlayer,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Card 40: if Sonos reports the old volume late, the announcement starts anyway."""
    monkeypatch.setitem(player_types.TYPES, None, player_types.TYPES["sonos"])
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)
    monkeypatch.setattr(ducking, "REPORT_TIMEOUT", 5)
    monkeypatch.setattr(ducking, "RELEASE_TIMEOUT", 5)
    player.change(supported_features=FULL | Feature.MEDIA_ANNOUNCE)
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")

    async def _late(volume: float) -> None:
        await player._record("volume", volume)

    monkeypatch.setattr(player, "async_set_volume_level", _late)
    satellite.to("processing")
    device.send()
    async with asyncio.timeout(1):
        await device.until("playing")
    assert player.calls[:3] == [LOW, OLD, ("play_media", SPEECH)]
    assert _volume(hass) == 0.07
    player.change(volume_level=0.22)
    await device.until("finished")
    await satellite.settle()
    assert _volume(hass) == 0.22


async def test_music_assistant_waits_for_report(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """Card 42: otherwise Music Assistant restores the lowered volume."""
    mass = MusicAssistant(hass, player)
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")
    assert _volume(hass) == 0.07

    async def _late(volume: float) -> None:
        await player._record("volume", volume)
        hass.loop.call_later(0.05, lambda: player.change(volume_level=volume))

    player.async_set_volume_level = _late  # type: ignore[method-assign]
    satellite.to("processing")
    device.send()
    await device.until("playing")
    assert mass.volumes == [0.22]
    assert player.calls == [LOW, OLD]
    mass.end.set()
    await device.until("finished")


async def test_response_while_other_listens(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """The response comes first, only then is the volume lowered again."""
    satellite = await _add(hass, speech_volume=45)
    other = await _add(hass, OTHER_MAC)
    device = await _respond(hass, satellite, aioclient_mock)
    await other.settle("listening")
    device.send()
    await device.until("playing")
    assert player.calls[:2] == [LOW, OLD]
    other.to("idle")
    count = len(player.calls)
    other.to("listening")
    await asyncio.sleep(0.02)
    assert len(player.calls) == count
    player.change(state=S.IDLE)
    await device.until("finished")
    await other.settle()
    assert player.calls[-2:] == [("seek", 50), LOW]
    await other.settle("idle")
    assert _volume(hass) == 0.22


async def test_satellite_renamed(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """After renaming the satellite, the new ID applies."""
    er.async_get(hass).async_update_entity(
        satellite.name, new_entity_id="assist_satellite.neu"
    )
    await hass.async_block_till_done()
    satellite.name = "assist_satellite.neu"
    await satellite.settle("listening")
    assert player.calls == [LOW]
    await satellite.settle("idle")
