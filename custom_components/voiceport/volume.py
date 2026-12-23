"""The only place that changes the volume of a speaker, see ARCHITECTURE.md "Volume".

Lowering while listening and the speech volume both borrow the volume and give it back.
Here is known which volume is the real one, even if the player still reports another.
What the user chooses in the meantime always wins.
"""

import asyncio
import logging
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerEntityFeature as Feature,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_VOLUME_DOWN,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
    SERVICE_VOLUME_UP,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from .journal import async_get_journal
from .player_state import PlayerSnapshot, async_capture_player, async_wait_for_player
from .queue import async_get_queue
from .speaker import async_get_speaker_key
from .user_change import STEP_TOLERANCE, VolumeChange, VolumeWatch

_LOGGER = logging.getLogger(__name__)

# Seconds for one action, so a player that does not answer does not block the queue.
ACTION_TIMEOUT = 10
# Seconds in which a player can still report the volume that was already given back.
LATE_REPORT = 10
# Seconds a player may take to appear after the start of Home Assistant.
RETURN_TIMEOUT = 600

DATA_VOLUMES: HassKey[dict[str, SpeakerVolume]] = HassKey("voiceport_speaker_volumes")


class Returned(Enum):
    """What happened when the volume was given back."""

    # The player has accepted the old volume.
    SET = auto()
    # The volume belongs to the user, or was never changed.
    KEPT = auto()
    # The player is unavailable or the action failed.
    FAILED = auto()


@dataclass(frozen=True, slots=True)
class _OnItsWay:
    """An old volume that was set, but not reported yet."""

    old: float
    own: float
    until: float


def is_nearer(level: float, one: float, other: float) -> bool:
    """Return whether a level belongs to the first volume rather than to the second.

    Players with few steps report a value near the one that was set.
    """
    return abs(level - one) < abs(level - other)


def _is_rounded_to_zero(own: float | None, level: float | None) -> bool:
    """Return whether the own volume is so low that it can be reported as muted."""
    return own is not None and (
        own == 0 or (level == 0 and round(own * 100) <= STEP_TOLERANCE)
    )


