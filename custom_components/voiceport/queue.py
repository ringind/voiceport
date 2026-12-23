"""Queue the responses per media player, see docs/checks.md "Queue".

The queue is shared by all config entries, because two satellites can use the
same media player. It outlives a reload of an entry, so a response of the new
setup still waits until the old one has restored the player.
"""

import asyncio
import logging
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from .incoming import SpeechRequest
from .speaker import async_get_speaker_key
from .status import Status

_LOGGER = logging.getLogger(__name__)

# Seconds a response may wait for the player, see docs/protocol.md "Time limits".
MAX_WAIT = 60
# Seconds the action "stop" waits for the players.
STOP_TIMEOUT = 30
# Open responses per satellite. The firmware only has one at a time.
MAX_OPEN = 4
# IDs remembered per satellite to recognize duplicates. Must exceed MAX_OPEN.
MAX_KNOWN_IDS = 32

DATA_QUEUE: HassKey[SpeechQueue] = HassKey("voiceport_queue")

# Plays one response, calls the function when it is audible, and returns the final
# status after the player has been restored. It is cancelled at most once by the
# queue, so it can restore the player in "finally".
type PlayFunction = Callable[[SpeechRequest, Callable[[], None]], Awaitable[Status]]
type ReportFunction = Callable[[Status], None]


@dataclass(slots=True, eq=False)
class _Job:
    """One open response, waiting or playing."""

    request: SpeechRequest
    entry_id: str
    report: ReportFunction
    task: asyncio.Task[None] | None = None
    cancelled: bool = False

    @callback
    def async_cancel(self) -> None:
        """Cancel once. A second cancellation would interrupt the restoration."""
        if not self.cancelled and self.task is not None:
            self.cancelled = True
            self.task.cancel()


class SpeechQueue:
    """Play one response at a time on each media player."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start without open responses."""
        self._hass = hass
        # asyncio.Lock wakes the waiting tasks in order of arrival.
        self._players: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        # Open responses by device ID and request ID.
        self._jobs: dict[tuple[str, str], _Job] = {}
        self._known_ids: defaultdict[str, deque[str]] = defaultdict(
            lambda: deque(maxlen=MAX_KNOWN_IDS)
        )

    @callback
    def async_get_lock(self, player: str) -> asyncio.Lock:
        """Return the lock that is held while a response uses the player.

        Two entities of the same speaker share it.
        """
        return self._players[async_get_speaker_key(self._hass, player)]

    @callback
    def _async_is_new(self, device_id: str, request_id: str) -> bool:
        """Remember the ID. Duplicates get no status, the first one gets it."""
        known_ids = self._known_ids[device_id]
        if (device_id, request_id) in self._jobs or request_id in known_ids:
            _LOGGER.debug("Ignored duplicate response %s", request_id)
            return False
        known_ids.append(request_id)
        return True

    @callback
    def async_reject(
        self,
        device_id: str,
        request_id: str,
        report: ReportFunction,
        status: Status = Status.ERROR,
    ) -> None:
        """Report the final status of a response that is not played."""
        if self._async_is_new(device_id, request_id):
            report(status)

    @callback
    def async_add(
        self,
        request: SpeechRequest,
        entry_id: str,
        player: str,
        play: PlayFunction,
        report: ReportFunction,
        held_lock: asyncio.Lock | None = None,
    ) -> bool:
        """Play the response as soon as the player is free.

        Exactly one final status is reported for every new ID. Whoever already holds
        the lock of the player can hand it over. False if the response is not played,
        the lock then stays with the caller.
        """
        device_id, request_id = key = (request.device_id, request.request_id)
        if not self._async_is_new(device_id, request_id):
            return False
        if sum(job.request.device_id == device_id for job in self._jobs.values()) >= (
            MAX_OPEN
        ):
            _LOGGER.warning("Rejected response %s: too many open", request_id)
            report(Status.ERROR)
            return False
        job = self._jobs[key] = _Job(request, entry_id, report)
        report(Status.ACCEPTED)
        self._hass.async_create_background_task(
            self._async_run(job, player, play, held_lock),
            f"voiceport response {request_id}",
        )
        return True

    @callback
    def async_stop(self, device_id: str, request_id: str) -> None:
        """Stop a waiting or playing response. Unknown IDs are ignored."""
        if (job := self._jobs.get((device_id, request_id))) is not None:
            job.async_cancel()

    async def async_stop_devices(self, device_ids: list[str] | None) -> None:
        """Stop all responses of these satellites, or of all if None.

        Returns when the players are restored, or after some time if one of them
        became unavailable.
        """
        tasks = []
        for job in list(self._jobs.values()):
            if device_ids is None or job.request.device_id in device_ids:
                job.async_cancel()
                if job.task is not None:
                    tasks.append(job.task)
        if tasks:
            await asyncio.wait(tasks, timeout=STOP_TIMEOUT)

    @callback
    def async_stop_entry(self, entry_id: str) -> None:
        """Stop all responses of a config entry."""
        for job in list(self._jobs.values()):
            if job.entry_id == entry_id:
                job.async_cancel()

    async def _async_run(
        self,
        job: _Job,
        player: str,
        play: PlayFunction,
        held_lock: asyncio.Lock | None,
    ) -> None:
        """Wait for the player and play one response."""
        player_lock = held_lock or self.async_get_lock(player)
        job.task = asyncio.current_task()
        request_id = job.request.request_id
        status = Status.ERROR
        try:
            try:
                if held_lock is None:
                    async with asyncio.timeout(MAX_WAIT):
                        await player_lock.acquire()
            except TimeoutError:
                _LOGGER.warning(
                    "Dropped response %s: %s was busy for %s s",
                    request_id,
                    player,
                    MAX_WAIT,
                )
                return
            try:
                status = await play(job.request, lambda: job.report(Status.PLAYING))
            finally:
                player_lock.release()
            _LOGGER.debug("Ended response %s: %s", request_id, status)
        except asyncio.CancelledError:
            status = Status.STOPPED
            _LOGGER.debug("Stopped response %s", request_id)
            raise
        except Exception as err:  # noqa: BLE001
            # The message or traceback could contain the URL with its token.
            _LOGGER.error(
                "Response %s failed on %s: %s", request_id, player, type(err).__name__
            )
        finally:
            del self._jobs[job.request.device_id, request_id]
            job.report(status)


@callback
def async_get_queue(hass: HomeAssistant) -> SpeechQueue:
    """Return the queue shared by all config entries."""
    if DATA_QUEUE not in hass.data:
        hass.data[DATA_QUEUE] = SpeechQueue(hass)
    return hass.data[DATA_QUEUE]
