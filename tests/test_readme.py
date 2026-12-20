"""Gleicht die Installationsanleitung mit Projekt und HA ab (Karte 33)."""

import json
from pathlib import Path
import re

import pytest

from custom_components.voiceport.const import EVENT_TTS

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
FIRMWARE_README = (ROOT / "firmware" / "README.md").read_text(encoding="utf-8")


def _json(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _anchors(text: str) -> set[str]:
    """Bildet die Anker wie GitHub: klein, ohne Satzzeichen, Leerzeichen als Bindestrich."""
    return {
        re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        for title in re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    }


def test_links() -> None:
    """Jeder Verweis im Projekt führt zu einer Datei und einem Abschnitt."""
    links = re.findall(r"\]\((?!https?://)([^)]+)\)", README)
    assert links
    for link in links:
        name, _, anchor = link.partition("#")
        path = ROOT / (name or "README.md")
        assert path.is_file(), link
        if anchor:
            assert anchor in _anchors(path.read_text(encoding="utf-8")), link


@pytest.mark.parametrize(
    "title",
    [
        "Installation",
        "Rechte und Datenschutz",
        "Welche Player funktionieren",
        "Zurück zur Original-Firmware",
        "Deinstallation",
    ],
)
def test_sections(title: str) -> None:
    """Die Abschnitte aus Karte 33 sind vorhanden."""
    assert f"\n## {title}\n" in README


def test_names_and_versions() -> None:
    """Version, Repository, Ereignis und Oberflächentexte entsprechen dem Code."""
    manifest = _json("custom_components/voiceport/manifest.json")
    german = _json("custom_components/voiceport/translations/de.json")
    assert f"Version {manifest['version'].rpartition('.')[0]}, " in README
    assert f"Home Assistant ab {_json('hacs.json')['homeassistant']}" in README
    assert f"`{manifest['documentation']}`" in README
    assert f"- {EVENT_TTS}\n" in README
    assert f"**{german['entity']['number']['speech_volume']['name']}**" in README
    assert f"**{german['options']['step']['init']['data']['media_player']}**" in README


def test_firmware_commands() -> None:
    """Prüf- und Baubefehl sind dieselben wie in der Firmware-Doku."""
    for command in ("config", "compile"):
        line = f"uvx --python 3.13 --from esphome==2026.12.1 esphome {command} voiceport.yaml"
        assert line in README
        assert line in FIRMWARE_README
