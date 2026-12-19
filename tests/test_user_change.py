"""Prüft, dass die Rückkehr eine Wahl des Benutzers nicht überschreibt (Karte 21)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.voiceport import playback
from custom_components.voiceport.playback import Outcome

from test_restore import (
    FULL,
    PLAY_MUSIC,
    PLAY_SPEECH,
    PLAYER,
    FakePlayer,
    Run,
    player,
    short_limits,
)

__all__ = ["player", "short_limits"]
RETURN = [PLAY_MUSIC, ("seek", 50)]
OLD_VOLUME = ("volume", 0.22)


def calls_after_speech(player: FakePlayer) -> list[tuple[Any, ...]]:
    return player.calls[player.calls.index(PLAY_SPEECH) + 1 :]


async def respond(
    hass: HomeAssistant,
    player: FakePlayer,
    reports: list[dict[str, Any]],
    volume: int | None = 45,
) -> list[tuple[Any, ...]]:
    """Meldet Änderungen während der Antwort, liefert die Aktionen danach."""
    run = Run(hass, player, volume)
    await run.until_started()
    for values in reports:
        player.change(**values)
    player.change(state=S.IDLE)
    assert await run.result() is Outcome.FINISHED
    return calls_after_speech(player)


@pytest.mark.parametrize(
    ("levels", "is_restored"),
    [
        # Vom Benutzer gewählt, auch nah am gesetzten Wert.
        ([0.6], False),
        ([0.47], False),
        ([0.1], False),
        ([0.6, None], False),
        ([0.6, 0.5], False),
        # Gerundet gleich, verspätete Meldung oder zurück zum Sprachpegel.
        ([0.4512], True),
        ([0.22], True),
        ([0.22, 0.45], True),
        ([0.6, 0.45], True),
        ([None], True),
    ],
)
async def test_volume(
    hass: HomeAssistant,
    player: FakePlayer,
    levels: list[float | None],
    is_restored: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Abnahme: eigener Pegel geht zurück, gewählter bleibt. Musik folgt immer."""
    back = await respond(hass, player, [{"volume_level": level} for level in levels])
    assert back == [*([OLD_VOLUME] if is_restored else []), *RETURN]
    assert not [r for r in caplog.records if r.exc_info]
    if not is_restored:
        chosen = [level for level in levels if level is not None][-1]
        assert chosen in (0.6, 0.47, 0.1, 0.5)
        if levels[-1] is not None:
            assert hass.states.get(PLAYER).attributes["volume_level"] == chosen


@pytest.mark.parametrize(
    ("reports", "is_restored"),
    [([], True), ([0.5333], False), ([0.4], False), ([0.5333, 0.4667], True)],
)
async def test_volume_steps(
    hass: HomeAssistant,
    player: FakePlayer,
    monkeypatch: pytest.MonkeyPatch,
    reports: list[float],
    is_restored: bool,
) -> None:
    """Ein Player mit 15 Stufen rundet selbst, das ist keine Wahl."""

    async def _set(volume: float) -> None:
        await player._record("volume", volume)
        player.change(volume_level=round(round(volume * 15) / 15, 4))

    monkeypatch.setattr(player, "async_set_volume_level", _set)
    back = await respond(hass, player, [{"volume_level": level} for level in reports])
    assert back == [*([OLD_VOLUME] if is_restored else []), *RETURN]


@pytest.mark.parametrize(
    ("old", "reports"),
    [
        # Der Player nähert sich dem Pegel schrittweise.
        (0.22, [0.42, 0.45]),
        # Der alte Pegel liegt nah am neuen und wird verspätet noch gemeldet.
        (0.43, [0.43, 0.4667]),
    ],
)
async def test_volume_is_reached_later(
    hass: HomeAssistant,
    player: FakePlayer,
    monkeypatch: pytest.MonkeyPatch,
    old: float,
    reports: list[float],
) -> None:
    async def _set(volume: float) -> None:
        await player._record("volume", volume)

    monkeypatch.setattr(player, "async_set_volume_level", _set)
    player._attr_volume_level = old
    back = await respond(hass, player, [{"volume_level": level} for level in reports])
    assert back == [("volume", old), *RETURN]


