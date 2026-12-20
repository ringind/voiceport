"""Prüft die Auswahl des Zielplayers (Karte 11)."""

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport.const import DOMAIN

from test_init import MAC, OTHER_MAC, _add_voice_pe, _setup

TEXTS = Path(__file__).parents[1] / "custom_components/voiceport/translations/en.json"


def _add_player(hass: HomeAssistant, name: str, device_id: str | None = None) -> str:
    """Registriert einen media_player, auf Wunsch am Gerät."""
    return (
        er.async_get(hass)
        .async_get_or_create(
            "media_player", "test", name, suggested_object_id=name, device_id=device_id
        )
        .entity_id
    )


async def _select(hass: HomeAssistant, entry: MockConfigEntry, player: str) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"media_player": player}
    )
    await hass.async_block_till_done()
    return result


def _issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"media_player_missing_{entry.entry_id}"
    )


async def test_selection_survives_reload(hass: HomeAssistant) -> None:
    """Die Auswahl gilt sofort, je Eintrag, und bleibt nach Reload erhalten."""
    first = await _setup(hass, _add_voice_pe(hass)[0])
    other = await _setup(hass, _add_voice_pe(hass, OTHER_MAC)[0], OTHER_MAC)
    assert first.runtime_data.media_player_entity_id is None
    player = _add_player(hass, "wohnzimmer")
    hass.config_entries.async_update_entry(first, options={"spaeter": 1})

    result = await _select(hass, first, player)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert first.options == {
        "spaeter": 1,
        "media_player": player,
        "duck_music": True,
    }
    assert first.runtime_data.media_player_entity_id == player

    assert await hass.config_entries.async_reload(first.entry_id)
    assert first.runtime_data.media_player_entity_id == player
    assert _issue(hass, first) is None
    assert other.options == {}
    assert other.runtime_data.media_player_entity_id is None


@pytest.mark.parametrize("stored", [{}, {"duck_music": False}])
async def test_duck_music_stays_off(hass: HomeAssistant, stored: dict) -> None:
    """Wer schon einen Player gewählt hat, behält ausgeschaltet, was aus war."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    player = _add_player(hass, "wohnzimmer")
    hass.config_entries.async_update_entry(
        entry, options={"media_player": player, **stored}
    )
    await _select(hass, entry, player)
    assert entry.options == {"media_player": player, "duck_music": False}


async def test_own_player_excluded(hass: HomeAssistant) -> None:
    """Der Player des Voice PE selbst ist nicht wählbar."""
    device_id, _ = _add_voice_pe(hass)
    own = _add_player(hass, "voice_pe", device_id)
    entry = await _setup(hass, device_id)
    with pytest.raises(InvalidData):
        await _select(hass, entry, own)
    assert entry.options == {}


async def test_unknown_player_recovers(hass: HomeAssistant) -> None:
    """Fehlt der Player beim Absenden: Formularfehler, danach Erfolg.

    Das geht auch, solange der Voice PE selbst fehlt.
    """
    entry = await _setup(hass, "fehlt")
    assert entry.state is ConfigEntryState.SETUP_RETRY
    result = await _select(hass, entry, "media_player.fehlt")
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"media_player": "media_player_not_found"}

    player = _add_player(hass, "kueche")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"media_player": player}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"media_player": player, "duck_music": True}


async def test_missing_registered_player(hass: HomeAssistant) -> None:
    """Deaktiviert oder gelöscht ergibt einen Hinweis, der von selbst verschwindet."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    player = _add_player(hass, "bad")
    await _select(hass, entry, player)
    registry = er.async_get(hass)

    registry.async_update_entity(player, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.async_block_till_done()
    issue = _issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders == {
        "title": entry.title,
        "entity_id": player,
    }
    registry.async_update_entity(player, disabled_by=None)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None

    registry.async_remove(player)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None
    assert entry.state is ConfigEntryState.LOADED

    # Nach Reload weiter erkannt, nach Entladen kein verwaister Hinweis.
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert _issue(hass, entry) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _issue(hass, entry) is None


async def test_renamed_player(hass: HomeAssistant) -> None:
    """Nach Umbenennen zeigt die Auswahl auf die neue ID."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    player = _add_player(hass, "alt")
    await _select(hass, entry, player)
    er.async_get(hass).async_update_entity(player, new_entity_id="media_player.neu")
    await hass.async_block_till_done()
    assert entry.options == {
        "media_player": "media_player.neu",
        "duck_music": True,
    }
    assert entry.runtime_data.media_player_entity_id == "media_player.neu"
    assert _issue(hass, entry) is None


async def test_player_without_registry_entry(hass: HomeAssistant) -> None:
    """Player ohne eindeutige ID zählen über ihren Zustand, auch nicht verfügbar."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    hass.states.async_set("media_player.yaml", "idle", {"supported_features": 512})
    await _select(hass, entry, "media_player.yaml")
    hass.states.async_set("media_player.yaml", "unavailable")
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None

    hass.states.async_remove("media_player.yaml")
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None
    hass.states.async_set("media_player.yaml", "idle")
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None


async def test_no_false_alarm_during_startup(hass: HomeAssistant) -> None:
    """Beim Start von HA wird erst nach dem Start geurteilt."""
    hass.set_state(CoreState.starting)
    device_id, _ = _add_voice_pe(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC,
        data={"device_id": device_id},
        options={"media_player": "media_player.fehlt"},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    # Ein Ereignis vor Ende des Starts löst noch keinen Hinweis aus.
    hass.states.async_set("media_player.fehlt", "idle")
    hass.states.async_remove("media_player.fehlt")
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None


async def test_translations(hass: HomeAssistant) -> None:
    """Formularfelder, Fehler und Hinweis haben Texte."""
    texts = json.loads(TEXTS.read_text(encoding="utf-8"))
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    step = texts["options"]["step"][result["step_id"]]
    fields = {str(key) for key in result["data_schema"].schema}
    assert fields == set(step["data"]) == set(step["data_description"])
    assert texts["options"]["error"]["media_player_not_found"]
    issue = texts["issues"]["media_player_missing"]
    assert "{title}" in issue["title"]
    assert "{entity_id}" in issue["description"]
