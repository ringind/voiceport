"""Checks manifest and import against docs/checks.md (card 08)."""

import json
from pathlib import Path

from awesomeversion import AwesomeVersion, AwesomeVersionStrategy
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component

from custom_components.voiceport import DOMAIN

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "voiceport"


def _manifest() -> dict:
    return json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))


def test_manifest_rules() -> None:
    """Required fields for HA and HACS, order as in hassfest."""
    manifest = _manifest()
    assert manifest["domain"] == INTEGRATION.name == DOMAIN
    assert manifest["name"] == "VoicePort"
    assert manifest["codeowners"] == ["@ringind"]
    assert manifest["integration_type"] == "service"
    assert manifest["iot_class"] == "local_push"
    for key in ("documentation", "issue_tracker"):
        assert manifest[key].startswith("https://github.com/")
    AwesomeVersion(manifest["version"], ensure_strategy=AwesomeVersionStrategy.SEMVER)
    # Values from integration_category in homeassistant/strings.json (2026.12.2), at most 3.
    assert manifest["categories"] == [
        "ai_voice.voice_assistants",
        "media_entertainment.speakers_audio",
    ]
    keys = list(manifest)
    assert keys == ["domain", "name", *sorted(keys[2:])]
    assert not manifest.get("requirements")
    assert "quality_scale" not in manifest


def test_config_flow_matches_file() -> None:
    """config_flow in the manifest and config_flow.py only exist together."""
    has_file = (INTEGRATION / "config_flow.py").is_file()
    assert _manifest().get("config_flow", False) is has_file


async def test_ha_loads_integration(hass: HomeAssistant) -> None:
    """HA finds VoicePort as a custom integration and loads it. Entries follow with card 09."""
    integration = await async_get_integration(hass, DOMAIN)
    assert not integration.is_built_in
    assert Path(integration.file_path) == INTEGRATION
    assert await async_setup_component(hass, DOMAIN, {})
    assert DOMAIN in hass.config.components
