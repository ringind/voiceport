"""Play a response as a native announcement, see docs/checks.md "Native announcement".

For Music Assistant see docs/music_assistant.md.
"""

import logging
from typing import Any

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.components.media_player import (
    ATTR_MEDIA_ANNOUNCE,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_EXTRA,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_PLAY_MEDIA,
    MediaType,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .strategy import MUSIC_ASSISTANT

_LOGGER = logging.getLogger(__name__)

CANCEL_BUTTON = "cancel_announcement"

# Action of the Music Assistant integration. Its code cannot be imported, because its
# requirements are only installed if it is set up.
SERVICE_PLAY_ANNOUNCEMENT = "play_announcement"


async def async_announce_sonos(
    hass: HomeAssistant, entity_id: str, url: str, speech_volume: int | None
) -> None:
    """Let a Sonos speaker mix the response into the running media.

    Returns when the speaker has accepted the response, not when it has ended.
    Errors of Sonos can contain the URL with its token and must not be logged.
    """
    if speech_volume == 0:
        # Sonos ignores volume 0 and would play at a volume of its own choice.
        raise ValueError("Sonos cannot announce at volume 0")
    data: dict[str, Any] = {
        ATTR_ENTITY_ID: entity_id,
        ATTR_MEDIA_ANNOUNCE: True,
        ATTR_MEDIA_CONTENT_ID: url,
        # Sonos ignores the type of announcements. If the speaker does not support
        # them, Home Assistant falls back to normal playback, which would replace
        # the running media. It rejects this type there, so the media is kept.
        ATTR_MEDIA_CONTENT_TYPE: MediaType.URL,
    }
    if speech_volume is not None:
        data[ATTR_MEDIA_EXTRA] = {"volume": speech_volume}
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_PLAY_MEDIA, data, blocking=True
    )


async def async_cancel_sonos(hass: HomeAssistant, entity_id: str) -> None:
    """Silence the announcement with the button that Home Assistant provides.

    The button is disabled by default. Without it, the speaker finishes the
    response.
    """
    registry = er.async_get(hass)
    player = registry.async_get(entity_id)
    if player is None or player.device_id is None:
        return
    for entity in er.async_entries_for_device(registry, player.device_id):
        if (entity.domain, entity.platform, entity.translation_key) != (
            BUTTON_DOMAIN,
            player.platform,
            CANCEL_BUTTON,
        ):
            continue
        try:
            await hass.services.async_call(
                BUTTON_DOMAIN,
                SERVICE_PRESS,
                {ATTR_ENTITY_ID: entity.entity_id},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001
            # The response is over for the device, whatever the speaker says.
            _LOGGER.warning(
                "Cannot cancel the announcement on %s: %s",
                entity_id,
                type(err).__name__,
            )
        return
    _LOGGER.info(
        "The response on %s plays to its end, because its button to cancel"
        " announcements is disabled",
        entity_id,
    )


async def async_announce_music_assistant(
    hass: HomeAssistant, entity_id: str, url: str, speech_volume: int | None
) -> None:
    """Let Music Assistant play the response and continue its queue afterwards.

    Returns when the response has ended and the player is restored. Cancelling this
    does not silence the player, Music Assistant has no command for that. Errors can
    contain the URL with its token and must not be logged.
    """
    if speech_volume == 0:
        # Music Assistant would raise it to the minimum of the player.
        raise ValueError("Music Assistant cannot announce at volume 0")
    data: dict[str, Any] = {
        ATTR_ENTITY_ID: entity_id,
        "url": url,
        # By default, Music Assistant plays a chime before speech.
        "use_pre_announce": False,
    }
    if speech_volume is not None:
        data["announce_volume"] = speech_volume
    await hass.services.async_call(
        MUSIC_ASSISTANT, SERVICE_PLAY_ANNOUNCEMENT, data, blocking=True
    )
