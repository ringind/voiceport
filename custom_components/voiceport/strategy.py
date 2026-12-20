"""Decide how a response may interrupt a player, see docs/checks.md "Strategy"."""

from enum import StrEnum
from urllib.parse import parse_qs, urlsplit

from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState,
    MediaType,
)

from .player_state import PlayerSnapshot

SONOS = "sonos"
MUSIC_ASSISTANT = "music_assistant"
SQUEEZEBOX = "squeezebox"
ESPHOME = "esphome"

# Integrations with an adapter in announce.py. They play an announcement at its own
# volume and continue the media themselves, which MEDIA_ANNOUNCE alone does not prove.
ANNOUNCE_PLATFORMS = frozenset({SONOS, MUSIC_ASSISTANT, SQUEEZEBOX})
# Their announcement only returns when it has ended.
REPORTED_PLATFORMS = frozenset({MUSIC_ASSISTANT, SQUEEZEBOX})

IDLE_STATES = frozenset({MediaPlayerState.IDLE, MediaPlayerState.OFF})
RUNNING_STATES = frozenset({MediaPlayerState.PLAYING, MediaPlayerState.BUFFERING})
ACTIVE_STATES = RUNNING_STATES | {MediaPlayerState.PAUSED}

# A player with one of these can hold a queue. Home Assistant does not report the
# queue, and playing a response would replace it.
QUEUE_FEATURES = (
    Feature.PREVIOUS_TRACK
    | Feature.NEXT_TRACK
    | Feature.CLEAR_PLAYLIST
    | Feature.SHUFFLE_SET
    | Feature.MEDIA_ENQUEUE
)

# Single audio items. Playlists, albums and channels would start from the beginning.
AUDIO_TYPES = frozenset({MediaType.MUSIC, MediaType.PODCAST, MediaType.URL})


class Strategy(StrEnum):
    """How to play a response."""

    # The player announces at a separate volume and continues its media itself.
    ANNOUNCE = "announce"
    # Nothing is playing, only the volume has to be restored.
    PLAY = "play"
    # Interrupt the media and start it again afterwards.
    RESTORE = "restore"
    # Leave the player alone and do not call any action.
    SKIP = "skip"


class SkipReason(StrEnum):
    """Why a response cannot be played. The values complete a log message."""

    UNAVAILABLE = "it is missing or unavailable"
    UNCLEAR_STATE = "its state does not tell whether something is playing"
    OFF = "it cannot play a response while it is off"
    NO_PLAY_MEDIA = "it does not support playing media"
    GROUP = "it is a group, select a single player instead"
    ASSUMED_STATE = "Home Assistant only assumes its state"
    NO_VOLUME_SET = "its volume cannot be set to the speech volume"
    ANNOUNCE_AT_ZERO = "it cannot announce at speech volume 0"
    MUTED = "it is muted and Home Assistant could not mute it again"
    VOLUME_UNKNOWN = "it does not report its volume, which could not be restored"
    PAUSED = "its paused media could not be restored"
    QUEUE = "it can have a queue, which the response would replace"
    MEDIA = "its current media could not be restored"


# Reasons that do not depend on what the player is doing.
UNSUPPORTED = frozenset(
    {SkipReason.NO_PLAY_MEDIA, SkipReason.GROUP, SkipReason.ASSUMED_STATE}
)
# Reasons that say nothing about what the player supports.
UNDECIDED = frozenset(
    {SkipReason.UNAVAILABLE, SkipReason.UNCLEAR_STATE, SkipReason.OFF}
)


def choose_strategy(
    snapshot: PlayerSnapshot | None, speech_volume: int | None
) -> Strategy:
    """Return the safest way to play, or SKIP if a session could be lost.

    The speech volume is None if the volume of the player should not change.
    """
    result = check_player(snapshot, speech_volume)
    return Strategy.SKIP if isinstance(result, SkipReason) else result


