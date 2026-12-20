"""Checks the files that HACS requires in the repository (card 31)."""

import json
from pathlib import Path

from awesomeversion import AwesomeVersion
from PIL import Image
import pytest

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "voiceport"


def test_single_integration() -> None:
    """HACS only manages the first integration, so there may only be one."""
    manifests = (ROOT / "custom_components").glob("*/manifest.json")
    assert [path.parent for path in manifests] == [INTEGRATION]


def test_hacs_json() -> None:
    """Only known keys, name as in the manifest, valid minimum version."""
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    assert set(hacs) == {"name", "homeassistant"}
    assert hacs["name"] == manifest["name"]
    # HA only supports a local brand/ from 2026.3.
    assert AwesomeVersion(hacs["homeassistant"]) >= AwesomeVersion("2026.3.0")


def test_readme_exists() -> None:
    """HACS requires a README in the root."""
    assert (ROOT / "README.md").read_text(encoding="utf-8").strip()


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_brand_icon(name: str, size: int) -> None:
    """Icons are readable, square PNGs with transparency."""
    with Image.open(INTEGRATION / "brand" / name) as image:
        image.load()
        assert image.format == "PNG"
        assert image.size == (size, size)
        assert image.mode == "RGBA"
