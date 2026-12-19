"""Prüft die Auswahl der Aktivierungswörter von ESPHome (Karte 39)."""

import ast
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import homeassistant.components
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.voiceport import wake_words

from test_init import MAC, _add_voice_pe, _setup


@pytest.fixture(autouse=True)
def no_delay():
    """Wiederholt ohne Wartezeit."""
    with patch.object(wake_words, "RETRY_DELAY", 0):
        yield


def _prepare(hass: HomeAssistant, refresh) -> tuple[str, str, str]:
    """Legt Satellit und erstes Auswahlfeld an. Ergibt Geräte- und Entitäts-IDs."""
    device_id, satellite = _add_voice_pe(hass)
    select = er.async_get(hass).async_get_or_create(
        "select", "esphome", f"{MAC.upper()}-wake_word", device_id=device_id
    )
    hass.states.async_set(select.entity_id, "unavailable")
    entity = Mock(spec=[])
    if refresh is not None:
        entity._update_satellite_config = refresh
    hass.data["assist_satellite"] = Mock(get_entity=Mock(return_value=entity))
    return device_id, satellite, select.entity_id


async def _wait(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_fills_select_after_every_connection(hass: HomeAssistant) -> None:
    """Je Verbindung eine Abfrage, andere Zustände lösen keine aus."""
    refresh = AsyncMock()
    device_id, satellite, select = _prepare(hass, refresh)
    refresh.side_effect = lambda: hass.states.async_set(select, "Hey Jarvis")
    hass.states.async_set(satellite, "idle")
    entry = await _setup(hass, device_id)
    await _wait(hass)
    assert refresh.await_count == 1

    hass.states.async_set(satellite, "listening")
    await _wait(hass)
    assert refresh.await_count == 1

    hass.states.async_set(satellite, "unavailable")
    hass.states.async_set(select, "unavailable")
    await _wait(hass)
    assert refresh.await_count == 1
    hass.states.async_set(satellite, "idle")
    await _wait(hass)
    assert refresh.await_count == 2

    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_set(select, "unavailable")
    hass.states.async_set(satellite, "unavailable")
    hass.states.async_set(satellite, "idle")
    await _wait(hass)
    assert refresh.await_count == 2


async def test_original_firmware_is_left_alone(hass: HomeAssistant) -> None:
    """Kann das Gerät Ansagen, fragt ESPHome selbst und VoicePort nicht."""
    refresh = AsyncMock()
    device_id, satellite, _ = _prepare(hass, refresh)
    hass.states.async_set(satellite, "idle", {"supported_features": 3})
    await _setup(hass, device_id)
    await _wait(hass)
    refresh.assert_not_awaited()


async def test_first_use_takes_over_active_word(hass: HomeAssistant) -> None:
    """War das Feld nie verfügbar, übernimmt ESPHome das Wort erst beim zweiten Mal."""
    refresh = AsyncMock()
    device_id, satellite, select = _prepare(hass, refresh)

    def _refresh() -> None:
        first = hass.states.get(select).state == "unavailable"
        hass.states.async_set(select, "no_wake_word" if first else "Hey Jarvis")

    refresh.side_effect = _refresh
    hass.states.async_set(satellite, "idle")
    await _setup(hass, device_id)
    await _wait(hass)
    assert refresh.await_count == 2
    assert hass.states.get(select).state == "Hey Jarvis"


async def test_retries_then_warns(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Fehler werden wiederholt, am Ende steht eine Warnung."""
    refresh = AsyncMock(side_effect=TimeoutError)
    device_id, satellite, _ = _prepare(hass, refresh)
    hass.states.async_set(satellite, "idle")
    await _setup(hass, device_id)
    await _wait(hass)
    assert refresh.await_count == wake_words.ATTEMPTS
    assert "cannot be selected" in caplog.text


async def test_home_assistant_without_method(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Fehlt die Methode nach einem HA-Update, bleibt nur eine Warnung."""
    device_id, satellite, _ = _prepare(hass, None)
    hass.states.async_set(satellite, "idle")
    entry = await _setup(hass, device_id)
    await _wait(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert "does not let VoicePort read" in caplog.text


def test_method_of_home_assistant() -> None:
    """Die gepinnte HA-Version hat die Methode, ohne Pflichtangaben.

    Aus dem Quelltext, weil die Testumgebung aioesphomeapi nicht enthält.
    """
    path = Path(homeassistant.components.__path__[0], "esphome/assist_satellite.py")
    methods = [
        node
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == wake_words.REFRESH_METHOD
    ]
    assert [[arg.arg for arg in node.args.args] for node in methods] == [["self"]]
