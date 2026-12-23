"""Receive and validate the events of the Voice PE, see docs/protocol.md.

Log messages never contain event data other than a validated ID. The URL holds an
access token, and any other field could hold spoken text.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.network import is_hass_url
from yarl import URL

from .const import EVENT_PREPARE, EVENT_STOP, EVENT_TTS

_LOGGER = logging.getLogger(__name__)

# 16 hex digits, as the firmware writes them.
ID_PATTERN = re.compile(r"[0-9a-f]{16}")
# Home Assistant names the stream "<random token>.<file extension>".
TTS_PATH_PATTERN = re.compile(r"/api/tts_proxy/[A-Za-z0-9_-]+\.[A-Za-z0-9]+")

# Media of an announcement, converted by ESPHome for one device. The device ID comes
# before the random token.
MEDIA_PATH_PATTERN = re.compile(
    r"/api/esphome/ffmpeg_proxy/([A-Za-z0-9_-]+)/[A-Za-z0-9_-]+\.[A-Za-z0-9]+"
)


@dataclass(frozen=True, slots=True)
class SpeechRequest:
    """One validated response or announcement to play."""

    device_id: str
    request_id: str
    # Not in repr, so that logging a request cannot leak the token.
    url: str = field(repr=False)
    # Media instead of speech. Home Assistant converts it anew for every request and
    # ends a conversion that is still running, so it must not be loaded twice at once.
    is_media: bool = False
    # Loop time of the event.
    received_at: float = 0.0
    # Version of the protocol, see docs/protocol.md.
    version: int = 1


class InvalidEventError(Exception):
    """The event is not usable. The message is safe to log."""


def parse_request_id(data: dict[str, Any]) -> str:
    """Return the validated ID of an event."""
    request_id = data.get("id")
    if not isinstance(request_id, str) or not ID_PATTERN.fullmatch(request_id):
        raise InvalidEventError("missing or malformed ID")
    return request_id


def parse_version(data: dict[str, Any]) -> int:
    """Return the version of the protocol, 1 for firmware that does not send it."""
    value = data.get("v")
    return int(value) if isinstance(value, str) and value.isdecimal() else 1


@callback
def async_parse_url(
    hass: HomeAssistant, data: dict[str, Any], device_id: str
) -> tuple[str, bool]:
    """Return the validated URL of an event and whether it is media, not speech."""
    value = data.get("url")
    if not isinstance(value, str) or not value:
        raise InvalidEventError("missing URL")
    try:
        url = URL(value)
        own_origin = is_hass_url(hass, value)
    except ValueError:
        # The original error can quote the URL, so it must not be chained.
        raise InvalidEventError("malformed URL") from None
    if not own_origin:
        raise InvalidEventError(
            "URL does not belong to this Home Assistant, check the internal and"
            " external URL in its network settings"
        )
    media = MEDIA_PATH_PATTERN.fullmatch(url.raw_path)
    is_media = media is not None and media[1] == device_id
    if (
        not (is_media or TTS_PATH_PATTERN.fullmatch(url.raw_path))
        or url.raw_query_string
        or url.raw_fragment
    ):
        raise InvalidEventError("URL is not a TTS stream or announcement")
    return str(url), is_media


@callback
def async_listen(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_id: str,
    on_speech: Callable[[SpeechRequest], None],
    on_stop: Callable[[str], None],
    on_reject: Callable[[str], None],
    on_prepare: Callable[[str], None],
) -> None:
    """Pass on valid events of this Voice PE until the entry is unloaded.

    A response with a valid ID but an unusable URL is rejected with its ID.
    """

    @callback
    def _async_is_own_device(data: dict[str, Any]) -> bool:
        """Ignore other satellites silently, they can have their own entry."""
        return data.get(ATTR_DEVICE_ID) == device_id

    @callback
    def _async_tts(event: Event) -> None:
        request_id: str | None = None
        try:
            request_id = parse_request_id(event.data)
            url, is_media = async_parse_url(hass, event.data, device_id)
        except InvalidEventError as err:
            _LOGGER.warning("Rejected response of %s: %s", entry.title, err)
            if request_id is not None:
                on_reject(request_id)
            return
        on_speech(
            SpeechRequest(
                device_id=device_id,
                request_id=request_id,
                url=url,
                is_media=is_media,
                received_at=hass.loop.time(),
                version=parse_version(event.data),
            )
        )

    @callback
    def _async_stop(event: Event) -> None:
        try:
            request_id = parse_request_id(event.data)
        except InvalidEventError as err:
            _LOGGER.warning("Rejected stop of %s: %s", entry.title, err)
            return
        on_stop(request_id)

    @callback
    def _async_prepare(event: Event) -> None:
        try:
            request_id = parse_request_id(event.data)
        except InvalidEventError as err:
            _LOGGER.warning("Rejected announcement of %s: %s", entry.title, err)
            return
        on_prepare(request_id)

    for event_type, listener in (
        (EVENT_TTS, _async_tts),
        (EVENT_STOP, _async_stop),
        (EVENT_PREPARE, _async_prepare),
    ):
        entry.async_on_unload(
            hass.bus.async_listen(
                event_type, listener, event_filter=_async_is_own_device
            )
        )
