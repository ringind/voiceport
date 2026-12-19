"""Prüft Pause, Pegelwechsel und Abspielen auf normalen Playern (Karte 19)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import setup_test_component_platform

from custom_components.voiceport import output, playback
from custom_components.voiceport.output import Changes, async_play_response
from custom_components.voiceport.playback import Outcome
from custom_components.voiceport.player_state import async_capture_player
from custom_components.voiceport.strategy import Strategy, choose_strategy

PLAYER = "media_player.kueche"
MUSIC = "http://radio.example/live"
SPEECH = "http://ha.local:8123/api/tts_proxy/abc.mp3"
BASE = Feature.PLAY_MEDIA | Feature.VOLUME_SET | Feature.VOLUME_MUTE
# Das leere "extra" ergänzt HA selbst.
PLAY = ("play", "music", SPEECH, {"extra": {}})


class FakePlayer(MediaPlayerEntity):
    """Player, der jeden Aufruf in seiner Reihenfolge festhält."""

    _attr_name = "Kueche"
    _attr_should_poll = False

    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []
        self.fail: str | None = None
        self.volume_after_start: float | None = None
        self.muted_after_start: bool | None = None
        self._attr_state = S.PLAYING
        self._attr_volume_level = 0.22
        self._attr_is_volume_muted = False
        self._attr_media_content_id = MUSIC
        self._attr_media_content_type = "music"
        self._attr_supported_features = BASE | Feature.PAUSE | Feature.STOP

    def _record(self, *call: Any) -> None:
        self.calls.append(call)
        if self.fail == call[0]:
            raise HomeAssistantError("abgelehnt")

    async def async_media_pause(self) -> None:
        self._record("pause")
        self._attr_state = S.PAUSED
        self.async_write_ha_state()

    async def async_media_stop(self) -> None:
        self._record("stop")
        self._attr_state = S.IDLE
        self.async_write_ha_state()

    async def async_set_volume_level(self, volume: float) -> None:
        self._record("volume", volume)
        self._attr_volume_level = volume
        self.async_write_ha_state()

    async def async_mute_volume(self, mute: bool) -> None:
        self._record("mute", mute)
        self._attr_is_volume_muted = mute
        self.async_write_ha_state()

    async def async_play_media(
        self, media_type: str, media_id: str, **kwargs: Any
    ) -> None:
        self._record("play", media_type, media_id, kwargs)
        self._attr_state = S.PLAYING
        self._attr_media_content_id = media_id
        if self.volume_after_start is not None:
            self._attr_volume_level = self.volume_after_start
            self._attr_is_volume_muted = self.muted_after_start
        self.async_write_ha_state()

    def finish(self) -> None:
        self._attr_state = S.IDLE
        self.async_write_ha_state()


@pytest.fixture(autouse=True)
def short_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ein Fehler soll schnell scheitern und nicht bis zur echten Grenze warten."""
    monkeypatch.setattr(playback, "START_TIMEOUT", 1)
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 1)
    monkeypatch.setattr(output, "VOLUME_TIMEOUT", 1)


@pytest.fixture
async def player(hass: HomeAssistant) -> FakePlayer:
    entity = FakePlayer()
    setup_test_component_platform(hass, "media_player", [entity])
    assert await async_setup_component(
        hass, "media_player", {"media_player": {"platform": "test"}}
    )
    await hass.async_block_till_done()
    return entity


async def respond(
    hass: HomeAssistant, player: FakePlayer, volume: int | None, strategy: Strategy
) -> Changes:
    """Spielt eine Antwort bis zum Ende, mit der Strategie aus dem echten Stand."""
    player.async_write_ha_state()
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    assert choose_strategy(before, volume) is strategy
    changes = Changes()
    started = asyncio.Event()
    task = hass.async_create_task(
        async_play_response(
            hass, before, strategy, SPEECH, volume, changes, started.set
        )
    )
    async with asyncio.timeout(2):
        await started.wait()
        # Nach dem Start kann noch der Pegel folgen.
        for _ in range(20):
            await asyncio.sleep(0)
        calls = list(player.calls)
        player.finish()
        assert await task is Outcome.FINISHED
    assert player.calls == calls, "Aufruf nach dem Ende der Antwort"
    return changes


