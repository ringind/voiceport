"""Checks Sonos lowering by itself, and the announcements of Squeezebox and ESPHome.

The players behave as in the code of Home Assistant 2026.12.2 and ESPHome 2026.12.1.
"""

import asyncio
import logging
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import playback
from custom_components.voiceport.strategy import SkipReason, Strategy, check_player

from fetching import fetch
from test_ducking import (
    LOW,
    OLD,
    _add,
    _respond,
    short_ducking as short_ducking,  # noqa: PLC0414
)
from test_incoming import LOGGER, TOKEN, _own_logs
from test_restore import (
    FULL,
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import (
    SPEECH,
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)
from test_strategy import _snapshot

SILENCE = "/api/voiceport/sounds/silence.wav"
ANNOUNCE = Feature.PLAY_MEDIA | Feature.VOLUME_SET | Feature.MEDIA_ANNOUNCE
QUEUE = Feature.NEXT_TRACK | Feature.PAUSE | Feature.STOP


class NativePlayer:
    """Give the simulated player a platform and record its announcements."""

    def __init__(self, hass: HomeAssistant, player: FakePlayer, platform: str) -> None:
        self.hass, self.player, self.platform = hass, player, platform
        self.announced: list[tuple[str, dict[str, Any]]] = []
        self.fail = False
        config = MockConfigEntry(domain=platform)
        config.add_to_hass(hass)
        self.device = dr.async_get(hass).async_get_or_create(
            config_entry_id=config.entry_id, identifiers={(platform, "1")}
        )
        hass.states.async_remove(PLAYER)
        er.async_get(hass).async_get_or_create(
            "media_player",
            platform,
            "1",
            suggested_object_id="kueche",
            device_id=self.device.id,
            config_entry=config,
        )
        self.config = config
        player.async_play_media = self._play  # type: ignore[method-assign]
        player.change(supported_features=FULL | Feature.MEDIA_ANNOUNCE | QUEUE)

    async def _play(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        assert kwargs["announce"] is True
        media_id = fetch(self.hass, media_id)
        self.announced.append((media_id, kwargs.get("extra", {})))
        if self.fail:
            raise HomeAssistantError(media_id)
        await self.announce(media_type)

    async def announce(self, media_type: str) -> None:
        """Return at once, like Sonos and ESPHome."""


class Sonos(NativePlayer):
    """Sonos with its button, which can be disabled."""

    def __init__(
        self, hass: HomeAssistant, player: FakePlayer, enabled: bool = True
    ) -> None:
        super().__init__(hass, player, "sonos")
        self.pressed = 0
        er.async_get(hass).async_get_or_create(
            "button",
            "sonos",
            "1-cancel_announcement",
            device_id=self.device.id,
            config_entry=self.config,
            translation_key="cancel_announcement",
            disabled_by=None if enabled else er.RegistryEntryDisabler.USER,
        )
        self.connect()

    def connect(self) -> None:
        """Receive the presses. The button of VoicePort replaces this at its setup."""
        self.hass.services.async_register("button", "press", self._press)

    async def _press(self, call: ServiceCall) -> None:
        self.pressed += 1


async def test_sonos_lowers_itself(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """Acceptance: the volume is never touched, the silence ends before the response."""
    sonos = Sonos(hass, player)
    satellite = await _add(hass, duck_with_announcement=True, speech_volume=45)
    sonos.connect()
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")
    assert sonos.announced == [(SILENCE, {})]
    assert sonos.pressed == 0
    await satellite.settle("processing")
    assert sonos.pressed == 1

    await satellite.settle("listening")
    device.send()
    await device.until("playing")
    assert sonos.pressed == 2
    assert sonos.announced[-1] == (SPEECH, {"volume": 45})
    await device.settled()
    assert player.calls == []


@pytest.mark.parametrize("case", ["disabled", "failing", "option off"])
async def test_sonos_falls_back(
    hass: HomeAssistant,
    player: FakePlayer,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """Without the button the silence could not be ended, so the volume is lowered."""
    sonos = Sonos(hass, player, enabled=case != "disabled")
    sonos.fail = case == "failing"
    satellite = await _add(hass, duck_with_announcement=case != "option off")
    await satellite.settle("listening")
    await satellite.settle("processing")
    assert player.calls == [LOW, OLD]
    assert len(sonos.announced) == (case == "failing")
    assert SILENCE not in "".join(_own_logs(caplog))


async def test_silence_only_for_sonos(hass: HomeAssistant, player: FakePlayer) -> None:
    other = NativePlayer(hass, player, "music_assistant")
    satellite = await _add(hass, duck_with_announcement=True)
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert other.announced == []
    assert player.calls == [LOW, OLD]


async def test_silence_without_music(hass: HomeAssistant, player: FakePlayer) -> None:
    sonos = Sonos(hass, player)
    player.change(state=S.PAUSED)
    satellite = await _add(hass, duck_with_announcement=True)
    await satellite.settle("listening")
    await satellite.settle("idle")
    assert sonos.announced == []
    assert sonos.pressed == 0


class Squeezebox(NativePlayer):
    """Squeezebox, whose action returns after it has restored the playlist."""

    def __init__(self, hass: HomeAssistant, player: FakePlayer) -> None:
        super().__init__(hass, player, "squeezebox")
        self.end = asyncio.Event()
        self.restored = False
        self.volumes: list[float] = []
        player.async_media_stop = self._stop  # type: ignore[method-assign]

    async def announce(self, media_type: str) -> None:
        assert media_type == "music"
        self.volumes.append(self.hass.states.get(PLAYER).attributes["volume_level"])
        await self.end.wait()
        await asyncio.sleep(0.02)
        self.restored = True

    async def _stop(self) -> None:
        await self.player._record("stop")
        self.end.set()


async def test_squeezebox(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """Music with a queue goes on, "finished" only follows after it."""
    box = Squeezebox(hass, player)
    device.send()
    await device.until("playing")
    assert box.announced == [(SPEECH, {"announce_volume": 0.45})]
    await asyncio.sleep(0.02)
    assert device.statuses[-1][1] == "playing"
    box.end.set()
    assert await device.settled() == ["accepted", "playing", "finished"]
    assert box.restored
    assert player.calls == []


async def test_squeezebox_stop(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """A stop ends only the response, the player returns to its playlist itself."""
    box = Squeezebox(hass, player)
    at_end: list[bool] = []

    async def _note(value: str) -> None:
        if value == "stopped":
            at_end.append(box.restored)

    device.on_status = _note
    device.send()
    await device.until("playing")
    device.stop()
    await device.until("stopped")
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert player.calls == [("stop",)]
    assert at_end == [True]


async def test_squeezebox_stop_fails(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The final report comes anyway, without the address in the log."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    box = Squeezebox(hass, player)
    player.fail["stop"] = 1
    device.send()
    await device.until("playing")
    device.stop()
    await device.until("stopped")
    box.end.set()
    await device.settled()
    assert any("did not return to its media" in m for m in _own_logs(caplog))
    assert all(TOKEN not in m for m in _own_logs(caplog))


async def test_squeezebox_restores_old_volume(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """It restores the volume that it finds, so this must not be the lowered one."""
    box = Squeezebox(hass, player)
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")

    async def _late(volume: float) -> None:
        await player._record("volume", volume)
        hass.loop.call_later(0.05, lambda: player.change(volume_level=volume))

    player.async_set_volume_level = _late  # type: ignore[method-assign]
    device.send()
    await device.until("playing")
    assert box.volumes == [0.22]
    box.end.set()
    await device.settled()


async def test_esphome_over_music(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Acceptance: music goes on, nobody changes its volume."""
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)
    esphome = NativePlayer(hass, player, "esphome")
    device.send()
    assert await device.settled() == ["accepted", "playing", "finished"]
    assert esphome.announced == [(SPEECH, {})]
    assert player.calls == []


async def test_esphome_stop(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It cannot cancel an announcement, and the music must not be stopped instead."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    NativePlayer(hass, player, "esphome")
    device.send()
    await device.until("playing")
    device.stop()
    await device.until("stopped")
    assert player.calls == []
    assert any("because esphome cannot cancel" in m for m in _own_logs(caplog))


async def test_esphome_waits_for_volume(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """It speaks at the volume of the music, so the old one must be back."""
    esphome = NativePlayer(hass, player, "esphome")
    volumes: list[float] = []

    async def _announce(media_type: str) -> None:
        volumes.append(hass.states.get(PLAYER).attributes["volume_level"])

    esphome.announce = _announce  # type: ignore[method-assign]
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")

    async def _late(volume: float) -> None:
        await player._record("volume", volume)
        hass.loop.call_later(0.05, lambda: player.change(volume_level=volume))

    player.async_set_volume_level = _late  # type: ignore[method-assign]
    device.send()
    await device.until("playing")
    assert volumes == [0.22]
    await device.settled()


@pytest.mark.parametrize(
    ("platform", "changes", "volume", "expected"),
    [
        ("squeezebox", {}, 45, Strategy.ANNOUNCE),
        ("squeezebox", {"state": "idle"}, 45, Strategy.ANNOUNCE),
        ("squeezebox", {}, 0, SkipReason.ANNOUNCE_AT_ZERO),
        ("esphome", {}, 45, Strategy.ANNOUNCE),
        ("esphome", {"state": "paused"}, None, Strategy.ANNOUNCE),
        ("esphome", {}, 0, SkipReason.ANNOUNCE_AT_ZERO),
        ("esphome", {"is_volume_muted": True}, 45, SkipReason.MUTED),
        # Without media, normal playback can use the speech volume.
        ("esphome", {"state": "idle"}, 45, Strategy.PLAY),
        # A single pipeline: the announcement would replace the media.
        ("esphome", {"supported_features": ANNOUNCE}, 45, Strategy.RESTORE),
        # Other integrations stay as they are.
        ("cast", {"supported_features": ANNOUNCE | QUEUE}, 45, SkipReason.QUEUE),
    ],
)
def test_strategy(
    platform: str, changes: dict[str, Any], volume: int | None, expected: Any
) -> None:
    features = {"supported_features": ANNOUNCE | Feature.PAUSE}
    snapshot = _snapshot(
        **{"platform": platform, "media_duration": None, **features, **changes}
    )
    assert check_player(snapshot, volume) is expected
