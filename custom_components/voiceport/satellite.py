"""Find the Voice PE and its Assist satellite in the Home Assistant registries."""

from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import ESPHOME_DOMAIN, VOICE_PE_MANUFACTURER, VOICE_PE_MODEL


@callback
def async_get_satellite(
    hass: HomeAssistant, device: dr.DeviceEntry
) -> er.RegistryEntry | None:
    """Return the enabled satellite entity if the device is a Voice PE."""
    if (device.manufacturer, device.model) != (VOICE_PE_MANUFACTURER, VOICE_PE_MODEL):
        return None
    return next(
        (
            entity
            for entity in er.async_entries_for_device(er.async_get(hass), device.id)
            if entity.domain == Platform.ASSIST_SATELLITE
            and entity.platform == ESPHOME_DOMAIN
        ),
        None,
    )


@callback
def async_get_own_players(
    hass: HomeAssistant, device_id: str
) -> list[er.RegistryEntry]:
    """Return the media players of a Voice PE, which use its internal speaker."""
    return [
        entity
        for entity in er.async_entries_for_device(
            er.async_get(hass), device_id, include_disabled_entities=True
        )
        if entity.domain == Platform.MEDIA_PLAYER
    ]


@callback
def async_get_node_name(hass: HomeAssistant, device_id: str) -> str | None:
    """Return the ESPHome name of a Voice PE, which its actions start with.

    ESPHome stores it in its config entry. The names in the registries can be
    changed by the user.
    """
    device = dr.async_get(hass).async_get(device_id)
    if device is None or (satellite := async_get_satellite(hass, device)) is None:
        return None
    if satellite.config_entry_id is None:
        return None
    entry = hass.config_entries.async_get_entry(satellite.config_entry_id)
    return entry.data.get("device_name") if entry is not None else None


@callback
def async_is_online(hass: HomeAssistant, device_id: str) -> bool:
    """Return whether the satellite of a Voice PE is available."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None or (satellite := async_get_satellite(hass, device)) is None:
        return False
    state = hass.states.get(satellite.entity_id)
    return state is not None and state.state != STATE_UNAVAILABLE


@callback
def async_find_satellite(
    hass: HomeAssistant, mac: str
) -> tuple[dr.DeviceEntry, er.RegistryEntry] | None:
    """Find a Voice PE by MAC.

    Several integrations can each have a device with this MAC. Only the one with
    an ESPHome satellite counts.
    """
    for device in dr.async_get(hass).async_get_devices(
        connections={(dr.CONNECTION_NETWORK_MAC, mac)}
    ):
        if (satellite := async_get_satellite(hass, device)) is not None:
            return device, satellite
    return None
