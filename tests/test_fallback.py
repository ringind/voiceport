"""Checks that the Voice PE speaks itself if the player fails (N2).

Its player behaves as in the code of ESPHome 2026.12.1: the stop action of Home Assistant
does not end an announcement, a new announcement replaces the old one.
"""

import asyncio
import logging
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry, setup_test_component_platform
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import playback
from custom_components.voiceport.const import DOMAIN

from test_duration import wav
from test_incoming import INTERNAL, LOGGER, TOKEN, _own_logs
from test_init import MAC, OTHER_MAC, _add_voice_pe
from test_restore import (
    FULL,
    PLAYER,
    FakePlayer,
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import SPEECH, Device

ID_B = "b" * 16
PAUSE = "/api/voiceport/sounds/pause.wav"


class OwnPlayer(FakePlayer):
    """The player of the Voice PE, which records its announcements."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self._attr_name = name
        self._attr_state = S.IDLE
        self._attr_supported_features = FULL | Feature.MEDIA_ANNOUNCE
        self.announced: list[tuple[str, dict[str, Any]]] = []

    async def async_play_media(
        self, media_type: str, media_id: str, **kwargs: Any
    ) -> None:
        assert kwargs["announce"] is True
        self.announced.append((media_id, kwargs.get("extra", {})))


class Setup:
    """A Voice PE with its own player and VoicePort."""

    def __init__(self, hass: HomeAssistant, mac: str, own: OwnPlayer) -> None:
        self.own = own
        self.device_id, _ = _add_voice_pe(hass, mac)
        esphome = next(
            e
            for e in hass.config_entries.async_entries("esphome")
            if e.unique_id == mac
        )
        name = str(own.name).lower()
        hass.states.async_remove(f"media_player.{name}")
        er.async_get(hass).async_get_or_create(
            "media_player",
            "esphome",
            f"{mac}-media_player",
            suggested_object_id=name,
            device_id=self.device_id,
            config_entry=esphome,
        )
        own.async_write_ha_state()
        self.entry = MockConfigEntry(
            domain=DOMAIN,
            unique_id=mac,
            data={"device_id": self.device_id},
            options={
                "media_player": PLAYER,
                "speech_volume": 45,
            },
        )
        self.entry.add_to_hass(hass)
        self.device = Device(hass, self.device_id)

    async def load(self, hass: HomeAssistant, **options: Any) -> None:
        hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, **options}
        )
        # The setup of the integration also loads the entries of other Voice PEs.
        if self.entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(self.entry.entry_id)
        await hass.async_block_till_done()


@pytest.fixture
async def players(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[FakePlayer, OwnPlayer, OwnPlayer]:
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)
    hass.config.internal_url = INTERNAL
    aioclient_mock.get(SPEECH, content=wav(None, 3200))
    result = FakePlayer(), OwnPlayer("Eigener"), OwnPlayer("Anderer")
    setup_test_component_platform(hass, "media_player", list(result))
    assert await async_setup_component(
        hass, "media_player", {"media_player": {"platform": "test"}}
    )
    await hass.async_block_till_done()
    return result


@pytest.fixture
def voice_pe(hass: HomeAssistant, players: tuple[Any, ...]) -> Setup:
    return Setup(hass, MAC, players[1])


@pytest.mark.parametrize(
    "changes",
    [
        {"available": False},
        {"state": S.PAUSED},
        {"supported_features": FULL | Feature.NEXT_TRACK},
    ],
)
async def test_voice_pe_speaks(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    changes: dict[str, Any],
) -> None:
    """Acceptance: the response is heard once, then the dialog goes on as usual.

    Also for entries from before the option, it is on by default.
    """
    await voice_pe.load(hass)
    players[0].change(**changes)
    voice_pe.device.send()
    assert await voice_pe.device.settled() == ["accepted", "playing", "finished"]
    # Already in its format, so without a second conversion.
    assert voice_pe.own.announced == [(SPEECH, {"bypass_proxy": True})]
    assert voice_pe.own.calls == players[0].calls == []


@pytest.mark.parametrize(
    ("options", "own"),
    [
        ({"voice_pe_fallback": False}, {}),
        # Who sets 0 wants silence.
        ({"speech_volume": 0}, {}),
        ({}, {"is_volume_muted": True}),
        ({}, {"available": False}),
    ],
)
async def test_stays_silent(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    options: dict[str, Any],
    own: dict[str, Any],
) -> None:
    """Acceptance: if it is turned off, only the red LED shows the failure."""
    await voice_pe.load(hass, **options)
    players[0].change(available=False)
    voice_pe.own.change(**own)
    voice_pe.device.send()
    assert await voice_pe.device.settled() == ["accepted", "error"]
    assert voice_pe.own.announced == []


async def test_never_twice(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
) -> None:
    """Acceptance: once the player has the response, the Voice PE stays silent."""
    await voice_pe.load(hass)
    players[0].fail["play_media"] = 1
    voice_pe.device.send()
    assert await voice_pe.device.settled() == ["accepted", "error"]
    players[0].change(state=S.IDLE)
    voice_pe.device.send(ID_B)
    await voice_pe.device.until("playing", ID_B)
    players[0].change(available=False)
    await voice_pe.device.until("error", ID_B)
    assert voice_pe.own.announced == []


async def test_stop(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Acceptance: a stop silences the Voice PE."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 5)
    await voice_pe.load(hass)
    players[0].change(available=False)
    voice_pe.device.send()
    await voice_pe.device.until("playing")
    voice_pe.device.stop()
    await voice_pe.device.until("stopped")
    assert await voice_pe.device.settled() == ["accepted", "playing", "stopped"]
    assert voice_pe.own.announced[1:] == [(PAUSE, {})]
    assert all(TOKEN not in m for m in _own_logs(caplog))


async def test_sound_is_converted(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    monkeypatch: pytest.MonkeyPatch,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The sound instead of a response is a WAV file, which Home Assistant converts."""
    from custom_components.voiceport import responses
    from custom_components.voiceport.rules import Reply
    from custom_components.voiceport.sounds import Sound

    monkeypatch.setattr(
        responses, "async_choose_reply", lambda *_: (Reply.SOUND, Sound.CONFIRM)
    )
    url = f"{INTERNAL}/api/voiceport/sounds/confirm.wav"
    aioclient_mock.get(url, content=wav(None, 3200))
    await voice_pe.load(hass)
    players[0].change(available=False)
    voice_pe.device.send()
    await voice_pe.device.until("finished")
    assert voice_pe.own.announced == [(url, {})]


async def test_every_voice_pe_speaks(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
) -> None:
    """An announcement to two Voice PEs is heard on both, they are in different rooms."""
    other = Setup(hass, OTHER_MAC, players[2])
    voice_pe.device.register()
    hass.services.async_register(
        "esphome", "voice_pe_02_voiceport_status", other.device._status
    )
    await voice_pe.load(hass)
    await other.load(hass)
    players[0].change(available=False)
    voice_pe.device.send()
    other.device.send(ID_B)
    await voice_pe.device.until("finished")
    await other.device.until("finished", ID_B)
    assert len(voice_pe.own.announced) == len(other.own.announced) == 1


async def test_own_player_in_use(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
) -> None:
    """If it speaks for another Voice PE, the response is skipped without waiting."""
    from custom_components.voiceport.queue import async_get_queue

    await voice_pe.load(hass)
    players[0].change(available=False)
    async with async_get_queue(hass).async_get_lock(voice_pe.own.entity_id):
        voice_pe.device.send()
        async with asyncio.timeout(1):
            await voice_pe.device.until("error")
    assert voice_pe.own.announced == []
