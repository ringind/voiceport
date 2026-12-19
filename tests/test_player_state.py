"""Prüft den erfassten Zustand des Zielplayers (Karte 15)."""

from datetime import datetime, timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.voiceport.player_state import (
    PlayerSnapshot,
    async_capture_player,
)

PLAYER = "media_player.wohnzimmer"
CONTENT_ID = "http://musik.local/lied.mp3?token=geheim"


def _set(hass: HomeAssistant, state: str, **attributes: Any) -> None:
    hass.states.async_set(PLAYER, state, attributes)


def _media(**changes: Any) -> dict[str, Any]:
    return {
        "volume_level": 0.22,
        "is_volume_muted": False,
        "source": "Spotify",
        "media_content_id": CONTENT_ID,
        "media_content_type": "music",
        "media_duration": 200,
        "media_position": 50,
        "media_position_updated_at": dt_util.utcnow(),
    } | changes


def _position(hass: HomeAssistant) -> float | None:
    snapshot = async_capture_player(hass, PLAYER)
    assert snapshot is not None
    return snapshot.media_position


@pytest.mark.parametrize(
    ("state", "position"),
    [("playing", 80.0), ("paused", 50.0), ("buffering", 50.0)],
)
async def test_captures_everything(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, state: str, position: float
) -> None:
    """Nur bei laufender Wiedergabe zählt die Zeit seit der Meldung mit."""
    _set(hass, state, **_media())
    freezer.tick(30)
    assert async_capture_player(hass, PLAYER) == PlayerSnapshot(
        entity_id=PLAYER,
        state=state,
        volume_level=0.22,
        is_volume_muted=False,
        source="Spotify",
        media_content_id=CONTENT_ID,
        media_content_type="music",
        media_duration=200.0,
        media_position=position,
        supported_features=MediaPlayerEntityFeature(0),
        platform=None,
        is_group=False,
        assumed_state=False,
    )


@pytest.mark.parametrize("state", ["idle", "off", "on", "playing", "paused", "unknown"])
async def test_missing_values(hass: HomeAssistant, state: str) -> None:
    """Was der Player nicht meldet, bleibt None und wird nicht erfunden."""
    _set(hass, state)
    assert async_capture_player(hass, PLAYER) == PlayerSnapshot(
        PLAYER,
        state,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        MediaPlayerEntityFeature(0),
        None,
        False,
        False,
    )


async def test_captures_capabilities(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Grundlage für die Strategie (Karte 16)."""
    entity_registry.async_get_or_create(
        "media_player", "sonos", "1", suggested_object_id="wohnzimmer"
    )
    _set(
        hass,
        "idle",
        supported_features=MediaPlayerEntityFeature.PLAY_MEDIA,
        entity_id=["media_player.a"],
        assumed_state=True,
    )
    snapshot = async_capture_player(hass, PLAYER)
    assert snapshot is not None
    assert snapshot.supported_features is MediaPlayerEntityFeature.PLAY_MEDIA
    assert snapshot.platform == "sonos"
    assert snapshot.is_group
    assert snapshot.assumed_state


async def test_idle_keeps_volume(hass: HomeAssistant) -> None:
    _set(hass, "idle", volume_level=0.22, is_volume_muted=True)
    snapshot = async_capture_player(hass, PLAYER)
    assert snapshot is not None
    assert (snapshot.volume_level, snapshot.is_volume_muted) == (0.22, True)
    assert snapshot.media_content_id is None


async def test_zero_is_a_value(hass: HomeAssistant) -> None:
    _set(hass, "paused", volume_level=0, media_position=0)
    snapshot = async_capture_player(hass, PLAYER)
    assert snapshot is not None
    assert (snapshot.volume_level, snapshot.media_position) == (0.0, 0.0)


async def test_missing_or_unavailable_player(hass: HomeAssistant) -> None:
    assert async_capture_player(hass, PLAYER) is None
    _set(hass, "unavailable")
    assert async_capture_player(hass, PLAYER) is None


async def test_position_stops_at_duration(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _set(hass, "playing", **_media())
    freezer.tick(500)
    assert _position(hass) == 200.0


@pytest.mark.parametrize("duration", [None, 0])
async def test_stream_without_duration(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, duration: int | None
) -> None:
    _set(hass, "playing", **_media(media_duration=duration))
    freezer.tick(500)
    assert _position(hass) == 550.0


async def test_player_clock_ahead(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    ahead = dt_util.utcnow() + timedelta(seconds=20)
    _set(hass, "playing", **_media(media_position_updated_at=ahead))
    assert _position(hass) == 50.0


@pytest.mark.parametrize(
    "updated_at", [None, "2026-12-19T10:00:00+00:00", datetime(2026, 12, 19, 10)]
)
async def test_playing_without_usable_time(
    hass: HomeAssistant, updated_at: Any
) -> None:
    """Ohne Zeitpunkt ist das Alter der Position unbekannt."""
    _set(hass, "playing", **_media(media_position_updated_at=updated_at))
    assert _position(hass) is None
    _set(hass, "paused", **_media(media_position_updated_at=updated_at))
    assert _position(hass) == 50.0


@pytest.mark.parametrize("value", ["50", True, -1, float("nan"), float("inf")])
async def test_invalid_numbers(hass: HomeAssistant, value: Any) -> None:
    _set(hass, "paused", volume_level=value, media_duration=value, media_position=value)
    snapshot = async_capture_player(hass, PLAYER)
    assert snapshot is not None
    assert snapshot.volume_level is None
    assert snapshot.media_duration is None
    assert snapshot.media_position is None


async def test_snapshot_does_not_change(hass: HomeAssistant) -> None:
    """Der Stand vor der Ansage bleibt, auch wenn sich der Player danach ändert."""
    _set(hass, "playing", **_media())
    before = async_capture_player(hass, PLAYER)
    _set(hass, "idle", volume_level=0.45)
    assert before is not None
    assert (before.state, before.volume_level) == ("playing", 0.22)


async def test_content_id_not_in_repr(hass: HomeAssistant) -> None:
    _set(hass, "playing", **_media())
    assert "geheim" not in repr(async_capture_player(hass, PLAYER))
