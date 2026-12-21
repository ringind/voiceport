# Tests
Test environment for HA Core 2026.12.2 (Python 3.14, at least 3.14.2). Run in the project root with [uv](https://docs.astral.sh/uv/):

```sh
uv venv --python 3.14 .venv
uv pip sync --python .venv --require-hashes tests/requirements.txt
.venv/bin/python -m pytest
```

It is based on [pytest-homeassistant](https://github.com/home-assistant/core/tree/2026.12.2/packages/pytest-homeassistant) from HA Core (checked 2026-12-19). The earlier `pytest-homeassistant-custom-component` ends at HA 2026.10.4 and itself refers to this package. Do not install both. Import helpers with `from pytest_homeassistant.common import MockConfigEntry`. Custom integrations are already enabled in `hass`.

CI (`.github/workflows/tests.yml`) runs exactly this block, and a test compares the two.

To change the HA version, change the number in `requirements.in`, then lock again and sync the environment as above:

```sh
uv pip compile --universal --python-version 3.14.2 --generate-hashes tests/requirements.in -o tests/requirements.txt
```

## Newest Home Assistant
Every night, CI (`.github/workflows/beta.yml`) runs the tests with the newest version of HA, betas included, without pinned packages. The same on your computer, the normal environment stays as it is:

```sh
uv venv --python 3.14 .venv-beta
uv pip install --python .venv-beta "pytest-homeassistant[bluetooth]>=0b0" "homeassistant>=0b0" pytest-cov
.venv-beta/bin/python -m pytest --deselect tests/test_environment.py::test_pinned_version
```

If `test_ha_internals.py` or `test_method_of_home_assistant` fails, HA has changed something internal that VoicePort uses.