async def test_order_with_music(hass: HomeAssistant, player: FakePlayer) -> None:
    """Abnahme: Pause, Pegel, Abspielen. Nicht stumm heißt kein Mute-Aufruf."""
    changes = await respond(hass, player, 45, Strategy.RESTORE)
    assert player.calls == [("pause",), ("volume", 0.45), PLAY]
    assert changes == Changes(
        interrupted=True, played=True, volume_level=0.22, speech_level=0.45
    )


async def test_order_when_muted(hass: HomeAssistant, player: FakePlayer) -> None:
    """Abnahme: war der Player stumm, wird er erst nach dem Pegel hörbar."""
    player._attr_is_volume_muted = True
    changes = await respond(hass, player, 45, Strategy.RESTORE)
    assert player.calls == [("pause",), ("volume", 0.45), ("mute", False), PLAY]
    assert changes == Changes(
        interrupted=True,
        played=True,
        volume_level=0.22,
        speech_level=0.45,
        unmuted=True,
    )


@pytest.mark.parametrize(
    ("volume", "calls"),
    [(None, []), (0, [("volume", 0.0)]), (22, [("mute", False)])],
)
async def test_muted_special_volumes(
    hass: HomeAssistant,
    player: FakePlayer,
    volume: int | None,
    calls: list[tuple[Any, ...]],
) -> None:
    """Ohne hörbare Sprachlautstärke bleibt der Player stumm."""
    player._attr_is_volume_muted = True
    changes = await respond(hass, player, volume, Strategy.RESTORE)
    assert player.calls == [("pause",), *calls, PLAY]
    assert changes.volume_level == (0.22 if volume == 0 else None)
    assert changes.unmuted is (volume == 22)


