"""Checks the queue per target player (card 14)."""

import asyncio
import logging
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport.const import EVENT_STOP, EVENT_TTS
from custom_components.voiceport.incoming import SpeechRequest
from custom_components.voiceport.queue import (
    MAX_KNOWN_IDS,
    MAX_OPEN,
    SpeechQueue,
    async_get_queue,
)
from custom_components.voiceport.status import Status

from test_incoming import INTERNAL, LOGGER, PATH, TOKEN, _own_logs
from test_init import MAC, OTHER_MAC, _add_voice_pe

PLAYER = "media_player.wohnzimmer"


class Player:
    """Replaces playback. Each one runs until the test ends it."""

    def __init__(self) -> None:
        self.log: list[str] = []
        self.active = 0
        self.overlap = False
        self.done: dict[str, asyncio.Event] = {}
        self.restored = asyncio.Event()
        self.restored.set()

    async def play(
        self, request: SpeechRequest, on_start: Callable[[], None]
    ) -> Status:
        name = request.request_id
        self.active += 1
        self.overlap |= self.active > 1
        self.log.append(f"start {name}")
        on_start()
        try:
            await self.done.setdefault(name, asyncio.Event()).wait()
        finally:
            # Stands for the restore from card 20.
            await self.restored.wait()
            self.active -= 1
            self.log.append(f"ende {name}")
        return Status.FINISHED

    async def finish(self, name: str) -> None:
        self.done.setdefault(name, asyncio.Event()).set()
        await _settle()


async def _settle() -> None:
    for _ in range(10):
        await asyncio.sleep(0)


def _request(name: str, device: str = "a") -> SpeechRequest:
    return SpeechRequest(device, name, INTERNAL + PATH)


@pytest.fixture
def player() -> Player:
    return Player()


@pytest.fixture
def reports() -> list[Status]:
    return []


@pytest.fixture
def queue(hass: HomeAssistant) -> SpeechQueue:
    return async_get_queue(hass)


async def test_two_satellites_share_player(hass: HomeAssistant, player: Player) -> None:
    """Acceptance: two entries, one target, real events, no overlap."""
    hass.config.internal_url = INTERNAL
    hass.states.async_set(PLAYER, "idle")
    devices = [_add_voice_pe(hass, mac)[0] for mac in (MAC, OTHER_MAC)]
    entries = [
        MockConfigEntry(
            domain="voiceport",
            unique_id=mac,
            data={"device_id": device_id},
            options={"media_player": PLAYER},
        )
        for mac, device_id in zip((MAC, OTHER_MAC), devices, strict=True)
    ]
    for entry in entries:
        entry.add_to_hass(hass)

    async def play(
        hass: HomeAssistant,
        entity_id: str,
        volume: int | None,
        request: SpeechRequest,
        on_start: Callable[[], None],
        on_loaded: Callable[[str], None] | None,
        handover: Any = None,
    ) -> Status:
        assert entity_id == PLAYER
        return await player.play(request, on_start)

    with patch("custom_components.voiceport.responses.async_play_speech", play):
        # Loads the integration and with it both entries.
        assert await hass.config_entries.async_setup(entries[0].entry_id)
        await hass.async_block_till_done()

        def fire(event: str, device: str, name: str) -> None:
            hass.bus.async_fire(
                event, {"device_id": device, "id": name, "url": INTERNAL + PATH}
            )

        one, two, three, four = (c * 16 for c in "1234")
        fire(EVENT_TTS, devices[0], one)
        fire(EVENT_TTS, devices[1], two)
        fire(EVENT_TTS, devices[0], three)
        await _settle()
        assert player.log == [f"start {one}"]
        # A foreign satellite cannot stop the job.
        fire(EVENT_STOP, devices[1], one)
        await _settle()
        assert player.log == [f"start {one}"]
        await player.finish(one)
        assert player.log[1:] == [f"ende {one}", f"start {two}"]
        fire(EVENT_STOP, devices[1], two)
        await _settle()
        assert player.log[3:] == [f"ende {two}", f"start {three}"]

        # Reload during playback: new jobs wait for the restore.
        player.restored.clear()
        assert await hass.config_entries.async_reload(entries[0].entry_id)
        fire(EVENT_TTS, devices[0], three)
        fire(EVENT_TTS, devices[0], four)
        await _settle()
        assert player.log[5:] == []
        player.restored.set()
        await _settle()
        assert player.log[5:] == [f"ende {three}", f"start {four}"]
        await player.finish(four)
    assert not player.overlap


async def test_other_player_runs_in_parallel(
    queue: SpeechQueue, player: Player, reports: list[Status]
) -> None:
    """Different targets do not wait for each other."""
    queue.async_add(_request("1"), "e", "media_player.a", player.play, reports.append)
    queue.async_add(_request("2"), "e", "media_player.b", player.play, reports.append)
    await _settle()
    assert player.log == ["start 1", "start 2"]
    await player.finish("1")
    await player.finish("2")


