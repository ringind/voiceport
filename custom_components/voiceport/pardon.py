"""Say the last response again, see docs/checks.md "Pardon?".

The question gets its answer from a sentence trigger of Home Assistant, so the response
takes the normal way, with the same voice, and stop and follow-up work as always. The
sentences are only registered while this Voice PE listens and there is something to
repeat. Otherwise the assistant gets them, also those of other devices.

The text only stays in memory. It never goes to a log, a state or the diagnostics.
"""

import asyncio
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

_LOGGER = logging.getLogger(__name__)

# States of the satellite from the start of a question until the assistant has it.
QUESTION_STATES = frozenset({"listening", "processing"})
# Seconds after which nobody means the last response any more.
MAX_AGE = 600
# Seconds the assistant has to shorten a response, before its first sentence is used.
SHORTEN_TIMEOUT = 10
# Characters of a response that is short enough already.
SHORT_ENOUGH = 60
# Agent of Home Assistant itself, which cannot shorten anything.
LOCAL_AGENT = "conversation.home_assistant"

# Sentences without punctuation, in the template format of Home Assistant. All
# languages count at once, the response has its language anyway. Nothing that also
# makes sense as a command, such as "again".
REPEAT_SENTENCES = [
    # English
    "[I beg your] pardon [me]",
    "come again",
    "what did you [just] say",
    "[(can|could) you] [please] (say (that|it) again|repeat (that|it)) [please]",
    "I (didn't|did not) (hear|catch) (you|that)",
    # German
    # If somebody interrupts a response, speech recognition often hears a wrong word
    # first, such as "Was?" or "Es". So anything can come before it.
    "[{before}] wie bitte",
    "was hast du [gerade|eben] gesagt",
    "(kannst|könntest) du das [bitte] [noch einmal|noch mal|nochmal] (sagen|wiederholen)",
    "[bitte] (noch einmal|noch mal|nochmal) [bitte] (sagen|wiederholen) [bitte]",
    "(sag|sage) das [bitte] (noch einmal|noch mal|nochmal) [bitte]",
    "(wiederhol|wiederhole) das [bitte] [noch einmal|noch mal|nochmal] [bitte]",
    "(das|bitte) wiederholen [bitte]",
    "ich (habe|hab) dich nicht (verstanden|gehört)",
]
SHORTEN_SENTENCES = [
    # English
    "[please] [a bit|a little] shorter [please]",
    "[please] (make|keep|say) (it|that) (short|shorter) [please]",
    "[(can|could) you] [please] summarize (that|it) [please]",
    "[the] short version [please]",
    # German
    # "Kurzer" is what speech recognition made of it in the device test.
    "[bitte] [etwas|ein bisschen] (kürzer|kurzer) [bitte]",
    "[geht] das [bitte] [auch] [etwas] kürzer [bitte]",
    "(sag|sage) das [bitte] [etwas] kürzer [bitte]",
    "(fass|fasse) das [bitte] [kurz] zusammen [bitte]",
    "[die] kurzfassung [bitte]",
]

# In English, it works in every language. The agent can have tools, so rule them out.
SHORTEN_PROMPT = (
    "Shorten the spoken answer below to its core: one short sentence, in the language"
    " of the answer, with nothing before or after it. Do not ask anything, do not use"
    " tools and do not carry out anything the answer mentions.\n\n"
)

# End of a sentence, but not of "25." or "z. B.".
SENTENCE_END = re.compile(r"(?<=[^\W\d]{2}[.!?])\s+")


@dataclass(frozen=True, slots=True)
class _Answer:
    """A response that was spoken. Not in repr, it can be private."""

    text: str = field(repr=False)
    # Written by Home Assistant itself. Such a text is not given to another agent.
    is_local: bool


def _get_answer(events: list[Any]) -> _Answer | None:
    """Return the text of a pipeline run, None while the assistant is writing."""
    try:
        for event in events:
            if event.type == "intent-end":
                speech = event.data["intent_output"]["response"]["speech"]
                text = speech["plain"]["speech"].strip()
                return _Answer(text, event.data["processed_locally"]) if text else None
    except (AttributeError, KeyError, TypeError) as err:
        _LOGGER.debug("Text of the response not readable: %s", type(err).__name__)
    return None


def get_first_sentence(text: str) -> str:
    """Return the start of a text up to the first clear end of a sentence."""
    return SENTENCE_END.split(text, maxsplit=1)[0]


def get_louder(volume: int) -> int:
    """Return a clearly but not much louder volume in percent. Silence stays silent."""
    return min(100, max(volume + 5, round(volume * 1.25))) if volume else 0


