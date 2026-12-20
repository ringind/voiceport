"""Checks the speech volume (card 12)."""

from datetime import timedelta
import json
from pathlib import Path
import re

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.voiceport.const import DOMAIN

from test_init import MAC, OTHER_MAC, _add_voice_pe, _setup
from test_options import DEFAULTS, _add_player, _select

TEXTS = Path(__file__).parents[1] / "custom_components/voiceport/translations/en.json"


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Temporary folder, because the automation integration writes blueprints into it."""
    return hass_tmp_config_dir


def _volume(hass: HomeAssistant, mac: str = MAC) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "number", DOMAIN, f"{mac}-speech_volume"
    )
    assert entity_id is not None
    return entity_id


async def _set(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


@pytest.mark.parametrize("value", [0, 45, 100])
async def test_value_survives_reload(hass: HomeAssistant, value: int) -> None:
    """The value applies immediately without a reload and then stays the same, as does the entity."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    entity_id = _volume(hass)
    # Never set is unknown, not 0.
    assert hass.states.get(entity_id).state == "unknown"

    data = entry.runtime_data
    await _set(hass, entity_id, value)
    await hass.async_block_till_done()
    assert entry.runtime_data is data
    assert hass.states.get(entity_id).state == str(value)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data is not data
    assert _volume(hass) == entity_id
    assert hass.states.get(entity_id).state == str(value)


@pytest.mark.parametrize("value", [0, 45, 100])
async def test_value_survives_restart(
    hass: HomeAssistant, hass_storage: dict, value: int
) -> None:
    """The stored entry contains the value, one loaded from it shows it."""
    device_id, _ = _add_voice_pe(hass)
    entry = await _setup(hass, device_id)
    await _set(hass, _volume(hass), value)
    await hass.config_entries._store.async_save(hass.config_entries._data_to_save())
    stored = next(
        item
        for item in json.loads(json.dumps(hass_storage["core.config_entries"]))["data"][
            "entries"
        ]
        if item["entry_id"] == entry.entry_id
    )
    assert stored["options"] == {"speech_volume": value}

    assert await hass.config_entries.async_remove(entry.entry_id)
    again = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data=stored["data"], options=stored["options"]
    )
    again.add_to_hass(hass)
    assert await hass.config_entries.async_setup(again.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(_volume(hass)).state == str(value)


@pytest.mark.parametrize("value", [-1, 101])
async def test_out_of_range(hass: HomeAssistant, value: int) -> None:
    """Values outside 0 to 100 are rejected and not stored."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    with pytest.raises(ServiceValidationError):
        await _set(hass, _volume(hass), value)
    assert entry.options == {}


async def test_kept_with_player_selection(hass: HomeAssistant) -> None:
    """Target player and speech volume do not overwrite each other."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    await _set(hass, _volume(hass), 0)
    player = _add_player(hass, "wohnzimmer")
    await _select(hass, entry, player)
    assert entry.options == {
        "media_player": player,
        "duck_music": True,
        **DEFAULTS,
        "speech_volume": 0,
    }
    assert hass.states.get(_volume(hass)).state == "0"
    await _set(hass, _volume(hass), 45)
    assert entry.options == {
        "media_player": player,
        "duck_music": True,
        **DEFAULTS,
        "speech_volume": 45,
    }


async def test_one_entity_per_voice_pe(hass: HomeAssistant) -> None:
    """Every Voice PE has its own named entity on its device."""
    first_device, _ = _add_voice_pe(hass)
    other_device, _ = _add_voice_pe(hass, OTHER_MAC)
    first = await _setup(hass, first_device)
    other = await _setup(hass, other_device, OTHER_MAC)
    name = json.loads(TEXTS.read_text(encoding="utf-8"))["entity"]["number"][
        "speech_volume"
    ]["name"]
    registry = er.async_get(hass)
    for entry, device_id, mac in (
        (first, first_device, MAC),
        (other, other_device, OTHER_MAC),
    ):
        (entity,) = [
            entity
            for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            if entity.domain == "number"
        ]
        assert entity.unique_id == f"{mac}-speech_volume"
        assert entity.device_id == device_id
        assert entity.has_entity_name
        assert entity.original_name == name
        attributes = hass.states.get(entity.entity_id).attributes
        assert (attributes["min"], attributes["max"], attributes["step"]) == (0, 100, 1)
        assert attributes["unit_of_measurement"] == "%"

    await _set(hass, _volume(hass), 45)
    assert other.options == {}
    assert hass.states.get(_volume(hass, OTHER_MAC)).state == "unknown"


async def test_unload(hass: HomeAssistant) -> None:
    """After unloading the entity is unavailable, the value stays."""
    entry = await _setup(hass, _add_voice_pe(hass)[0])
    await _set(hass, _volume(hass), 45)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.states.get(_volume(hass)).state == "unavailable"
    assert entry.options == {"speech_volume": 45}


@pytest.mark.parametrize("readme", ["README.md", "README.de.md"])
async def test_night_volume_example(hass: HomeAssistant, freezer, readme: str) -> None:
    """The automation from the guide sets the volume in the evening and morning (B5)."""
    text = (Path(__file__).parents[1] / readme).read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\n(.*?)```", text, re.DOTALL)
    (block,) = [block for block in blocks if "number.set_value" in block]
    await _setup(hass, _add_voice_pe(hass)[0])
    entity_id = _volume(hass)
    automation = yaml.safe_load(re.sub(r"number\.(?!set_value)\w+", entity_id, block))

    now = dt_util.now().replace(hour=12, minute=0, second=0, microsecond=0)
    freezer.move_to(now)
    assert await async_setup_component(hass, "automation", {"automation": automation})
    await hass.async_block_till_done()
    for hours, value in ((10, "10"), (19, "25")):
        moment = now + timedelta(hours=hours)
        freezer.move_to(moment)
        async_fire_time_changed(hass, moment)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == value

    # Otherwise its next time trigger would remain after the test.
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )
