"""Decide whether a response is spoken, see docs/checks.md "Response rules".

Home Assistant only sends the text to the Voice PE, not what the assistant did. This
reads it from the events of the last pipeline runs that Home Assistant keeps for its
debug view. Nothing is changed there. If they are missing or look different after an
update, every response is spoken.
"""

import logging
from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from homeassistant.core import HomeAssistant, callback
from yarl import URL

from .const import CONF_CONFIRMATION, CONF_NOT_UNDERSTOOD
from .sounds import Sound

_LOGGER = logging.getLogger(__name__)

# Key of the assist_pipeline integration in hass.data.
PIPELINE_DATA = "assist_pipeline"

# Card of an intent that asks for no response, for example from intent_script.
CARD_TYPE = "voiceport"
CARD_SILENT = "silent"


class Reply(StrEnum):
    """What the user wants to hear instead of a kind of response."""

    SPEAK = "speak"
    SOUND = "sound"
    SILENT = "silent"


@callback
def async_find_run(hass: HomeAssistant, url: str) -> list[Any] | None:
    """Return the events of the pipeline run that generates this response.

    None for announcements, which have no run. Home Assistant adds the later events of
    the run to the same list.
    """
    path = URL(url).path
    try:
        for runs in hass.data[PIPELINE_DATA].pipeline_debug.values():
            for run in reversed(list(runs.values())):
                for event in run.events:
                    if event.type == "run-start":
                        output = event.data.get("tts_output")
                        if output and URL(output["url"]).path == path:
                            return run.events
                        break
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        _LOGGER.debug("Pipeline runs not readable: %s", type(err).__name__)
    return None


@callback
def async_choose_reply(
    events: list[Any] | None, options: Mapping[str, Any]
) -> tuple[Reply, Sound]:
    """Return what to do with a response, and the sound if one replaces it."""
    try:
        return _choose(events or [], options)
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        _LOGGER.debug("Result of the assistant not readable: %s", type(err).__name__)
        return Reply.SPEAK, Sound.CONFIRM


def _choose(events: list[Any], options: Mapping[str, Any]) -> tuple[Reply, Sound]:
    speak = Reply.SPEAK, Sound.CONFIRM
    # Missing if the response started while the assistant was still writing.
    end = next((event.data for event in events if event.type == "intent-end"), None)
    if end is None:
        return speak
    output = end["intent_output"]
    response = output["response"]
    card = response.get("card", {}).get(CARD_TYPE)
    if card and str(card["title"]).strip().lower() == CARD_SILENT:
        return Reply.SILENT, Sound.CONFIRM
    # Only what Home Assistant handled itself has a reliable result. An agent such as
    # a language model reports every answer as done. A question must be heard.
    if not end["processed_locally"] or output["continue_conversation"]:
        return speak
    data = response["data"]
    if response["response_type"] == "error":
        if data["code"] != "no_intent_match":
            return speak
        return Reply(options.get(CONF_NOT_UNDERSTOOD, Reply.SPEAK)), Sound.ERROR
    # Without a target, the text is the result, for example the time or a timer.
    if (
        response["response_type"] == "action_done"
        and data["success"]
        and not data["failed"]
    ):
        return Reply(options.get(CONF_CONFIRMATION, Reply.SPEAK)), Sound.CONFIRM
    return speak