def check_player(
    snapshot: PlayerSnapshot | None, speech_volume: int | None
) -> Strategy | SkipReason:
    """Return the safest way to play, or why there is none. Never returns SKIP."""
    if snapshot is None:
        return SkipReason.UNAVAILABLE
    if snapshot.state not in MediaPlayerState:
        return SkipReason.UNCLEAR_STATE
    features = snapshot.supported_features
    # Some players only report their features while they are on.
    is_off = snapshot.state == MediaPlayerState.OFF
    if Feature.PLAY_MEDIA not in features:
        return SkipReason.OFF if is_off else SkipReason.NO_PLAY_MEDIA
    if Feature.MEDIA_ANNOUNCE in features and snapshot.platform in ANNOUNCE_PLATFORMS:
        # Sonos ignores volume 0, Music Assistant raises it. Both would be audible.
        return SkipReason.ANNOUNCE_AT_ZERO if speech_volume == 0 else Strategy.ANNOUNCE
    if _is_esphome_mixing(snapshot):
        # It speaks at the volume of the media, because it has no separate one.
        if speech_volume == 0:
            return SkipReason.ANNOUNCE_AT_ZERO
        return SkipReason.MUTED if snapshot.is_volume_muted else Strategy.ANNOUNCE
    # The state of a group hides its members, and setting its volume would
    # overwrite their different volumes.
    if snapshot.is_group:
        return SkipReason.GROUP
    if snapshot.assumed_state:
        return SkipReason.OFF if is_off else SkipReason.ASSUMED_STATE
    if speech_volume is not None and Feature.VOLUME_SET not in features:
        return SkipReason.OFF if is_off else SkipReason.NO_VOLUME_SET
    # Setting the volume can unmute a player, which could not be undone.
    if (
        speech_volume is not None
        and snapshot.is_volume_muted
        and Feature.VOLUME_MUTE not in features
    ):
        return SkipReason.MUTED
    if snapshot.state in IDLE_STATES:
        return Strategy.PLAY
    if snapshot.state not in ACTIVE_STATES:
        return SkipReason.UNCLEAR_STATE
    if speech_volume is not None and snapshot.volume_level is None:
        return SkipReason.VOLUME_UNKNOWN
    # The response would replace paused media, and Home Assistant cannot load it
    # again without starting it.
    if snapshot.state not in RUNNING_STATES:
        return SkipReason.PAUSED
    if features & QUEUE_FEATURES:
        return SkipReason.QUEUE
    return Strategy.RESTORE if _is_restorable(snapshot) else SkipReason.MEDIA


def check_voice_pe(snapshot: PlayerSnapshot | None) -> Strategy | SkipReason:
    """Return whether the player of the Voice PE itself can speak a response.

    Always as an announcement: its firmware lowers normal media by 20 dB until the
    dialog has ended.
    """
    if snapshot is None:
        return SkipReason.UNAVAILABLE
    if Feature.PLAY_MEDIA | Feature.MEDIA_ANNOUNCE not in snapshot.supported_features:
        return SkipReason.NO_PLAY_MEDIA
    return SkipReason.MUTED if snapshot.is_volume_muted else Strategy.ANNOUNCE


def _is_esphome_mixing(snapshot: PlayerSnapshot) -> bool:
    """Return whether an ESPHome player has media that continues after an announcement.

    ESPHome only supports pausing if media and announcements have separate pipelines.
    With a single one, the announcement would replace the media. Without media, normal
    playback is better, because it can set the speech volume.
    """
    return (
        snapshot.platform == ESPHOME
        and snapshot.state in ACTIVE_STATES
        and Feature.MEDIA_ANNOUNCE | Feature.PAUSE in snapshot.supported_features
    )


def _is_restorable(snapshot: PlayerSnapshot) -> bool:
    """Return whether the player reports enough to start the same media again."""
    if not _is_audio(snapshot.media_content_type):
        return False
    if not _is_replayable(snapshot.media_content_id):
        return False
    # Without a duration it is a live stream, which has no position to return to.
    return not snapshot.media_duration or (
        Feature.SEEK in snapshot.supported_features
        and snapshot.media_position is not None
    )


def _is_audio(content_type: str | None) -> bool:
    return isinstance(content_type, str) and (
        content_type in AUDIO_TYPES or content_type.startswith("audio/")
    )


def _is_replayable(content_id: str | None) -> bool:
    """Return whether play_media accepts the ID again.

    Other IDs, such as those of streaming apps, only mean something to the app.
    URLs signed by Home Assistant expire.
    """
    if not isinstance(content_id, str):
        return False
    try:
        url = urlsplit(content_id)
    except ValueError:
        return False
    if url.scheme == "media-source":
        return True
    return (
        url.scheme in ("http", "https")
        and bool(url.hostname)
        and "authSig" not in parse_qs(url.query)
    )
