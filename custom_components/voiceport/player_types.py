"""What the players of an integration can do beyond the features they report.

Home Assistant only knows that a player accepts announcements, not whether they have
their own volume, whether the media continues or how they are ended. The code asks for
one of these properties and never for the name of an integration.
"""

from dataclasses import dataclass

SONOS = "sonos"
MUSIC_ASSISTANT = "music_assistant"
SQUEEZEBOX = "squeezebox"
ESPHOME = "esphome"


@dataclass(frozen=True, slots=True, kw_only=True)
class PlayerType:
    """How the players of one integration behave. The defaults fit unknown ones."""

    # Plays an announcement at its own volume and continues the media itself.
    announces: bool = False
    # Can play an announcement over active media, but only at the volume of the media.
    announces_over_media: bool = False
    # The action of an announcement only returns when it has ended.
    reports_end: bool = False
    # An announcement can be ended early.
    can_cancel: bool = False
    # A canceled announcement still restores the media, which has to be waited for.
    restores_on_cancel: bool = False
    # An announcement uses or restores the volume the player has at its start. So the
    # old one must have been reported before.
    needs_reported_volume: bool = False
    # Loads an announcement while its speech does not exist yet.
    can_start_early: bool = False
    # Its players take over the unique ID of the integration they control.
    adopts_unique_id: bool = False


# The announcing ones have an adapter in announce.py.
TYPES: dict[str | None, PlayerType] = {
    SONOS: PlayerType(announces=True, can_cancel=True, can_start_early=True),
    MUSIC_ASSISTANT: PlayerType(
        announces=True,
        reports_end=True,
        needs_reported_volume=True,
        adopts_unique_id=True,
    ),
    SQUEEZEBOX: PlayerType(
        announces=True,
        reports_end=True,
        can_cancel=True,
        restores_on_cancel=True,
        needs_reported_volume=True,
    ),
    ESPHOME: PlayerType(announces_over_media=True, needs_reported_volume=True),
}
UNKNOWN = PlayerType()


def get_player_type(platform: str | None) -> PlayerType:
    """Return what the players of an integration can do."""
    return TYPES.get(platform, UNKNOWN)
