"""German and English texts are complete and match the code."""

import ast
import json
from pathlib import Path
import re

import pytest
import yaml

from custom_components.voiceport.const import DOMAIN
from custom_components.voiceport.rules import Reply
from custom_components.voiceport.strategy import SkipReason
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

ROOT = Path(__file__).parents[1] / "custom_components/voiceport"
LANGUAGES = ("de", "en")
# Text prefix of each repair flow.
REPAIR_FLOWS = {"CancelButtonRepairFlow": "issues.sonos_cancel_disabled.fix_flow"}


def _flatten(node: dict, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in node.items():
        if isinstance(value, dict):
            result |= _flatten(value, f"{prefix}{key}.")
        else:
            result[prefix + key] = value
    return result


def _load(language: str) -> dict[str, str]:
    path = ROOT / "translations" / f"{language}.json"
    return _flatten(json.loads(path.read_text(encoding="utf-8")))


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"{(\w+)}", text))


def _text(node: ast.AST | None) -> str:
    """Keys must be fixed strings in the code, otherwise they cannot be checked."""
    assert isinstance(node, ast.Constant), ast.dump(node) if node else "missing"
    assert isinstance(node.value, str)
    return node.value


def _used_keys() -> set[str]:
    """Collect the keys used by the code, without form fields."""
    used: set[str] = set()
    for path in ROOT.glob("*.py"):
        for cls in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            # Forms and errors belong to the config flow or options flow.
            section = "config"
            if isinstance(cls, ast.ClassDef):
                section = "options" if "Options" in cls.name else "config"
                section = REPAIR_FLOWS.get(cls.name, section)
                for node in ast.walk(cls):
                    if isinstance(node, ast.Assign):
                        target = node.targets[0]
                        if (
                            isinstance(target, ast.Subscript)
                            and isinstance(target.value, ast.Name)
                            and target.value.id == "errors"
                        ):
                            used.add(f"{section}.error.{_text(node.value)}")
                        if (
                            isinstance(target, ast.Name)
                            and target.id == "_attr_translation_key"
                        ):
                            used.add(f"entity.{path.stem}.{_text(node.value)}.name")
                    if isinstance(node, ast.Call):
                        name = getattr(node.func, "attr", "")
                        words = {word.arg: word.value for word in node.keywords}
                        if name == "async_show_form":
                            step = _text(words.get("step_id"))
                            used |= {
                                f"{section}.step.{step}.{part}"
                                for part in ("title", "description")
                            }
                        if name == "_abort_if_unique_id_configured":
                            used.add(f"{section}.abort.already_configured")
                        if name == "async_abort":
                            used.add(f"{section}.abort.{_text(words.get('reason'))}")
            if isinstance(cls, ast.Call):
                words = {word.arg: word.value for word in cls.keywords}
                if "translation_key" in words:
                    if isinstance(words["translation_key"], ast.JoinedStr):
                        # Only output_check.py, with the name of the reason.
                        assert path.stem == "output_check"
                        used |= {
                            f"exceptions.skip_{reason.name.lower()}.message"
                            for reason in SkipReason
                        }
                        continue
                    key = _text(words["translation_key"])
                    if getattr(cls.func, "attr", "") == "async_create_issue":
                        used.add(f"issues.{key}.title")
                        # Home Assistant shows the form instead of a description.
                        if not ast.literal_eval(words["is_fixable"]):
                            used.add(f"issues.{key}.description")
                    elif getattr(cls.func, "attr", "") == "SelectSelectorConfig":
                        used |= {f"selector.{key}.options.{reply}" for reply in Reply}
                    else:
                        used.add(f"exceptions.{key}.message")
    services = yaml.safe_load((ROOT / "services.yaml").read_text(encoding="utf-8"))
    for service, definition in services.items():
        for path in (service, *(f"{service}.fields.{f}" for f in definition["fields"])):
            used |= {f"services.{path}.name", f"services.{path}.description"}
    return used


@pytest.mark.parametrize("language", LANGUAGES)
def test_used_keys_have_texts(language: str) -> None:
    """Every used key has a text, no text is left over.

    test_config_flow.py and test_options.py check the form fields.
    """
    fields = re.compile(r"^(config|options)\.step\.\w+\.data(_description)?\.")
    texts = {key for key in _load(language) if not fields.match(key)}
    assert texts == _used_keys()


def test_same_keys_and_placeholders() -> None:
    """HA discards texts whose placeholders differ from the English ones."""
    german, english = _load("de"), _load("en")
    assert german.keys() == english.keys()
    for key, text in english.items():
        assert _placeholders(german[key]) == _placeholders(text), key


@pytest.mark.parametrize("language", LANGUAGES)
def test_text_rules(language: str) -> None:
    """Text rules from hassfest, which only checks en.json for custom integrations."""
    for key, text in _load(language).items():
        assert text and text == text.strip(), key
        assert not re.search(r"<[a-zA-Z/!]", text), key
        assert not re.search(r"\w+://|www\.", text), key
        assert not re.search(r"'{\w+}'", text), key
        assert "[%" not in text, key


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_home_assistant_loads_texts(hass: HomeAssistant, language: str) -> None:
    """HA itself delivers the texts of the selected language."""
    texts = _load(language)
    for category in ("config", "options", "entity", "exceptions", "issues", "selector", "services"):
        loaded = await async_get_translations(hass, language, category, {DOMAIN})
        assert loaded == {
            f"component.{DOMAIN}.{key}": text
            for key, text in texts.items()
            if key.startswith(f"{category}.")
        }