async def test_unknown_mute_is_not_changed(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    player._attr_is_volume_muted = None
    changes = await respond(hass, player, 45, Strategy.RESTORE)
    assert player.calls == [("pause",), ("volume", 0.45), PLAY]
    assert not changes.unmuted


@pytest.mark.parametrize(
    ("state", "features", "strategy", "calls"),
    [
        (S.BUFFERING, Feature.PAUSE, Strategy.RESTORE, [("pause",)]),
        (S.PLAYING, Feature.STOP, Strategy.RESTORE, [("stop",)]),
        (S.PLAYING, Feature(0), Strategy.RESTORE, []),
        (S.IDLE, Feature.PAUSE, Strategy.PLAY, []),
    ],
)
async def test_interrupts_only_running_media(
    hass: HomeAssistant,
    player: FakePlayer,
    state: S,
    features: Feature,
    strategy: Strategy,
    calls: list[tuple[Any, ...]],
) -> None:
    player._attr_state = state
    player._attr_supported_features = BASE | features
    changes = await respond(hass, player, 45, strategy)
    assert player.calls == [*calls, ("volume", 0.45), PLAY]
    assert changes.interrupted is bool(calls)


@pytest.mark.parametrize(
    ("muted", "features", "calls", "level"),
    [
        (False, BASE, [("volume", 0.45)], 0.8),
        (True, BASE, [("volume", 0.45), ("mute", False)], 0.8),
        # Stummschaltung ließe sich nicht wiederherstellen.
        (True, BASE & ~Feature.VOLUME_MUTE, [], None),
    ],
)
async def test_player_that_was_off(
    hass: HomeAssistant,
    player: FakePlayer,
    muted: bool,
    features: Feature,
    calls: list[tuple[Any, ...]],
    level: float | None,
) -> None:
    """Der alte Pegel ist erst nach dem Start bekannt und wird dann gesichert."""
    player._attr_state = S.OFF
    player._attr_volume_level = None
    player._attr_is_volume_muted = None
    player._attr_supported_features = features
    player.volume_after_start = 0.8
    player.muted_after_start = muted
    changes = await respond(hass, player, 45, Strategy.PLAY)
    assert player.calls == [PLAY, *calls]
    assert changes == Changes(
        played=True,
        volume_level=level,
        speech_level=None if level is None else 0.45,
        unmuted=len(calls) == 2,
    )


async def test_volume_is_reported_later(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    player._attr_state = S.IDLE
    player._attr_volume_level = None
    player.async_write_ha_state()
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    changes = Changes()
    started = asyncio.Event()
    task = hass.async_create_task(
        async_play_response(
            hass, before, Strategy.PLAY, SPEECH, 45, changes, started.set
        )
    )
    async with asyncio.timeout(2):
        await started.wait()
    player._attr_volume_level = 0.8
    player.async_write_ha_state()
    player._attr_volume_level = 0.7
    player.async_write_ha_state()
    for _ in range(20):
        await asyncio.sleep(0)
    player.finish()
    assert await task is Outcome.FINISHED
    assert player.calls == [PLAY, ("volume", 0.45)]
    assert changes.volume_level == 0.8


async def test_volume_reported_after_end_is_ignored(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nach dem Ende der Antwort darf der Pegel nicht mehr wechseln."""
    monkeypatch.setattr(output, "VOLUME_TIMEOUT", 0.05)
    player._attr_state = S.IDLE
    player._attr_volume_level = None
    player.async_write_ha_state()
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    changes = Changes()
    started = asyncio.Event()
    task = hass.async_create_task(
        async_play_response(
            hass, before, Strategy.PLAY, SPEECH, 45, changes, started.set
        )
    )
    async with asyncio.timeout(2):
        await started.wait()
        player._attr_volume_level = 0.8
        player.finish()
        assert await task is Outcome.FINISHED
    assert player.calls == [PLAY]
    assert changes == Changes(played=True)


async def test_volume_is_never_reported(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ohne bekannten alten Pegel bleibt er unverändert."""
    monkeypatch.setattr(output, "VOLUME_TIMEOUT", 0.01)
    player._attr_state = S.IDLE
    player._attr_volume_level = None
    changes = await respond(hass, player, 45, Strategy.PLAY)
    assert player.calls == [PLAY]
    assert changes == Changes(played=True)


@pytest.mark.parametrize(
    ("fail", "services", "expected"),
    [
        ("pause", ["pause"], Changes(interrupted=True)),
        (
            "volume",
            ["pause", "volume"],
            Changes(interrupted=True, volume_level=0.22, speech_level=0.45),
        ),
        (
            "mute",
            ["pause", "volume", "mute"],
            Changes(
                interrupted=True, volume_level=0.22, speech_level=0.45, unmuted=True
            ),
        ),
        (
            "play",
            ["pause", "volume", "mute", "play"],
            Changes(
                interrupted=True,
                played=True,
                volume_level=0.22,
                speech_level=0.45,
                unmuted=True,
            ),
        ),
    ],
)
async def test_error_stops_and_keeps_changes(
    hass: HomeAssistant,
    player: FakePlayer,
    fail: str,
    services: list[str],
    expected: Changes,
) -> None:
    """Nach einem Fehler folgt kein Schritt mehr, Karte 20 kennt den alten Stand."""
    player._attr_is_volume_muted = True
    player.async_write_ha_state()
    player.fail = fail
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    changes = Changes()
    with pytest.raises(HomeAssistantError):
        await async_play_response(
            hass, before, Strategy.RESTORE, SPEECH, 45, changes, lambda: None
        )
    assert [call[0] for call in player.calls] == services
    assert changes == expected


@pytest.mark.parametrize("strategy", [Strategy.SKIP, Strategy.ANNOUNCE])
async def test_other_strategies_are_rejected(
    hass: HomeAssistant, player: FakePlayer, strategy: Strategy
) -> None:
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    changes = Changes()
    with pytest.raises(ValueError):
        await async_play_response(
            hass, before, strategy, SPEECH, 45, changes, lambda: None
        )
    assert player.calls == []
    assert changes == Changes()
