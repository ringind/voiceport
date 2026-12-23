"""Report the status of a response to the Voice PE, see docs/protocol.md."""

import asyncio
import logging
from collections.abc import Callable
from enum import StrEnum

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceNotFound

from .const import ESPHOME_DOMAIN
from .satellite import async_get_node_name, async_is_online

_LOGGER = logging.getLogger(__name__)

ACTION = "voiceport_status"
# Seconds. The device confirms every call, but it can be offline.
SEND_TIMEOUT = 5


class Status(StrEnum):
    """Values the firmware knows. The last four end a response.

    The first two and "local" only exist since version 2 of the protocol.
    """

    # Before the response exists: Home Assistant will take care of it.
    READY = "ready"
    # Repeated while the response is open. If it stays away, the device helps itself.
    LEASE = "lease"
    ACCEPTED = "accepted"
    PLAYING = "playing"
    FINISHED = "finished"
    STOPPED = "stopped"
    ERROR = "error"
    # The device speaks the response itself, no player has it.
    LOCAL = "local"


OPEN_STATUSES = frozenset({Status.READY, Status.ACCEPTED, Status.PLAYING})

# Version of the protocol from which the device understands all of them.
VERSION_LEASE = 2
# Seconds between two leases. The device helps itself after 15 s without one.
LEASE_INTERVAL = 5
# Seconds after a confirmed status in which a playback may still start. Must stay below
# the 15 s, otherwise the response could be heard twice.
CLAIM_VALID = 10
# Leases in a row that may get lost before the response is given up.
MAX_LOST = 3
# Answer of the device to a response it no longer knows.
UNKNOWN_ID = "unknown_id"


def get_action_name(node_name: str) -> str:
    """Return the ESPHome action that only the VoicePort firmware provides."""
    return f"{node_name.replace('-', '_')}_{ACTION}"


class StatusReporter:
    """Send the statuses of one response in order, without delaying it.

    A status that cannot be delivered is not repeated, the device has its own
    time limits.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        device_id: str,
        request_id: str,
        version: int = 1,
        on_given_up: Callable[[], None] | None = None,
    ) -> None:
        """Remember where to send the statuses.

        The function is called once if the device has given up on the response.
        """
        self.version = version
        self._on_given_up = on_given_up
        self._is_given_up = False
        # Loop time before the last status that the device has confirmed.
        self._confirmed_at: float | None = None
        self._lost = 0
        self._renewal: asyncio.TimerHandle | None = None
        self._hass = hass
        self._device_id = device_id
        self._request_id = request_id
        self._last: asyncio.Task[None] | None = None

    @callback
    def __call__(self, status: Status) -> None:
        """Send after the previous status, also if the response was cancelled."""
        self._async_stop_renewal()
        if self._is_given_up:
            return
        self._async_queue(status)
        if status in OPEN_STATUSES and self.version >= VERSION_LEASE:
            self._async_renew_later()

    @callback
    def _async_queue(self, status: Status) -> None:
        self._last = self._hass.async_create_background_task(
            self._async_send(status, self._last),
            f"voiceport status {self._request_id} {status}",
        )

    @callback
    def _async_stop_renewal(self) -> None:
        if self._renewal is not None:
            self._renewal.cancel()
            self._renewal = None

    @callback
    def _async_renew_later(self) -> None:
        self._renewal = self._hass.loop.call_later(LEASE_INTERVAL, self._async_renew)

    @callback
    def _async_renew(self) -> None:
        self._async_queue(Status.LEASE)
        self._async_renew_later()

    async def async_is_claimed(self) -> bool:
        """Return whether the playback may start.

        The device speaks itself if it does not hear from Home Assistant. So it must
        have confirmed that it does not, before the player gets the response. Older
        firmware never speaks itself.
        """
        if self.version < VERSION_LEASE:
            return not self._is_given_up
        if not self._is_claim_valid() and self._last is not None:
            await asyncio.wait([self._last], timeout=SEND_TIMEOUT)
        return self._is_claim_valid()

    def _is_claim_valid(self) -> bool:
        return (
            not self._is_given_up
            and self._confirmed_at is not None
            and self._hass.loop.time() - self._confirmed_at < CLAIM_VALID
        )

    @callback
    def _async_give_up(self, status: Status) -> None:
        """End a response that the device no longer waits for."""
        if status not in OPEN_STATUSES | {Status.LEASE} or self._is_given_up:
            return
        self._is_given_up = True
        self._async_stop_renewal()
        if self._on_given_up is not None:
            self._on_given_up()

    async def _async_send(
        self, status: Status, previous: asyncio.Task[None] | None
    ) -> None:
        if previous is not None:
            await asyncio.wait([previous])
        name = async_get_node_name(self._hass, self._device_id)
        if name is None:
            _LOGGER.warning("Cannot report %s: Voice PE not found", self._request_id)
            return
        sent_at = self._hass.loop.time()
        try:
            async with asyncio.timeout(SEND_TIMEOUT):
                await self._hass.services.async_call(
                    ESPHOME_DOMAIN,
                    get_action_name(name),
                    {"id": self._request_id, "status": status.value},
                    blocking=True,
                )
            self._confirmed_at = sent_at
            self._lost = 0
        except ServiceNotFound:
            _LOGGER.warning(
                "Cannot report %s: the Voice PE %s",
                self._request_id,
                "has no VoicePort firmware"
                if async_is_online(self._hass, self._device_id)
                else "is offline, check its power and Wi-Fi",
            )
        except Exception as err:  # noqa: BLE001
            # Also raised if the device has given up on this response.
            _LOGGER.debug(
                "Status %s of %s not delivered: %s",
                status,
                self._request_id,
                type(err).__name__,
            )
            placeholders = getattr(err, "translation_placeholders", None) or {}
            if UNKNOWN_ID in (str(err), placeholders.get("error")):
                self._async_give_up(status)
                return
            if status is Status.LEASE:
                self._lost += 1
                if self._lost >= MAX_LOST:
                    self._async_give_up(status)
