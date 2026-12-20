"""Lower the music while a Voice PE listens, see docs/checks.md "Music while listening"."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerEntityFeature as Feature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_HOMEASSISTANT_STOP,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.hass_dict import HassKey

from .output import Changes, async_wait_for_player
from .player_state import PlayerSnapshot, async_capture_player
from .queue import async_get_queue
from .strategy import RUNNING_STATES
from .user_change import VolumeWatch

_LOGGER = logging.getLogger(__name__)

# State of the satellite between the wake word and the end of the question.
STATE_LISTENING = "listening"

# Share of the old volume that remains while listening.
DUCK_FACTOR = 0.3
# Not 0, because players can report that as muted.
MIN_LEVEL = 0.01
# Seconds after which the volume returns even if the satellite still listens.
MAX_LISTENING = 60
# Seconds for one action.
ACTION_TIMEOUT = 10
# Seconds until the player has to report the old volume, and how often it is set.
REPORT_TIMEOUT = 5
ATTEMPTS = 2
# Seconds to wait for a player that became unavailable while its music was lowered.
RETURN_TIMEOUT = 600
# Seconds a response waits for the old volume.
RELEASE_TIMEOUT = 10

DATA_DUCKING: HassKey[dict[str, PlayerDucking]] = HassKey("voiceport_ducking")


@dataclass(slots=True, eq=False)
class _Lowered:
    """A volume that has to be restored."""

    before: PlayerSnapshot
    old_level: float
    own_level: float
    watch: VolumeWatch
    # The player has accepted the old volume, but may not have reported it yet.
    accepted: asyncio.Event = field(default_factory=asyncio.Event)
    restored: asyncio.Event = field(default_factory=asyncio.Event)


class PlayerDucking:
    """Lower one player while at least one of its satellites listens.

    Shared by all config entries with this player, so that the second satellite
    does not take the lowered volume for the old one. It outlives a reload.
    """

    def __init__(self, hass: HomeAssistant, entity_id: str) -> None:
        """Start without listening satellites."""
        self._hass = hass
        self._entity_id = entity_id
        # Listening config entries with their time limit.
        self._listening: dict[str, asyncio.TimerHandle] = {}
        # Somebody started listening and the volume was not handled yet.
        self._requested = False
        self._lowered: _Lowered | None = None
        self._task: asyncio.Task[None] | None = None
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_hass_stops)

    @callback
    def async_start(self, entry_id: str) -> None:
        """Lower the music, because the satellite of this entry listens."""
        self._async_forget(entry_id)
        self._listening[entry_id] = self._hass.loop.call_later(
            MAX_LISTENING, self.async_stop, entry_id
        )
        self._requested = True
        self._async_update()

    @callback
    def async_stop(self, entry_id: str) -> None:
        """Restore the volume, unless another satellite still listens."""
        if self._async_forget(entry_id) and not self._listening:
            self._requested = False
            self._async_update()

    async def async_release(self, wait_for_report: bool = True) -> None:
        """Restore the volume before a response, even if somebody listens.

        Without waiting for the report, the old volume is set, but the state of the
        player can still show the lowered one. Reports can take seconds, see
        docs/checks.md "Performance".

        Must be called while the player is reserved in the queue. Then nothing
        is lowered until the response has ended.
        """
        for entry_id in list(self._listening):
            self._async_forget(entry_id)
        self._requested = False
        lowered = self._lowered
        if lowered is None or async_capture_player(self._hass, self._entity_id) is None:
            return
        self._async_update()
        try:
            async with asyncio.timeout(RELEASE_TIMEOUT):
                await (lowered.restored if wait_for_report else lowered.accepted).wait()
        except TimeoutError:
            _LOGGER.warning("%s did not return to its volume in time", self._entity_id)

    @callback
    def _async_forget(self, entry_id: str) -> bool:
        """Return whether the entry was listening."""
        if (timer := self._listening.pop(entry_id, None)) is None:
            return False
        timer.cancel()
        return True

    @callback
    def _async_hass_stops(self, event: Event) -> None:
        """Restore in a new task, because background tasks are cancelled now."""
        for entry_id in list(self._listening):
            self._async_forget(entry_id)
        self._requested = False
        if (
            self._lowered is not None
            and async_capture_player(self._hass, self._entity_id) is not None
        ):
            self._hass.async_create_task(
                self._async_restore(self._lowered),
                f"voiceport volume {self._entity_id}",
            )

    @callback
    def _async_update(self) -> None:
        """Let one task at a time bring the player to the wanted volume."""
        if self._task is None or self._task.done():
            self._task = self._hass.async_create_background_task(
                self._async_run(), f"voiceport ducking {self._entity_id}"
            )

    async def _async_run(self) -> None:
        """Follow the requests until nothing is left to do."""
        while True:
            if self._lowered is not None:
                if self._listening:
                    return
                await self._async_restore(self._lowered)
            elif self._requested:
                # A response that is still playing or being stopped comes first.
                async with async_get_queue(self._hass).async_get_lock(self._entity_id):
                    if self._requested:
                        self._requested = False
                        await self._async_lower()
            else:
                return

    async def _async_lower(self) -> None:
        """Lower the volume if music is audible and the volume can be restored."""
        before = async_capture_player(self._hass, self._entity_id)
        if (
            before is None
            or before.state not in RUNNING_STATES
            or before.volume_level is None
            or before.is_volume_muted
            # A group would overwrite the different volumes of its members.
            or before.is_group
            or before.assumed_state
            or Feature.VOLUME_SET not in before.supported_features
        ):
            return
        old_level = before.volume_level
        own_level = max(MIN_LEVEL, round(old_level * DUCK_FACTOR, 2))
        if own_level >= old_level:
            return
        changes = Changes(volume_level=old_level, speech_level=own_level)
        # Before the action, because one that fails can still have an effect.
        self._lowered = _Lowered(
            before, old_level, own_level, VolumeWatch(self._hass, before, changes)
        )
        await self._async_call(
            SERVICE_VOLUME_SET, **{ATTR_MEDIA_VOLUME_LEVEL: own_level}
        )

    async def _async_restore(self, lowered: _Lowered) -> None:
        """Return to the old volume, unless the user has chosen another one."""
        if async_capture_player(self._hass, self._entity_id) is None:
            # Home Assistant silently ignores actions for unavailable players.
            await async_wait_for_player(
                self._hass, self._entity_id, lambda _: True, RETURN_TIMEOUT
            )
        for _ in range(ATTEMPTS):
            if await self._async_set_old_volume(lowered):
                break
        else:
            _LOGGER.warning("%s did not return to its volume", self._entity_id)
        # Not in "finally": If Home Assistant stops, it restores once more.
        lowered.watch.stop()
        lowered.accepted.set()
        lowered.restored.set()
        if self._lowered is lowered:
            self._lowered = None

    async def _async_set_old_volume(self, lowered: _Lowered) -> bool:
        """Return whether the player has the old volume or one the user chose."""
        current = async_capture_player(self._hass, self._entity_id)
        if current is None:
            return False
        if lowered.watch.is_volume_chosen():
            return True
        # Setting the volume can unmute a player that the user muted meanwhile.
        # Players that round to 0 can report muted without anybody's choice.
        mute = lowered.watch.is_muted() and current.volume_level != 0
        if mute and Feature.VOLUME_MUTE not in lowered.before.supported_features:
            return True
        is_set = await self._async_call(
            SERVICE_VOLUME_SET, **{ATTR_MEDIA_VOLUME_LEVEL: lowered.old_level}
        )
        if mute:
            await self._async_call(
                SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: True}
            )
        if not is_set:
            return False
        lowered.accepted.set()
        # Whoever reads the volume next must not take the lowered one for the old.
        reported = await async_wait_for_player(
            self._hass,
            self._entity_id,
            lambda player: (
                player.volume_level is not None
                and abs(player.volume_level - lowered.old_level)
                < abs(player.volume_level - lowered.own_level)
            ),
            REPORT_TIMEOUT,
        )
        return reported is not None

    async def _async_call(self, service: str, **data: Any) -> bool:
        """Call an action and return whether it succeeded."""
        try:
            async with asyncio.timeout(ACTION_TIMEOUT):
                await self._hass.services.async_call(
                    MEDIA_PLAYER_DOMAIN,
                    service,
                    {ATTR_ENTITY_ID: self._entity_id, **data},
                    blocking=True,
                )
        except Exception as err:  # noqa: BLE001
            # The message could contain the URL of the media with its token.
            _LOGGER.warning(
                "Changing the volume of %s failed at %s: %s",
                self._entity_id,
                service,
                type(err).__name__,
            )
            return False
        return True


@callback
def async_get_ducking(hass: HomeAssistant, player: str) -> PlayerDucking:
    """Return the ducking of a player, shared by all config entries."""
    players = hass.data.setdefault(DATA_DUCKING, {})
    if player not in players:
        players[player] = PlayerDucking(hass, player)
    return players[player]


@callback
def async_duck_while_listening(
    hass: HomeAssistant, entry: ConfigEntry, satellite: str, player: str
) -> None:
    """Lower the player whenever the satellite listens, until the entry is unloaded."""
    ducking = async_get_ducking(hass, player)

    @callback
    def _async_changed(event: Event[EventStateChangedData]) -> None:
        new, old = event.data["new_state"], event.data["old_state"]
        if new is None or new.state != STATE_LISTENING:
            ducking.async_stop(entry.entry_id)
        elif old is None or old.state != STATE_LISTENING:
            ducking.async_start(entry.entry_id)

    entry.async_on_unload(lambda: ducking.async_stop(entry.entry_id))
    entry.async_on_unload(
        async_track_state_change_event(hass, satellite, _async_changed)
    )
