"""Take a response from the Voice PE to its end, see docs/fast_path.md.

Decides who speaks: the player, or the Voice PE if the player cannot. Never both.
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .const import (
    CONF_DUCK_ANNOUNCE,
    CONF_FALLBACK,
    CONF_SPEECH_VOLUME,
    CONF_WARM_START,
)
from .ducking import async_restore_music
from .incoming import SpeechRequest
from .pardon import Pardon, get_louder
from .player_state import async_capture_player
from .queue import async_get_queue
from .repeats import async_play_once
from .rules import Reply, async_choose_reply, async_find_run
from .satellite import async_get_own_players
from .selection import PlayerSelection
from .sounds import async_get_sound_url
from .speech import NotFetchedError, async_play_speech
from .status import VERSION_LEASE, Status, StatusReporter
from .strategy import SkipReason, check_player
from .target import async_check_support
from .warm import WarmStart, async_start_warm

_LOGGER = logging.getLogger(__name__)

# Seconds after which a question without a response is forgotten.
MAX_PREPARED = 300


class _Prepared:
    """A question that the assistant is still answering."""

    def __init__(self, report: StatusReporter, limit: asyncio.TimerHandle) -> None:
        self.report = report
        self.limit = limit
        self.warm: WarmStart | None = None


class Responses:
    """The responses of one Voice PE."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        device_id: str,
        selection: PlayerSelection,
        pardon: Pardon | None = None,
    ) -> None:
        """Start without a response."""
        self._hass = hass
        self._entry = entry
        self._device_id = device_id
        self._selection = selection
        self._pardon = pardon
        self._queue = async_get_queue(hass)
        self._prepared: dict[str, _Prepared] = {}

    @callback
    def _async_create_report(self, request_id: str, version: int) -> StatusReporter:
        return StatusReporter(
            self._hass,
            self._device_id,
            request_id,
            version,
            lambda: self.async_stop(request_id),
        )

    @callback
    def async_prepare(self, request_id: str) -> None:
        """Get everything ready that does not need the response.

        So the network is only waited for while the assistant is thinking.
        """
        if request_id in self._prepared:
            return
        # The device only has one question at a time.
        self.async_drop_prepared()
        report = self._async_create_report(request_id, VERSION_LEASE)
        prepared = self._prepared[request_id] = _Prepared(
            report,
            self._hass.loop.call_later(MAX_PREPARED, self.async_stop, request_id),
        )
        report(Status.READY)
        player = self._selection.current
        if (
            player is not None
            and self._entry.options.get(CONF_WARM_START, False)
            and not self._entry.options.get(CONF_DUCK_ANNOUNCE, False)
        ):
            prepared.warm = async_start_warm(
                self._hass, player, self._entry.options.get(CONF_SPEECH_VOLUME)
            )

    @callback
    def async_drop_prepared(self) -> None:
        """Forget the questions that got no response."""
        for request_id in list(self._prepared):
            self._async_forget(request_id)

    @callback
    def _async_forget(self, request_id: str) -> None:
        if (prepared := self._prepared.pop(request_id, None)) is None:
            return
        prepared.limit.cancel()
        prepared.report(Status.STOPPED)
        if prepared.warm is not None:
            prepared.warm.async_cancel()

    @callback
    def async_stop(self, request_id: str) -> None:
        """Stop a response, or the preparation for one."""
        self._async_forget(request_id)
        self._queue.async_stop(self._device_id, request_id)

    @callback
    def async_reject(self, request_id: str, status: Status = Status.ERROR) -> None:
        """Report the end of a response that is not played."""
        prepared = self._prepared.pop(request_id, None)
        if prepared is None:
            report = self._async_create_report(request_id, 1)
        else:
            prepared.limit.cancel()
            report = prepared.report
            if prepared.warm is not None:
                prepared.warm.async_cancel()
        self._queue.async_reject(self._device_id, request_id, report, status)

    @callback
    def _async_get_free_own_player(self) -> str | None:
        """Return the player of this Voice PE.

        None if it speaks for another Voice PE right now. Waiting for it while the
        own player is reserved could block both forever.
        """
        return next(
            (
                player.entity_id
                for player in async_get_own_players(self._hass, self._device_id)
                if not player.disabled
                and not self._queue.async_get_lock(player.entity_id).locked()
            ),
            None,
        )

    @property
    def _may_fall_back(self) -> bool:
        return (
            self._entry.options.get(CONF_FALLBACK, True)
            # Who sets 0 wants silence.
            and self._entry.options.get(CONF_SPEECH_VOLUME) != 0
        )

    @callback
    def _async_get_louder(self, player: str, speech_volume: int | None) -> int | None:
        """Return the volume for a repeated response. The set one stays as it is."""
        before = async_capture_player(self._hass, player)
        volume = speech_volume
        if volume is None:
            if before is None or before.volume_level is None or before.is_volume_muted:
                return None
            volume = round(before.volume_level * 100)
        louder = get_louder(volume)
        # Better as loud as before than not at all.
        is_possible = not isinstance(check_player(before, louder), SkipReason)
        return louder if is_possible else speech_volume

    @callback
    def async_speak(self, request: SpeechRequest) -> None:
        """Play a response or an announcement."""
        # Read now, because it can change while the response waits or plays.
        player = self._selection.current
        if player is None:
            _LOGGER.debug("No media player for response %s", request.request_id)
        # Read now, because Home Assistant only keeps the last runs.
        run = async_find_run(self._hass, request.url)
        reply, sound = async_choose_reply(run, self._entry.options)
        is_louder = self._pardon is not None and self._pardon.async_note(run)
        if reply is Reply.SILENT and player is not None:
            _LOGGER.debug("Response %s is not spoken", request.request_id)
            # Not "finished", after which the Voice PE could listen again.
            self.async_reject(request.request_id, Status.STOPPED)
            return
        if player is None:
            speaks_itself = (
                self._may_fall_back
                and reply is Reply.SPEAK
                and request.version >= VERSION_LEASE
            )
            self.async_reject(
                request.request_id, Status.LOCAL if speaks_itself else Status.ERROR
            )
            return

        prepared = self._prepared.pop(request.request_id, None)
        # A question without a response is over as soon as something else is played.
        self.async_drop_prepared()
        warm: WarmStart | None = None
        if prepared is None:
            report = self._async_create_report(request.request_id, request.version)
        else:
            prepared.limit.cancel()
            report = prepared.report
            warm = prepared.warm
            if warm is not None and not (
                reply is Reply.SPEAK
                # Its volume is already set.
                and not is_louder
                and warm.player == player
                and warm.async_take()
            ):
                warm.async_cancel()
                warm = None

        async def _async_play(
            request: SpeechRequest, on_start: Callable[[], None]
        ) -> Status:
            options = self._entry.options
            if warm is not None:
                try:
                    return await warm.async_play(request, on_start)
                except NotFetchedError:
                    _LOGGER.debug("Warm start on %s not possible", player)
            # First, so the lowered volume is not taken for the one to restore.
            # Another entry can have lowered it, so do not check the option.
            await async_restore_music(
                self._hass, player, options.get(CONF_SPEECH_VOLUME)
            )
            # Read late, because the volume can change while the response waits.
            speech_volume = self._entry.options.get(CONF_SPEECH_VOLUME)
            async_check_support(self._hass, self._entry, player, speech_volume)
            if is_louder:
                speech_volume = self._async_get_louder(player, speech_volume)
            if not await report.async_is_claimed():
                _LOGGER.info(
                    "Response %s not played, the Voice PE did not confirm it",
                    request.request_id,
                )
                return Status.ERROR
            if reply is Reply.SOUND:
                request = replace(
                    request,
                    url=await async_get_sound_url(self._hass, sound, request.url),
                )

            async def _async_fall_back() -> Status | None:
                """Let the Voice PE speak. None if it cannot."""
                if not self._may_fall_back:
                    return None
                if report.version >= VERSION_LEASE and reply is Reply.SPEAK:
                    # It has the address and does it without Home Assistant.
                    _LOGGER.info(
                        "%s cannot play response %s, the Voice PE speaks itself",
                        player,
                        request.request_id,
                    )
                    return Status.LOCAL
                if (own := self._async_get_free_own_player()) is None:
                    return None
                _LOGGER.info(
                    "%s cannot play response %s, the Voice PE speaks itself",
                    player,
                    request.request_id,
                )
                # Not once for several Voice PEs, each one speaks in its own room.
                async with self._queue.async_get_lock(own):
                    return await async_play_speech(
                        self._hass, own, None, request, on_start, on_voice_pe=True
                    )

            if (
                isinstance(
                    check_player(
                        async_capture_player(self._hass, player), speech_volume
                    ),
                    SkipReason,
                )
                and (status := await _async_fall_back()) is not None
            ):
                return status

            async def _async_play_now(
                on_loaded: Callable[[str], None] | None = None,
            ) -> Status:
                return await async_play_speech(
                    self._hass,
                    player,
                    speech_volume,
                    request,
                    on_start,
                    on_loaded,
                )

            try:
                if run is None:
                    # An announcement. The same one can go to several Voice PEs.
                    return await async_play_once(
                        self._hass, player, request, _async_play_now
                    )
                return await _async_play_now()
            except NotFetchedError as err:
                # Nothing was heard, and the player cannot start late any more.
                if (status := await _async_fall_back()) is not None:
                    return status
                if err.__cause__ is not None:
                    raise err.__cause__ from None
                return Status.ERROR

        is_added = self._queue.async_add(
            request,
            self._entry.entry_id,
            player,
            _async_play,
            report,
            None if warm is None else warm.lock,
        )
        if not is_added and warm is not None:
            warm.async_cancel()