async def test_volume_without_own_change(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    assert await respond(hass, player, [{"volume_level": 0.6}], None) == RETURN


async def test_volume_after_cancel(hass: HomeAssistant, player: FakePlayer) -> None:
    run = Run(hass, player)
    await run.until_started()
    player.change(volume_level=0.6)
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    assert calls_after_speech(player) == [("stop",), *RETURN]


@pytest.mark.parametrize(
    ("muted", "volume", "back"),
    [
        # Vorher stumm: geht zurück, außer der Benutzer hat selbst laut gestellt.
        ([], 45, [OLD_VOLUME, ("mute", True)]),
        ([True], 45, [OLD_VOLUME, ("mute", True)]),
        ([True, False], 45, [OLD_VOLUME]),
        # Der Pegel 0 hebt die Stummschaltung hier auf.
        ([], 0, [OLD_VOLUME, ("mute", True)]),
        # Ohne eigene Änderung bleibt es, wie es ist.
        ([False], None, []),
    ],
)
async def test_was_muted(
    hass: HomeAssistant,
    player: FakePlayer,
    muted: list[bool],
    volume: int | None,
    back: list[tuple[Any, ...]],
) -> None:
    player._attr_is_volume_muted = True
    reports = [{"is_volume_muted": value} for value in muted]
    assert await respond(hass, player, reports, volume) == [*back, *RETURN]


@pytest.mark.parametrize(
    ("volume", "features", "back"),
    [
        (45, FULL, [OLD_VOLUME, ("mute", True)]),
        # Ließe sich nicht wieder stumm schalten.
        (45, FULL & ~Feature.VOLUME_MUTE, []),
        # Player melden Pegel 0 auch als stumm.
        (0, FULL, [OLD_VOLUME]),
        (None, FULL, []),
    ],
)
async def test_muted_by_user(
    hass: HomeAssistant,
    player: FakePlayer,
    volume: int | None,
    features: Feature,
    back: list[tuple[Any, ...]],
) -> None:
    """Wer während der Antwort stumm schaltet, hört danach auch keine Musik."""
    player._attr_supported_features = features
    reports = [{"is_volume_muted": True}]
    assert await respond(hass, player, reports, volume) == [*back, *RETURN]


@pytest.mark.parametrize(
    "values", [{"source": "TV"}, {"source": "TV", "state": S.IDLE}]
)
async def test_source_chosen(
    hass: HomeAssistant, player: FakePlayer, values: dict[str, Any]
) -> None:
    """Abnahme: andere Quelle, also keine Musik mehr, nur der eigene Pegel zurück."""
    player._attr_source = "Radio"
    run = Run(hass, player)
    await run.until_started()
    # Die Antwort wählt selbst eine Quelle, kurz nach dem Start.
    player.change(source="Netzwerk")
    assert not run.task.done()
    player.change(**values)
    assert await run.result() is Outcome.INTERRUPTED
    assert calls_after_speech(player) == [OLD_VOLUME]
    assert hass.states.get(PLAYER).state == values.get("state", S.PLAYING)


async def test_source_chosen_later(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nach der Frist ist schon der erste Wechsel eine Wahl."""
    monkeypatch.setattr(playback, "SOURCE_SETTLE", 0)
    player._attr_source = "Radio"
    run = Run(hass, player)
    await run.until_started()
    player.change(source="TV")
    assert await run.result() is Outcome.INTERRUPTED
    assert calls_after_speech(player) == [OLD_VOLUME]


async def test_old_source_chosen(hass: HomeAssistant, player: FakePlayer) -> None:
    player._attr_source = "Radio"
    run = Run(hass, player)
    await run.until_started()
    player.change(source="Netzwerk")
    player.change(source="Radio")
    assert await run.result() is Outcome.INTERRUPTED


@pytest.mark.parametrize("end", ["Radio", "Netzwerk", None])
async def test_source_of_response(
    hass: HomeAssistant, player: FakePlayer, end: str | None
) -> None:
    """Wechselt der Player wegen der Antwort die Quelle, kehrt die Musik zurück."""
    player._attr_source = "Radio"
    run = Run(hass, player)
    await run.until_started()
    player.change(source="Netzwerk")
    player.change(source=None)
    player.change(state=S.IDLE, source=end)
    assert await run.result() is Outcome.FINISHED
    assert calls_after_speech(player) == [OLD_VOLUME, *RETURN]


@pytest.mark.parametrize(("source", "is_chosen"), [("TV", True), (None, False)])
async def test_source_chosen_before_response(
    hass: HomeAssistant, player: FakePlayer, source: str | None, is_chosen: bool
) -> None:
    player._attr_source = "Radio"
    player.hang = "volume"
    run = Run(hass, player)
    for _ in range(50):
        await asyncio.sleep(0)
    player.hang = None
    player.change(source=source)
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    back = [OLD_VOLUME, *([] if is_chosen else [("play",)])]
    assert player.calls == [("pause",), ("volume", 0.45), *back]


async def test_listener_is_removed(hass: HomeAssistant, player: FakePlayer) -> None:
    listeners = hass.bus.async_listeners().get("state_changed", 0)
    await respond(hass, player, [])
    player.fail["play_media"] = 1
    player.calls.clear()
    with pytest.raises(HomeAssistantError):
        await Run(hass, player).result()
    assert hass.bus.async_listeners().get("state_changed", 0) == listeners


@pytest.mark.parametrize(
    ("level", "back"), [(None, [OLD_VOLUME, ("play",)]), (0.6, [("play",)])]
)
async def test_own_volume_is_never_reported(
    hass: HomeAssistant,
    player: FakePlayer,
    level: float | None,
    back: list[tuple[Any, ...]],
) -> None:
    """Abbruch während des Pegelwechsels: nur eine klare Wahl bleibt."""
    player.hang = "volume"
    run = Run(hass, player)
    for _ in range(50):
        await asyncio.sleep(0)
    player.hang = None
    if level is not None:
        player.change(volume_level=level)
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    assert player.calls == [("pause",), ("volume", 0.45), *back]
