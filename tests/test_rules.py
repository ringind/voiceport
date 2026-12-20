"""Checks which responses are spoken, replaced by a sound or kept silent.

The results below were recorded with the conversation agent of Home Assistant 2026.12.2.
"""

import asyncio
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.components.media_player import MediaPlayerState as S
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport.rules import Reply, async_choose_reply, async_find_run
from custom_components.voiceport.sounds import Sound

from test_duration import wav
from test_incoming import INTERNAL, PATH
from test_restore import (
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import (
    SPEECH,
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)

LIGHT = {"name": "Küche", "type": "entity", "id": "light.kuche"}
DONE = {"response_type": "action_done", "data": {"success": [LIGHT], "failed": []}}
NO_MATCH = {"response_type": "error", "data": {"code": "no_intent_match"}}
NO_TARGET = {"response_type": "error", "data": {"code": "no_valid_targets"}}
TIME = {"response_type": "action_done", "data": {"success": [], "failed": []}}
PARTLY = {
    "response_type": "action_done",
    "data": {"success": [LIGHT], "failed": [LIGHT]},
}
ANSWER = {"response_type": "query_answer", "data": {"success": [LIGHT], "failed": []}}
CARD = {"card": {"voiceport": {"title": " Silent ", "content": ""}}}
OTHER_CARD = {"card": {"simple": {"title": "silent", "content": ""}}}

BOTH = {"not_understood": "silent", "confirmation": "sound"}
SPEAK = Reply.SPEAK


def _event(kind: str, **data: Any) -> SimpleNamespace:
    return SimpleNamespace(type=kind, data=data)


def _run(
    response: dict[str, Any] | None,
    path: str = PATH,
    local: bool = True,
    question: bool = False,
) -> SimpleNamespace:
    """Return a run as assist_pipeline keeps it, unfinished without a response."""
    events = [
        _event("run-start", tts_output={"token": "x", "url": path}),
        _event("intent-start", engine="conversation.home_assistant"),
    ]
    if response is not None:
        output = {
            "response": {"card": {}, **response},
            "conversation_id": "1",
            "continue_conversation": question,
        }
        events.append(
            _event("intent-end", processed_locally=local, intent_output=output)
        )
    return SimpleNamespace(events=events)


def _store(hass: HomeAssistant, *runs: Any) -> None:
    hass.data["assist_pipeline"] = SimpleNamespace(
        pipeline_debug={"pipeline": {str(i): run for i, run in enumerate(runs)}}
    )


@pytest.mark.parametrize(
    ("run", "options", "expected"),
    [
        (_run(NO_MATCH), BOTH, Reply.SILENT),
        (_run(NO_MATCH), {"not_understood": "sound"}, Reply.SOUND),
        (_run(NO_MATCH), {}, SPEAK),
        (_run(NO_TARGET), BOTH, SPEAK),
        (_run(DONE), BOTH, Reply.SOUND),
        (_run(DONE), {"confirmation": "silent"}, Reply.SILENT),
        (_run(DONE), {}, SPEAK),
        # The text is the result, or something went wrong.
        (_run(TIME), BOTH, SPEAK),
        (_run(ANSWER), BOTH, SPEAK),
        (_run(PARTLY), BOTH, SPEAK),
        # A question must be heard, and a language model reports everything as done.
        (_run(DONE, question=True), BOTH, SPEAK),
        (_run(DONE, local=False), BOTH, SPEAK),
        # Speech can start while the language model is still writing.
        (_run(None), BOTH, SPEAK),
        # The card counts without any option.
        (_run(TIME | CARD), {}, Reply.SILENT),
        (_run(DONE | CARD, local=False), {}, Reply.SILENT),
        (_run(TIME | OTHER_CARD), {}, SPEAK),
        # Another form after an update, or an invalid option.
        (_run({"data": None}), BOTH, SPEAK),
        (_run(DONE), {"confirmation": "laut"}, SPEAK),
    ],
)
def test_choose(run: Any, options: dict[str, str], expected: Reply) -> None:
    assert async_choose_reply(run.events, options)[0] is expected


def test_sound_tells_the_result() -> None:
    assert async_choose_reply(_run(NO_MATCH).events, BOTH)[1] is Sound.ERROR
    assert async_choose_reply(_run(DONE).events, BOTH)[1] is Sound.CONFIRM


async def test_find_run(hass: HomeAssistant) -> None:
    """The address of the response leads to its run, announcements have none."""
    mine = _run(DONE)
    _store(
        hass, _run(NO_MATCH, "/api/tts_proxy/alt.mp3"), mine, SimpleNamespace(events=[])
    )
    assert async_find_run(hass, SPEECH) == mine.events
    assert async_find_run(hass, f"{INTERNAL}/api/tts_proxy/neu.mp3") is None


@pytest.mark.parametrize(
    "data", [None, SimpleNamespace(), SimpleNamespace(pipeline_debug={"p": {"r": 1}})]
)
async def test_other_home_assistant_version(hass: HomeAssistant, data: Any) -> None:
    """If Home Assistant keeps its runs differently, everything is spoken."""
    if data is not None:
        hass.data["assist_pipeline"] = data
    assert async_find_run(hass, SPEECH) is None
    assert async_choose_reply(None, BOTH)[0] is SPEAK


@pytest.fixture
def rules(hass: HomeAssistant, entry: MockConfigEntry) -> Iterator[None]:
    hass.config_entries.async_update_entry(entry, options={**entry.options, **BOTH})
    yield


@pytest.mark.usefixtures("rules")
async def test_silent(hass: HomeAssistant, player: FakePlayer, device: Device) -> None:
    """Acceptance: nothing is played, and the Voice PE gets its final report."""
    _store(hass, _run(NO_MATCH))
    device.send()
    device.send()
    assert await device.settled() == ["stopped"]
    assert player.calls == []


@pytest.mark.usefixtures("rules")
async def test_sound_instead(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Acceptance: the sound goes the way of a response, at the speech volume."""
    sound = f"{INTERNAL}/api/voiceport/sounds/confirm.wav"
    aioclient_mock.get(sound, content=wav(None, 3200))
    _store(hass, _run(DONE))
    device.send()
    await device.until("playing")
    assert ("play_media", sound) in player.calls
    assert ("play_media", SPEECH) not in player.calls
    assert ("volume", 0.45) in player.calls
    player.change(state=S.IDLE)
    await device.until("finished")


@pytest.mark.usefixtures("rules")
async def test_run_is_read_at_once(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """A waiting response keeps its rule, even if newer runs replace its run."""
    second = "b" * 16
    other = f"{INTERNAL}/api/tts_proxy/zweites.mp3"
    _store(hass, _run(ANSWER), _run(DONE, "/api/tts_proxy/zweites.mp3"))
    device.send()
    device.send(second, other)
    await device.until("playing")
    _store(hass)
    player.change(state=S.IDLE)
    async with asyncio.timeout(3):
        while not any("/sounds/confirm" in str(call) for call in player.calls):
            await asyncio.sleep(0.001)
    player.change(state=S.IDLE)
    await device.settled()
