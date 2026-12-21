"""Checks the entity "Output player" and further players that get quieter (N3, N4)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import MediaPlayerState as S
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry, setup_test_component_platform
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import ducking
from custom_components.voiceport.const import DOMAIN

from test_ducking import (
    LOW,
    OLD,
    _add,
    _respond,
    short_ducking as short_ducking,  # noqa: PLC0414
)
from test_init import MAC, _add_voice_pe, _setup
from test_options import _add_player
from test_restore import (
    PLAYER,
    FakePlayer,
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import SPEECH
from test_volume_command import (
    _quieter,
    chat_log as chat_log,  # noqa: PLC0414
)

OTHER = "media_player.bad"
BOTH = {"more_media_players": [OTHER], "speech_volume": 45}


@pytest.fixture
async def players(hass: HomeAssistant) -> tuple[FakePlayer, FakePlayer]:
    kitchen, bath = FakePlayer(), FakePlayer()
    bath._attr_name = "Bad"
    setup_test_component_platform(hass, "media_player", [kitchen, bath])
    assert await async_setup_component(
        hass, "media_player", {"media_player": {"platform": "test"}}
    )
    await hass.async_block_till_done()
    return kitchen, bath


def _select_id(hass: HomeAssistant) -> str | None:
    return er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, f"{MAC}-output_player"
    )


async def _switch(hass: HomeAssistant, player: str) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": _select_id(hass), "option": player},
        blocking=True,
    )


async def test_switch_between_questions(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Acceptance: the response comes from the selected player, without a reload."""
    kitchen, bath = players
    satellite = await _add(hass, **BOTH)
    data = satellite.entry.runtime_data
    device = await _respond(hass, satellite, aioclient_mock)
    assert hass.states.get(_select_id(hass)).state == PLAYER
    assert hass.states.get(_select_id(hass)).attributes["options"] == [PLAYER, OTHER]

    await _switch(hass, OTHER)
    assert satellite.entry.runtime_data is data
    await satellite.settle("listening")
    assert (kitchen.calls, bath.calls) == ([], [LOW])
    satellite.to("processing")
    device.send()
    await device.until("playing")
    assert ("play_media", SPEECH) in bath.calls
    bath.change(state=S.IDLE)
    await device.until("finished")
    assert kitchen.calls == []


async def test_switch_during_question(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Acceptance: the player is fixed until the end of the question."""
    kitchen, bath = players
    satellite = await _add(hass, **BOTH)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")
    await _switch(hass, OTHER)
    assert hass.states.get(_select_id(hass)).state == OTHER
    satellite.to("processing")
    device.send()
    await device.until("playing")
    assert kitchen.calls[:2] == [LOW, OLD]
    assert ("play_media", SPEECH) in kitchen.calls
    assert bath.calls == []
    kitchen.change(state=S.IDLE)
    await device.until("finished")
    count = len(kitchen.calls)

    await satellite.settle("idle")
    await satellite.settle("listening")
    assert bath.calls == [LOW]
    await satellite.settle("unavailable")
    assert bath.calls == [LOW, OLD]
    assert len(kitchen.calls) == count


async def test_announcement_uses_selection(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Without a question before it, a switch applies at once."""
    satellite = await _add(hass, **BOTH)
    device = await _respond(hass, satellite, aioclient_mock)
    await _switch(hass, OTHER)
    device.send()
    await device.until("playing")
    assert players[0].calls == []
    assert ("play_media", SPEECH) in players[1].calls
    players[1].change(state=S.IDLE)
    await device.settled()


async def _options(
    hass: HomeAssistant, entry: MockConfigEntry, **values: Any
) -> dict[str, Any]:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], values
    )
    await hass.async_block_till_done()
    return result


