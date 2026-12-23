"""Remember changed volumes across a crash, see docs/fast_path.md.

VoicePort lowers music and sets a speech volume. If Home Assistant crashes meanwhile, the
old volume would be lost, and the next question would take the changed one for it.
"""

import logging
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .player_state import async_capture_player

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = "voiceport.volumes"
STORAGE_VERSION = 1
# Seconds a player may take to appear after the start of Home Assistant.
RETURN_TIMEOUT = 600

DATA_JOURNAL: HassKey[VolumeJournal] = HassKey("voiceport_journal")


class VolumeJournal:
    """The old volume of every player whose volume VoicePort has changed."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start empty."""
        self._hass = hass
        self._store: Store[dict[str, dict[str, Any]]] = Store(
            hass, STORAGE_VERSION, STORAGE_KEY
        )
        self._volumes: dict[str, dict[str, Any]] = {}

    @callback
    def async_note(
        self, entity_id: str, old: float, own: float, muted: bool = False
    ) -> None:
        """Remember the old volume. Does not wait for the disk."""
        self._volumes[entity_id] = {"old": old, "own": own, "muted": muted}
        self._async_save()

    @callback
    def async_forget(self, entity_id: str, own: float | None = None) -> None:
        """The volume is back, or belongs to the user.

        With the changed volume, only if it was not changed again meanwhile.
        """
        volume = self._volumes.get(entity_id)
        if volume is not None and own in (None, volume["own"]):
            del self._volumes[entity_id]
            self._async_save()

    @callback
    def _async_save(self) -> None:
        self._store.async_delay_save(lambda: dict(self._volumes), 0)

    async def async_recover(self) -> None:
        """Start to restore what a crash has left behind."""
        left = await self._store.async_load() or {}
        for entity_id, volume in left.items():
            self._volumes.setdefault(entity_id, volume)
            self._hass.async_create_background_task(
                self._async_restore(entity_id, volume),
                f"voiceport recover {entity_id}",
            )

    async def _async_restore(self, entity_id: str, volume: dict[str, Any]) -> None:
        """Restore one player, unless somebody has chosen another volume."""
        # Imported late, because the output uses the journal too.
        from .output import async_wait_for_player  # noqa: PLC0415
        from .queue import async_get_queue  # noqa: PLC0415

        await async_wait_for_player(
            self._hass,
            entity_id,
            lambda player: player.volume_level is not None,
            RETURN_TIMEOUT,
        )
        async with async_get_queue(self._hass).async_get_lock(entity_id):
            if self._volumes.get(entity_id) is not volume:
                # Changed again meanwhile, so somebody else restores it.
                return
            current = async_capture_player(self._hass, entity_id)
            if current is None or current.volume_level is None:
                # Tried again at the next start.
                return
            old, own = volume["old"], volume["own"]
            if abs(current.volume_level - own) < abs(current.volume_level - old):
                _LOGGER.info("Restoring the volume of %s after a crash", entity_id)
                try:
                    await self._async_call(
                        SERVICE_VOLUME_SET, entity_id, {ATTR_MEDIA_VOLUME_LEVEL: old}
                    )
                    if volume["muted"]:
                        await self._async_call(
                            SERVICE_VOLUME_MUTE,
                            entity_id,
                            {ATTR_MEDIA_VOLUME_MUTED: True},
                        )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning(
                        "Cannot restore the volume of %s: %s",
                        entity_id,
                        type(err).__name__,
                    )
                    return
            self.async_forget(entity_id)

    async def _async_call(
        self, service: str, entity_id: str, data: dict[str, Any]
    ) -> None:
        await self._hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            service,
            {ATTR_ENTITY_ID: entity_id, **data},
            blocking=True,
        )


@callback
def async_get_journal(hass: HomeAssistant) -> VolumeJournal:
    """Return the journal shared by all config entries."""
    if DATA_JOURNAL not in hass.data:
        hass.data[DATA_JOURNAL] = VolumeJournal(hass)
    return hass.data[DATA_JOURNAL]