class SpeakerVolume:
    """The volume of one speaker, shared by all its entities and config entries.

    Whoever changes it for longer must hold the lock of the speaker in the queue.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Start with the volume the player reports."""
        self._hass = hass
        self._on_its_way: _OnItsWay | None = None

    @callback
    def _async_get_on_its_way(self) -> _OnItsWay | None:
        if (
            self._on_its_way is not None
            and self._hass.loop.time() > self._on_its_way.until
        ):
            self._on_its_way = None
        return self._on_its_way

    @property
    def late_level(self) -> float | None:
        """The own volume that the player can still report, although it is over."""
        on_its_way = self._async_get_on_its_way()
        return None if on_its_way is None else on_its_way.own

    @callback
    def async_capture(self, entity_id: str) -> PlayerSnapshot | None:
        """Return the player with its real volume, not with a late report of the own."""
        player = async_capture_player(self._hass, entity_id)
        on_its_way = self._async_get_on_its_way()
        if player is None or on_its_way is None:
            return player
        level = player.volume_level
        if level is None or is_nearer(level, on_its_way.own, on_its_way.old):
            return replace(player, volume_level=on_its_way.old)
        return player

    async def async_borrow(
        self, player: PlayerSnapshot, level: float, change: VolumeChange
    ) -> None:
        """Set an own volume and note in the change what has to be given back.

        Noted before the actions, because one that fails can still have an effect. Raises
        the errors of the actions.
        """
        old = player.volume_level
        if old is not None and round(old * 100) != round(level * 100):
            change.volume_level = old
            change.speech_level = level
            async_get_journal(self._hass).async_note(
                player.entity_id, old, level, player.is_volume_muted is True
            )
            await self._async_call(player.entity_id, level=level)
        # After the volume, so nothing is audible at the old one.
        if player.is_volume_muted and level > 0:
            change.unmuted = True
            await self._async_call(player.entity_id, mute=False)

    async def async_give_back(
        self, before: PlayerSnapshot, change: VolumeChange, watch: VolumeWatch
    ) -> Returned:
        """Set the old volume and mute, unless the user has chosen something else.

        Returns when the player has accepted it, not when it has reported it.
        """
        entity_id = before.entity_id
        current = async_capture_player(self._hass, entity_id)
        if current is None:
            # Home Assistant silently ignores actions for unavailable players.
            return Returned.FAILED
        set_volume = change.volume_level is not None and not watch.is_volume_chosen()
        if change.unmuted:
            mute = not watch.is_unmute_chosen()
        else:
            # Setting the volume can unmute a player that was muted before or by the
            # user. At volume 0, players can report muted without anybody's choice.
            mute = set_volume and (
                before.is_volume_muted is True
                or (
                    watch.is_muted()
                    and not _is_rounded_to_zero(
                        change.speech_level, current.volume_level
                    )
                )
            )
            if mute and Feature.VOLUME_MUTE not in before.supported_features:
                # Could not be muted again, so the choice of the user comes first.
                set_volume = mute = False
        is_set = not set_volume or await self.async_set(
            entity_id, level=change.volume_level
        )
        # After the volume, because setting it can unmute the player.
        if mute:
            await self.async_set(entity_id, mute=True)
        if not is_set:
            return Returned.FAILED
        return Returned.SET if set_volume else Returned.KEPT

    @callback
    def async_settle(self, entity_id: str, change: VolumeChange) -> None:
        """Nothing is left to give back, also after a crash."""
        if change.speech_level is not None:
            async_get_journal(self._hass).async_forget(entity_id, change.speech_level)

    @callback
    def async_expect(self, old: float, own: float) -> None:
        """Count on the old volume, which the player has accepted but not reported."""
        self._on_its_way = _OnItsWay(old, own, self._hass.loop.time() + LATE_REPORT)

    async def async_set(
        self,
        entity_id: str,
        *,
        level: float | None = None,
        mute: bool | None = None,
        step_up: bool | None = None,
    ) -> bool:
        """Set one of the values and return whether it succeeded."""
        try:
            async with asyncio.timeout(ACTION_TIMEOUT):
                await self._async_call(
                    entity_id, level=level, mute=mute, step_up=step_up
                )
        except Exception as err:  # noqa: BLE001
            # The message could contain the URL of the media with its token.
            _LOGGER.warning(
                "Changing the volume of %s failed at %s: %s",
                entity_id,
                _get_service(level, mute, step_up),
                type(err).__name__,
            )
            return False
        return True

    async def _async_call(
        self,
        entity_id: str,
        *,
        level: float | None = None,
        mute: bool | None = None,
        step_up: bool | None = None,
    ) -> None:
        data: dict[str, Any] = {ATTR_ENTITY_ID: entity_id}
        if level is not None:
            self._on_its_way = None
            data[ATTR_MEDIA_VOLUME_LEVEL] = level
        elif mute is not None:
            data[ATTR_MEDIA_VOLUME_MUTED] = mute
        await self._hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, _get_service(level, mute, step_up), data, blocking=True
        )


def _get_service(level: float | None, mute: bool | None, step_up: bool | None) -> str:
    if level is not None:
        return SERVICE_VOLUME_SET
    if mute is not None:
        return SERVICE_VOLUME_MUTE
    return SERVICE_VOLUME_UP if step_up else SERVICE_VOLUME_DOWN


@callback
def async_get_volume(hass: HomeAssistant, entity_id: str) -> SpeakerVolume:
    """Return the volume of the speaker this entity belongs to."""
    volumes = hass.data.setdefault(DATA_VOLUMES, {})
    key = async_get_speaker_key(hass, entity_id)
    if key not in volumes:
        volumes[key] = SpeakerVolume(hass)
    return volumes[key]


async def async_recover_volumes(hass: HomeAssistant) -> None:
    """Start to give back what a crash has left behind."""
    for entity_id, noted in (await async_get_journal(hass).async_load()).items():
        hass.async_create_background_task(
            _async_recover(hass, entity_id, noted), f"voiceport recover {entity_id}"
        )


async def _async_recover(
    hass: HomeAssistant, entity_id: str, noted: dict[str, Any]
) -> None:
    """Restore one player, unless somebody has chosen another volume."""
    journal = async_get_journal(hass)
    await async_wait_for_player(
        hass,
        entity_id,
        lambda player: player.volume_level is not None,
        RETURN_TIMEOUT,
    )
    async with async_get_queue(hass).async_get_lock(entity_id):
        if not journal.async_is_current(entity_id, noted):
            # Changed again meanwhile, so somebody else restores it.
            return
        current = async_capture_player(hass, entity_id)
        if current is None or current.volume_level is None:
            # Tried again at the next start.
            return
        if is_nearer(current.volume_level, noted["own"], noted["old"]):
            _LOGGER.info("Restoring the volume of %s after a crash", entity_id)
            volume = async_get_volume(hass, entity_id)
            if not await volume.async_set(entity_id, level=noted["old"]) or (
                noted["muted"] and not await volume.async_set(entity_id, mute=True)
            ):
                return
        journal.async_forget(entity_id)
