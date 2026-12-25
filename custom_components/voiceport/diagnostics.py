"""Diagnostics of one Voice PE, see docs/checks.md "Troubleshooting".

Only listed values are included, never whole states, events or snapshots. These
can contain URLs with tokens, media titles or spoken text.
"""

from typing import Any

from homeassistant.components.media_player import MediaType
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from . import VoicePortConfigEntry
from .const import (
    CONF_CONFIRMATION,
    CONF_DUCK_ANNOUNCE,
    CONF_DUCK_MUSIC,
    CONF_DUCK_PLAYERS,
    CONF_FALLBACK,
    CONF_NOT_UNDERSTOOD,
    CONF_PARDON,
    CONF_SPEECH_VOLUME,
    CONF_WARM_START,
    ESPHOME_DOMAIN,
)
from .player_state import async_capture_player
from .rules import Reply
from .satellite import async_get_node_name, async_is_online
from .selection import get_players
from .status import get_action_name
from .strategy import check_player


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VoicePortConfigEntry
) -> dict[str, Any]:
    """Return what decides whether responses can be played."""
    data = entry.runtime_data
    speech_volume = entry.options.get(CONF_SPEECH_VOLUME)
    device = dr.async_get(hass).async_get(data.device_id)
    name = async_get_node_name(hass, data.device_id)
    return {
        "speech_volume": speech_volume,
        "selectable_players": len(get_players(entry.options)),
        "voice_pe_fallback": entry.options.get(CONF_FALLBACK, True),
        "duck_music": entry.options.get(CONF_DUCK_MUSIC, False),
        "further_players_to_lower": len(entry.options.get(CONF_DUCK_PLAYERS, [])),
        "duck_with_announcement": entry.options.get(CONF_DUCK_ANNOUNCE, False),
        "warm_start": entry.options.get(CONF_WARM_START, False),
        "pardon": entry.options.get(CONF_PARDON, True),
        "not_understood": entry.options.get(CONF_NOT_UNDERSTOOD, Reply.SPEAK),
        "confirmation": entry.options.get(CONF_CONFIRMATION, Reply.SPEAK),
        "voice_pe": {
            "online": async_is_online(hass, data.device_id),
            "sw_version": device.sw_version if device is not None else None,
            "has_voiceport_firmware": name is not None
            and hass.services.has_service(ESPHOME_DOMAIN, get_action_name(name)),
        },
        "media_player": _player_diagnostics(
            hass, data.media_player_entity_id, speech_volume
        ),
    }


def _player_diagnostics(
    hass: HomeAssistant, entity_id: str | None, speech_volume: int | None
) -> dict[str, Any] | None:
    """Return the state of the player without its media and source."""
    if entity_id is None:
        return None
    snapshot = async_capture_player(hass, entity_id)
    result: dict[str, Any] = {
        "entity_id": entity_id,
        # How a response would be played now, or why not.
        "next_response": check_player(snapshot, speech_volume).name.lower(),
    }
    if snapshot is None:
        return result
    content_type = snapshot.media_content_type
    if content_type is not None and content_type not in MediaType:
        # Integrations can report any text here.
        content_type = "other"
    return result | {
        "platform": snapshot.platform,
        "state": snapshot.state,
        "supported_features": int(snapshot.supported_features),
        "volume_level": snapshot.volume_level,
        "is_volume_muted": snapshot.is_volume_muted,
        "is_group": snapshot.is_group,
        "assumed_state": snapshot.assumed_state,
        "media_content_type": content_type,
        "has_media_content_id": snapshot.media_content_id is not None,
        "has_media_duration": snapshot.media_duration is not None,
        "has_media_position": snapshot.media_position is not None,
    }
