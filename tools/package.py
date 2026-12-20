"""Baut getrennte Archive für Integration und Firmware (Karte 34).

Aufruf im Projektstamm: python tools/package.py [Zielordner, sonst dist]
Entscheidungen: docs/checks.md, „Pakete“. Veröffentlicht nichts.
"""

import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "voiceport"
# Nur diese Dateitypen gehören in die Integration. Anderes bricht den Bau ab.
INTEGRATION_SUFFIXES = {".py", ".json", ".png"}
# Einzeln benannt, damit secrets.yaml, .esphome/ und build/ nie hineingeraten.
FIRMWARE_FILES = (
    "firmware/voiceport.yaml",
    "firmware/dialog.yaml",
    "firmware/dialog.h",
    "firmware/uebergabe.yaml",
    "firmware/components/voiceport_relay/__init__.py",
    "firmware/components/voiceport_relay/media_player.py",
    "firmware/components/voiceport_relay/relay.h",
    "firmware/secrets.example.yaml",
    "firmware/README.md",
    "firmware/audio.md",
    "docs/protocol.md",
)
SECRETS = {
    "privater Schlüssel": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Token (JWT)": rb"eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}",
    "GitHub-Token": rb"gh[pousr]_\w{30,}|github_pat_\w{30,}",
    "signierte URL": rb"authSig=[\w%.-]{10,}",
    "Schlüssel (32 Byte, Base64)": rb"(?<![\w+/=])[A-Za-z0-9+/]{43}=(?![\w=])",
    "WLAN-Passwort im Klartext": rb"(?m)^\s*(?:wifi_)?password:\s*(?!!secret\b|\"beispiel-passwort\"\s*$)\S",
}


def integration_files() -> dict[str, bytes]:
    """Inhalt von custom_components/voiceport ohne Überordner, wie zip_release es verlangt."""
    files = {}
    for path in sorted(INTEGRATION.rglob("*")):
        name = path.relative_to(INTEGRATION)
        if path.is_dir() or "__pycache__" in name.parts or path.name == ".DS_Store":
            continue
        if path.is_symlink() or path.suffix not in INTEGRATION_SUFFIXES:
            raise SystemExit(f"Unerwartete Datei in der Integration: {name}")
        files[name.as_posix()] = path.read_bytes()
    return files | _license()


def firmware_files() -> dict[str, bytes]:
    """Quellen der Firmware in ihren Projektordnern, damit die Verweise stimmen."""
    return {name: (ROOT / name).read_bytes() for name in FIRMWARE_FILES} | _license()


def _license() -> dict[str, bytes]:
    """LICENSE kommt in beide Archive, sobald Daniel eine gewählt hat (Karte 37)."""
    path = ROOT / "LICENSE"
    return {"LICENSE": path.read_bytes()} if path.is_file() else {}


def find_secrets(files: dict[str, bytes]) -> list[str]:
    """Nennt Datei und Art jedes Fundes, nie den Wert."""
    return [
        f"{name}: {kind}"
        for name, content in files.items()
        for kind, pattern in SECRETS.items()
        if re.search(pattern, content)
    ]


def version() -> str:
    """Gemeinsame Version beider Teile."""
    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    firmware = (ROOT / "firmware" / "voiceport.yaml").read_text(encoding="utf-8")
    match = re.search(r'^  voiceport_version: "(.+)"$', firmware, re.MULTILINE)
    if not match or match[1] != manifest["version"]:
        raise SystemExit("Versionen von Integration und Firmware weichen voneinander ab.")
    return manifest["version"]


def build(target: Path) -> list[Path]:
    """Schreibt beide Archive. Gleicher Inhalt ergibt dieselben Bytes."""
    version()
    archives = {
        "voiceport.zip": integration_files(),
        "voiceport-firmware.zip": firmware_files(),
    }
    for files in archives.values():
        if found := find_secrets(files):
            raise SystemExit("Mögliche Zugangsdaten: " + ", ".join(found))
    target.mkdir(parents=True, exist_ok=True)
    for archive, files in archives.items():
        with zipfile.ZipFile(target / archive, "w") as output:
            for name, content in sorted(files.items()):
                info = zipfile.ZipInfo(name)  # fester Zeitstempel
                info.external_attr = 0o644 << 16
                output.writestr(info, content, zipfile.ZIP_DEFLATED)
    return [target / archive for archive in archives]


if __name__ == "__main__":
    for built in build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"):
        print(f"{built} ({built.stat().st_size} Bytes)")
