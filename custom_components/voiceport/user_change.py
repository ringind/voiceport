"""Detect volume changes by the user, see docs/checks.md "User changes"."""

from dataclasses import dataclass

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .player_state import PlayerSnapshot, async_capture_player

# Players with few volume steps report a value near the one that was set.
# Ten steps are at most 5 percentage points away.
STEP_TOLERANCE = 5


@dataclass(slots=True)
class VolumeChange:
    """What was changed on the volume of a player and has to be given back."""

    # Volume before the change. None if it was not changed.
    volume_level: float | None = None
    # Volume that was set instead. None if it was not changed.
    speech_level: float | None = None
    # The player was muted before and was unmuted for the response.
    unmuted: bool = False


class VolumeWatch:
    """Record what the player reports while VoicePort changes its volume."""

    def __init__(
        self,
        hass: HomeAssistant,
        before: PlayerSnapshot,
        changes: VolumeChange,
        late_level: float | None = None,
    ) -> None:
        """Start listening. The changes are filled in later by the playback.

        The last value is a lowered volume that the player can still report, although
        VoicePort has already replaced it.
        """
        self._hass = hass
        self._before = before
        self._changes = changes
        self._late_level = None if late_level is None else round(late_level * 100)
        # Reported since the own change, in percent and without repetitions.
        self._levels: list[int] = []
        # Reported since the start, without repetitions.
        self._muted: list[bool] = []
        self.stop = async_track_state_change_event(
            hass, before.entity_id, self._async_changed
        )

    @callback
    def _async_changed(self, event: Event[EventStateChangedData]) -> None:
        current = async_capture_player(self._hass, self._before.entity_id)
        if current is None:
            return
        if self._changes.volume_level is not None and current.volume_level is not None:
            level = round(current.volume_level * 100)
            if level != self._late_level and self._levels[-1:] != [level]:
                self._levels.append(level)
        muted = current.is_volume_muted
        if muted is not None and self._muted[-1:] != [muted]:
            self._muted.append(muted)

    def is_volume_chosen(self) -> bool:
        """Return whether the last volume is neither the old nor the own one."""
        old = self._changes.volume_level
        own = self._changes.speech_level
        if old is None or own is None or not self._levels:
            return False
        old_level, own_level = round(old * 100), round(own * 100)
        last = self._levels[-1]
        # The old value can be a late report, and returning to it does no harm.
        if last in (old_level, own_level):
            return False
        # The first value near the own one is how the player rounds it. Others
        # that follow, even if they are near too, were chosen by somebody.
        for level in self._levels:
            if level != old_level and abs(level - own_level) <= STEP_TOLERANCE:
                return last != level
        return True

    def is_muted(self) -> bool:
        """Return whether the player was last reported as muted."""
        return self._muted[-1:] == [True]

    def is_unmute_chosen(self) -> bool:
        """Return whether somebody muted and unmuted after the own unmuting."""
        # The own unmuting is the first False. Only a second one is a choice.
        return not self.is_muted() and self._muted.count(False) > 1
