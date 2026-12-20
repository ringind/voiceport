"""Checks start and end of playback (card 18)."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.voiceport import playback
from custom_components.voiceport.playback import (
    Outcome,
    async_play_announcement,
    async_play_media,
    async_play_reported_announcement,
)
from custom_components.voiceport.player_state import async_capture_player

PLAYER = "media_player.kueche"
MUSIC = "http://radio.example/live"
SPEECH = "http://ha.local:8123/api/tts_proxy/abc.mp3"
OTHER = "http://radio.example/anderes"


class Run:
    """Starts playback and reports states like a player."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.starts = 0

    def report(self, state: str, media: str | None = None) -> None:
        self.hass.states.async_set(
            PLAYER, state, {"media_content_id": media} if media else {}
        )

    def start(
        self,
        play: Callable[[], Awaitable[None]] | None = None,
        duration: asyncio.Future[float | None] | None = None,
    ) -> asyncio.Task[Outcome]:
        async def _accepted() -> None:
            """The action returns immediately."""

        def _on_start() -> None:
            self.starts += 1

        before = async_capture_player(self.hass, PLAYER)
        assert before is not None
        return self.hass.async_create_task(
            async_play_media(self.hass, before, play or _accepted, _on_start, duration)
        )


@pytest.fixture
def run(hass: HomeAssistant) -> Run:
    return Run(hass)


@pytest.fixture
def short_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(playback, "START_TIMEOUT", 0.05)
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 0.15)
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)


def length(seconds: float | None) -> asyncio.Future[float | None]:
    future = asyncio.get_running_loop().create_future()
    future.set_result(seconds)
    return future


async def settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


async def test_start_and_end(run: Run) -> None:
    run.report("idle")
    task = run.start()
    await settle()
    assert run.starts == 0
    run.report("buffering", SPEECH)
    assert run.starts == 0
    run.report("playing", SPEECH)
    run.report("buffering", SPEECH)
    run.report("playing", SPEECH)
    await settle()
    assert run.starts == 1
    assert not task.done()
    run.report("idle")
    assert await task is Outcome.FINISHED


async def test_short_audio_ends_before_action_returns(run: Run) -> None:
    """Acceptance: short audio."""
    run.report("idle")

    async def _play() -> None:
        run.report("playing", SPEECH)
        run.report("idle")
        await asyncio.sleep(0)

    assert await run.start(_play) is Outcome.FINISHED
    assert run.starts == 1


async def test_late_events_of_old_media(run: Run) -> None:
    """Acceptance: late events of the music are neither start nor end."""
    run.report("playing", MUSIC)
    task = run.start()
    await settle()
    run.report("paused", MUSIC)
    run.report("playing", MUSIC)
    run.report("playing")
    run.report("idle")
    await settle()
    assert run.starts == 0
    assert not task.done()
    run.report("playing", SPEECH)
    run.report("idle")
    assert await task is Outcome.FINISHED
    assert run.starts == 1


async def test_id_follows_after_start(run: Run) -> None:
    """An idle player still names the old media at first."""
    run.report("idle", MUSIC)
    task = run.start()
    await settle()
    run.report("playing", MUSIC)
    run.report("playing")
    run.report("playing", SPEECH)
    await settle()
    assert not task.done()
    run.report("idle", SPEECH)
    assert await task is Outcome.FINISHED


@pytest.mark.parametrize(
    ("state", "media"),
    [("playing", OTHER), ("playing", MUSIC), ("off", None), ("unavailable", None)],
)
async def test_interrupted(run: Run, state: str, media: str | None) -> None:
    run.report("playing", MUSIC)
    task = run.start()
    await settle()
    run.report("playing", SPEECH)
    run.report(state, media)
    # What comes after does not change the result.
    run.report("idle")
    assert await task is Outcome.INTERRUPTED


async def test_player_removed(hass: HomeAssistant, run: Run) -> None:
    run.report("idle")
    task = run.start()
    await settle()
    hass.states.async_remove(PLAYER)
    assert await task is Outcome.INTERRUPTED


@pytest.mark.usefixtures("short_limits")
async def test_return_of_action_is_no_success(run: Run) -> None:
    """Acceptance: no success without evidence. Music playing throughout is none."""
    run.report("playing", MUSIC)
    assert await run.start() is Outcome.TIMEOUT
    assert run.starts == 0


