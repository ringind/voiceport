# Tests
Testumgebung für HA Core 2026.12.2 (Python 3.14, mindestens 3.14.2). Im Projektstamm mit [uv](https://docs.astral.sh/uv/) ausführen:

```sh
uv venv --python 3.14 .venv
uv pip sync --python .venv --require-hashes tests/requirements.txt
.venv/bin/python -m pytest
```

Grundlage ist [pytest-homeassistant](https://github.com/home-assistant/core/tree/2026.12.2/packages/pytest-homeassistant) aus HA Core (geprüft 2026-12-19). Das frühere `pytest-homeassistant-custom-component` endet bei HA 2026.10.4 und verweist selbst auf dieses Paket. Nicht beide installieren. Helfer importieren: `from pytest_homeassistant.common import MockConfigEntry`. Custom Integrationen sind in `hass` bereits freigeschaltet.

Die CI (`.github/workflows/tests.yml`) führt genau diesen Block aus, ein Test vergleicht beide.

HA-Version wechseln: Zahl in `requirements.in` ändern, dann neu sperren und Umgebung wie oben abgleichen:

```sh
uv pip compile --universal --python-version 3.14.2 --generate-hashes tests/requirements.in -o tests/requirements.txt
```

## Neuestes Home Assistant
Jede Nacht führt die CI (`.github/workflows/beta.yml`) die Tests mit der neuesten Version von HA aus, Betas eingeschlossen, ohne festgelegte Pakete. Dasselbe am Rechner, die normale Umgebung bleibt unberührt:

```sh
uv venv --python 3.14 .venv-beta
uv pip install --python .venv-beta "pytest-homeassistant[bluetooth]>=0b0" "homeassistant>=0b0" pytest-cov
.venv-beta/bin/python -m pytest --deselect tests/test_environment.py::test_pinned_version
```

Schlägt `test_ha_internals.py` oder `test_method_of_home_assistant` fehl, hat HA etwas Internes geändert, das VoicePort nutzt.
