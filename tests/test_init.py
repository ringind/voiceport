"""Prüft Laden, Entladen und Reload je Eintrag (Karte 10)."""

import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.voiceport.const import DOMAIN

MAC = "02:00:00:00:00:01"
OTHER_MAC = "02:00:00:00:00:02"


def _add_voice_pe(hass: HomeAssistant, mac: str = MAC) -> tuple[str, str]:
    """Legt einen Voice PE wie ESPHome an. Ergibt Geräte- und Entitäts-ID."""
    esphome = MockConfigEntry(
        domain="esphome",
        unique_id=mac,
        data={"device_name": f"voice-pe-{mac[-2:]}"},
    )
    esphome.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=esphome.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        manufacturer="Nabu Casa",
        model="Home Assistant Voice PE",
    )
    satellite = er.async_get(hass).async_get_or_create(
        "assist_satellite",
        "esphome",
        f"{mac}-assist_satellite",
        config_entry=esphome,
        device_id=device.id,
    )
    return device.id, satellite.entity_id


async def _setup(
    hass: HomeAssistant, device_id: str, mac: str = MAC
) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=mac, data={"device_id": device_id})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_runtime_data_per_entry(hass: HomeAssistant) -> None:
    """Zwei Einträge teilen keinen Zustand, Entladen trifft nur einen."""
    first_ids = _add_voice_pe(hass)
    other_ids = _add_voice_pe(hass, OTHER_MAC)
    first = await _setup(hass, first_ids[0])
    other = await _setup(hass, other_ids[0], OTHER_MAC)
    for entry, ids in ((first, first_ids), (other, other_ids)):
        data = entry.runtime_data
        assert (data.device_id, data.satellite_entity_id) == ids

    assert await hass.config_entries.async_unload(first.entry_id)
    assert first.state is ConfigEntryState.NOT_LOADED
    assert not hasattr(first, "runtime_data")
    assert other.state is ConfigEntryState.LOADED
    assert other.runtime_data.device_id == other_ids[0]


async def test_reload_keeps_one_listener(hass: HomeAssistant) -> None:
    """Nach drei Reloads löst eine Änderung genau einen Reload aus, entladen keinen."""
    device_id, entity_id = _add_voice_pe(hass)
    entry = await _setup(hass, device_id)
    old_data = entry.runtime_data
    for _ in range(3):
        assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.runtime_data is not old_data

    registry = er.async_get(hass)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        registry.async_update_entity(entity_id, name="Nur ein neuer Name")
        reload.assert_not_called()
        registry.async_update_entity(
            entity_id, disabled_by=er.RegistryEntryDisabler.USER
        )
        reload.assert_called_once_with(entry.entry_id)

        reload.reset_mock()
        assert await hass.config_entries.async_unload(entry.entry_id)
        registry.async_update_entity(entity_id, disabled_by=None)
        registry.async_remove(entity_id)
        reload.assert_not_called()


async def test_renamed_satellite(hass: HomeAssistant) -> None:
    """Nach Umbenennen gilt die neue Entitäts-ID."""
    device_id, entity_id = _add_voice_pe(hass)
    entry = await _setup(hass, device_id)
    er.async_get(hass).async_update_entity(
        entity_id, new_entity_id="assist_satellite.kueche"
    )
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.satellite_entity_id == "assist_satellite.kueche"


async def test_offline_voice_pe_loads(hass: HomeAssistant) -> None:
    """Ist das Gerät nur nicht erreichbar, lädt der Eintrag trotzdem."""
    device_id, _ = _add_voice_pe(hass)
    esphome = hass.config_entries.async_entries("esphome")[0]
    assert esphome.state is ConfigEntryState.NOT_LOADED
    assert (await _setup(hass, device_id)).state is ConfigEntryState.LOADED


async def test_removed_and_added_again(hass: HomeAssistant) -> None:
    """Fehlt das Gerät, versucht HA es erneut und übernimmt die neue Geräte-ID."""
    old_id, _ = _add_voice_pe(hass)
    entry = await _setup(hass, old_id)
    devices = dr.async_get(hass)
    devices.async_remove_device(old_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "voice_pe_not_found"

    # Dieselbe MAC bei einer anderen Integration ist kein Ersatz.
    router = MockConfigEntry(domain="router")
    router.add_to_hass(hass)
    devices.async_get_or_create(
        config_entry_id=router.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, MAC)},
    )
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=11))
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY

    new_id, _ = _add_voice_pe(hass)
    assert new_id != old_id
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=22))
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data == {"device_id": new_id}
    assert entry.runtime_data.device_id == new_id


def test_exception_translated() -> None:
    """Der Grund für den erneuten Versuch hat einen Text."""
    path = (
        Path(__file__).parents[1] / "custom_components/voiceport/translations/en.json"
    )
    exceptions = json.loads(path.read_text(encoding="utf-8"))["exceptions"]
    assert exceptions["voice_pe_not_found"]["message"]