async def test_entity_and_options(hass: HomeAssistant) -> None:
    """The entity only exists with a choice, and follows the options."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    first, second, third = (
        _add_player(hass, name) for name in ("eins", "zwei", "drei")
    )
    await _options(hass, entry, media_player=first)
    assert _select_id(hass) is None

    await _options(hass, entry, media_player=first, more_media_players=[second, first])
    state = hass.states.get(_select_id(hass))
    assert (state.state, state.attributes["options"]) == (first, [first, second])
    await _switch(hass, second)
    with pytest.raises(ServiceValidationError):
        await _switch(hass, third)

    # Survives a reload and other changes in the options.
    await _options(
        hass, entry, media_player=first, more_media_players=[second], duck_music=False
    )
    assert hass.states.get(_select_id(hass)).state == second
    # Another player in the options applies at once.
    await _options(hass, entry, media_player=third, more_media_players=[second])
    assert entry.runtime_data.media_player_entity_id == third
    # A selected player that is no longer offered falls back.
    await _switch(hass, second)
    await _options(hass, entry, media_player=third, more_media_players=[])
    assert entry.runtime_data.media_player_entity_id == third
    assert _select_id(hass) is None


async def test_further_player_missing_or_renamed(hass: HomeAssistant) -> None:
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    first, second = _add_player(hass, "eins"), _add_player(hass, "zwei")
    result = await _options(
        hass, entry, media_player=first, more_media_players=["media_player.fehlt"]
    )
    assert result["errors"] == {"more_media_players": "media_player_not_found"}
    await _options(hass, entry, media_player=first, more_media_players=[second])
    await _switch(hass, second)

    registry = er.async_get(hass)
    registry.async_update_entity(second, new_entity_id="media_player.neu")
    await hass.async_block_till_done()
    assert entry.options["media_player"] == first
    assert entry.options["more_media_players"] == ["media_player.neu"]
    assert hass.states.get(_select_id(hass)).state == "media_player.neu"

    registry.async_remove("media_player.neu")
    await hass.async_block_till_done()
    issues = ir.async_get(hass)
    missing = f"media_player_missing_{entry.entry_id}"
    assert issues.async_get_issue(DOMAIN, missing) is None
    issue = issues.async_get_issue(DOMAIN, f"{missing}_media_player.neu")
    assert issue is not None
    assert issue.translation_placeholders["entity_id"] == "media_player.neu"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert issues.async_get_issue(DOMAIN, f"{missing}_media_player.neu") is None


@pytest.mark.parametrize("duck_music", [True, False])
@pytest.mark.parametrize("state", [S.PLAYING, S.ON])
async def test_further_player_gets_quieter(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    state: S,
    duck_music: bool,
) -> None:
    """Acceptance: the TV stays quieter until the response has ended (N4b).

    Also if it only reports "on". The output player returns at once.
    """
    kitchen, tv = players
    tv.change(state=state)
    satellite = await _add(hass, duck_music=duck_music, duck_media_players=[OTHER])
    await satellite.settle("listening")
    assert tv.calls == [LOW]
    assert kitchen.calls == ([LOW] if duck_music else [])
    await satellite.settle("processing")
    assert kitchen.calls == ([LOW, OLD] if duck_music else [])
    await satellite.settle("responding")
    assert tv.calls == [LOW]
    await satellite.settle("idle")
    assert tv.calls == [LOW, OLD]
    # The choice of the user stays.
    await satellite.settle("listening")
    tv.change(volume_level=0.5)
    await satellite.settle("idle")
    assert hass.states.get(OTHER).attributes["volume_level"] == 0.5
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.22


async def test_further_player_follow_up(
    hass: HomeAssistant, players: tuple[FakePlayer, FakePlayer]
) -> None:
    """A follow-up question keeps the TV low, without a jump to its volume."""
    _, tv = players
    satellite = await _add(hass, duck_media_players=[OTHER])
    for state in ("listening", "processing", "responding", "listening"):
        await satellite.settle(state)
    assert tv.calls == [LOW]
    await satellite.settle("unavailable")
    assert tv.calls == [LOW, OLD]


async def test_further_player_command(
    hass: HomeAssistant, players: tuple[FakePlayer, FakePlayer]
) -> None:
    """Acceptance: "TV 10 % quieter" applies to its old volume, and it stays there."""
    _, tv = players
    satellite = await _add(hass, duck_media_players=[OTHER])
    await satellite.settle("listening")
    await satellite.settle("processing")
    # What Home Assistant does with the lowered volume.
    tv.change(volume_level=0)
    _quieter(target=OTHER)
    await satellite.settle("responding")
    assert hass.states.get(OTHER).attributes["volume_level"] == 0.12
    await satellite.settle("idle")
    assert hass.states.get(OTHER).attributes["volume_level"] == 0.12


async def test_further_player_time_limit(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If the satellite never rests again, the TV still returns."""
    monkeypatch.setattr(ducking, "MAX_HOLD", 0.05)
    _, tv = players
    satellite = await _add(hass, duck_media_players=[OTHER])
    await satellite.settle("listening")
    await satellite.settle("responding")
    await asyncio.sleep(0.1)
    await satellite.settle()
    assert tv.calls == [LOW, OLD]


async def test_further_player_fails(
    hass: HomeAssistant,
    players: tuple[FakePlayer, FakePlayer],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A TV that does not react does not delay the response."""
    kitchen, tv = players
    tv.hang = "volume"
    satellite = await _add(hass, duck_media_players=[OTHER], speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    satellite.to("listening")
    satellite.to("processing")
    device.send()
    await device.until("playing")
    kitchen.change(state=S.IDLE)
    await device.until("finished")


async def test_same_speaker_lowered_once(
    hass: HomeAssistant, players: tuple[FakePlayer, FakePlayer]
) -> None:
    """The second entity of a speaker in Music Assistant is the same speaker."""
    registry = er.async_get(hass)
    for player, platform in ((PLAYER, "music_assistant"), (OTHER, "sonos")):
        hass.states.async_remove(player)
        registry.async_get_or_create(
            "media_player", platform, "1", suggested_object_id=player.partition(".")[2]
        )
    for player in players:
        player.async_write_ha_state()
    satellite = await _add(hass, duck_media_players=[PLAYER, OTHER])
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert [player.calls for player in players] == [[LOW, OLD], []]


async def test_further_quieter_player_renamed(hass: HomeAssistant) -> None:
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    first, tv = _add_player(hass, "eins"), _add_player(hass, "tv")
    await _options(hass, entry, media_player=first, duck_media_players=[tv])
    er.async_get(hass).async_update_entity(tv, new_entity_id="media_player.neu")
    await hass.async_block_till_done()
    assert entry.options["duck_media_players"] == ["media_player.neu"]
