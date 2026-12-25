"""Compares the installation guide with the project and HA, in both languages (card 33)."""

import json
from pathlib import Path
import re

import pytest

from custom_components.voiceport.const import EVENT_TTS

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
README_DE = (ROOT / "README.de.md").read_text(encoding="utf-8")
DOCS = [
    *ROOT.glob("*.md"),
    *(ROOT / "docs").rglob("*.md"),
    *(ROOT / "steps").glob("*.md"),
    *(ROOT / "firmware").glob("*.md"),
    *(ROOT / "tests").glob("*.md"),
]


def _json(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _anchors(text: str) -> set[str]:
    """Build the anchors like GitHub: lowercase, no punctuation, spaces as hyphens."""
    return {
        re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        for title in re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    }


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links(doc: Path) -> None:
    """Every link within the project leads to a file and a section."""
    for link in re.findall(r"\]\((?!https?://)([^)]+)\)", doc.read_text(encoding="utf-8")):
        name, _, anchor = link.partition("#")
        path = doc.parent / name if name else doc
        assert path.is_file(), link
        if anchor:
            assert anchor in _anchors(path.read_text(encoding="utf-8")), link


@pytest.mark.parametrize(
    "title",
    [
        "In short",
        "What makes VoicePort special",
        "Limits",
        "Spoken, a sound or silent",
        "Alternatives",
        "Questions and answers",
        "Installation",
        "Permissions and privacy",
        "Which players work",
        "Back to the original firmware",
        "Uninstalling",
    ],
)
def test_sections(title: str) -> None:
    """The sections from card 33 are present."""
    assert f"\n## {title}\n" in README


def test_languages_match() -> None:
    """Both guides link to each other and have the same structure and code blocks."""
    assert "(README.de.md)" in README
    assert "(README.md)" in README_DE
    levels = [re.findall(r"^#+(?= )", text, re.MULTILINE) for text in (README, README_DE)]
    assert levels[0] == levels[1]
    shell = [re.findall(r"```sh\n(.*?)```", text, re.DOTALL) for text in (README, README_DE)]
    assert shell[0] == shell[1]


@pytest.mark.parametrize(
    ("readme", "short", "limits"),
    [(README, "In short", "Limits"), (README_DE, "Kurzfassung", "Grenzen")],
    ids=["en", "de"],
)
def test_short_version_and_limits(readme: str, short: str, limits: str) -> None:
    """The short version is the first section, the limits are one table (D2)."""
    sections = re.split(r"^## ", readme, flags=re.MULTILINE)
    assert sections[1].startswith(f"{short}\n")
    (section,) = [s for s in sections if s.startswith(f"{limits}\n")]
    lines = section.strip().splitlines()[1:]
    assert len(lines) > 10
    assert all(re.fullmatch(r"\| .+ \| .+ \|", line) for line in lines)


def test_limits_match() -> None:
    """Both tables have the same number of rows."""
    rows = [len(re.findall(r"^\| ", text, re.MULTILINE)) for text in (README, README_DE)]
    assert rows[0] == rows[1]


def test_installer_link() -> None:
    """Both guides lead to the web installer, and the page leads back to the guides."""
    link = "(https://ringind.github.io/voiceport/)"
    assert link in README and link in README_DE
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    base = "https://github.com/ringind/voiceport"
    for anchor in re.findall(rf'"{base}#([^"]+)"', page):
        assert anchor in _anchors(README)
    for anchor in re.findall(rf'"{base}/blob/main/README\.de\.md#([^"]+)"', page):
        assert anchor in _anchors(README_DE)


@pytest.mark.parametrize(
    ("readme", "language", "minimum"),
    [
        (README, "en", "Home Assistant {} or later"),
        (README_DE, "de", "Home Assistant ab {}"),
    ],
    ids=["en", "de"],
)
def test_names_and_versions(readme: str, language: str, minimum: str) -> None:
    """Version, repository, event and UI texts match the code."""
    manifest = _json("custom_components/voiceport/manifest.json")
    texts = _json(f"custom_components/voiceport/translations/{language}.json")
    options = texts["options"]["step"]["init"]["data"]
    assert f"Version {manifest['version'].rpartition('.')[0]}, " in readme
    assert minimum.format(_json("hacs.json")["homeassistant"]) in readme
    assert f"`{manifest['documentation']}`" in readme
    assert f"- {EVENT_TTS}\n" in readme
    assert f"**{texts['entity']['number']['speech_volume']['name']}**" in readme
    assert f"**{options['media_player']}**" in readme
    assert f"**{options['duck_music']}**" in readme
    for option in set(options) - {"media_player", "duck_music"}:
        assert f"**{options[option]}**" in readme, option
    for platform, key in (("select", "output_player"), ("button", "test_output")):
        assert f"**{texts['entity'][platform][key]['name']}**" in readme


@pytest.mark.parametrize("folder", ["firmware", "docs/de/firmware"])
def test_firmware_commands(folder: str) -> None:
    """The check and build commands are the same as in the firmware docs."""
    firmware = (ROOT / folder / "README.md").read_text(encoding="utf-8")
    for command in ("config", "compile"):
        line = f"uvx --python 3.13 --from esphome==2026.12.2 esphome {command} voiceport.yaml"
        assert line in README
        assert line in firmware


def test_every_doc_in_both_languages() -> None:
    """Every English document has a German version with the same sections (Daniel, 2026-12-20)."""
    english = [
        path
        for folder in ("docs", "steps", "firmware", "tests")
        for path in (ROOT / folder).glob("*.md")
    ]
    for path in [*english, *(ROOT / f"{n}.md" for n in ("ARCHITECTURE", "CHANGELOG", "ROADMAP"))]:
        name = path.relative_to(ROOT / "docs" if path.parent.name == "docs" else ROOT)
        german = ROOT / "docs" / "de" / name
        assert german.is_file(), name
        count = [
            len(re.findall(r"^##+ ", p.read_text(encoding="utf-8"), re.MULTILINE))
            for p in (path, german)
        ]
        assert count[0] == count[1], name
