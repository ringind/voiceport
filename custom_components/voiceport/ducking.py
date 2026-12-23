"""Lower the music while a Voice PE listens, see docs/checks.md "Music while listening"."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_HOMEASSISTANT_STOP,
    SERVICE_VOLUME_DOWN,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
    SERVICE_VOLUME_UP,
    STATE_IDLE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.hass_dict import HassKey

from .announce import (
    async_announce_sonos,
    async_cancel_sonos,
    async_get_cancel_button,
)
from .journal import async_get_journal
from .output import Changes, async_wait_for_player
from .player_state import PlayerSnapshot, async_capture_player
from .queue import async_get_queue
from .sounds import SILENCE_NAME, URL_PATH
from .speaker import async_get_speaker_key
from .strategy import (
    ESPHOME,
    REPORTED_PLATFORMS,
    RUNNING_STATES,
    Strategy,
    check_player,
)
from .user_change import VolumeWatch
from .volume_command import (
    VolumeCommand,
    async_is_same_speaker,
    async_listen_for_commands,
)

_LOGGER = logging.getLogger(__name__)

# State of the satellite between the wake word and the end of the question.
STATE_LISTENING = "listening"
# States of the satellite in which no question is open.
RESTING_STATES = frozenset({STATE_IDLE, STATE_UNAVAILABLE, STATE_UNKNOWN})

# Share of the old volume that remains while listening.
DUCK_FACTOR = 0.3
# Not 0, because players can report that as muted.
MIN_LEVEL = 0.01
# Seconds after which the volume returns even if the satellite still listens.
MAX_LISTENING = 60
# The same for further players, which stay low until the response has ended.
MAX_HOLD = 300
# Seconds for one action.
ACTION_TIMEOUT = 10
# Seconds until the player has to report the old volume, and how often it is set.
REPORT_TIMEOUT = 5
ATTEMPTS = 2
# Seconds to wait for a player that became unavailable while its music was lowered.
RETURN_TIMEOUT = 600
# Seconds a response waits for the old volume.
RELEASE_TIMEOUT = 10
# Seconds after the return to the old volume in which a volume command can still have
# met the lowered one.
COMMAND_WINDOW = 2

# Announcements on these players use or restore the volume of the music.
WAIT_PLATFORMS = REPORTED_PLATFORMS | {ESPHOME}

# TVs often only report that they are on. Lowering one that is silent does no harm.
AUDIBLE_STATES = RUNNING_STATES | {MediaPlayerState.ON}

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
    # The action for the old volume succeeded.
    is_set: bool = False
    # A response has taken over the volume, so it must not be set again.
    is_handed_over: bool = False


@dataclass(frozen=True, slots=True)
class Handover:
    """The volume a response continues with, before the player has reported it."""

    old_level: float
    # The player can still report this one.
    own_level: float


@dataclass(slots=True, eq=False)
class _Clip:
    """A silent announcement, for which Sonos lowers the music itself."""

    accepted: asyncio.Event = field(default_factory=asyncio.Event)
    restored: asyncio.Event = field(default_factory=asyncio.Event)


@dataclass(slots=True, eq=False)
class _Repeat:
    """A volume command that has to be applied to the old volume."""

    lowered: _Lowered
    command: VolumeCommand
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
        # Whether Sonos should lower the music itself, and its announcement for that.
        self._use_clip = False
        self._clip: _Clip | None = None
        # The last lowered volume and when it was restored, for volume commands.
        self._last: _Lowered | None = None
        self._restored_at = 0.0
        self._repeat: _Repeat | None = None
        self._last_command_id: str | None = None
        self._task: asyncio.Task[None] | None = None
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_hass_stops)

    @callback
    def async_use(self, entity_id: str) -> None:
        """Use another entity of the same speaker if this one is not available."""
        if (
            entity_id != self._entity_id
            and self._lowered is None
            and self._clip is None
            and self._repeat is None
            and (self._task is None or self._task.done())
            and async_capture_player(self._hass, self._entity_id) is None
        ):
            self._entity_id = entity_id

    @callback
    def async_start(
        self, entry_id: str, use_clip: bool = False, limit: float | None = None
    ) -> None:
        """Lower the music, because the satellite of this entry listens."""
        self._async_forget(entry_id)
        self._listening[entry_id] = self._hass.loop.call_later(
            MAX_LISTENING if limit is None else limit, self.async_stop, entry_id
        )
        self._requested = True
        self._use_clip = use_clip
        self._async_update()

    @callback
    def async_stop(self, entry_id: str) -> None:
        """Restore the volume, unless another satellite still listens."""
        if self._async_forget(entry_id) and not self._listening:
            self._requested = False
            self._async_update()

    @callback
    def async_repeat(self, command: VolumeCommand) -> None:
        """Apply a volume command again if it can have met the lowered volume."""
        lowered = self._lowered
        if (
            lowered is None
            and self._hass.loop.time() - self._restored_at <= COMMAND_WINDOW
        ):
            lowered = self._last
        if lowered is None or command.command_id == self._last_command_id:
            return
        # Whoever addresses the player wants to hear the result: it no longer stays
        # low until the end of the response (further players, N4b).
        for entry_id in list(self._listening):
            self._async_forget(entry_id)
        self._requested = False
        self._last_command_id = command.command_id
        self._repeat = _Repeat(lowered, command)
        self._async_update()

    async def async_release(
        self, wait_for_report: bool = True, hand_over: bool = False
    ) -> Handover | None:
        """Restore the volume before a response, even if somebody listens.

        Without waiting for the report, the old volume is set, but the state of the
        player can still show the lowered one. Reports can take seconds, see
        docs/checks.md "Performance". If the volume can be handed over, this does not
        wait either and returns the old volume, which the player still has to report.

        Must be called while the player is reserved in the queue. Then nothing
        is lowered until the response has ended.
        """
        for entry_id in list(self._listening):
            self._async_forget(entry_id)
        self._requested = False
        open_changes = [
            change
            for change in (self._lowered, self._clip, self._repeat)
            if change is not None
        ]
        if (
            not open_changes
            or async_capture_player(self._hass, self._entity_id) is None
        ):
            return None
        lowered = self._lowered
        if (
            not hand_over
            or open_changes != [lowered]
            or lowered is None
            # Muting could be undone by the volume, so it needs the whole way.
            or lowered.watch.is_muted()
        ):
            lowered = None
        if lowered is not None:
            wait_for_report = False
        self._async_update()
        try:
            async with asyncio.timeout(RELEASE_TIMEOUT):
                for change in open_changes:
                    await (
                        change.restored if wait_for_report else change.accepted
                    ).wait()
        except TimeoutError:
            _LOGGER.warning("%s did not return to its volume in time", self._entity_id)
            return None
        if lowered is None or self._lowered is not lowered or not lowered.is_set:
            # Already reported, or the user has chosen another volume.
            return None
        lowered.is_handed_over = True
        lowered.restored.set()
        self._async_finish(lowered)
        return Handover(lowered.old_level, lowered.own_level)

    @callback
    def _async_finish(self, lowered: _Lowered) -> None:
        """Note that the old volume is back."""
        if self._lowered is lowered:
            self._lowered = None
            self._last = lowered
            self._restored_at = self._hass.loop.time()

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
            elif self._clip is not None:
                if self._listening:
                    return
                await self._async_end_clip(self._clip)
            elif self._repeat is not None:
                await self._async_apply(self._repeat)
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
            or before.state not in AUDIBLE_STATES
            or before.volume_level is None
            or before.is_volume_muted
            # A group would overwrite the different volumes of its members.
            or before.is_group
            or before.assumed_state
            or Feature.VOLUME_SET not in before.supported_features
        ):
            return
        if self._use_clip and await self._async_start_clip():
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
        async_get_journal(self._hass).async_note(self._entity_id, old_level, own_level)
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
            if await self._async_set_old_volume(lowered) or lowered.is_handed_over:
                async_get_journal(self._hass).async_forget(
                    self._entity_id, lowered.own_level
                )
                break
        else:
            _LOGGER.warning("%s did not return to its volume", self._entity_id)
        # Not in "finally": If Home Assistant stops, it restores once more.
        lowered.watch.stop()
        lowered.accepted.set()
        lowered.restored.set()
        self._async_finish(lowered)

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
        lowered.is_set = True
        lowered.accepted.set()
        # Whoever reads the volume next must not take the lowered one for the old.
        reported = await async_wait_for_player(
            self._hass,
            self._entity_id,
            lambda player: (
                lowered.is_handed_over
                or player.volume_level is not None
                and abs(player.volume_level - lowered.old_level)
                < abs(player.volume_level - lowered.own_level)
            ),
            REPORT_TIMEOUT,
        )
        return reported is not None

    async def _async_start_clip(self) -> bool:
        """Play silence, for which Sonos lowers the music. False if not possible."""
        button = async_get_cancel_button(self._hass, self._entity_id)
        if button is None or button.disabled:
            # The silence could not be ended, and the response would wait for it.
            return False
        clip = self._clip = _Clip()
        try:
            async with asyncio.timeout(ACTION_TIMEOUT):
                await async_announce_sonos(
                    self._hass, self._entity_id, f"{URL_PATH}{SILENCE_NAME}", None
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Cannot lower %s with an announcement: %s",
                self._entity_id,
                type(err).__name__,
            )
            # It can have started anyway.
            await self._async_end_clip(clip)
            return False
        return True

    async def _async_end_clip(self, clip: _Clip) -> None:
        """End the silence. It also ends by itself after some seconds."""
        try:
            async with asyncio.timeout(ACTION_TIMEOUT):
                await async_cancel_sonos(self._hass, self._entity_id)
        except TimeoutError:
            _LOGGER.warning("%s did not end the silence in time", self._entity_id)
        self._clip = None
        clip.accepted.set()
        clip.restored.set()

    async def _async_apply(self, repeat: _Repeat) -> None:
        """Set the old volume and apply the volume command to it."""
        command, old_level = repeat.command, repeat.lowered.old_level
        level = old_level
        if command.level is not None:
            level = command.level
        elif command.change is not None:
            level = min(1.0, max(0.0, round(old_level + command.change, 2)))
        await self._async_call(SERVICE_VOLUME_SET, **{ATTR_MEDIA_VOLUME_LEVEL: level})
        await self._async_wait_for_level(lambda current: abs(current - level) < 0.01)
        if command.step_up is not None:
            # Only the player knows the size of a step.
            await self._async_call(
                SERVICE_VOLUME_UP if command.step_up else SERVICE_VOLUME_DOWN
            )
            repeat.accepted.set()
            await self._async_wait_for_level(
                lambda current: abs(current - level) >= 0.01
            )
        repeat.accepted.set()
        repeat.restored.set()
        if self._repeat is repeat:
            self._repeat = None

    async def _async_wait_for_level(self, is_reached: Callable[[float], bool]) -> None:
        """Wait a limited time until the player reports a matching volume."""
        await async_wait_for_player(
            self._hass,
            self._entity_id,
            lambda player: (
                player.volume_level is not None and is_reached(player.volume_level)
            ),
            REPORT_TIMEOUT,
        )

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
    """Return the ducking of a player, shared by all config entries.

    Two entities of the same speaker share it as well. Otherwise the second one would
    take the lowered volume for the old one.
    """
    players = hass.data.setdefault(DATA_DUCKING, {})
    key = async_get_speaker_key(hass, player)
    if key not in players:
        players[key] = PlayerDucking(hass, player)
    players[key].async_use(player)
    return players[key]


async def async_restore_music(
    hass: HomeAssistant, player: str, speech_volume: int | None
) -> Handover | None:
    """Return to the old volume before a response on the player.

    An announcement has its own volume and leaves that of the music alone. Others can
    change the volume for it and restore the one they know, or use that of the music,
    so there the old volume must have arrived.

    If VoicePort sets the speech volume itself, it does not wait for the report of the
    old one and returns it instead.
    """
    before = async_capture_player(hass, player)
    strategy = check_player(before, speech_volume)
    return await async_get_ducking(hass, player).async_release(
        wait_for_report=strategy is not Strategy.ANNOUNCE
        or before is None
        or before.platform in WAIT_PLATFORMS,
        hand_over=speech_volume is not None
        and strategy in (Strategy.PLAY, Strategy.RESTORE),
    )


@callback
def async_duck_while_listening(
    hass: HomeAssistant,
    entry: ConfigEntry,
    satellite: str,
    players: list[str],
    get_players: Callable[[], list[tuple[str, bool]]],
    use_clip: bool = False,
) -> None:
    """Lower players whenever the satellite listens, until the entry is unloaded.

    The function returns which of the players to lower for this question, each with
    whether it stays low until the response has ended. The output player returns at
    once, because its volume matters for the response. Further players, such as a
    TV, stay low until the satellite rests again (N4b). With the clip, Sonos lowers
    the music itself, if its cancel button is enabled.
    """
    lowered: list[PlayerDucking] = []
    held: list[PlayerDucking] = []

    @callback
    def _async_stop(duckings: list[PlayerDucking]) -> None:
        for ducking in duckings:
            ducking.async_stop(entry.entry_id)
        duckings.clear()

    @callback
    def _async_stop_all() -> None:
        _async_stop(lowered)
        _async_stop(held)

    @callback
    def _async_changed(event: Event[EventStateChangedData]) -> None:
        new, old = event.data["new_state"], event.data["old_state"]
        if new is None or new.state in RESTING_STATES:
            _async_stop_all()
        elif new.state != STATE_LISTENING:
            _async_stop(lowered)
        elif old is None or old.state != STATE_LISTENING:
            _async_stop(lowered)
            chosen: list[str] = []
            # A follow-up question keeps the held players low instead of
            # restoring them for a moment.
            still_held = list(held)
            held.clear()
            for player, hold in get_players():
                # The same speaker can have two entities. The second one would take
                # the lowered volume for the old one.
                if any(async_is_same_speaker(hass, player, p) for p in chosen):
                    continue
                chosen.append(player)
                ducking = async_get_ducking(hass, player)
                (held if hold else lowered).append(ducking)
                ducking.async_start(
                    entry.entry_id, use_clip, MAX_HOLD if hold else None
                )
            _async_stop([d for d in still_held if d not in held])

    entry.async_on_unload(_async_stop_all)
    entry.async_on_unload(
        async_track_state_change_event(hass, satellite, _async_changed)
    )
    for player in players:
        entry.async_on_unload(
            async_listen_for_commands(
                hass, player, async_get_ducking(hass, player).async_repeat
            )
        )
