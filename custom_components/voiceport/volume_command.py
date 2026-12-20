"""Repeat volume commands that met lowered music, see docs/checks.md "Volume commands".

"Quieter" is carried out right after the question, often before the player reports its
old volume again. Home Assistant then calculates from the lowered volume, or the command
is lost because the old volume is set after it. So the command is applied once more, to
the old volume. Neither the player nor the intents of Home Assistant are changed.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .strategy import MUSIC_ASSISTANT

_LOGGER = logging.getLogger(__name__)

# Names of the intents. Assistants can put a prefix and "__" in front.
SET_VOLUME = "HassSetVolume"
SET_VOLUME_RELATIVE = "HassSetVolumeRelative"
# Commands whose result is still open. An assistant can be cancelled before it.
MAX_OPEN = 16


@dataclass(frozen=True, slots=True)
class VolumeCommand:
    """A volume command that Home Assistant has carried out."""

    # Two entries with the same player see the same command.
    command_id: str
    # Volume from 0 to 1, or change of it. None for a single step.
    level: float | None = None
    change: float | None = None
    # Direction of a single step, whose size only the player knows.
    step_up: bool | None = None


def parse_command(
    command_id: str, name: str, args: dict[str, Any]
) -> VolumeCommand | None:
    """Return the command of a tool call, or None if it is another one."""
    name = name.rpartition("__")[2]
    try:
        if name == SET_VOLUME:
            level = int(args["volume_level"]) / 100
            return VolumeCommand(command_id, level=min(1.0, max(0.0, level)))
        if name == SET_VOLUME_RELATIVE:
            step = args["volume_step"]
            if step in ("up", "down"):
                return VolumeCommand(command_id, step_up=step == "up")
            return VolumeCommand(command_id, change=int(step) / 100)
    except (KeyError, TypeError, ValueError):
        _LOGGER.debug("Volume command not readable")
    return None


@callback
def async_is_same_speaker(hass: HomeAssistant, target: str, player: str) -> bool:
    """Whether a command for one entity changes the volume of the other.

    A speaker in Music Assistant often has a second entity from its own integration.
    Music Assistant adopts the unique ID of it, for example with Sonos.
    """
    if target == player:
        return True
    registry = er.async_get(hass)
    first, second = registry.async_get(target), registry.async_get(player)
    return (
        first is not None
        and second is not None
        and first.domain == second.domain
        and first.unique_id == second.unique_id
        and MUSIC_ASSISTANT in (first.platform, second.platform)
    )


@callback
def async_listen_for_commands(
    hass: HomeAssistant, player: str, on_command: Callable[[VolumeCommand], None]
) -> Callable[[], None]:
    """Pass on volume commands for the player after they were carried out.

    Reads the chat log, in which both Home Assistant and language models record their
    actions. If an update changes it, commands are no longer repeated.
    """
    try:
        # Not at the top, so that a change there cannot break the integration.
        from homeassistant.components.conversation.chat_log import (  # noqa: PLC0415
            async_subscribe_chat_logs,
        )
    except ImportError:
        _LOGGER.debug("Chat log not available")
        return lambda: None

    commands: dict[str, VolumeCommand] = {}

    def _handle(content: dict[str, Any]) -> None:
        for call in content.get("tool_calls") or ():
            if command := parse_command(call.id, call.tool_name, call.tool_args):
                commands[call.id] = command
                if len(commands) > MAX_OPEN:
                    del commands[next(iter(commands))]
        if content["role"] != "tool_result":
            return
        if (command := commands.pop(content["tool_call_id"], None)) is None:
            return
        targets = content["result"]["data"]["data"]["success"]
        if any(async_is_same_speaker(hass, target["id"], player) for target in targets):
            on_command(command)

    @callback
    def _async_changed(
        _conversation_id: str, _event: str, data: dict[str, Any]
    ) -> None:
        try:
            if "content" in data:
                _handle(data["content"])
        except (AttributeError, KeyError, TypeError) as err:
            # Runs inside the assistant, so nothing may be raised here.
            _LOGGER.debug("Chat log not readable: %s", type(err).__name__)

    return async_subscribe_chat_logs(hass, _async_changed)
