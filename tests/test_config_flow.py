"""Prüft die Einrichtung über die HA-Oberfläche (Karte 09)."""

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport.const import DOMAIN

MAC = "02:00:00:00:00:01"
OTHER_MAC = "02:00:00:00:00:02"


def _add_device(
    hass: HomeAssistant,
    mac: str = MAC,
    *,
    model: str = "Home Assistant Voice PE",
    satellite: bool = True,
    disabled: bool = False,
    with_mac: bool = True,
) -> str:
    """Legt ein Gerät an, wie es die ESPHome-Integration registriert."""
    entry = MockConfigEntry(domain="esphome", unique_id=mac)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, mac)} if with_mac else set(),
        identifiers=set() if with_mac else {("esphome", mac)},
        manufacturer="Nabu Casa",
        model=model,
        name=f"Voice {mac[-2:]}",
    )
    if satellite:
        er.async_get(hass).async_get_or_create(
            "assist_satellite",
            "esphome",
            f"{mac}-assist_satellite",
            config_entry=entry,
            device_id=device.id,
            disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
        )
    return device.id


async def _submit(hass: HomeAssistant, device_id: str) -> dict:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"device_id": device_id}
    )
    await hass.async_block_till_done()
    return result


async def test_success(hass: HomeAssistant) -> None:
    """Ein Voice PE ergibt einen geladenen Eintrag mit der MAC als ID."""
    device_id = _add_device(hass)
    result = await _submit(hass, device_id)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Voice 01"
    assert result["data"] == {"device_id": device_id}
    assert result["result"].unique_id == MAC
    assert result["result"].state is ConfigEntryState.LOADED


async def test_duplicate_and_second_device(hass: HomeAssistant) -> None:
    """Dasselbe Gerät nur einmal, ein zweiter Voice PE ist möglich."""
    device_id = _add_device(hass)
    await _submit(hass, device_id)

    result = await _submit(hass, device_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"

    result = await _submit(hass, _add_device(hass, OTHER_MAC))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2


async def test_duplicate_with_new_device_id(hass: HomeAssistant) -> None:
    """Die ID hängt an der MAC, nicht an der Geräte-ID von HA."""
    MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={"device_id": "frueher"}
    ).add_to_hass(hass)
    result = await _submit(hass, _add_device(hass))
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("device", "error"),
    [
        (None, "device_not_found"),
        ({"model": "Satellite1"}, "not_voice_pe"),
        ({"satellite": False}, "not_voice_pe"),
        ({"disabled": True}, "not_voice_pe"),
        ({"with_mac": False}, "not_voice_pe"),
    ],
)
async def test_errors_recover(
    hass: HomeAssistant, device: dict | None, error: str
) -> None:
    """Fehlendes oder ungeeignetes Gerät: Formularfehler, danach Erfolg."""
    bad_id = "fehlt" if device is None else _add_device(hass, OTHER_MAC, **device)
    result = await _submit(hass, bad_id)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"device_id": error}
    assert hass.config_entries.async_entries(DOMAIN) == []

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"device_id": _add_device(hass)}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_translations_match_form(hass: HomeAssistant) -> None:
    """Jedes Formularfeld hat Namen und Beschreibung, nichts ist übrig."""
    path = Path(__file__).parents[1] / "custom_components/voiceport/translations/en.json"
    step = json.loads(path.read_text(encoding="utf-8"))["config"]["step"]["user"]
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    fields = {str(key) for key in result["data_schema"].schema}
    assert fields == set(step["data"]) == set(step["data_description"])