@pytest.mark.usefixtures("short_limits")
async def test_timeout_without_end(run: Run) -> None:
    """After the start the longer limit applies."""
    run.report("idle")
    task = run.start()
    await settle()
    run.report("playing", SPEECH)
    await asyncio.sleep(0.08)
    assert not task.done()
    assert await task is Outcome.TIMEOUT
    assert run.starts == 1


@pytest.mark.usefixtures("short_limits")
async def test_hanging_action(run: Run) -> None:
    """An action that does not return does not hide a proven end."""
    run.report("idle")

    async def _play() -> None:
        run.report("playing", SPEECH)
        run.report("idle")
        await asyncio.Event().wait()

    assert await run.start(_play) is Outcome.FINISHED


@pytest.mark.parametrize("error", [HomeAssistantError, TimeoutError])
async def test_error_of_action(
    hass: HomeAssistant, run: Run, error: type[Exception]
) -> None:
    run.report("idle")
    listeners = hass.bus.async_listeners().get("state_changed", 0)

    async def _play() -> None:
        raise error

    with pytest.raises(error):
        await run.start(_play)
    assert hass.bus.async_listeners().get("state_changed", 0) == listeners


async def test_cancel_removes_listener(hass: HomeAssistant, run: Run) -> None:
    run.report("idle")
    listeners = hass.bus.async_listeners().get("state_changed", 0)
    task = run.start()
    await settle()
    assert hass.bus.async_listeners()["state_changed"] == listeners + 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert hass.bus.async_listeners().get("state_changed", 0) == listeners
    run.report("playing", SPEECH)
    assert run.starts == 0


@pytest.mark.usefixtures("short_limits")
@pytest.mark.parametrize(
    ("duration", "outcome", "waited"),
    [
        (0.05, Outcome.UNCONFIRMED, 0.06),
        (None, Outcome.TIMEOUT, 0.15),
        (9, Outcome.TIMEOUT, 0.15),
    ],
)
async def test_announcement_is_never_success(
    duration: float | None, outcome: Outcome, waited: float
) -> None:
    """Sonos proves no end but keeps the player occupied for that long."""
    calls: list[Any] = []

    async def _play() -> None:
        calls.append(None)

    loop = asyncio.get_running_loop()
    begin = loop.time()
    assert await async_play_announcement(_play, length(duration)) is outcome
    assert loop.time() - begin >= waited - 0.005
    assert len(calls) == 1


@pytest.mark.usefixtures("short_limits")
async def test_announcement_errors() -> None:
    async def _hang() -> None:
        await asyncio.Event().wait()

    async def _fail() -> None:
        raise HomeAssistantError

    with pytest.raises(TimeoutError):
        await async_play_announcement(_hang, length(1))
    with pytest.raises(HomeAssistantError):
        await async_play_announcement(_fail, length(1))


@pytest.mark.usefixtures("short_limits")
async def test_announcement_length_follows() -> None:
    """The duration may come later but counts from the acceptance."""

    async def _play() -> None:
        pass

    loop = asyncio.get_running_loop()
    duration: asyncio.Future[float | None] = loop.create_future()
    loop.call_later(0.05, duration.set_result, 0.08)
    begin = loop.time()
    assert await async_play_announcement(_play, duration) is Outcome.UNCONFIRMED
    assert 0.085 <= loop.time() - begin < 0.13
    # If it does not come, the longest playback applies.
    assert await async_play_announcement(_play, loop.create_future()) is Outcome.TIMEOUT


@pytest.mark.usefixtures("short_limits")
async def test_announcement_starts_with_the_speech() -> None:
    """Early start (card 40): the duration only counts once there is something to hear."""

    async def _play() -> None:
        pass

    loop = asyncio.get_running_loop()
    begin = loop.time()
    outcome = await async_play_announcement(_play, length(0.05), lambda: begin + 0.05)
    assert outcome is Outcome.UNCONFIRMED
    assert 0.105 <= loop.time() - begin < 0.15


@pytest.mark.parametrize(
    ("seconds", "outcome"),
    [
        (60, Outcome.STOPPED),
        (playback.STOP_TOLERANCE - 0.5, Outcome.FINISHED),
        (None, Outcome.FINISHED),
    ],
)
async def test_idle_before_the_end(
    run: Run, seconds: float | None, outcome: Outcome
) -> None:
    """If the response ends well before its duration, it was stopped."""
    run.report("idle")
    task = run.start(duration=length(seconds))
    await settle()
    run.report("playing", SPEECH)
    run.report("idle")
    assert await task is outcome


