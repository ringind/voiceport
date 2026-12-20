"""Checks only the test environment, without VoicePort."""

import re
from importlib.metadata import version
from pathlib import Path

from homeassistant.const import __version__
from homeassistant.core import CoreState, HomeAssistant


async def test_empty_hass_starts(hass: HomeAssistant) -> None:
    """An empty HA runs and has no config entries."""
    assert hass.state is CoreState.running
    assert hass.config_entries.async_entries() == []


def test_pinned_version() -> None:
    """Exactly the pinned HA version is installed."""
    text = (Path(__file__).parent / "requirements.in").read_text(encoding="utf-8")
    pinned = re.search(r"^pytest-homeassistant==(\S+)$", text, re.MULTILINE).group(1)
    assert __version__ == version("pytest-homeassistant") == pinned
