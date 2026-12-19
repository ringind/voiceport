"""Deutsche und englische Texte sind vollständig und passen zum Code."""

import ast
import json
from pathlib import Path
import re

import pytest

from custom_components.voiceport.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

ROOT = Path(__file__).parents[1] / "custom_components/voiceport"
LANGUAGES = ("de", "en")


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
    """Schlüssel müssen als feste Texte im Code stehen, sonst unprüfbar."""
    assert isinstance(node, ast.Constant), ast.dump(node) if node else "fehlt"
    assert isinstance(node.value, str)
    return node.value


def _used_keys() -> set[str]:
    """Sammelt die Schlüssel, die der Code verwendet, ohne Formularfelder."""
    used: set[str] = set()
    for path in ROOT.glob("*.py"):
        for cls in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            # Formulare und Fehler gehören zum Config Flow oder Options Flow.
            section = "config"
            if isinstance(cls, ast.ClassDef):
                section = "options" if "Options" in cls.name else "config"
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
                    key = _text(words["translation_key"])
                    if getattr(cls.func, "attr", "") == "async_create_issue":
                        used |= {f"issues.{key}.title", f"issues.{key}.description"}
                    else:
                        used.add(f"exceptions.{key}.message")
    return used


@pytest.mark.parametrize("language", LANGUAGES)
def test_used_keys_have_texts(language: str) -> None:
    """Jeder verwendete Schlüssel hat einen Text, kein Text ist übrig.

    Die Formularfelder prüfen test_config_flow.py und test_options.py.
    """
    fields = re.compile(r"^(config|options)\.step\.\w+\.data(_description)?\.")
    texts = {key for key in _load(language) if not fields.match(key)}
    assert texts == _used_keys()


def test_same_keys_and_placeholders() -> None:
    """HA verwirft Texte, deren Platzhalter vom Englischen abweichen."""
    german, english = _load("de"), _load("en")
    assert german.keys() == english.keys()
    for key, text in english.items():
        assert _placeholders(german[key]) == _placeholders(text), key


@pytest.mark.parametrize("language", LANGUAGES)
def test_text_rules(language: str) -> None:
    """Textregeln aus hassfest, das bei Custom Integrationen nur en.json prüft."""
    for key, text in _load(language).items():
        assert text and text == text.strip(), key
        assert not re.search(r"<[a-zA-Z/!]", text), key
        assert not re.search(r"\w+://|www\.", text), key
        assert not re.search(r"'{\w+}'", text), key
        assert "[%" not in text, key


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_home_assistant_loads_texts(hass: HomeAssistant, language: str) -> None:
    """HA selbst liefert die Texte der gewählten Sprache aus."""
    texts = _load(language)
    for category in ("config", "options", "entity", "exceptions", "issues"):
        loaded = await async_get_translations(hass, language, category, {DOMAIN})
        assert loaded == {
            f"component.{DOMAIN}.{key}": text
            for key, text in texts.items()
            if key.startswith(f"{category}.")
        }