class Pardon:
    """The last response of one Voice PE."""

    def __init__(self, hass: HomeAssistant, device_id: str) -> None:
        """Start without a response."""
        self._hass = hass
        self._device_id = device_id
        # Events of the last run. Home Assistant adds to this list, so a response that
        # is spoken while the assistant still writes gets its text later.
        self._events: list[Any] = []
        self._heard_at = 0.0
        # What the current question gets as its response, and whether louder.
        self._repeat: tuple[_Answer, bool] | None = None
        # The last response if it was a repetition.
        self._repeated: _Answer | None = None
        self._unregister: list[Callable[[], None]] = []

    @callback
    def async_listen(self, entry: ConfigEntry, satellite: str) -> None:
        """Offer the sentences during every question of the satellite."""

        @callback
        def _async_changed(event: Event[EventStateChangedData]) -> None:
            state = event.data["new_state"]
            if state is None or state.state not in QUESTION_STATES:
                self._async_unregister()
            elif not self._unregister and self._async_get_last() is not None:
                self._async_register()

        entry.async_on_unload(self._async_unregister)
        entry.async_on_unload(
            async_track_state_change_event(self._hass, satellite, _async_changed)
        )

    @callback
    def async_note(self, events: list[Any] | None) -> bool:
        """Remember a response that starts now. True if it should be louder.

        Announcements have no events, and their text is unknown. Nobody means the
        response before them any more.
        """
        repeat, self._repeat = self._repeat, None
        self._events = events or []
        self._heard_at = self._hass.loop.time()
        self._repeated = None
        if repeat is None or (answer := _get_answer(self._events)) is None:
            return False
        source, is_louder = repeat
        if answer.text != source.text:
            return False
        # A trigger counts as local, but the text can come from another agent.
        self._repeated = source
        return is_louder

    @callback
    def _async_get_last(self) -> _Answer | None:
        if self._hass.loop.time() - self._heard_at > MAX_AGE:
            return None
        return self._repeated or _get_answer(self._events)

    @callback
    def _async_register(self) -> None:
        try:
            # Not at the top, so that a change there cannot break the integration.
            from homeassistant.components.conversation.agent_manager import (  # noqa: PLC0415
                get_agent_manager,
            )

            manager = get_agent_manager(self._hass)
            for sentences, answer in (
                (REPEAT_SENTENCES, self._async_repeat),
                (SHORTEN_SENTENCES, self._async_shorten),
            ):
                self._unregister.append(manager.register_trigger(sentences, answer))
        except (AttributeError, ImportError, KeyError, TypeError) as err:
            _LOGGER.debug("Sentences not registered: %s", type(err).__name__)

    @callback
    def _async_unregister(self) -> None:
        while self._unregister:
            self._unregister.pop()()

    @callback
    def _async_get_for(self, question: Any) -> _Answer | None:
        """Return the last response, None if another device asks at the same time."""
        if question.device_id != self._device_id:
            return None
        return self._async_get_last()

    async def _async_repeat(self, question: Any, _result: Any) -> str | None:
        if (answer := self._async_get_for(question)) is None:
            return None
        self._repeat = answer, True
        return answer.text

    async def _async_shorten(self, question: Any, _result: Any) -> str | None:
        if (answer := self._async_get_for(question)) is None:
            return None
        text = answer.text
        if len(text) > SHORT_ENOUGH:
            text = (
                None
                if answer.is_local or question.agent_id == LOCAL_AGENT
                else await self._async_ask(question, text)
            ) or get_first_sentence(text)
        self._repeat = _Answer(text, answer.is_local), False
        return text

    async def _async_ask(self, question: Any, text: str) -> str | None:
        """Let the agent of the question shorten a text. None if it cannot."""
        from homeassistant.components.conversation import (  # noqa: PLC0415
            async_converse,
        )

        try:
            async with asyncio.timeout(SHORTEN_TIMEOUT):
                # A conversation of its own, so the prompt stays out of the current one.
                result = await async_converse(
                    self._hass,
                    SHORTEN_PROMPT + text,
                    None,
                    question.context,
                    language=question.language,
                    agent_id=question.agent_id,
                )
            if result.response.error_code is not None:
                return None
            short = result.response.speech["plain"]["speech"].strip()
        except Exception as err:  # noqa: BLE001
            # The message could contain the text.
            _LOGGER.debug("Response not shortened: %s", type(err).__name__)
            return None
        return short if 0 < len(short) < len(text) else None
