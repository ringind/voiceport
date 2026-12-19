"""Prüft Fehlermeldungen und Diagnosedaten (Karte 29)."""

import json
import logging
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport import playback
from custom_components.voiceport.const import DOMAIN
from custom_components.voiceport.diagnostics import async_get_config_entry_diagnostics
from custom_components.voiceport.strategy import SkipReason, Strategy, check_player

from test_incoming import LOGGER, TOKEN, _own_logs
from test_options import _select
from test_restore import (
    MUSIC,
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
from test_strategy import BASIC, NATIVE, SEEKABLE, _snapshot

PRIVATE = "Geheimer gesprochener Text"


@pytest.mark.parametrize(
    ("changes", "volume", "expected"),
    [
        ({"state": "unknown"}, 45, SkipReason.UNCLEAR_STATE),
        ({"state": "on"}, 45, SkipReason.UNCLEAR_STATE),
        ({"supported_features": Feature(0)}, None, SkipReason.NO_PLAY_MEDIA),
        ({"supported_features": Feature(0), "state": "off"}, None, SkipReason.OFF),
        (NATIVE, 0, SkipReason.ANNOUNCE_AT_ZERO),
        ({"is_group": True}, None, SkipReason.GROUP),
        ({"assumed_state": True}, None, SkipReason.ASSUMED_STATE),
        ({"assumed_state": True, "state": "off"}, None, SkipReason.OFF),
        ({"supported_features": Feature.PLAY_MEDIA}, 45, SkipReason.NO_VOLUME_SET),
        ({"is_volume_muted": True}, 45, SkipReason.MUTED),
        ({"volume_level": None}, 45, SkipReason.VOLUME_UNKNOWN),
        ({"state": "paused"}, 45, SkipReason.PAUSED),
        ({"supported_features": BASIC | Feature.NEXT_TRACK}, 45, SkipReason.QUEUE),
        ({"media_content_id": "spotify:track:1"}, 45, SkipReason.MEDIA),
        ({"supported_features": SEEKABLE}, 45, Strategy.RESTORE),
    ],
)
def test_reasons(changes: dict[str, Any], volume: int | None, expected: Any) -> None:
    assert check_player(_snapshot(**changes), volume) is expected


def test_reason_unavailable() -> None:
    assert check_player(None, 45) is SkipReason.UNAVAILABLE


@pytest.mark.parametrize(
    ("state", "attributes", "accepted"),
    [
        ("idle", {"supported_features": int(BASIC)}, True),
        ("idle", {"supported_features": int(Feature.VOLUME_SET)}, False),
        ("idle", {"supported_features": int(BASIC), "entity_id": [PLAYER]}, False),
        ("off", {"supported_features": 0}, True),
        ("unavailable", {}, True),
    ],
)
async def test_selection(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    state: str,
    attributes: dict[str, Any],
    accepted: bool,
) -> None:
    """Nur was nie gehen kann, wird abgelehnt. Im Zweifel ist es wählbar."""
    hass.states.async_set("media_player.neu", state, attributes)
    result = await _select(hass, entry, "media_player.neu")
    if accepted:
        assert result["type"] is FlowResultType.CREATE_ENTRY
    else:
        assert result["errors"] == {"media_player": "media_player_unsupported"}


@pytest.mark.parametrize(
    ("missing", "key"),
    [
        (Feature.PLAY_MEDIA, "media_player_unsupported"),
        (Feature.VOLUME_SET, "media_player_no_volume"),
    ],
)
async def test_issue(
    hass: HomeAssistant,
    player: FakePlayer,
    entry: MockConfigEntry,
    device: Device,
    missing: Feature,
    key: str,
) -> None:
    """Der Hinweis kommt mit der Antwort und geht mit der nächsten spielbaren."""

    def _issue() -> ir.IssueEntry | None:
        return ir.async_get(hass).async_get_issue(
            DOMAIN, f"media_player_unsupported_{entry.entry_id}"
        )

    features = player.supported_features
    player.change(supported_features=features & ~missing)
    device.send()
    assert await device.settled() == ["accepted", "error"]
    assert (issue := _issue()) is not None
    assert issue.translation_key == key

    # Nicht verfügbar sagt nichts darüber, was der Player kann.
    player.change(available=False)
    device.send("b" * 16)
    await device.settled()
    assert _issue() is not None

    player.change(available=True, supported_features=features)
    device.send("c" * 16)
    await device.until("playing", "c" * 16)
    assert _issue() is None
    player.change(state=S.IDLE)
    await device.settled()

    player.change(supported_features=features & ~missing)
    device.send("d" * 16)
    await device.settled()
    assert _issue() is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _issue() is None


async def test_connection_messages(
    hass: HomeAssistant,
    player: FakePlayer,
    entry: MockConfigEntry,
    device: Device,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Abnahme: Fehler nennen Grund und Player, aber nie URL oder Inhalt."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)

    async def _no_start(*_args: Any, **_kwargs: Any) -> playback.Outcome:
        return playback.Outcome.TIMEOUT

    with monkeypatch.context() as patch:
        patch.setattr(
            "custom_components.voiceport.speech.async_play_and_restore", _no_start
        )
        device.send()
        await device.settled()
    assert any(f"did not start on {PLAYER}" in m for m in _own_logs(caplog))

    player.fail["play_media"] = 1
    device.send("b" * 16)
    await device.settled()
    assert any(f"failed on {PLAYER}" in m for m in _own_logs(caplog))

    device.send("c" * 16, f"http://boese.test/{PRIVATE}")
    await device.settled()
    assert any("network settings" in m for m in _own_logs(caplog))

    hass.services.async_remove("esphome", "voice_pe_01_voiceport_status")
    satellite = entry.runtime_data.satellite_entity_id
    for state, text in (("unavailable", "is offline"), ("idle", "no VoicePort")):
        hass.states.async_set(satellite, state)
        caplog.clear()
        device.send(("d" if state == "idle" else "e") * 16, "http://boese.test")
        await device.settled()
        assert text in _own_logs(caplog)[-1]
    assert all(
        secret not in r.getMessage() + str(r.exc_info)
        for r in caplog.records
        if r.name.startswith(LOGGER)
        for secret in (TOKEN, MUSIC, PRIVATE)
    )


async def test_diagnostics(
    hass: HomeAssistant, player: FakePlayer, entry: MockConfigEntry, device: Device
) -> None:
    """Abnahme: weder URL noch Titel, Quelle oder freier Text."""
    hass.states.async_set(
        PLAYER,
        "playing",
        {
            "supported_features": int(SEEKABLE),
            "volume_level": 0.22,
            "media_content_id": SPEECH,
            "media_content_type": PRIVATE,
            "media_title": PRIVATE,
            "source": PRIVATE,
            "entity_picture": SPEECH,
        },
    )
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    assert all(s not in text for s in (TOKEN, PRIVATE, "http", entry.unique_id))
    assert result["speech_volume"] == 45
    assert result["voice_pe"]["has_voiceport_firmware"] is True
    assert result["media_player"]["next_response"] == "media"
    assert result["media_player"]["media_content_type"] == "other"
    assert result["media_player"]["has_media_content_id"] is True

    hass.services.async_remove("esphome", "voice_pe_01_voiceport_status")
    hass.states.async_remove(PLAYER)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["voice_pe"]["has_voiceport_firmware"] is False
    assert result["media_player"] == {
        "entity_id": PLAYER,
        "next_response": "unavailable",
    }
    hass.config_entries.async_update_entry(entry, options={})
    assert await hass.config_entries.async_reload(entry.entry_id)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["media_player"] is None
