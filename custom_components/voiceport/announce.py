"""Play a response as a native announcement, see docs/checks.md "Native announcement".

For Music Assistant see docs/music_assistant.md.
"""

import asyncio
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
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_MEDIA_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .player_types import ESPHOME, MUSIC_ASSISTANT, SONOS, SQUEEZEBOX
from .sounds import PAUSE_NAME, URL_PATH

_LOGGER = logging.getLogger(__name__)

CANCEL_BUTTON = "cancel_announcement"

# Action of the Music Assistant integration. Its code cannot be imported, because its
# requirements are only installed if it is set up.
SERVICE_PLAY_ANNOUNCEMENT = "play_announcement"

# Seconds Squeezebox may take to return to its media after a stop.
SQUEEZEBOX_RESTORE_TIMEOUT = 30


@callback
def async_get_cancel_button(
    hass: HomeAssistant, entity_id: str
) -> er.RegistryEntry | None:
    """Return the button of a Sonos speaker that cancels announcements.

    It can be disabled, which it is by default. None for players of other integrations.
    """
    registry = er.async_get(hass)
    player = registry.async_get(entity_id)
    if player is None or player.device_id is None or player.platform != SONOS:
        return None
    return next(
        (
            entity
            for entity in er.async_entries_for_device(
                registry, player.device_id, include_disabled_entities=True
            )
            if (entity.domain, entity.platform, entity.translation_key)
            == (BUTTON_DOMAIN, SONOS, CANCEL_BUTTON)
        ),
        None,
    )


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
    button = async_get_cancel_button(hass, entity_id)
    if button is None or button.disabled:
        _LOGGER.info(
            "The response on %s plays to its end, because its button to cancel"
            " announcements is disabled",
            entity_id,
        )
        return
    try:
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: button.entity_id},
            blocking=True,
        )
    except Exception as err:  # noqa: BLE001
        # The response is over for the device, whatever the speaker says.
        _LOGGER.warning(
            "Cannot cancel the announcement on %s: %s", entity_id, type(err).__name__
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


async def async_announce_squeezebox(
    hass: HomeAssistant, entity_id: str, url: str, speech_volume: int | None
) -> None:
    """Let Squeezebox play the response and return to its playlist afterwards.

    Returns when the response has ended and the player is restored. Errors can contain
    the URL with its token and must not be logged.
    """
    if speech_volume == 0:
        raise ValueError("Squeezebox cannot announce at volume 0")
    data: dict[str, Any] = {
        ATTR_ENTITY_ID: entity_id,
        ATTR_MEDIA_ANNOUNCE: True,
        ATTR_MEDIA_CONTENT_ID: url,
        # The only type it accepts for announcements.
        ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC,
    }
    if speech_volume is not None:
        data[ATTR_MEDIA_EXTRA] = {"announce_volume": speech_volume / 100}
    call = hass.async_create_task(
        hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_PLAY_MEDIA, data, blocking=True
        ),
        f"voiceport announcement {entity_id}",
    )
    try:
        # The action restores the playlist itself. Cancelling it would leave the
        # player with the response, so it is stopped and may finish.
        await asyncio.shield(call)
    except asyncio.CancelledError:
        if not call.done():
            await _async_stop_squeezebox(hass, entity_id, call)
        raise


async def _async_stop_squeezebox(
    hass: HomeAssistant, entity_id: str, call: asyncio.Task[Any]
) -> None:
    """Stop the response and wait until its action has restored the player."""
    try:
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            SERVICE_MEDIA_STOP,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
        async with asyncio.timeout(SQUEEZEBOX_RESTORE_TIMEOUT):
            await asyncio.shield(call)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning(
            "%s did not return to its media: %s", entity_id, type(err).__name__
        )


async def async_announce_esphome(
    hass: HomeAssistant, entity_id: str, url: str, bypass_proxy: bool = False
) -> None:
    """Let an ESPHome media player play the response over its media.

    Returns when the player has the address, not when the response has ended. It has no
    separate volume for a single announcement. Errors can contain the URL with its
    token and must not be logged.

    Home Assistant converts the audio, unless it is bypassed for audio that already has
    the format of the player.
    """
    data: dict[str, Any] = {
        ATTR_ENTITY_ID: entity_id,
        ATTR_MEDIA_ANNOUNCE: True,
        ATTR_MEDIA_CONTENT_ID: url,
        ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC,
    }
    if bypass_proxy:
        data[ATTR_MEDIA_EXTRA] = {"bypass_proxy": True}
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_PLAY_MEDIA, data, blocking=True
    )


async def async_cancel_voice_pe(hass: HomeAssistant, entity_id: str) -> None:
    """End an announcement on the Voice PE itself.

    The stop action of Home Assistant only ends media, not an announcement. A new
    announcement replaces the old one, so a moment of silence ends it.
    """
    try:
        await async_announce_esphome(hass, entity_id, f"{URL_PATH}{PAUSE_NAME}")
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning(
            "Cannot cancel the response on %s: %s", entity_id, type(err).__name__
        )


async def async_announce(
    hass: HomeAssistant,
    platform: str | None,
    entity_id: str,
    url: str,
    speech_volume: int | None,
) -> None:
    """Announce with the adapter of the integration, see player_types.py.

    When it returns depends on the integration (reports_end).
    """
    if platform == ESPHOME:
        await async_announce_esphome(hass, entity_id, url)
    elif platform == MUSIC_ASSISTANT:
        await async_announce_music_assistant(hass, entity_id, url, speech_volume)
    elif platform == SQUEEZEBOX:
        await async_announce_squeezebox(hass, entity_id, url, speech_volume)
    else:
        await async_announce_sonos(hass, entity_id, url, speech_volume)
