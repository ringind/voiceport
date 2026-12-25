"""Build separate archives for the integration and the firmware (card 34).

Run in the project root: python tools/package.py [target folder, otherwise dist]
Decisions: docs/checks.md, "Packages". Publishes nothing.
"""

import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "voiceport"
# Only these file types belong in the integration. Anything else aborts the build.
INTEGRATION_SUFFIXES = {".py", ".json", ".png"}
# By name, so that secrets.yaml never gets in.
INTEGRATION_FILES = {"services.yaml"}
# Named individually so that secrets.yaml, .esphome/ and build/ never get in.
FIRMWARE_FILES = (
    "firmware/voiceport.yaml",
    "firmware/voiceport.factory.yaml",
    "firmware/core.yaml",
    "firmware/dialog.yaml",
    "firmware/dialog.h",
    "firmware/uebergabe.yaml",
    "firmware/components/voiceport_relay/__init__.py",
    "firmware/components/voiceport_relay/media_player.py",
    "firmware/components/voiceport_relay/relay.h",
    "firmware/secrets.example.yaml",
    "firmware/licenses/XMOS.rst",
    "firmware/sounds/listening.flac",
    "firmware/sounds/make.py",
    "firmware/README.md",
    "firmware/audio.md",
    "docs/protocol.md",
)
SECRETS = {
    "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Token (JWT)": rb"eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}",
    "GitHub token": rb"gh[pousr]_\w{30,}|github_pat_\w{30,}",
    "signed URL": rb"authSig=[\w%.-]{10,}",
    "key (32 bytes, Base64)": rb"(?<![\w+/=])[A-Za-z0-9+/]{43}=(?![\w=])",
    "Wi-Fi password in plain text": rb"(?m)^\s*(?:wifi_)?password:\s*(?!!secret\b|\"example-password\"\s*$)\S",
}


def integration_files() -> dict[str, bytes]:
    """Content of custom_components/voiceport without a parent folder, as zip_release requires."""
    files = {}
    for path in sorted(INTEGRATION.rglob("*")):
        name = path.relative_to(INTEGRATION)
        if path.is_dir() or "__pycache__" in name.parts or path.name == ".DS_Store":
            continue
        if path.is_symlink() or (
            path.suffix not in INTEGRATION_SUFFIXES
            and name.as_posix() not in INTEGRATION_FILES
        ):
            raise SystemExit(f"Unexpected file in the integration: {name}")
        files[name.as_posix()] = path.read_bytes()
    return files | _license()


def firmware_files() -> dict[str, bytes]:
    """Sources of the firmware in their project folders, so that the links are correct."""
    return {name: (ROOT / name).read_bytes() for name in FIRMWARE_FILES} | _license()


def _license() -> dict[str, bytes]:
    """LICENSE goes into both archives once Daniel has chosen one (card 37)."""
    path = ROOT / "LICENSE"
    return {"LICENSE": path.read_bytes()} if path.is_file() else {}


def find_secrets(files: dict[str, bytes]) -> list[str]:
    """Name file and kind of every hit, never the value."""
    return [
        f"{name}: {kind}"
        for name, content in files.items()
        for kind, pattern in SECRETS.items()
        if re.search(pattern, content)
    ]


def version() -> str:
    """Shared version of both parts."""
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    firmware = (ROOT / "firmware" / "core.yaml").read_text(encoding="utf-8")
    match = re.search(r'^  voiceport_version: "(.+)"$', firmware, re.MULTILINE)
    if not match or match[1] != manifest["version"]:
        raise SystemExit("Versions of integration and firmware differ.")
    return manifest["version"]


def build(target: Path) -> list[Path]:
    """Write both archives. The same content gives the same bytes."""
    version()
    archives = {
        "voiceport.zip": integration_files(),
        "voiceport-firmware.zip": firmware_files(),
    }
    for files in archives.values():
        if found := find_secrets(files):
            raise SystemExit("Possible credentials: " + ", ".join(found))
    target.mkdir(parents=True, exist_ok=True)
    for archive, files in archives.items():
        with zipfile.ZipFile(target / archive, "w") as output:
            for name, content in sorted(files.items()):
                info = zipfile.ZipInfo(name)  # fixed timestamp
                info.external_attr = 0o644 << 16
                output.writestr(info, content, zipfile.ZIP_DEFLATED)
    return [target / archive for archive in archives]


if __name__ == "__main__":
    for built in build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"):
        print(f"{built} ({built.stat().st_size} bytes)")