async def test_idle_with_open_or_cancelled_length(run: Run) -> None:
    """A duration that is still unknown does not delay the end."""
    unknown = asyncio.get_running_loop().create_future()
    for _ in range(2):
        run.report("idle")
        task = run.start(duration=unknown)
        await settle()
        run.report("playing", SPEECH)
        run.report("idle")
        assert await task is Outcome.FINISHED
        unknown.cancel()


@pytest.mark.usefixtures("short_limits")
@pytest.mark.parametrize(
    ("seconds", "outcome"),
    [(60, Outcome.STOPPED), (1, Outcome.FINISHED), (None, Outcome.TIMEOUT)],
)
async def test_stays_paused(
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    seconds: float | None,
    outcome: Outcome,
) -> None:
    """Paused before the end is a user change, at the end some players stay that way."""
    monkeypatch.setattr(playback, "PAUSE_LIMIT", 0.03)
    run.report("idle")
    task = run.start(duration=length(seconds))
    await settle()
    run.report("playing", SPEECH)
    run.report("paused", SPEECH)
    assert await task is outcome


async def test_short_pause(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    """Resuming ends the pause. A stop afterwards counts from the pause."""
    monkeypatch.setattr(playback, "PAUSE_LIMIT", 0.03)
    monkeypatch.setattr(playback, "STOP_TOLERANCE", 0)
    run.report("idle")
    task = run.start(duration=length(0.06))
    await settle()
    run.report("playing", SPEECH)
    run.report("paused", SPEECH)
    await settle()
    run.report("playing", SPEECH)
    await asyncio.sleep(0.08)
    assert not task.done()
    run.report("idle")
    assert await task is Outcome.FINISHED

    monkeypatch.setattr(playback, "PAUSE_LIMIT", 1)
    run.report("idle")
    task = run.start(duration=length(0.06))
    await settle()
    run.report("playing", SPEECH)
    run.report("paused", SPEECH)
    await asyncio.sleep(0.08)
    run.report("idle")
    assert await task is Outcome.STOPPED


class Reported:
    """Announcement on Music Assistant: the action only returns at the end (card 42)."""

    def __init__(self, duration: asyncio.Future[float | None]) -> None:
        self.starts = 0
        self.audio = asyncio.Event()
        self.action: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.task = asyncio.ensure_future(
            async_play_reported_announcement(
                self._play, duration, self.audio, self._on_start
            )
        )

    async def _play(self) -> None:
        await self.action

    def _on_start(self) -> None:
        self.starts += 1


@pytest.mark.parametrize(
    ("seconds", "outcome"),
    [(1, Outcome.FINISHED), (None, Outcome.FINISHED), (60, Outcome.STOPPED)],
)
async def test_reported_end(seconds: float | None, outcome: Outcome) -> None:
    """The action reports the end. Clearly too early means stopped."""
    duration = asyncio.get_running_loop().create_future()
    run = Reported(duration)
    await settle()
    assert run.starts == 0
    run.audio.set()
    await settle()
    assert run.starts == 1
    duration.set_result(seconds)
    await settle()
    assert not run.task.done()
    run.action.set_result(None)
    assert await run.task is outcome
    assert run.starts == 1


async def test_reported_start_without_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    """If the response cannot be measured, the start does not wait forever."""
    monkeypatch.setattr(playback, "STOP_TOLERANCE", 0.01)
    run = Reported(length(None))
    await settle()
    assert run.starts == 1
    run.action.set_result(None)
    assert await run.task is Outcome.FINISHED

    monkeypatch.setattr(playback, "START_TIMEOUT", 0.02)
    run = Reported(asyncio.get_running_loop().create_future())
    await asyncio.sleep(0.04)
    assert run.starts == 1
    run.action.set_result(None)
    assert await run.task is Outcome.FINISHED


@pytest.mark.usefixtures("short_limits")
async def test_reported_end_missing() -> None:
    run = Reported(length(1))
    assert await run.task is Outcome.TIMEOUT
    assert run.action.cancelled()


@pytest.mark.parametrize("started", [False, True])
@pytest.mark.parametrize("lost", [False, True])
async def test_reported_errors(started: bool, lost: bool) -> None:
    """A lost connection is an error and not a stop on the device."""
    run = Reported(asyncio.get_running_loop().create_future())
    if started:
        run.audio.set()
    await settle()
    if lost:
        run.action.cancel()
    else:
        run.action.set_exception(HomeAssistantError("abgelehnt"))
    with pytest.raises(HomeAssistantError):
        await run.task
    assert run.starts == started


async def test_reported_cancelled() -> None:
    run = Reported(length(1))
    await settle()
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.task
    await settle()
    assert run.action.cancelled()
