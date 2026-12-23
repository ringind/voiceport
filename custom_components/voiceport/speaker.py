"""Tell which entities are the same loudspeaker, see docs/fast_path.md."""

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .player_types import get_player_type


@callback
def async_get_speaker_key(hass: HomeAssistant, entity_id: str) -> str:
    """Return one key for all entities of a speaker, otherwise the entity ID.

    A speaker in Music Assistant often has a second entity from its own integration,
    whose unique ID Music Assistant adopts, for example with Sonos.
    """
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or entry.domain != MEDIA_PLAYER_DOMAIN:
        return entity_id
    platforms = {
        other.platform
        for other in registry.entities.values()
        if other.domain == MEDIA_PLAYER_DOMAIN and other.unique_id == entry.unique_id
    }
    if len(platforms) > 1 and any(
        get_player_type(platform).adopts_unique_id for platform in platforms
    ):
        return f"speaker {entry.unique_id}"
    return entity_id
