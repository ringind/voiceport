"""Checks the selection of the target player (card 11)."""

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
# The form always stores these. They keep the behavior without the options.
DEFAULTS = {
    "more_media_players": [],
    "voice_pe_fallback": True,
    "duck_media_players": [],
    "duck_with_announcement": False,
    "warm_start": False,
    "pardon": True,
    "not_understood": "speak",
    "confirmation": "speak",
}


def _add_player(hass: HomeAssistant, name: str, device_id: str | None = None) -> str:
    """Register a media_player, on the device if requested."""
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
    """The selection applies immediately, per entry, and survives a reload."""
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
        **DEFAULTS,
    }
    assert first.runtime_data.media_player_entity_id == player

    assert await hass.config_entries.async_reload(first.entry_id)
    assert first.runtime_data.media_player_entity_id == player
    assert _issue(hass, first) is None
    assert other.options == {}
    assert other.runtime_data.media_player_entity_id is None


@pytest.mark.parametrize("stored", [{}, {"duck_music": False}])
async def test_duck_music_stays_off(hass: HomeAssistant, stored: dict) -> None:
    """Whoever has already selected a player keeps off what was off."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    player = _add_player(hass, "wohnzimmer")
    hass.config_entries.async_update_entry(
        entry, options={"media_player": player, **stored}
    )
    await _select(hass, entry, player)
    assert entry.options == {"media_player": player, "duck_music": False, **DEFAULTS}


async def test_own_player_excluded(hass: HomeAssistant) -> None:
    """The player of the Voice PE itself cannot be selected."""
    device_id, _ = _add_voice_pe(hass)
    own = _add_player(hass, "voice_pe", device_id)
    entry = await _setup(hass, device_id)
    with pytest.raises(InvalidData):
        await _select(hass, entry, own)
    assert entry.options == {}


async def test_unknown_player_recovers(hass: HomeAssistant) -> None:
    """If the player is missing on submit: form error, then success.

    This also works while the Voice PE itself is missing.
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
    assert entry.options == {"media_player": player, "duck_music": True, **DEFAULTS}


async def test_missing_registered_player(hass: HomeAssistant) -> None:
    """Disabled or deleted gives an issue that disappears by itself."""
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

    # Still detected after a reload, no orphaned issue after unloading.
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert _issue(hass, entry) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _issue(hass, entry) is None


async def test_renamed_player(hass: HomeAssistant) -> None:
    """After renaming, the selection points to the new ID."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    player = _add_player(hass, "alt")
    await _select(hass, entry, player)
    er.async_get(hass).async_update_entity(player, new_entity_id="media_player.neu")
    await hass.async_block_till_done()
    assert entry.options == {
        "media_player": "media_player.neu",
        "duck_music": True,
        **DEFAULTS,
    }
    assert entry.runtime_data.media_player_entity_id == "media_player.neu"
    assert _issue(hass, entry) is None


async def test_player_without_registry_entry(hass: HomeAssistant) -> None:
    """Players without a unique ID count by their state, even unavailable."""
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
    """When HA starts, judgment only happens after startup."""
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
    # An event before the end of startup does not trigger an issue yet.
    hass.states.async_set("media_player.fehlt", "idle")
    hass.states.async_remove("media_player.fehlt")
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None


async def test_translations(hass: HomeAssistant) -> None:
    """Form fields, errors and the issue have texts."""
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