async def test_duplicates(
    queue: SpeechQueue, player: Player, reports: list[Status]
) -> None:
    """Same ID only once per device, the memory stays limited."""
    for _ in range(2):
        queue.async_add(_request("1"), "e", PLAYER, player.play, reports.append)
    await player.finish("1")
    queue.async_add(_request("1"), "e", PLAYER, player.play, reports.append)
    # Another device may have the same ID by chance.
    queue.async_add(_request("1", "b"), "e", PLAYER, player.play, reports.append)
    await _settle()
    assert player.log == ["start 1", "ende 1"] * 2

    for number in range(2, MAX_KNOWN_IDS + 10):
        await player.finish(str(number))
        queue.async_add(_request(str(number)), "e", PLAYER, player.play, reports.append)
        await _settle()
    assert len(queue._known_ids["a"]) == MAX_KNOWN_IDS
    assert queue._jobs == {}


async def test_too_many_open(
    queue: SpeechQueue,
    player: Player,
    reports: list[Status],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One device cannot fill the queue, others remain possible."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    for number in range(MAX_OPEN + 1):
        queue.async_add(_request(str(number)), "e", PLAYER, player.play, reports.append)
    assert _own_logs(caplog) == [f"Rejected response {MAX_OPEN}: too many open"]
    assert reports.count(Status.ERROR) == 1
    queue.async_add(_request("x", "b"), "e", PLAYER, player.play, reports.append)
    assert len(queue._jobs) == MAX_OPEN + 1
    # Many rejected IDs do not displace the identifier of an open job.
    for number in range(100, 100 + MAX_KNOWN_IDS):
        queue.async_add(_request(str(number)), "e", PLAYER, player.play, reports.append)
    caplog.clear()
    queue.async_add(_request("0"), "e", PLAYER, player.play, reports.append)
    assert _own_logs(caplog) == ["Ignored duplicate response 0"]
    queue.async_stop_entry("e")
    await _settle()
    assert queue._jobs == {}


async def test_stop(queue: SpeechQueue, player: Player, reports: list[Status]) -> None:
    """Waiting jobs are dropped, running ones restore first despite a second stop."""
    for name in ("1", "2", "3"):
        queue.async_add(_request(name), "e", PLAYER, player.play, reports.append)
    queue.async_stop("a", "unbekannt")
    queue.async_stop("a", "2")
    player.restored.clear()
    await _settle()
    for _ in range(2):
        queue.async_stop("a", "1")
        await _settle()
    assert player.log == ["start 1"]
    player.restored.set()
    await _settle()
    assert player.log == ["start 1", "ende 1", "start 3"]
    await player.finish("3")


async def test_wait_limit(
    queue: SpeechQueue,
    player: Player,
    reports: list[Status],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whoever waits too long is dropped. Then it continues normally."""
    with patch("custom_components.voiceport.queue.MAX_WAIT", 0.01):
        queue.async_add(_request("1"), "e", PLAYER, player.play, reports.append)
        queue.async_add(_request("2"), "e", PLAYER, player.play, reports.append)
        await asyncio.sleep(0.05)
    assert _own_logs(caplog) == [f"Dropped response 2: {PLAYER} was busy for 0.01 s"]
    assert reports[-1] is Status.ERROR
    queue.async_add(_request("3"), "e", PLAYER, player.play, reports.append)
    await player.finish("1")
    await player.finish("3")
    assert player.log == ["start 1", "ende 1", "start 3", "ende 3"]


async def test_failure_frees_player(
    queue: SpeechQueue,
    player: Player,
    reports: list[Status],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An error frees the player and does not reveal the URL."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)

    async def fail(request: SpeechRequest, on_start: Callable[[], None]) -> Status:
        raise ValueError(request.url)

    queue.async_add(_request("1"), "e", PLAYER, fail, reports.append)
    queue.async_add(_request("2"), "e", PLAYER, player.play, reports.append)
    await player.finish("2")
    assert player.log == ["start 2", "ende 2"]
    assert f"Response 1 failed on {PLAYER}: ValueError" in _own_logs(caplog)
    assert TOKEN not in caplog.text


async def test_one_final_status(queue: SpeechQueue, player: Player) -> None:
    """Every new ID ends exactly once, duplicates report nothing."""
    log: dict[str, list[Status]] = {}

    def add(name: str, play: Any = player.play) -> None:
        queue.async_add(
            _request(name), "e", PLAYER, play, log.setdefault(name, []).append
        )

    async def fail(request: SpeechRequest, on_start: Callable[[], None]) -> Status:
        raise ValueError

    add("gut")
    add("wartet")
    add("fehler", fail)
    add("gut")
    queue.async_stop("a", "wartet")
    await player.finish("gut")
    add("laeuft")
    await _settle()
    queue.async_stop("a", "laeuft")
    await _settle()
    for _ in range(2):
        queue.async_reject("a", "abgelehnt", log.setdefault("abgelehnt", []).append)
        queue.async_reject("a", "gut", log["gut"].append)
    assert log == {
        "gut": ["accepted", "playing", "finished"],
        "wartet": ["accepted", "stopped"],
        "fehler": ["accepted", "error"],
        "laeuft": ["accepted", "playing", "stopped"],
        "abgelehnt": ["error"],
    }
