"""Prüft die Dateien, die HACS im Repository verlangt (Karte 31)."""

import json
from pathlib import Path

from awesomeversion import AwesomeVersion
from PIL import Image
import pytest

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "voiceport"


def test_single_integration() -> None:
    """HACS verwaltet nur die erste Integration, also darf es nur eine geben."""
    manifests = (ROOT / "custom_components").glob("*/manifest.json")
    assert [path.parent for path in manifests] == [INTEGRATION]


def test_hacs_json() -> None:
    """Nur bekannte Schlüssel, Name wie im Manifest, gültige Mindestversion."""
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    assert set(hacs) == {"name", "homeassistant"}
    assert hacs["name"] == manifest["name"]
    # Lokales brand/ kennt HA erst ab 2026.3.
    assert AwesomeVersion(hacs["homeassistant"]) >= AwesomeVersion("2026.3.0")


def test_readme_exists() -> None:
    """HACS verlangt eine README im Stamm."""
    assert (ROOT / "README.md").read_text(encoding="utf-8").strip()


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_brand_icon(name: str, size: int) -> None:
    """Symbole sind lesbare, quadratische PNG mit Transparenz."""
    with Image.open(INTEGRATION / "brand" / name) as image:
        image.load()
        assert image.format == "PNG"
        assert image.size == (size, size)
        assert image.mode == "RGBA"
