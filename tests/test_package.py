"""Checks the archives for the integration and the firmware (card 34)."""

import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

from homeassistant.components.marketplace.repositories.base import RepositoryArchive
from homeassistant.components.marketplace.repositories.integration import (
    _check_loadable_manifest,
)
from homeassistant.components.marketplace.utils.validate import REPOSITORY_MANIFEST_VALUES
import pytest

from tools import package

ROOT = Path(__file__).parents[1]

# Runs without the project folder in the search path, so that only the archive can be imported.
IMPORT_ALL = """
import importlib, pkgutil, sys
sys.path.insert(0, sys.argv[1])
import custom_components.voiceport as voiceport
assert voiceport.__file__.startswith(sys.argv[1]), voiceport.__file__
for module in pkgutil.iter_modules(voiceport.__path__):
    importlib.import_module(f"custom_components.voiceport.{module.name}")
    print(module.name)
"""


@pytest.fixture(name="archives")
def archives_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """Freshly built archives: integration, firmware."""
    integration, firmware = package.build(tmp_path / "dist")
    return integration, firmware


def _names(archive: Path) -> set[str]:
    with zipfile.ZipFile(archive) as file:
        assert file.testzip() is None
        names = file.namelist()
    assert len(names) == len(set(names))
    return set(names)


def _assert_importable(config: Path) -> None:
    """Import every module from config in its own process."""
    integration = config / "custom_components" / "voiceport"
    _check_loadable_manifest(integration, "voiceport")
    result = subprocess.run(
        [sys.executable, "-I", "-c", IMPORT_ALL, str(config)],
        cwd=config,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    expected = {path.stem for path in integration.glob("*.py")} - {"__init__"}
    assert set(result.stdout.split()) == expected


def test_integration_archive(archives: tuple[Path, Path]) -> None:
    """The archive contains exactly the runtime files, without a parent folder."""
    source = package.INTEGRATION
    expected = {
        path.relative_to(source).as_posix()
        for path in source.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    names = _names(archives[0]) - {"LICENSE"}
    assert names == expected - {".DS_Store"}
    assert {"manifest.json", "__init__.py", "brand/icon.png"} <= names


def test_firmware_archive(archives: tuple[Path, Path]) -> None:
    """Only sources and docs. Included files and links are present."""
    names = _names(archives[1]) - {"LICENSE"}
    assert names == set(package.FIRMWARE_FILES)
    assert "firmware/secrets.yaml" not in names
    with zipfile.ZipFile(archives[1]) as file:
        for name in names:
            if name.endswith(".flac"):
                continue
            text = file.read(name).decode()
            links = re.findall(r"!include (\S+)", text)
            links += re.findall(r"file: (sounds/\S+)", text)
            links += re.findall(r"includes: \[(.+)\]", text)
            if name.endswith(".md"):
                links += re.findall(r"\]\((?!https?://|#)([^)#]+)", text)
            for link in links:
                path = (ROOT / name).parent / link
                assert path.resolve().relative_to(ROOT).as_posix() in names | {"LICENSE"}, (name, link)


def test_firmware_archive_has_whole_component() -> None:
    """No file of our own ESPHome component is missing in the archive."""
    files = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "firmware" / "components").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert files and files <= set(package.FIRMWARE_FILES)


def test_separate(archives: tuple[Path, Path]) -> None:
    """No part contains files of the other."""
    integration, firmware = map(_names, archives)
    assert not any("firmware" in name for name in integration)
    assert not any("custom_components" in name for name in firmware)


def test_integration_imports_without_firmware(
    archives: tuple[Path, Path], tmp_path: Path
) -> None:
    """Unpacked as with zip_release, every module can be imported without the firmware."""
    target = tmp_path / "config" / "custom_components" / "voiceport"
    with zipfile.ZipFile(archives[0]) as file:
        file.extractall(target)
    _assert_importable(tmp_path / "config")


def test_marketplace_takes_only_integration(tmp_path: Path) -> None:
    """Without zip_release the Marketplace cuts the integration out of the repository archive."""
    source = tmp_path / "repository.zip"
    files = {f"custom_components/voiceport/{n}": c for n, c in package.integration_files().items()}
    files |= package.firmware_files()
    files["hacs.json"] = (ROOT / "hacs.json").read_bytes()
    with zipfile.ZipFile(source, "w") as file:
        for name, content in files.items():
            file.writestr(f"ringind-voiceport-0000000/{name}", content)
    target = tmp_path / "config" / "custom_components" / "voiceport"
    target.mkdir(parents=True)
    RepositoryArchive(source.read_bytes()).extract_directory(
        "custom_components/voiceport", str(target)
    )
    installed = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    assert installed == set(package.integration_files())
    _assert_importable(tmp_path / "config")


def test_marketplace_reads_hacs_json() -> None:
    """The Marketplace knows every key in hacs.json and accepts the value."""
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    for key, value in hacs.items():
        assert REPOSITORY_MANIFEST_VALUES[key](value) == value


def test_reproducible(archives: tuple[Path, Path], tmp_path: Path) -> None:
    """Two runs give the same bytes."""
    for first, second in zip(archives, package.build(tmp_path / "again"), strict=True):
        assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize(
    "content",
    [
        "-----BEGIN RSA PRIVATE KEY-----",
        "eyJ" + "a" * 20 + "." + "b" * 20 + "." + "c" * 20,
        "ghp_" + "a" * 36,
        "/api/tts_proxy/x.mp3?authSig=" + "a" * 20,
        'key: "' + "A" * 43 + '="',
        'wifi_password: "geheim"',
        "  password: geheim",
    ],
)
def test_secrets_are_found(content: str) -> None:
    """The search detects credentials and does not name the value."""
    found = package.find_secrets({"datei": content.encode()})
    assert len(found) == 1
    assert content not in found[0]


def test_build_stops_on_secret(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No archive is created when something is found."""
    monkeypatch.setattr(package, "firmware_files", lambda: {"x": b'wifi_password: "geheim"'})
    with pytest.raises(SystemExit, match="credentials"):
        package.build(tmp_path / "dist")
    assert not (tmp_path / "dist").exists()


def test_unexpected_file_stops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A foreign file in the integration folder aborts the build."""
    (tmp_path / "secrets.yaml").write_text("x")
    monkeypatch.setattr(package, "INTEGRATION", tmp_path)
    with pytest.raises(SystemExit, match="secrets.yaml"):
        package.integration_files()


def test_same_version() -> None:
    """Integration and firmware have the same version."""
    assert package.version()
