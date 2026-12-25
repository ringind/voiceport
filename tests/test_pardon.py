"""Checks "Pardon?" and "shorter, please", see docs/checks.md "Pardon?"."""

import logging
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.components.media_player import MediaPlayerState as S
from homeassistant.core import Context, HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import pardon
from custom_components.voiceport.diagnostics import async_get_config_entry_diagnostics
from custom_components.voiceport.pardon import (
    REPEAT_SENTENCES,
    SHORTEN_SENTENCES,
    get_first_sentence,
    get_louder,
)

from test_duration import wav
from test_incoming import INTERNAL, LOGGER
from test_restore import (
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_rules import _event, _store
from test_speech import (
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)

LONG = (
    "Der Rhein ist rund 1230 Kilometer lang. Er entspringt am 25. Tag der Reise in den"
    " Schweizer Alpen und mündet in die Nordsee."
)
FIRST = "Der Rhein ist rund 1230 Kilometer lang."
SHORT = "1230 Kilometer."
AGENT = "conversation.llm"


class Assist:
    """Home Assistant with its sentence triggers, its runs and a language model."""

    def __init__(self, hass: HomeAssistant, device: Device, satellite: str) -> None:
        self.hass, self.device, self.satellite = hass, device, satellite
        self.triggers: list[tuple[list[str], Any]] = []
        self.asked: list[str] = []
        self.answer: Any = SHORT
        self.count = 0
        self.runs: list[Any] = []

    def register_trigger(self, sentences: list[str], answer: Any) -> Any:
        item = (sentences, answer)
        self.triggers.append(item)
        return lambda: self.triggers.remove(item)

    async def converse(
        self, _hass: HomeAssistant, text: str, conversation_id: Any, *_: Any, **kw: Any
    ) -> Any:
        assert conversation_id is None
        assert kw["agent_id"] == AGENT
        self.asked.append(text)
        if isinstance(self.answer, Exception):
            raise self.answer
        return SimpleNamespace(
            response=SimpleNamespace(
                error_code=None if self.answer else "unknown",
                speech={"plain": {"speech": self.answer or "Fehler"}},
            )
        )

    def to(self, state: str) -> None:
        self.hass.states.async_set(self.satellite, state)

    async def ask(
        self, sentences: list[str], device_id: str | None = None, agent: str = AGENT
    ) -> str | None:
        """Ask one of the questions and return what the trigger answers."""
        self.to("listening")
        self.to("processing")
        answer = next(a for s, a in self.triggers if s is sentences)
        question = SimpleNamespace(
            device_id=device_id or self.device.device_id,
            agent_id=agent,
            language="de",
            context=Context(),
        )
        return await answer(question, None)

    def start(self, text: str | None, local: bool = False) -> tuple[str, Any]:
        """Let the device send a response, unfinished without a text."""
        self.count += 1
        path = f"/api/tts_proxy/antwort{self.count}.mp3"
        run = SimpleNamespace(events=[_event("run-start", tts_output={"url": path})])
        self.runs.append(run)
        if text is not None:
            self.end(run, text, local)
        _store(self.hass, *self.runs)
        name = f"{self.count:016x}"
        self.to("responding")
        self.device.send(name, INTERNAL + path)
        return name, run

    @staticmethod
    def end(run: Any, text: str, local: bool = False) -> None:
        output = {
            "response": {
                "response_type": "action_done",
                "speech": {"plain": {"speech": text}},
                "data": {"success": [], "failed": []},
            },
            "continue_conversation": False,
        }
        run.events.append(
            _event("intent-end", processed_locally=local, intent_output=output)
        )

    async def respond(
        self, player: FakePlayer, text: str | None, local: bool = False
    ) -> float:
        """Speak a response to its end and return its volume."""
        name, _ = self.start(text, local)
        await self.device.until("playing", name)
        volume = self.hass.states.get(PLAYER).attributes["volume_level"]
        player.change(state=S.IDLE)
        await self.device.until("finished", name)
        self.to("idle")
        return volume


@pytest.fixture
def assist(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    device: Device,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> Assist:
    for count in range(1, 6):
        aioclient_mock.get(
            f"{INTERNAL}/api/tts_proxy/antwort{count}.mp3", content=wav(None, 3200)
        )
    assist = Assist(hass, device, entry.runtime_data.satellite_entity_id)
    # Their requirements are not installed for the tests.
    name = "homeassistant.components.conversation"
    manager = SimpleNamespace(get_agent_manager=lambda _hass: assist)
    monkeypatch.setitem(
        sys.modules,
        name,
        SimpleNamespace(async_converse=assist.converse, agent_manager=manager),
    )
    monkeypatch.setitem(sys.modules, f"{name}.agent_manager", manager)
    return assist


async def test_repeat(
    hass: HomeAssistant, player: FakePlayer, assist: Assist, entry: MockConfigEntry
) -> None:
    """Acceptance: same text, louder, as often as asked, then as before."""
    options = dict(entry.options)
    assert await assist.respond(player, LONG) == 0.45
    for _ in range(2):
        assert await assist.ask(REPEAT_SENTENCES) == LONG
        assert await assist.respond(player, LONG, local=True) == 0.56
    assert await assist.respond(player, "Etwas anderes.") == 0.45
    assert entry.options == options
    assert assist.asked == []


async def test_only_during_a_question(player: FakePlayer, assist: Assist) -> None:
    """Without a response or a question, the assistant gets the sentences."""
    assist.to("listening")
    assert assist.triggers == []
    await assist.respond(player, LONG)
    assert assist.triggers == []
    assist.to("listening")
    assert len(assist.triggers) == 2
    assist.to("processing")
    assert len(assist.triggers) == 2
    assist.to("responding")
    assert assist.triggers == []


async def test_not_offered(
    hass: HomeAssistant,
    player: FakePlayer,
    assist: Assist,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Not after a long time, an empty response or an announcement."""
    await assist.respond(player, LONG)
    with monkeypatch.context() as patch:
        patch.setattr(pardon, "MAX_AGE", -1)
        assist.to("listening")
        assert assist.triggers == []
        assist.to("idle")
    await assist.respond(player, " ")
    assist.to("listening")
    assert assist.triggers == []
    await assist.respond(player, LONG)
    assist.runs.clear()
    _store(hass)
    assist.device.send("c" * 16, f"{INTERNAL}/api/tts_proxy/antwort5.mp3")
    assist.to("listening")
    assert assist.triggers == []
    await assist.device.settled()


async def test_switched_off(
    hass: HomeAssistant, player: FakePlayer, assist: Assist, entry: MockConfigEntry
) -> None:
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "pardon": False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await assist.respond(player, LONG)
    assist.to("listening")
    assert assist.triggers == []


async def test_unload_removes_sentences(
    hass: HomeAssistant, player: FakePlayer, assist: Assist, entry: MockConfigEntry
) -> None:
    await assist.respond(player, LONG)
    assist.to("listening")
    assert assist.triggers
    await hass.config_entries.async_unload(entry.entry_id)
    assert assist.triggers == []


async def test_text_that_comes_later(player: FakePlayer, assist: Assist) -> None:
    """A long response is spoken while the assistant is still writing."""
    name, run = assist.start(None)
    await assist.device.until("playing", name)
    assist.end(run, LONG)
    player.change(state=S.IDLE)
    await assist.device.until("finished", name)
    assert await assist.ask(REPEAT_SENTENCES) == LONG


async def test_other_device(player: FakePlayer, assist: Assist) -> None:
    """The text does not go to another device that asks at the same time."""
    await assist.respond(player, LONG)
    assert await assist.ask(REPEAT_SENTENCES, "anderes") is None
    assert await assist.ask(SHORTEN_SENTENCES, "anderes") is None
    assert await assist.respond(player, LONG) == 0.45


async def test_shorten(player: FakePlayer, assist: Assist) -> None:
    """Acceptance: only the core, at the normal volume. It can be repeated."""
    await assist.respond(player, LONG)
    # Also after a repetition, which Home Assistant counts as its own response.
    assert await assist.ask(REPEAT_SENTENCES) == LONG
    await assist.respond(player, LONG, local=True)
    assert await assist.ask(SHORTEN_SENTENCES) == SHORT
    assert len(assist.asked) == 1
    assert assist.asked[0].endswith(LONG)
    assert await assist.respond(player, SHORT, local=True) == 0.45
    assert await assist.ask(REPEAT_SENTENCES) == SHORT
    assert await assist.respond(player, SHORT, local=True) == 0.56


@pytest.mark.parametrize("answer", [None, ValueError(LONG), LONG + LONG, " "])
async def test_shorten_fails(
    player: FakePlayer, assist: Assist, answer: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Without a usable answer of the language model, the first sentence counts."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    assist.answer = answer
    await assist.respond(player, LONG)
    assert await assist.ask(SHORTEN_SENTENCES) == FIRST
    assert "Rhein" not in caplog.text


@pytest.mark.parametrize(
    ("text", "local", "agent", "expected"),
    [
        (LONG, True, AGENT, FIRST),
        (LONG, False, pardon.LOCAL_AGENT, FIRST),
        ("Es ist 9 Uhr.", False, AGENT, "Es ist 9 Uhr."),
    ],
)
async def test_shorten_without_language_model(
    player: FakePlayer,
    assist: Assist,
    text: str,
    local: bool,
    agent: str,
    expected: str,
) -> None:
    """A response of Home Assistant itself is not given to a language model."""
    await assist.respond(player, text, local)
    assert await assist.ask(SHORTEN_SENTENCES, agent=agent) == expected
    assert assist.asked == []


async def test_without_speech_volume(
    hass: HomeAssistant, player: FakePlayer, assist: Assist, entry: MockConfigEntry
) -> None:
    """Louder than the player is now, and back afterwards."""
    options = {k: v for k, v in entry.options.items() if k != "speech_volume"}
    hass.config_entries.async_update_entry(entry, options=options)
    before = hass.states.get(PLAYER).attributes["volume_level"]
    assert await assist.respond(player, LONG) == before == 0.22
    await assist.ask(REPEAT_SENTENCES)
    assert await assist.respond(player, LONG, local=True) == 0.28
    assert hass.states.get(PLAYER).attributes["volume_level"] == before


async def test_private(
    hass: HomeAssistant,
    player: FakePlayer,
    assist: Assist,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The text is in no log, state or diagnostics."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    await assist.respond(player, LONG)
    await assist.ask(REPEAT_SENTENCES)
    await assist.respond(player, LONG, local=True)
    assert "Rhein" not in caplog.text
    assert "Rhein" not in repr(await async_get_config_entry_diagnostics(hass, entry))
    assert not any("Rhein" in repr(s.as_dict()) for s in hass.states.async_all())


async def test_other_home_assistant_version(
    player: FakePlayer, assist: Assist, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the sentences cannot be registered, everything else works."""
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.conversation.agent_manager",
        SimpleNamespace(),
    )
    await assist.respond(player, LONG)
    assist.to("listening")
    assert assist.triggers == []
    assert await assist.respond(player, LONG) == 0.45


def test_louder() -> None:
    values = [get_louder(volume) for volume in (0, 1, 15, 20, 40, 45, 90, 100)]
    assert values == [0, 6, 20, 25, 50, 56, 100, 100]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (LONG, FIRST),
        ("Am 25. Dezember um 9 Uhr.", "Am 25. Dezember um 9 Uhr."),
        ("Zum Beispiel z. B. so! Und so.", "Zum Beispiel z. B. so!"),
        ("Ohne Ende", "Ohne Ende"),
    ],
)
def test_first_sentence(text: str, expected: str) -> None:
    assert get_first_sentence(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Wie bitte?", "repeat"),
        ("Was? Wie bitte?", "repeat"),
        ("Es, wie bitte?", "repeat"),
        ("Wie bitte geht das?", None),
        ("Pardon?", "repeat"),
        ("I beg your pardon?", "repeat"),
        ("Was hast du gerade gesagt?", "repeat"),
        ("Kannst du das bitte noch einmal wiederholen?", "repeat"),
        ("Can you repeat that, please?", "repeat"),
        ("Say that again.", "repeat"),
        ("Kürzer, bitte!", "shorten"),
        ("Kurzer, bitte.", "shorten"),
        ("Bitte etwas kürzer.", "shorten"),
        ("Geht das auch kürzer?", "shorten"),
        ("Fass das bitte zusammen.", "shorten"),
        ("Shorter, please.", "shorten"),
        ("Make it shorter.", "shorten"),
        # Commands and questions of their own.
        ("Noch einmal", None),
        ("Repeat", None),
        ("Repeat that song", None),
        ("Wiederhole das Lied", None),
        ("Wie wird das Wetter?", None),
    ],
)
def test_sentences(text: str, expected: str | None) -> None:
    """Recognized as Home Assistant does it, see requirements.in."""
    pytest.importorskip("hassil")
    from hassil.intents import Intents  # noqa: PLC0415
    from hassil.intents import WildcardSlotList  # noqa: PLC0415
    from hassil.recognize import recognize_all  # noqa: PLC0415

    sentences = {"repeat": REPEAT_SENTENCES, "shorten": SHORTEN_SENTENCES}
    intents = Intents.from_dict(
        {
            "language": "en",
            "intents": {k: {"data": [{"sentences": v}]} for k, v in sentences.items()},
        }
    )
    # Home Assistant does this for every name in a sentence trigger.
    intents.slot_lists["before"] = WildcardSlotList("before")
    found = {result.intent.name for result in recognize_all(text, intents)}
    assert found == ({expected} if expected else set())
