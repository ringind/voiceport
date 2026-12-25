"""Checks in the source of Home Assistant that the internals VoicePort reads still exist (T1).

From the source text, because the test environment lacks the requirements of these
integrations. The other tests use fakes and would not notice a change. The method used
by wake_words.py is checked in test_wake_words.py.
"""

import ast
from pathlib import Path

import homeassistant
import pytest

from custom_components.voiceport import rules, volume_command

ROOT = Path(homeassistant.__file__).parent


def _names(path: str) -> set[str]:
    """Return every name, attribute and text in a file or an integration."""
    source = ROOT / path
    names: set[str] = set()
    for file in [source] if source.is_file() else source.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                names.add(node.value)
            elif isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names.add(node.name)
    return names


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (
            "components/assist_pipeline",
            {
                rules.PIPELINE_DATA,
                "pipeline_debug",
                "events",
                "run-start",
                "tts_output",
                "url",
                "intent-end",
                "intent_output",
                "processed_locally",
            },
        ),
        (
            "components/conversation/models.py",
            {"response", "continue_conversation"},
        ),
        (
            "helpers/intent.py",
            {"card", "speech", "plain", "error_code", "response_type", "data", "code", "success", "failed"}
            | {"error", "action_done", "no_intent_match"},
        ),
        (
            "components/conversation/chat_log.py",
            {"async_subscribe_chat_logs", "content", "role", "tool_result"}
            | {"tool_calls", "tool_call_id", "result"},
        ),
        # pardon.py
        (
            "components/conversation/agent_manager.py",
            {"get_agent_manager", "register_trigger", "async_converse"},
        ),
        ("components/conversation/models.py", {"device_id", "agent_id", "language"}),
        ("helpers/llm.py", {"id", "tool_name", "tool_args"}),
        (
            "components/media_player",
            {volume_command.SET_VOLUME, volume_command.SET_VOLUME_RELATIVE}
            | {"volume_level", "volume_step", "up", "down"},
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_names_exist(path: str, expected: set[str]) -> None:
    """If a name is missing, the module that reads it silently does nothing."""
    assert expected - _names(path) == set()
