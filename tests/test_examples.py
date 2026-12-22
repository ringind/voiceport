"""Checks the example automations against Home Assistant, see docs/voice_commands.md."""

from pathlib import Path
import re

import pytest
from homeassistant.components.script.config import SCRIPT_ENTITY_SCHEMA
from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import yaml as yaml_util
from pytest_homeassistant.common import MockConfigEntry, async_mock_service

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "examples" / "voice_commands"
FILES = sorted(FOLDER.glob("*.yaml"))
SONOS = "media_player.your_kitchen_sonos"
MUSIC_ASSISTANT = "media_player.your_kitchen_music_assistant"


def _load(name: str) -> dict:
    return yaml_util.load_yaml_dict(str(FOLDER / name))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
async def test_valid(hass: HomeAssistant, path: Path) -> None:
    """Home Assistant accepts the steps, and every file is in both guides."""
    config = _load(path.name)
    if "sequence" in config:
        SCRIPT_ENTITY_SCHEMA(config)
    else:
        cv.TRIGGER_SCHEMA(config["triggers"])
        cv.SCRIPT_SCHEMA(config["actions"])
    for guide in ("docs/voice_commands.md", "docs/de/voice_commands.md"):
        assert f"/{path.name})" in (ROOT / guide).read_text(encoding="utf-8")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_only_placeholders(path: Path) -> None:
    """No entity of a real home ends up in the public examples."""
    text = path.read_text(encoding="utf-8")
    entities = re.findall(r"\b(?:media_player|todo|assist_satellite)\.(\w+)", text)
    actions = {"select_source", "add_item", "get_items", "update_item", "announce"}
    assert all(name.startswith("your_") for name in set(entities) - actions)
    assert not re.search(r"\b[0-9A-HJKMNP-TV-Z]{26}\b|\b[0-9a-f]{32}\b|@", text)


@pytest.mark.parametrize(
    ("station", "stations", "uri", "speech"),
    [
        ("ndr zwei", [], None, ""),
        ("WDR 2", ["WDR 2 Extra", "WDR 2"], "radio://1", ""),
        ("WDR", ["WDR 5", "WDR 2"], "radio://0", ""),
        ("Test", [], None, "Den Sender Test habe ich nicht gefunden."),
    ],
    ids=["favorite", "same name", "first result", "not found"],
)
async def test_radio_script(
    hass: HomeAssistant, station: str, stations: list[str], uri: str | None, speech: str
) -> None:
    """The script prefers the favorite, then Music Assistant, and reports a failure."""
    entry = MockConfigEntry(domain="music_assistant")
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "media_player",
        "music_assistant",
        "kitchen",
        suggested_object_id=MUSIC_ASSISTANT.partition(".")[2],
        config_entry=entry,
    )
    hass.states.async_set(SONOS, "idle", {"source_list": ["TV", "NDR 2"]})
    source = async_mock_service(hass, "media_player", "select_source")
    play = async_mock_service(hass, "music_assistant", "play_media")
    search = async_mock_service(
        hass,
        "music_assistant",
        "search",
        response={
            "radio": [{"name": n, "uri": f"radio://{i}"} for i, n in enumerate(stations)]
        },
        supports_response=SupportsResponse.ONLY,
    )
    config = {"script": {"play_radio": _load("radio_script.yaml")}}
    assert await async_setup_component(hass, "script", config)

    result = await hass.services.async_call(
        "script",
        "play_radio",
        {"station": station, "room": "Küche"},
        blocking=True,
        return_response=True,
    )

    assert result == {"success": not speech, "speech": speech}
    if station == "ndr zwei":
        assert source[0].data == {"entity_id": [SONOS], "source": "NDR 2"}
        assert not search
        return
    assert not source
    assert search[0].data["config_entry_id"] == entry.entry_id
    assert [call.data["media_id"] for call in play] == ([uri] if uri else [])
    assert all(call.data["entity_id"] == [MUSIC_ASSISTANT] for call in play)
