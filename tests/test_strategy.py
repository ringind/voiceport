"""Prüft, wann und wie eine Antwort den Player unterbrechen darf (Karte 16)."""

from typing import Any

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature as Feature
from homeassistant.core import HomeAssistant

from custom_components.voiceport.player_state import (
    PlayerSnapshot,
    async_capture_player,
)
from custom_components.voiceport.strategy import Strategy, choose_strategy

BASIC = Feature.PLAY_MEDIA | Feature.VOLUME_SET
SEEKABLE = BASIC | Feature.SEEK | Feature.PAUSE
NATIVE = {"platform": "sonos", "supported_features": BASIC | Feature.MEDIA_ANNOUNCE}
# Music Assistant kann immer eine Warteschlange haben (Karte 42).
MASS = {
    "platform": "music_assistant",
    "supported_features": SEEKABLE
    | Feature.MEDIA_ANNOUNCE
    | Feature.NEXT_TRACK
    | Feature.MEDIA_ENQUEUE,
}


def _snapshot(**changes: Any) -> PlayerSnapshot:
    """Ein Lied, das sich sicher fortsetzen lässt."""
    values: dict[str, Any] = {
        "entity_id": "media_player.wohnzimmer",
        "state": "playing",
        "volume_level": 0.22,
        "is_volume_muted": False,
        "source": None,
        "media_content_id": "http://musik.local/lied.mp3",
        "media_content_type": "music",
        "media_duration": 200.0,
        "media_position": 50.0,
        "supported_features": SEEKABLE,
        "platform": "cast",
        "is_group": False,
        "assumed_state": False,
    }
    return PlayerSnapshot(**values | changes)


@pytest.mark.parametrize("native", [NATIVE, MASS])
@pytest.mark.parametrize("state", ["playing", "paused", "idle", "on", "off"])
@pytest.mark.parametrize("speech_volume", [None, 1, 45])
def test_native_preferred(
    native: dict[str, Any], state: str, speech_volume: int | None
) -> None:
    """Auch bei Medien, die sich nicht wiederherstellen ließen."""
    snapshot = _snapshot(**native, state=state, media_content_id=None)
    assert choose_strategy(snapshot, speech_volume) is Strategy.ANNOUNCE


@pytest.mark.parametrize("native", [NATIVE, MASS])
@pytest.mark.parametrize("state", ["playing", "idle"])
def test_native_volume_zero(native: dict[str, Any], state: str) -> None:
    """Sonos übergeht Pegel 0, Music Assistant hebt ihn an. Beides wäre hörbar."""
    assert choose_strategy(_snapshot(**native, state=state), 0) is Strategy.SKIP


@pytest.mark.parametrize("platform", ["esphome", "group", None])
def test_announce_flag_is_not_enough(platform: str | None) -> None:
    """Ohne eigenen Adapter gibt es keine native Ansage."""
    snapshot = _snapshot(
        platform=platform,
        supported_features=BASIC | Feature.MEDIA_ANNOUNCE,
        media_content_id=None,
    )
    assert choose_strategy(snapshot, 45) is Strategy.SKIP


def test_native_needs_announce_flag() -> None:
    snapshot = _snapshot(platform="sonos", media_content_id=None)
    assert choose_strategy(snapshot, 45) is Strategy.SKIP


@pytest.mark.parametrize("state", ["unavailable", None])
async def test_unavailable_player(hass: HomeAssistant, state: str | None) -> None:
    """Abnahme: nicht verfügbare Player bleiben unverändert."""
    if state is not None:
        hass.states.async_set("media_player.wohnzimmer", state, NATIVE)
    snapshot = async_capture_player(hass, "media_player.wohnzimmer")
    assert choose_strategy(snapshot, 45) is Strategy.SKIP


@pytest.mark.parametrize("changes", [{}, NATIVE])
def test_unknown_state(changes: dict[str, Any]) -> None:
    assert choose_strategy(_snapshot(state="unknown", **changes), 45) is Strategy.SKIP


def test_unclear_state_on() -> None:
    """„on“ sagt nicht, ob etwas läuft."""
    assert choose_strategy(_snapshot(state="on"), 45) is Strategy.SKIP


@pytest.mark.parametrize("state", ["idle", "off"])
def test_nothing_playing(state: str) -> None:
    """Ausgeschaltete Player melden keinen Pegel."""
    snapshot = _snapshot(state=state, volume_level=None, media_content_id=None)
    assert choose_strategy(snapshot, 45) is Strategy.PLAY


@pytest.mark.parametrize("state", ["playing", "buffering"])
@pytest.mark.parametrize("speech_volume", [None, 0, 45])
def test_restorable(state: str, speech_volume: int | None) -> None:
    assert choose_strategy(_snapshot(state=state), speech_volume) is Strategy.RESTORE


@pytest.mark.parametrize(
    "changes",
    [
        {"media_content_type": "audio/mpeg"},
        {"media_content_id": "media-source://media_source/local/lied.mp3"},
        {"media_position": 0.0},
        # Radio
        {"media_duration": None, "supported_features": BASIC},
        {"media_duration": 0.0, "media_position": None, "supported_features": BASIC},
    ],
)
def test_other_restorable_media(changes: dict[str, Any]) -> None:
    assert choose_strategy(_snapshot(**changes), 45) is Strategy.RESTORE


@pytest.mark.parametrize(
    "changes",
    [
        {"media_content_id": None},
        {"media_content_id": ""},
        {"media_content_id": 42},
        {"media_content_id": "spotify:track:123"},
        {"media_content_id": "http://"},
        {"media_content_id": "http://[kaputt/lied.mp3"},
        {"media_content_id": "http://ha.local/media/lied.mp3?authSig=abc"},
        {"media_content_type": None},
        {"media_content_type": "playlist"},
        {"media_content_type": "video"},
        {"media_position": None},
        {"supported_features": SEEKABLE & ~Feature.SEEK},
        # Pausiertes ließe sich nur durch Starten wieder laden (Karte 20).
        {"state": "paused"},
        {"state": "paused", "media_duration": None},
        {"supported_features": SEEKABLE | Feature.NEXT_TRACK},
        {"supported_features": SEEKABLE | Feature.PREVIOUS_TRACK},
        {"supported_features": SEEKABLE | Feature.CLEAR_PLAYLIST},
        {"supported_features": SEEKABLE | Feature.SHUFFLE_SET},
        {"supported_features": SEEKABLE | Feature.MEDIA_ENQUEUE},
    ],
)
def test_unknown_session_untouched(changes: dict[str, Any]) -> None:
    """Abnahme: eine unbekannte aktive Sitzung bleibt unverändert."""
    assert choose_strategy(_snapshot(**changes), 45) is Strategy.SKIP


@pytest.mark.parametrize("state", ["playing", "idle"])
@pytest.mark.parametrize("changes", [{"is_group": True}, {"assumed_state": True}])
def test_unreliable_state(state: str, changes: dict[str, Any]) -> None:
    assert choose_strategy(_snapshot(state=state, **changes), None) is Strategy.SKIP


@pytest.mark.parametrize("state", ["playing", "idle"])
def test_player_without_play_media(state: str) -> None:
    snapshot = _snapshot(
        state=state, supported_features=SEEKABLE & ~Feature.PLAY_MEDIA
    )
    assert choose_strategy(snapshot, 45) is Strategy.SKIP


@pytest.mark.parametrize("state", ["playing", "idle"])
def test_volume_cannot_be_set(state: str) -> None:
    """Ohne eigene Sprachlautstärke ist das kein Hindernis."""
    snapshot = _snapshot(
        state=state, supported_features=SEEKABLE & ~Feature.VOLUME_SET
    )
    assert choose_strategy(snapshot, 45) is Strategy.SKIP
    assert choose_strategy(snapshot, None) is not Strategy.SKIP


def test_volume_cannot_be_restored() -> None:
    snapshot = _snapshot(volume_level=None)
    assert choose_strategy(snapshot, 45) is Strategy.SKIP
    assert choose_strategy(snapshot, None) is Strategy.RESTORE


@pytest.mark.parametrize("state", ["playing", "idle"])
@pytest.mark.parametrize(
    ("muted", "speech_volume", "can_mute", "skipped"),
    [
        (True, 45, False, True),
        (True, 0, False, True),
        (True, 45, True, False),
        (True, None, False, False),
        (False, 45, False, False),
        (None, 45, False, False),
    ],
)
def test_mute_must_be_restorable(
    state: str,
    muted: bool | None,
    speech_volume: int | None,
    can_mute: bool,
    skipped: bool,
) -> None:
    """Ein Pegelwechsel kann die Stummschaltung aufheben (Karte 19)."""
    snapshot = _snapshot(
        state=state,
        is_volume_muted=muted,
        supported_features=SEEKABLE | (Feature.VOLUME_MUTE if can_mute else 0),
    )
    assert (choose_strategy(snapshot, speech_volume) is Strategy.SKIP) is skipped
