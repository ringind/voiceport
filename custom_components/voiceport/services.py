"""Actions of VoicePort, see docs/checks.md "Action stop"."""

import probatio

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .queue import async_get_queue

SERVICE_STOP = "stop"
STOP_SCHEMA = probatio.Schema(
    {probatio.Optional(ATTR_DEVICE_ID): probatio.All(cv.ensure_list, [cv.string])}
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions once, independent of the entries."""

    async def _async_stop(call: ServiceCall) -> None:
        """Stop responses and return when their players are restored."""
        device_ids: list[str] | None = call.data.get(ATTR_DEVICE_ID)
        if device_ids is not None:
            known = {
                entry.runtime_data.device_id
                for entry in hass.config_entries.async_entries(DOMAIN)
                if entry.state is ConfigEntryState.LOADED
            }
            if not known.issuperset(device_ids):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="device_not_set_up"
                )
        await async_get_queue(hass).async_stop_devices(device_ids)

    hass.services.async_register(DOMAIN, SERVICE_STOP, _async_stop, STOP_SCHEMA)
