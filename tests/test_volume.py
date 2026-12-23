"""Checks the only place that changes volumes, see ARCHITECTURE.md "Volume"."""

import re
from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant

from custom_components.voiceport import journal, volume
from custom_components.voiceport.player_types import TYPES, UNKNOWN, get_player_type
from custom_components.voiceport.user_change import VolumeChange, VolumeWatch
from custom_components.voiceport.volume import Returned, async_get_volume

from test_restore import (
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)

SOURCES = Path(volume.__file__).parent


def test_only_one_place_changes_the_volume() -> None:
    """Whoever sets a volume elsewhere would not know which one is the real one."""
    pattern = re.compile(
        r"SERVICE_VOLUME_|async_set_volume|async_mute_volume|[\"']volume_(set|mute|up|down)"
    )
    found = {
        path.name for path in SOURCES.glob("*.py") if pattern.search(path.read_text())
    }
    assert found == {"volume.py"}


def test_only_named_places_ask_for_the_integration() -> None:
    """Everybody else asks for a property of the player type."""
    pattern = re.compile(r"\b(SONOS|MUSIC_ASSISTANT|SQUEEZEBOX|ESPHOME)\b")
    found = {
        path.name for path in SOURCES.glob("*.py") if pattern.search(path.read_text())
    }
    assert found == {"player_types.py", "announce.py"}


def test_player_types() -> None:
    assert get_player_type("cast") is get_player_type(None) is UNKNOWN
    for player_type in TYPES.values():
        # Only an announcement that is waited for can restore the media afterwards.
        assert player_type.reports_end or not player_type.restores_on_cancel
        assert not (player_type.announces and player_type.announces_over_media)


async def _borrow(
    hass: HomeAssistant, level: float
) -> tuple[volume.SpeakerVolume, volume.PlayerSnapshot, VolumeChange, VolumeWatch]:
    speaker = async_get_volume(hass, PLAYER)
    before = speaker.async_capture(PLAYER)
    assert before is not None
    change = VolumeChange()
    watch = VolumeWatch(hass, before, change)
    await speaker.async_borrow(before, level, change)
    await hass.async_block_till_done()
    return speaker, before, change, watch


async def test_borrow_and_give_back(hass: HomeAssistant, player: FakePlayer) -> None:
    speaker, before, change, watch = await _borrow(hass, 0.45)
    volumes = journal.async_get_journal(hass)._volumes
    assert change == VolumeChange(volume_level=0.22, speech_level=0.45)
    assert volumes == {PLAYER: {"old": 0.22, "own": 0.45, "muted": False}}
    assert await speaker.async_give_back(before, change, watch) is Returned.SET
    speaker.async_settle(PLAYER, change)
    watch.stop()
    assert volumes == {}
    assert player.calls == [("volume", 0.45), ("volume", 0.22)]


async def test_choice_of_the_user_wins(hass: HomeAssistant, player: FakePlayer) -> None:
    speaker, before, change, watch = await _borrow(hass, 0.45)
    player.change(volume_level=0.7)
    await hass.async_block_till_done()
    assert await speaker.async_give_back(before, change, watch) is Returned.KEPT
    watch.stop()
    assert player.calls == [("volume", 0.45)]


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        # A late report of the lowered volume, also if the player rounds it.
        (0.07, 0.22),
        (0.1, 0.22),
        (None, 0.22),
        # Already back, or chosen by the user in the meantime.
        (0.22, 0.22),
        (0.5, 0.5),
    ],
)
async def test_real_volume(
    hass: HomeAssistant, player: FakePlayer, reported: float | None, expected: float
) -> None:
    """The lowered volume is never taken for the old one."""
    speaker = async_get_volume(hass, PLAYER)
    speaker.async_expect(0.22, 0.07)
    player.change(volume_level=reported)
    await hass.async_block_till_done()
    current = speaker.async_capture(PLAYER)
    assert current is not None
    assert current.volume_level == expected
    assert speaker.late_level == 0.07


async def test_late_report_expires(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Later on, the volume the player reports counts, whoever has set it."""
    monkeypatch.setattr(volume, "LATE_REPORT", -1)
    speaker = async_get_volume(hass, PLAYER)
    speaker.async_expect(0.22, 0.07)
    player.change(volume_level=0.07)
    await hass.async_block_till_done()
    current = speaker.async_capture(PLAYER)
    assert current is not None
    assert current.volume_level == 0.07
    assert speaker.late_level is None


async def test_new_volume_ends_waiting(hass: HomeAssistant, player: FakePlayer) -> None:
    speaker = async_get_volume(hass, PLAYER)
    speaker.async_expect(0.22, 0.07)
    assert await speaker.async_set(PLAYER, level=0.08)
    await hass.async_block_till_done()
    current = speaker.async_capture(PLAYER)
    assert current is not None
    assert current.volume_level == 0.08


@pytest.mark.parametrize(
    ("own", "expected"),
    [
        # So low that the player has rounded it to 0 and calls that muted.
        (0.04, [("volume", 0.22)]),
        # Too loud for that, so the user has muted it.
        (0.45, [("volume", 0.22), ("mute", True)]),
    ],
)
async def test_muted_at_zero(
    hass: HomeAssistant, player: FakePlayer, own: float, expected: list[object]
) -> None:
    speaker, before, change, watch = await _borrow(hass, own)
    # The volume 0 comes with the mute and must not count as chosen here.
    watch.is_volume_chosen = lambda: False  # type: ignore[method-assign]
    player.change(volume_level=0, is_volume_muted=True)
    await hass.async_block_till_done()
    player.calls.clear()
    assert await speaker.async_give_back(before, change, watch) is Returned.SET
    watch.stop()
    assert player.calls == expected


async def test_unavailable_player_stays_noted(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    speaker, before, change, watch = await _borrow(hass, 0.45)
    player.change(available=False)
    await hass.async_block_till_done()
    assert await speaker.async_give_back(before, change, watch) is Returned.FAILED
    watch.stop()
    assert PLAYER in journal.async_get_journal(hass)._volumes
