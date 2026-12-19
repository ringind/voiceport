"""Prüft die Rückkehr zu Pegel, Medium und Position (Karte 20)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import setup_test_component_platform

from custom_components.voiceport import output, playback, restore
from custom_components.voiceport.playback import Outcome
from custom_components.voiceport.player_state import (
    PlayerSnapshot,
    async_capture_player,
)
from custom_components.voiceport.restore import async_play_and_restore
from custom_components.voiceport.strategy import Strategy, choose_strategy

PLAYER = "media_player.kueche"
MUSIC = "http://musik.example/lied.mp3?token=geheim"
OTHER = "http://musik.example/anderes.mp3"
SPEECH = "http://ha.local:8123/api/tts_proxy/abc.mp3"
BASE = Feature.PLAY_MEDIA | Feature.VOLUME_SET | Feature.VOLUME_MUTE
FULL = (
    BASE | Feature.PAUSE | Feature.PLAY | Feature.STOP | Feature.SEEK | Feature.TURN_OFF
)
PLAY_SPEECH = ("play_media", SPEECH)
PLAY_MUSIC = ("play_media", MUSIC)


class FakePlayer(MediaPlayerEntity):
    """Player, der sich wie ein echter verhält und jeden Aufruf festhält."""

    _attr_name = "Kueche"
    _attr_should_poll = False

    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []
        # Aktionen, die scheitern, mit Nummer des Aufrufs (0 heißt immer).
        self.fail: dict[str, int] = {}
        self.hang: str | None = None
        # Lädt das alte Medium erst auf Zuruf.
        self.slow_load = False
        self.volume_after_start: float | None = None
        self._attr_state = S.PLAYING
        self._attr_volume_level = 0.22
        self._attr_is_volume_muted = False
        self._attr_media_content_id = MUSIC
        self._attr_media_content_type = "music"
        self._attr_media_duration = 200
        self._attr_media_position = 50
        self._attr_media_position_updated_at = dt_util.utcnow()
        self._attr_supported_features = FULL

    async def _record(self, *call: Any) -> None:
        self.calls.append(call)
        count = sum(done[0] == call[0] for done in self.calls)
        if self.fail.get(call[0]) in (0, count):
            raise HomeAssistantError(f"abgelehnt {MUSIC}")
        if self.hang == call[0]:
            await asyncio.Event().wait()

    def change(self, **values: Any) -> None:
        for name, value in values.items():
            setattr(self, f"_attr_{name}", value)
        self.async_write_ha_state()

    async def async_media_pause(self) -> None:
        await self._record("pause")
        self.change(state=S.PAUSED)

    async def async_media_play(self) -> None:
        await self._record("play")
        self.change(state=S.PLAYING)

    async def async_media_stop(self) -> None:
        await self._record("stop")
        self.change(state=S.IDLE)

    async def async_media_seek(self, position: float) -> None:
        await self._record("seek", round(position))
        self.change(media_position=position)

    async def async_set_volume_level(self, volume: float) -> None:
        await self._record("volume", volume)
        # Manche Player werden dadurch hörbar.
        self.change(volume_level=volume, is_volume_muted=False)

    async def async_mute_volume(self, mute: bool) -> None:
        await self._record("mute", mute)
        self.change(is_volume_muted=mute)

    async def async_turn_off(self) -> None:
        await self._record("off")
        self.change(state=S.OFF)

    async def async_play_media(
        self, media_type: str, media_id: str, **kwargs: Any
    ) -> None:
        await self._record("play_media", media_id)
        if self.volume_after_start is not None:
            self._attr_volume_level = self.volume_after_start
        if self.slow_load and media_id == MUSIC:
            return
        self.change(state=S.PLAYING, media_content_id=media_id, media_position=0)


@pytest.fixture(autouse=True)
def short_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(playback, "START_TIMEOUT", 0.3)
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 0.3)
    monkeypatch.setattr(output, "VOLUME_TIMEOUT", 0.3)
    monkeypatch.setattr(restore, "ACTION_TIMEOUT", 0.3)
    monkeypatch.setattr(restore, "LOAD_TIMEOUT", 0.3)


@pytest.fixture
async def player(hass: HomeAssistant) -> FakePlayer:
    entity = FakePlayer()
    setup_test_component_platform(hass, "media_player", [entity])
    assert await async_setup_component(
        hass, "media_player", {"media_player": {"platform": "test"}}
    )
    await hass.async_block_till_done()
    return entity


class Run:
    """Eine Antwort samt Rückkehr, mit der Strategie aus dem echten Stand."""

    def __init__(
        self,
        hass: HomeAssistant,
        player: FakePlayer,
        volume: int | None = 45,
        seconds: float | None = None,
    ) -> None:
        duration = hass.loop.create_future()
        duration.set_result(seconds)
        player.async_write_ha_state()
        before = async_capture_player(hass, PLAYER)
        assert before is not None
        strategy = choose_strategy(before, volume)
        assert strategy in (Strategy.PLAY, Strategy.RESTORE)
        self.started = asyncio.Event()
        self.task = hass.async_create_task(
            async_play_and_restore(
                hass, before, strategy, SPEECH, volume, self.started.set, duration
            )
        )

    async def until_started(self) -> None:
        async with asyncio.timeout(2):
            await self.started.wait()
        for _ in range(20):
            await asyncio.sleep(0)

    async def result(self) -> Outcome:
        async with asyncio.timeout(3):
            return await self.task


async def test_acceptance_volume_media_position(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Abnahme: 22, 45, 22. Erst danach Medium und Position."""
    run = Run(hass, player)
    await run.until_started()
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.45
    player.change(state=S.IDLE)
    assert await run.result() is Outcome.FINISHED
    assert player.calls == [
        ("pause",),
        ("volume", 0.45),
        PLAY_SPEECH,
        ("volume", 0.22),
        PLAY_MUSIC,
        ("seek", 50),
    ]
    state = hass.states.get(PLAYER)
    assert state.state == S.PLAYING
    assert state.attributes["volume_level"] == 0.22
    assert state.attributes["media_content_id"] == MUSIC


