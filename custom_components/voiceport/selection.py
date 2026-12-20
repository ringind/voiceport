"""Choose the player for the responses of one Voice PE, see docs/checks.md "Output player"."""

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_IDLE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_MEDIA_PLAYER, CONF_MORE_PLAYERS, CONF_SELECTED_PLAYER
from .ducking import STATE_LISTENING

# States of the satellite in which no question is open.
RESTING_STATES = frozenset({STATE_IDLE, STATE_UNAVAILABLE, STATE_UNKNOWN})


def get_players(options: Mapping[str, Any]) -> list[str]:
    """Return the players that can be selected, the one from the options first."""
    if (first := options.get(CONF_MEDIA_PLAYER)) is None:
        return []
    # Without duplicates, in the order of the user.
    return list(dict.fromkeys([first, *options.get(CONF_MORE_PLAYERS, [])]))


def get_selected_player(options: Mapping[str, Any]) -> str | None:
    """Return the player for the next question."""
    players = get_players(options)
    if (selected := options.get(CONF_SELECTED_PLAYER)) in players:
        return selected
    return players[0] if players else None


class PlayerSelection:
    """Keep the player from the question to the end of its response.

    Otherwise a change in between would restore one player and speak on another.
    """

    def __init__(self, entry: ConfigEntry) -> None:
        """Start without an open question."""
        self._entry = entry
        self._in_use: str | None = None

    @property
    def current(self) -> str | None:
        """Return the player of the open question, otherwise the selected one."""
        return self._in_use or get_selected_player(self._entry.options)

    @callback
    def async_watch(self, hass: HomeAssistant, satellite: str) -> None:
        """Follow the satellite until the entry is unloaded."""

        @callback
        def _async_changed(event: Event[EventStateChangedData]) -> None:
            new = event.data["new_state"]
            if new is None or new.state in RESTING_STATES:
                self._in_use = None
            elif new.state == STATE_LISTENING:
                self._in_use = self.current

        self._entry.async_on_unload(
            async_track_state_change_event(hass, satellite, _async_changed)
        )
