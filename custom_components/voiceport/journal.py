"""Remember changed volumes across a crash, see docs/fast_path.md.

VoicePort lowers music and sets a speech volume. If Home Assistant crashes meanwhile, the
old volume would be lost, and the next question would take the changed one for it. Only
the storage, volume.py restores.
"""

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

STORAGE_KEY = "voiceport.volumes"
STORAGE_VERSION = 1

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

    async def async_load(self) -> dict[str, dict[str, Any]]:
        """Return what the last run has left behind and keep it."""
        left = await self._store.async_load() or {}
        for entity_id, volume in left.items():
            self._volumes.setdefault(entity_id, volume)
        return left

    @callback
    def async_is_current(self, entity_id: str, noted: dict[str, Any]) -> bool:
        """Return whether nothing was noted for the player since."""
        return self._volumes.get(entity_id) is noted


@callback
def async_get_journal(hass: HomeAssistant) -> VolumeJournal:
    """Return the journal shared by all config entries."""
    if DATA_JOURNAL not in hass.data:
        hass.data[DATA_JOURNAL] = VolumeJournal(hass)
    return hass.data[DATA_JOURNAL]