async def test_muted_again_after_volume(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Der Pegelwechsel hebt die Stummschaltung auf, also kommt sie danach."""
    player._attr_is_volume_muted = True
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    back = player.calls[player.calls.index(PLAY_SPEECH) + 1 :]
    assert back == [("volume", 0.22), ("mute", True), PLAY_MUSIC, ("seek", 50)]
    assert hass.states.get(PLAYER).attributes["is_volume_muted"] is True


async def test_unchanged_volume_is_not_set(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    run = Run(hass, player, None)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    assert player.calls == [("pause",), PLAY_SPEECH, PLAY_MUSIC, ("seek", 50)]


@pytest.mark.parametrize(
    "values",
    [
        {"media_duration": None, "media_position": None},
        {"media_duration": None, "media_position": 50},
        {"media_position": 0, "state": S.BUFFERING},
    ],
)
async def test_no_seek(
    hass: HomeAssistant, player: FakePlayer, values: dict[str, Any]
) -> None:
    """Livestreams und der Anfang brauchen keine Position."""
    player.change(**values)
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    assert player.calls[-2:] == [("volume", 0.22), PLAY_MUSIC]


async def test_seek_waits_until_loaded(hass: HomeAssistant, player: FakePlayer) -> None:
    player.slow_load = True
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    for _ in range(50):
        await asyncio.sleep(0)
    assert player.calls[-1] == PLAY_MUSIC
    player.change(state=S.PLAYING, media_content_id=MUSIC)
    await run.result()
    assert player.calls[-1] == ("seek", 50)


async def test_seek_without_report(hass: HomeAssistant, player: FakePlayer) -> None:
    """Meldet der Player das Laden nie, wird die Position trotzdem versucht."""
    player.slow_load = True
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    assert player.calls[-1] == ("seek", 50)


@pytest.mark.parametrize("fail", [None, "play_media"])
async def test_paused_media_never_starts(
    hass: HomeAssistant, player: FakePlayer, fail: str | None
) -> None:
    """Abnahme: die Strategie lässt Pausiertes stehen, und auch sonst startet nichts."""
    player.change(state=S.PAUSED)
    before = async_capture_player(hass, PLAYER)
    assert before is not None
    assert choose_strategy(before, 45) is Strategy.SKIP
    if fail:
        player.fail[fail] = 1
    started = asyncio.Event()
    task = hass.async_create_task(
        async_play_and_restore(hass, before, Strategy.RESTORE, SPEECH, 45, started.set)
    )
    if fail:
        with pytest.raises(HomeAssistantError):
            await task
    else:
        async with asyncio.timeout(2):
            await started.wait()
        player.change(state=S.IDLE)
        await task
    assert PLAY_MUSIC not in player.calls
    assert ("play",) not in player.calls
    assert hass.states.get(PLAYER).state != S.PLAYING
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.22


@pytest.mark.parametrize(
    ("fail", "back"),
    [
        ("pause", [("play",)]),
        ("volume", [("volume", 0.22), ("play",)]),
        ("play_media", [("stop",), ("volume", 0.22), PLAY_MUSIC, ("seek", 50)]),
    ],
)
async def test_error(
    hass: HomeAssistant, player: FakePlayer, fail: str, back: list[tuple[Any, ...]]
) -> None:
    """Abnahme: nach jedem Fehler stimmen Pegel und Medium, der Fehler bleibt."""
    player.fail[fail] = 1
    with pytest.raises(HomeAssistantError):
        await Run(hass, player).result()
    failed = next(i for i, call in enumerate(player.calls) if call[0] == fail)
    assert player.calls[failed + 1 :] == back
    state = hass.states.get(PLAYER)
    assert state.state == S.PLAYING
    assert state.attributes["volume_level"] == 0.22
    assert state.attributes["media_content_id"] == MUSIC


async def test_error_after_stop_starts_stream_again(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Gestoppte Radios werden neu gestartet, denn „play“ wäre unsicher."""
    player.change(
        media_duration=None, supported_features=BASE | Feature.STOP | Feature.PLAY
    )
    player.fail["volume"] = 1
    with pytest.raises(HomeAssistantError):
        await Run(hass, player).result()
    assert player.calls == [
        ("stop",),
        ("volume", 0.45),
        ("volume", 0.22),
        PLAY_MUSIC,
    ]


async def test_error_without_interruption(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Die Musik lief weiter und wird nicht angefasst."""
    player.change(media_duration=None, supported_features=BASE)
    player.fail["volume"] = 1
    with pytest.raises(HomeAssistantError):
        await Run(hass, player).result()
    assert player.calls == [("volume", 0.45), ("volume", 0.22)]


@pytest.mark.parametrize(
    ("features", "stop"),
    [
        (FULL, [("stop",)]),
        (FULL & ~Feature.STOP, [("pause",)]),
        (FULL & ~Feature.STOP & ~Feature.PAUSE, []),
    ],
)
@pytest.mark.parametrize("cancel", [True, False])
async def test_running_response_is_stopped_first(
    hass: HomeAssistant,
    player: FakePlayer,
    features: Feature,
    stop: list[tuple[Any, ...]],
    cancel: bool,
) -> None:
    """Abbruch oder Zeitgrenze: Antwort stoppen, dann Pegel, dann Medium."""
    player.change(supported_features=features)
    run = Run(hass, player)
    await run.until_started()
    if cancel:
        run.task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await run.result()
    else:
        assert await run.result() is Outcome.TIMEOUT
    back = player.calls[player.calls.index(PLAY_SPEECH) + 1 :]
    assert back == [*stop, ("volume", 0.22), PLAY_MUSIC, ("seek", 50)]


async def test_cancel_before_start(hass: HomeAssistant, player: FakePlayer) -> None:
    """Abbruch, während der Player die Antwort noch annimmt."""
    player.hang = "play_media"
    run = Run(hass, player)
    for _ in range(50):
        await asyncio.sleep(0)
    assert player.calls[-1] == PLAY_SPEECH
    player.hang = None
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    assert player.calls[-4:] == [
        ("stop",),
        ("volume", 0.22),
        PLAY_MUSIC,
        ("seek", 50),
    ]


@pytest.mark.parametrize(
    "values",
    [{"media_content_id": OTHER}, {"state": S.OFF}, {"media_content_id": MUSIC}],
)
async def test_user_choice_stays(
    hass: HomeAssistant, player: FakePlayer, values: dict[str, Any]
) -> None:
    """Anderes Medium oder aus: nur der eigene Pegel geht zurück."""
    run = Run(hass, player)
    await run.until_started()
    player.change(**values)
    assert await run.result() is Outcome.INTERRUPTED
    assert player.calls[-2:] == [PLAY_SPEECH, ("volume", 0.22)]


async def test_new_media_right_after_response(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    player.change(state=S.PLAYING, media_content_id=OTHER)
    assert await run.result() is Outcome.FINISHED
    assert player.calls[-1] == ("volume", 0.22)


@pytest.mark.parametrize("values", [{"media_content_id": OTHER}, {"state": S.OFF}])
async def test_user_choice_before_response(
    hass: HomeAssistant, player: FakePlayer, values: dict[str, Any]
) -> None:
    """Auch vor dem Start der Antwort gilt die Wahl des Benutzers."""
    player.hang = "volume"
    run = Run(hass, player)
    for _ in range(50):
        await asyncio.sleep(0)
    assert player.calls[-1] == ("volume", 0.45)
    player.hang = None
    player.change(**{"state": S.PLAYING, **values})
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    assert player.calls[-1] == ("volume", 0.22)


@pytest.mark.parametrize("vanish", ["before", "during"])
async def test_unavailable(
    hass: HomeAssistant,
    player: FakePlayer,
    vanish: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Ohne Player ist nichts möglich, auch nicht, wenn er mittendrin verschwindet."""
    run = Run(hass, player)
    await run.until_started()
    if vanish == "before":
        player.change(available=False)
        assert await run.result() is Outcome.INTERRUPTED
        assert player.calls[-1] == PLAY_SPEECH
        assert "player is unavailable" in caplog.text
    else:
        player.hang = "volume"
        player.change(state=S.IDLE)
        for _ in range(50):
            await asyncio.sleep(0)
        player.change(available=False)
        assert await run.result() is Outcome.FINISHED
        assert player.calls[-1] == ("volume", 0.22)


async def test_idle_player_only_gets_its_volume(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    player.change(state=S.IDLE)
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    assert player.calls == [("volume", 0.45), PLAY_SPEECH, ("volume", 0.22)]


@pytest.mark.parametrize("can_turn_off", [True, False])
async def test_player_that_was_off(
    hass: HomeAssistant, player: FakePlayer, can_turn_off: bool
) -> None:
    """Der Pegel ist erst nach dem Start bekannt, danach geht der Player wieder aus."""
    player.change(
        state=S.OFF,
        volume_level=None,
        supported_features=FULL if can_turn_off else FULL & ~Feature.TURN_OFF,
    )
    player.volume_after_start = 0.22
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    await run.result()
    assert player.calls == [
        PLAY_SPEECH,
        ("volume", 0.45),
        ("volume", 0.22),
        *([("off",)] if can_turn_off else []),
    ]


@pytest.mark.parametrize("problem", ["fail", "hang"])
async def test_failed_restore_continues(
    hass: HomeAssistant,
    player: FakePlayer,
    problem: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Ein Fehler bei der Rückkehr hält weder sie noch die Warteschlange auf."""
    run = Run(hass, player)
    await run.until_started()
    if problem == "fail":
        player.fail["volume"] = 0
    else:
        player.hang = "volume"
    player.change(state=S.IDLE)
    assert await run.result() is Outcome.FINISHED
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]
    assert "failed at volume_set" in caplog.text
    # Nur eigene Meldungen, HA selbst protokolliert Aktionen bei DEBUG.
    own = [r.getMessage() for r in caplog.records if "voiceport" in r.name]
    assert own and not any("geheim" in message for message in own)


async def test_nothing_changed(hass: HomeAssistant, player: FakePlayer) -> None:
    before = async_capture_player(hass, PLAYER)
    assert isinstance(before, PlayerSnapshot)
    with pytest.raises(ValueError):
        await async_play_and_restore(
            hass, before, Strategy.SKIP, SPEECH, 45, lambda: None
        )
    assert player.calls == []


@pytest.mark.parametrize("state", [S.IDLE, S.PAUSED])
async def test_stopped_by_user_keeps_silence(
    hass: HomeAssistant,
    player: FakePlayer,
    monkeypatch: pytest.MonkeyPatch,
    state: S,
) -> None:
    """Wer am Player stoppt oder pausiert, bekommt keine Musik, nur den Pegel."""
    monkeypatch.setattr(playback, "PAUSE_LIMIT", 0.03)
    run = Run(hass, player, seconds=60)
    await run.until_started()
    player.change(state=state)
    assert await run.result() is Outcome.STOPPED
    assert player.calls[-2:] == [PLAY_SPEECH, ("volume", 0.22)]


async def test_stopped_by_user_turns_off_again(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Ein vorher ausgeschalteter Player wird auch dann wieder ausgeschaltet."""
    player._attr_state = S.OFF
    run = Run(hass, player, None, seconds=60)
    await run.until_started()
    player.change(state=S.IDLE)
    assert await run.result() is Outcome.STOPPED
    assert player.calls == [PLAY_SPEECH, ("off",)]


async def test_paused_at_the_end_restores(
    hass: HomeAssistant, player: FakePlayer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Player, die am Ende pausiert bleiben, bekommen ihre Musik zurück."""
    monkeypatch.setattr(playback, "PAUSE_LIMIT", 0.03)
    run = Run(hass, player, seconds=1)
    await run.until_started()
    player.change(state=S.PAUSED)
    assert await run.result() is Outcome.FINISHED
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]


async def test_cancel_during_restoration(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Ein Stopp während der Rückkehr lässt sie trotzdem zu Ende laufen."""
    player.slow_load = True
    run = Run(hass, player)
    await run.until_started()
    player.change(state=S.IDLE)
    async with asyncio.timeout(2):
        while player.calls[-1] != PLAY_MUSIC:
            await asyncio.sleep(0)
    run.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run.result()
    assert player.calls[-1] == ("seek", 50)
