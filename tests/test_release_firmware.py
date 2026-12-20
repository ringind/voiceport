"""Checks the preparation of the published firmware (D1)."""

import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

import pytest

from tools import package, release_firmware as release

ROOT = Path(__file__).parents[1]
VERSION = package.version()
IMAGE = (
    b"\xe9" + bytes(11) + b"\x09\x00" + b"Nabu Casa.Home Assistant Voice PE\0" + VERSION.encode()
)


def _includes(name: str) -> set[str]:
    text = (ROOT / "firmware" / name).read_text(encoding="utf-8")
    found = {name}
    for file in re.findall(r"!include (\S+)", text):
        found |= _includes(file)
    return found


def test_public_config_is_complete() -> None:
    """Every included file is checked for credentials, voiceport.yaml is not among them."""
    assert _includes("voiceport.factory.yaml") == set(release.PUBLIC_CONFIG)
    release.check_config()


@pytest.mark.parametrize("line", ["  ssid: home", "  password: !secret x", "api_key: !secret y"])
def test_credentials_in_config_stop(
    line: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wi-Fi credentials or !secret in the public configuration abort."""
    for name in release.PUBLIC_CONFIG:
        (tmp_path / name).write_text("# !secret in a comment is fine\n")
    monkeypatch.setattr(release, "FIRMWARE", tmp_path)
    release.check_config()
    (tmp_path / "core.yaml").write_text(f"wifi:\n{line}\n")
    with pytest.raises(SystemExit, match=r"core\.yaml"):
        release.check_config()


@pytest.fixture(name="secrets")
def secrets_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Own credentials as after building voiceport.yaml locally."""
    (tmp_path / "secrets.yaml").write_text('wifi_ssid: "My Wi-Fi"\nwifi_password: hunter22\n')
    monkeypatch.setattr(release, "FIRMWARE", tmp_path)


@pytest.mark.usefixtures("secrets")
def test_image_with_credentials_stops() -> None:
    """An image with the local credentials is rejected, without naming them."""
    release.check_image(IMAGE, VERSION)
    for value in (b"My Wi-Fi", b"hunter22"):
        with pytest.raises(SystemExit) as error:
            release.check_image(IMAGE + value, VERSION)
        assert value.decode() not in str(error.value)


def test_short_wifi_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A short Wi-Fi name inside another word is no hit, as a complete string it is."""
    (tmp_path / "secrets.yaml").write_text('wifi_ssid: "home"\n')
    monkeypatch.setattr(release, "FIRMWARE", tmp_path)
    release.check_image(IMAGE + b"\0homepage\0", VERSION)
    with pytest.raises(SystemExit, match="wifi_ssid"):
        release.check_image(IMAGE + b"\0home\0", VERSION)


def test_image_with_example_values_stops() -> None:
    """The self-built variant of the CI can never be published by mistake."""
    with pytest.raises(SystemExit, match="wifi_ssid"):
        release.check_image(IMAGE + b"example-wifi", VERSION)


@pytest.mark.parametrize("image", [b"", IMAGE.replace(b"\x09", b"\x00"), IMAGE[:-1]])
def test_wrong_image_stops(image: bytes) -> None:
    """Empty, for another chip or another version."""
    with pytest.raises(SystemExit):
        release.check_image(image, VERSION)


def _tools() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name in (
            "package/dist/web/install-button.js",
            "package/LICENSE",
            "package/dist/other.js",
            "../evil.js",
        ):
            tar.addfile(tarfile.TarInfo(name), io.BytesIO())
    return buffer.getvalue()


def test_site(tmp_path: Path) -> None:
    """The page is complete, loads nothing from elsewhere and the manifest fits the image."""
    site = tmp_path / "site"
    release.write_site(site, VERSION, IMAGE, "licenses", _tools())
    names = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    assert names == {
        "index.html",
        "manifest.json",
        release.IMAGE,
        "licenses.txt",
        "esp-web-tools/install-button.js",
        "esp-web-tools/LICENSE",
    }
    page = (site / "index.html").read_text(encoding="utf-8")
    assert "{{" not in page
    assert VERSION in page
    for source in re.findall(r'(?:src|manifest)="([^"]+)"', page):
        assert (site / source).is_file()
    manifest = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == VERSION
    assert manifest["new_install_prompt_erase"] is True
    (build,) = manifest["builds"]
    assert build["chipFamily"] == "ESP32-S3"
    assert [(p["path"], p["offset"]) for p in build["parts"]] == [(release.IMAGE, 0)]


def _git(path: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-C", str(path), *args],
        check=True,
        capture_output=True,
    )


def test_source_and_licenses(tmp_path: Path) -> None:
    """Sources contain the generated code and the base, but no build output and no Git data."""
    esphome = tmp_path / ".esphome"
    base = esphome / "packages" / "abc"
    (base / "sounds").mkdir(parents=True)
    (base / "LICENSE").write_text("GPL text")
    (base / "sounds" / "LICENSE.md").write_text("CC BY 4.0")
    _git(base, "init")
    _git(base, "add", ".")
    _git(base, "commit", "-m", "x", "--no-gpg-sign")
    build = esphome / "build" / "home-assistant-voice"
    (build / "src").mkdir(parents=True)
    (build / "src" / "main.cpp").write_text("int main;")
    (build / "build").mkdir()
    (build / "build" / "x.o").write_text("")
    lib = build / "managed_components" / "lib"
    lib.mkdir(parents=True)
    (lib / "LICENSE").write_text("Lib license")
    idf = tmp_path / "idf"
    idf.mkdir()
    (idf / "LICENSE").write_text("Apache")

    target = tmp_path / "source.tar.gz"
    release.write_source(target, build, "v6.1.1")
    with tarfile.open(target) as tar:
        names = {n.removeprefix("voiceport-firmware-source/") for n in tar.getnames()}
    assert {"README.txt", "voiceport/firmware/core.yaml", "project/src/main.cpp"} <= names
    assert any(re.fullmatch(r"checkouts/[0-9a-f]+/sounds/LICENSE\.md", n) for n in names)
    assert not any("/.git/" in n or n.startswith("project/build/") for n in names)
    assert not any(n.endswith("secrets.yaml") for n in names)

    project = {
        "idf_path": str(idf),
        "git_revision": "v6.1.1",
        "build_component_info": {"lib": {"dir": str(lib)}},
    }
    text = release.licenses(build, project)
    for part in ("GPL text", "CC BY 4.0", "Lib license", "Apache", "XMOS PUBLIC LICENCE"):
        assert part in text


def test_esphome_version() -> None:
    """The source archive names the ESPHome version with which the image is built."""
    workflow = (ROOT / ".github" / "workflows" / "firmware.yml").read_text(encoding="utf-8")
    (version,) = set(re.findall(r"esphome==([\d.]+)", workflow))
    source = (ROOT / "tools" / "release_firmware.py").read_text(encoding="utf-8")
    assert f"esphome/esphome/tree/{version}" in source
