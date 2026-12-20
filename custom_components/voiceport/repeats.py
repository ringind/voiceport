"""Play an announcement to several Voice PEs once, see docs/checks.md "Same announcement".

Every Voice PE gets its own address for the same text, so only the sound tells that two
announcements are the same. Home Assistant generates the same text only once.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from .duration import async_measure_duration
from .incoming import SpeechRequest
from .status import Status

# Seconds between the arrival of two announcements that can be the same.
REPEAT_WINDOW = 5
# Seconds to load the second one for the comparison.
COMPARE_TIMEOUT = 5

DATA_LAST: HassKey[dict[str, _Announcement]] = HassKey("voiceport_last_announcement")


@dataclass(slots=True, eq=False)
class _Announcement:
    """The last announcement on a player."""

    device_id: str
    received_at: float
    # Of its sound. None until it is completely loaded.
    digest: str | None = None
    status: Status | None = None


async def async_play_once(
    hass: HomeAssistant,
    player: str,
    request: SpeechRequest,
    play: Callable[[Callable[[str], None]], Awaitable[Status]],
) -> Status:
    """Play the announcement, unless another Voice PE has just had the same one.

    Must be called while the player is reserved in the queue, so the first one has
    ended and the second one gets its status. Play gets a function that takes the
    digest of the sound.
    """
    announcements = hass.data.setdefault(DATA_LAST, {})
    last = announcements.get(player)
    if (
        last is not None
        and last.digest is not None
        and last.status in (Status.FINISHED, Status.STOPPED)
        and last.device_id != request.device_id
        and request.received_at - last.received_at <= REPEAT_WINDOW
        and await _async_digest(hass, request.url) == last.digest
    ):
        return last.status

    current = announcements[player] = _Announcement(
        request.device_id, request.received_at
    )

    @callback
    def _async_loaded(digest: str) -> None:
        current.digest = digest

    try:
        current.status = await play(_async_loaded)
    except asyncio.CancelledError:
        current.status = Status.STOPPED
        raise
    return current.status


async def _async_digest(hass: HomeAssistant, url: str) -> str | None:
    """Return the digest of the sound, or None if it cannot be loaded in time."""
    digests: list[str] = []
    try:
        async with asyncio.timeout(COMPARE_TIMEOUT):
            await async_measure_duration(hass, url, on_loaded=digests.append)
    except TimeoutError:
        return None
    return digests[0] if digests else None
