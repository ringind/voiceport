"""Kopiert die ESPHome-Komponente audio nach components/ und erlaubt sie auf dem Rechner."""

import shutil
from pathlib import Path

import esphome

source = Path(esphome.__file__).parent / "components" / "audio"
target = Path(__file__).parent / "components" / "audio"
shutil.copytree(
    source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__")
)
init = target / "__init__.py"
text = init.read_text()
assert text.count("    cv.only_on_esp32,\n") == 1
assert text.count("async def to_code(config: ConfigType) -> None:\n") == 1
text = text.replace("    cv.only_on_esp32,\n", "")
init.write_text(
    text.replace(
        "async def to_code(config: ConfigType) -> None:\n",
        "async def to_code(config: ConfigType) -> None:\n    return\n",
    )
)
