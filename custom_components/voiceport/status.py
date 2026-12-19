"""Report the status of a response to the Voice PE, see docs/protocol.md."""

import asyncio
import logging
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
    """Values the firmware knows. The last three end a response."""

    ACCEPTED = "accepted"
    PLAYING = "playing"
    FINISHED = "finished"
    STOPPED = "stopped"
    ERROR = "error"


def get_action_name(node_name: str) -> str:
    """Return the ESPHome action that only the VoicePort firmware provides."""
    return f"{node_name.replace('-', '_')}_{ACTION}"


class StatusReporter:
    """Send the statuses of one response in order, without delaying it.

    A status that cannot be delivered is not repeated, the device has its own
    time limits.
    """

    def __init__(self, hass: HomeAssistant, device_id: str, request_id: str) -> None:
        """Remember where to send the statuses."""
        self._hass = hass
        self._device_id = device_id
        self._request_id = request_id
        self._last: asyncio.Task[None] | None = None

    @callback
    def __call__(self, status: Status) -> None:
        """Send after the previous status, also if the response was cancelled."""
        self._last = self._hass.async_create_background_task(
            self._async_send(status, self._last),
            f"voiceport status {self._request_id} {status}",
        )

    async def _async_send(
        self, status: Status, previous: asyncio.Task[None] | None
    ) -> None:
        if previous is not None:
            await asyncio.wait([previous])
        name = async_get_node_name(self._hass, self._device_id)
        if name is None:
            _LOGGER.warning("Cannot report %s: Voice PE not found", self._request_id)
            return
        try:
            async with asyncio.timeout(SEND_TIMEOUT):
                await self._hass.services.async_call(
                    ESPHOME_DOMAIN,
                    get_action_name(name),
                    {"id": self._request_id, "status": status.value},
                    blocking=True,
                )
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
