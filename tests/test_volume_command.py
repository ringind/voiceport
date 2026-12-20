"""Checks that volume commands also apply if the music was lowered for the question."""

import asyncio
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.voiceport import ducking
from custom_components.voiceport.volume_command import (
    VolumeCommand,
    async_is_same_speaker,
    parse_command,
)

from test_ducking import (
    LOW,
    OLD,
    Satellite,
    _add,
    _volume,
    satellite as satellite,  # noqa: PLC0414
    short_ducking as short_ducking,  # noqa: PLC0414
)
from test_init import OTHER_MAC
from test_restore import (
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
)

# Who listens to the chat log.
SUBSCRIBERS: list[Any] = []


@pytest.fixture(autouse=True)
def chat_log(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace the chat log, whose requirements are not installed for the tests."""
    SUBSCRIBERS.clear()

    def _subscribe(_hass: HomeAssistant, on_change: Any) -> Any:
        SUBSCRIBERS.append(on_change)
        return lambda: SUBSCRIBERS.remove(on_change)

    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.conversation.chat_log",
        SimpleNamespace(async_subscribe_chat_logs=_subscribe),
    )


def _send(content: dict[str, Any]) -> None:
    for on_change in list(SUBSCRIBERS):
        on_change("1", "content_added", {"content": content})


def _command(
    name: str, args: dict[str, Any], call_id: str = "c1", target: str = PLAYER
) -> None:
    """Report a command as Home Assistant does after carrying it out."""
    call = SimpleNamespace(id=call_id, tool_name=name, tool_args=args)
    _send({"role": "assistant", "content": None, "tool_calls": [call]})
    result = {"data": {"success": [{"id": target, "type": "entity"}], "failed": []}}
    _send({"role": "tool_result", "tool_call_id": call_id, "result": {"data": result}})


def _quieter(call_id: str = "c1", target: str = PLAYER) -> None:
    _command("HassSetVolumeRelative", {"volume_step": -10}, call_id, target)


@pytest.mark.parametrize(
    ("name", "args", "expected"),
    [
        ("HassSetVolume", {"volume_level": 40}, {"level": 0.4}),
        ("HassSetVolume", {"volume_level": "140"}, {"level": 1.0}),
        ("media_player__HassSetVolume", {"volume_level": 5}, {"level": 0.05}),
        ("HassSetVolumeRelative", {"volume_step": -10}, {"change": -0.1}),
        ("HassSetVolumeRelative", {"volume_step": "up"}, {"step_up": True}),
        ("HassSetVolumeRelative", {"volume_step": "down"}, {"step_up": False}),
        ("HassSetVolumeRelative", {"volume_step": "etwas"}, None),
        ("HassSetVolume", {}, None),
        ("HassTurnOn", {"name": "x"}, None),
    ],
)
def test_parse(name: str, args: dict[str, Any], expected: dict | None) -> None:
    command = parse_command("c1", name, args)
    assert command == (None if expected is None else VolumeCommand("c1", **expected))


async def test_relative_before_report(
    hass: HomeAssistant,
    player: FakePlayer,
    satellite: Satellite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Acceptance: "10 % quieter" from 22 % gives 12 %, not 0 % or 22 %.

    The player reports the old volume late, so Home Assistant calculates from 7 %.
    """
    await satellite.settle("listening")
    assert _volume(hass) == LOW[1]
    late = asyncio.Event()

    async def _set(volume: float) -> None:
        await player._record("volume", volume)
        if not late.is_set():
            await late.wait()
        player.change(volume_level=volume)

    monkeypatch.setattr(player, "async_set_volume_level", _set)
    satellite.to("processing")
    await asyncio.sleep(0.01)
    # What Home Assistant does with the lowered volume.
    player.change(volume_level=0)
    _quieter()
    late.set()
    await satellite.settle()
    assert _volume(hass) == 0.12


async def test_just_after_return(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """The volume is back, but the command was calculated before."""
    await satellite.settle("listening")
    await satellite.settle("processing")
    assert player.calls == [LOW, OLD]
    _command("HassSetVolume", {"volume_level": 40})
    await satellite.settle()
    assert _volume(hass) == 0.4


async def test_step(
    hass: HomeAssistant,
    player: FakePlayer,
    satellite: Satellite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the player knows its step, so it starts from the old volume."""

    async def _down() -> None:
        await player._record("down")
        player.change(volume_level=round(player.volume_level - 0.05, 2))

    monkeypatch.setattr(player, "async_volume_down", _down)
    await satellite.settle("listening")
    await satellite.settle("processing")
    player.change(volume_level=0.02)
    _command("HassSetVolumeRelative", {"volume_step": "down"})
    await satellite.settle()
    assert player.calls == [LOW, OLD, OLD, ("down",)]
    assert _volume(hass) == 0.17


async def test_without_lowering(
    player: FakePlayer, satellite: Satellite, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without lowered music, the command of Home Assistant is right."""
    _quieter()
    await satellite.settle()
    assert player.calls == []
    monkeypatch.setattr(ducking, "COMMAND_WINDOW", -1)
    await satellite.settle("listening")
    await satellite.settle("processing")
    _quieter("c2")
    await satellite.settle()
    assert player.calls == [LOW, OLD]


async def test_other_player(player: FakePlayer, satellite: Satellite) -> None:
    await satellite.settle("listening")
    await satellite.settle("processing")
    _quieter(target="media_player.bad")
    await satellite.settle()
    assert player.calls == [LOW, OLD]


@pytest.mark.parametrize(
    ("domain", "platform", "unique_id", "same"),
    [
        ("media_player", "sonos", "RINCON_1", True),
        ("media_player", "sonos", "RINCON_2", False),
        ("sensor", "sonos", "RINCON_1", False),
    ],
)
async def test_second_entity_of_speaker(
    hass: HomeAssistant, domain: str, platform: str, unique_id: str, same: bool
) -> None:
    """A command for the Sonos entity also counts for the one of Music Assistant."""
    registry = er.async_get(hass)
    chosen = registry.async_get_or_create("media_player", "music_assistant", "RINCON_1")
    other = registry.async_get_or_create(domain, platform, unique_id)
    assert async_is_same_speaker(hass, other.entity_id, chosen.entity_id) is same
    assert async_is_same_speaker(hass, chosen.entity_id, other.entity_id) is same


async def test_same_id_without_music_assistant(hass: HomeAssistant) -> None:
    """Other integrations can use the same ID for different devices."""
    registry = er.async_get(hass)
    one = registry.async_get_or_create("media_player", "dlna_dmr", "1")
    two = registry.async_get_or_create("media_player", "sonos", "1")
    assert not async_is_same_speaker(hass, one.entity_id, two.entity_id)


async def test_two_entries_apply_once(
    hass: HomeAssistant, player: FakePlayer, satellite: Satellite
) -> None:
    """Both entries with this player hear of the same command."""
    await _add(hass, OTHER_MAC)
    assert len(SUBSCRIBERS) == 2
    await satellite.settle("listening")
    await satellite.settle("processing")
    _quieter()
    await satellite.settle()
    assert player.calls == [LOW, OLD, ("volume", 0.12)]


async def test_other_chat_log(player: FakePlayer, satellite: Satellite) -> None:
    """An unexpected form must not disturb the assistant."""
    await satellite.settle("listening")
    await satellite.settle("processing")
    for content in ({}, {"role": "tool_result"}, {"tool_calls": [1]}, None):
        _send(content)  # type: ignore[arg-type]
    call = SimpleNamespace(
        id="c1", tool_name="HassSetVolume", tool_args={"volume_level": 40}
    )
    _send({"role": "assistant", "tool_calls": [call]})
    _send({"role": "tool_result", "tool_call_id": "c1", "result": {"error": "x"}})
    await satellite.settle()
    assert player.calls == [LOW, OLD]


async def test_unload(hass: HomeAssistant, satellite: Satellite) -> None:
    assert len(SUBSCRIBERS) == 1
    assert await hass.config_entries.async_unload(satellite.entry.entry_id)
    assert SUBSCRIBERS == []
