"""Checks the relay, the claim, the journal and the preparation, see docs/fast_path.md."""

import asyncio
from http import HTTPStatus
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.voiceport import (
    duration,
    journal,
    playback,
    relay as relays,
    status,
    warm,
)
from custom_components.voiceport.const import DOMAIN, EVENT_PREPARE, EVENT_TTS
from custom_components.voiceport.ducking import async_get_ducking
from custom_components.voiceport.queue import async_get_queue
from custom_components.voiceport.relay import AudioRelay, AudioView
from custom_components.voiceport.speaker import async_get_speaker_key

from fetching import fetch
from test_ducking import _add, _respond, short_ducking as short_ducking  # noqa: PLC0414
from test_fallback import (
    ID_B,
    OwnPlayer,
    Setup,
    players as players,  # noqa: PLC0414
    voice_pe as voice_pe,  # noqa: PLC0414
)
from test_incoming import INTERNAL, TOKEN, _own_logs
from test_more_players import Sonos
from test_restore import (
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import (
    ID,
    SPEECH,
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)

FRAME, FRAME_SECONDS = duration.create_silent_frame()


def _send(device: Device, name: str = ID, url: str = SPEECH) -> None:
    device.hass.bus.async_fire(
        EVENT_TTS, {"device_id": device.device_id, "id": name, "url": url, "v": "2"}
    )


def _prepare(device: Device, name: str = ID) -> None:
    device.hass.bus.async_fire(
        EVENT_PREPARE, {"device_id": device.device_id, "id": name, "v": "2"}
    )


def _ignore(player: FakePlayer) -> None:
    """Accept every address without ever loading it."""

    async def _play(media_type: str, media_id: str, **kwargs: Any) -> None:
        player.calls.append(("ignored", media_id))

    player.async_play_media = _play  # type: ignore[method-assign]
    player.change(state=S.IDLE, media_content_id=None)


@pytest.fixture
def short_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(relays, "FETCH_DEFAULT", 0.05)


@pytest.mark.usefixtures("short_fetch")
@pytest.mark.parametrize("version", [1, 2])
async def test_player_never_loads(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    hass_client_no_auth: ClientSessionGenerator,
    caplog: pytest.LogCaptureFixture,
    version: int,
) -> None:
    """Acceptance: the Voice PE speaks, and the player cannot start late."""
    await voice_pe.load(hass)
    _ignore(players[0])
    if version == 1:
        voice_pe.device.send()
        assert (await voice_pe.device.settled())[-1] == "finished"
        assert len(voice_pe.own.announced) == 1
    else:
        _send(voice_pe.device)
        assert await voice_pe.device.settled() == ["accepted", "local"]
        # The firmware speaks, not Home Assistant.
        assert voice_pe.own.announced == []
    [(_, url)] = [c for c in players[0].calls if c[0] == "ignored"]
    client = await hass_client_no_auth()
    response = await client.get(url.removeprefix(INTERNAL))
    assert response.status == HTTPStatus.GONE
    assert any("internal URL" in m for m in _own_logs(caplog))
    assert all(TOKEN not in m and url not in m for m in _own_logs(caplog))


@pytest.mark.usefixtures("short_fetch")
async def test_no_second_voice_after_fetch(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
) -> None:
    """Acceptance: whoever has loaded it may be audible, so the Voice PE stays silent."""
    await voice_pe.load(hass)

    async def _play(media_type: str, media_id: str, **kwargs: Any) -> None:
        fetch(hass, media_id)

    players[0].async_play_media = _play  # type: ignore[method-assign]
    players[0].change(state=S.IDLE, media_content_id=None)
    _send(voice_pe.device)
    assert await voice_pe.device.settled() == ["accepted", "error"]
    assert voice_pe.own.announced == []


@pytest.mark.parametrize(("fallback", "end"), [(True, "local"), (False, "error")])
async def test_no_player_selected(
    hass: HomeAssistant,
    players: tuple[FakePlayer, OwnPlayer, OwnPlayer],
    voice_pe: Setup,
    fallback: bool,
    end: str,
) -> None:
    await voice_pe.load(hass, media_player=None, voice_pe_fallback=fallback)
    _send(voice_pe.device)
    assert await voice_pe.device.settled() == [end]


@pytest.mark.parametrize("version", [1, 2])
async def test_device_gave_up(
    hass: HomeAssistant, player: FakePlayer, device: Device, version: int
) -> None:
    """Acceptance: no late response if the device no longer knows it."""

    async def _reject(value: str) -> None:
        if value == ("playing" if version == 1 else "accepted"):
            raise HomeAssistantError("unknown_id")

    device.on_status = _reject
    if version == 1:
        device.send()
        await device.until("playing")
        await device.settled()
        assert hass.states.get(PLAYER).attributes["volume_level"] == 0.22
    else:
        _send(device)
        await device.settled()
        assert not any(call[0] == "play_media" for call in player.calls)


async def test_unconfirmed_claim(
    player: FakePlayer, device: Device, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without an answer the device may already speak itself."""
    monkeypatch.setattr(status, "SEND_TIMEOUT", 0.02)

    async def _hang(value: str) -> None:
        await asyncio.Event().wait()

    device.on_status = _hang
    _send(device)
    assert (await device.settled())[-1] == "error"
    assert not any(call[0] == "play_media" for call in player.calls)


async def test_lease_is_renewed(
    player: FakePlayer, device: Device, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status, "LEASE_INTERVAL", 0.01)
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 3)
    _send(device)
    await device.until("playing")
    await device.until("lease")
    player.change(state=S.IDLE)
    statuses = await device.settled()
    assert statuses[-1] == "finished"
    # Older firmware does not know it.
    device.statuses.clear()
    device.send(ID_B)
    await device.until("playing", ID_B)
    await asyncio.sleep(0.05)
    player.change(state=S.IDLE)
    assert await device.settled() == ["accepted", "playing", "finished"]


async def test_lost_device_stops_playback(
    player: FakePlayer, device: Device, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status, "LEASE_INTERVAL", 0.01)
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 3)

    async def _lost(value: str) -> None:
        if value == "lease":
            raise HomeAssistantError("not connected")

    device.on_status = _lost
    _send(device)
    await device.until("playing")
    async with asyncio.timeout(1):
        await device.settled()
    assert ("stop",) in player.calls


async def test_prepared_needs_no_second_answer(
    player: FakePlayer, device: Device
) -> None:
    """Acceptance: the network is only waited for while the assistant thinks."""
    block = asyncio.Event()

    async def _slow(value: str) -> None:
        if value == "accepted":
            await block.wait()

    device.on_status = _slow
    _prepare(device)
    await device.until("ready")
    await asyncio.sleep(0.01)
    _send(device)
    async with asyncio.timeout(1):
        while not any(call[0] == "play_media" for call in player.calls):
            await asyncio.sleep(0.001)
    block.set()
    await device.until("playing")
    player.change(state=S.IDLE)
    assert (await device.settled())[-1] == "finished"


async def test_question_without_response(device: Device) -> None:
    _prepare(device)
    await device.until("ready")
    device.stop()
    _prepare(device, ID_B)
    await device.until("ready", ID_B)
    _prepare(device, "c" * 16)
    await device.until("stopped", ID_B)
    device.stop("c" * 16)
    assert (ID, "stopped") in device.statuses
    await device.settled()


async def test_one_speaker_two_entities(
    hass: HomeAssistant, player: FakePlayer
) -> None:
    """Acceptance: Sonos and Music Assistant are one speaker, so they wait and share."""
    registry = er.async_get(hass)
    first, second, other = (
        registry.async_get_or_create("media_player", platform, unique).entity_id
        for platform, unique in (
            ("sonos", "RINCON_1"),
            ("music_assistant", "RINCON_1"),
            ("sonos", "RINCON_2"),
        )
    )
    # The same ID in unrelated integrations means nothing.
    third, fourth = (
        registry.async_get_or_create("media_player", platform, "1").entity_id
        for platform in ("cast", "dlna_dmr")
    )
    queue = async_get_queue(hass)
    assert queue.async_get_lock(first) is queue.async_get_lock(second)
    assert async_get_ducking(hass, first) is async_get_ducking(hass, second)
    keys = {async_get_speaker_key(hass, e) for e in (first, other, third, fourth)}
    assert len(keys) == 4
    assert async_get_speaker_key(hass, PLAYER) == PLAYER


async def test_speech_volume_without_report(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> None:
    """Acceptance: no waiting for the old volume, but it is the one that returns."""
    satellite = await _add(hass, speech_volume=45)
    device = await _respond(hass, satellite, aioclient_mock)
    await satellite.settle("listening")
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.07

    async def _late(volume: float) -> None:
        await player._record("volume", volume)
        hass.loop.call_later(0.1, lambda: player.change(volume_level=volume))

    player.async_set_volume_level = _late  # type: ignore[method-assign]
    started_at = hass.loop.time()
    device.send()
    await device.until("playing")
    assert hass.loop.time() - started_at < 0.09
    await asyncio.sleep(0.15)
    player.change(state=S.IDLE)
    await device.settled()
    await asyncio.sleep(0.15)
    volumes = [call[1] for call in player.calls if call[0] == "volume"]
    assert volumes == [0.07, 0.22, 0.45, 0.22]
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.22


async def test_journal(
    hass: HomeAssistant, player: FakePlayer, hass_storage: dict[str, Any]
) -> None:
    """Noted while the volume is lowered, forgotten when it is back."""
    satellite = await _add(hass)
    volumes = journal.async_get_journal(hass)._volumes
    await satellite.settle("listening")
    assert volumes == {PLAYER: {"old": 0.22, "own": 0.07, "muted": False}}
    await satellite.settle("processing")
    assert volumes == {}


@pytest.mark.parametrize(
    ("now", "muted", "expected"),
    [
        (0.07, False, [("volume", 0.22)]),
        (0.07, True, [("volume", 0.22), ("mute", True)]),
        # Somebody has turned it up since.
        (0.5, False, []),
    ],
)
async def test_recovery_after_crash(
    hass: HomeAssistant,
    player: FakePlayer,
    hass_storage: dict[str, Any],
    now: float,
    muted: bool,
    expected: list[Any],
) -> None:
    """Acceptance: the old volume returns after the restart."""
    hass_storage[journal.STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": journal.STORAGE_KEY,
        "data": {PLAYER: {"old": 0.22, "own": 0.07, "muted": muted}},
    }
    player.change(volume_level=now)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert player.calls == expected
    assert journal.async_get_journal(hass)._volumes == {}


def test_silent_frame() -> None:
    assert len(FRAME) == 192
    assert FRAME_SECONDS == pytest.approx(0.024)
    assert duration.parse_duration(FRAME * 50) == pytest.approx(1.2)
    # MPEG 2, 24 kHz, joint stereo, with a checksum.
    other = duration.find_mp3_format(b"\xff\xf2\x84\x64")
    frame, seconds = duration.create_silent_frame(other)
    assert duration.find_mp3_format(frame) == other
    assert seconds == pytest.approx(0.024)
    assert duration.find_mp3_format(b"RIFF") is None
    assert duration.find_mp3_format(b"ID3") == b""


async def test_silence_learns_format(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Speech in another format cannot follow. The next silence matches it."""
    speech = duration.create_silent_frame(bytes((0xF3, 0x04, 0xC4)))[0] * 20
    aioclient_mock.get(SPEECH, content=speech)
    for is_spliceable in (False, True):
        relay = AudioRelay(hass, INTERNAL, ".mp3")
        relay.is_warm = True
        relay.async_load(SPEECH)
        await relay.duration
        assert relay.is_spliceable is is_spliceable


async def _client(hass: HomeAssistant, factory: ClientSessionGenerator) -> Any:
    assert await async_setup_component(hass, "http", {})
    hass.http.register_view(AudioView(hass))
    return await factory()


async def test_relay_streams(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The player gets every piece at once, not only the complete sound."""
    pieces: asyncio.Queue[bytes | None] = asyncio.Queue()

    async def _measure(
        _hass: Any, _url: str, on_audio: Any, _loaded: Any, on_data: Any
    ):
        while (piece := await pieces.get()) is not None:
            on_data(piece)
        return 1.0

    monkeypatch.setattr(relays, "async_measure_duration", _measure)
    client = await _client(hass, hass_client_no_auth)
    relay = AudioRelay(hass, INTERNAL, ".mp3")
    path = relay.url.removeprefix(INTERNAL)
    assert (await client.head(path)).status == HTTPStatus.OK
    assert not relay.fetched.is_set()
    relay.async_load(SPEECH)
    pieces.put_nowait(b"one")
    response = await client.get(path)
    assert response.content_type == "audio/mpeg"
    async with asyncio.timeout(1):
        assert await response.content.read(3) == b"one"
        pieces.put_nowait(b"two")
        assert await response.content.read(3) == b"two"
        pieces.put_nowait(None)
        assert await response.content.read() == b""
    assert relay.fetched.is_set()
    assert not relay.async_revoke()
    # A second request, for example after a look at the format.
    assert await (await client.get(path)).read() == b"onetwo"
    relay.async_close()
    assert (await client.get(f"{relays.URL_PATH}fremd.mp3")).status == 404


@pytest.mark.parametrize("tag", [b"", b"ID3\x04\x00\x00\x00\x00\x00\x05abcde"])
async def test_relay_warm(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
    tag: bytes,
) -> None:
    """Acceptance: silence as fast as it is played, then the speech without a gap."""
    monkeypatch.setattr(relays, "SILENCE_STEP", 0.01)
    speech = FRAME[:4] + bytes(range(188))
    aioclient_mock.get(SPEECH, content=tag + speech * 20)
    client = await _client(hass, hass_client_no_auth)
    relay = AudioRelay(hass, INTERNAL, ".mp3")
    relay.is_warm = True
    response = await client.get(relay.url.removeprefix(INTERNAL))
    await asyncio.sleep(0.2)
    # Half a second ahead, no more.
    assert 0.6 < relay.silence < 0.9
    relay.async_load(SPEECH)
    async with asyncio.timeout(1):
        data = await response.read()
    count = round(relay.silence / FRAME_SECONDS)
    assert data == FRAME * count + speech * 20


async def test_fetch_limit_is_learned(hass: HomeAssistant) -> None:
    assert relays.async_get_fetch_limit(hass, PLAYER) == relays.FETCH_DEFAULT
    times = relays._async_get_times(hass, PLAYER)
    for seconds, expected in ((0.2, 5), (3, 9), (8, 15)):
        times.extend([seconds] * 3)
        assert relays.async_get_fetch_limit(hass, PLAYER) == pytest.approx(expected)


@pytest.fixture
async def warm_sonos(
    hass: HomeAssistant,
    player: FakePlayer,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Sonos, Device, list[str]]:
    monkeypatch.setattr(warm, "ANNOUNCE_MARGIN", 0.01)
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)
    sonos = Sonos(hass, player)
    urls: list[str] = []

    async def _play(media_type: str, media_id: str, **kwargs: Any) -> None:
        relay = hass.data[relays.DATA_RELAYS][media_id.rpartition("/")[2]]
        relay.async_note_fetch()
        urls.append("warm" if relay.is_warm else "usual")

    player.async_play_media = _play  # type: ignore[method-assign]
    satellite = await _add(hass, warm_start=True, speech_volume=45)
    sonos.connect()
    device = await _respond(hass, satellite, aioclient_mock)
    return sonos, device, urls


async def test_warm_start(
    hass: HomeAssistant,
    warm_sonos: tuple[Sonos, Device, list[str]],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Acceptance: one announcement, started before the response exists."""
    sonos, device, urls = warm_sonos
    aioclient_mock.clear_requests()
    aioclient_mock.get(SPEECH, content=FRAME * 10)
    _prepare(device)
    await device.until("ready")
    await asyncio.sleep(0.01)
    assert urls == ["warm"]
    assert async_get_queue(hass).async_get_lock(PLAYER).locked()
    _send(device)
    assert await device.settled() == ["ready", "accepted", "playing", "finished"]
    assert urls == ["warm"]
    assert sonos.pressed == 0
    assert not async_get_queue(hass).async_get_lock(PLAYER).locked()


async def test_warm_start_other_format(
    hass: HomeAssistant, warm_sonos: tuple[Sonos, Device, list[str]]
) -> None:
    """Speech that cannot follow MP3 silence is played as usual."""
    sonos, device, urls = warm_sonos
    _prepare(device)
    await device.until("ready")
    await asyncio.sleep(0.01)
    _send(device)
    assert await device.settled() == ["ready", "accepted", "playing", "finished"]
    assert urls == ["warm", "usual"]
    assert sonos.pressed == 1


@pytest.mark.parametrize("case", ["stop", "limit", "stop while speaking"])
async def test_warm_start_ends(
    hass: HomeAssistant,
    warm_sonos: tuple[Sonos, Device, list[str]],
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    """Acceptance: the speaker is free again in every case."""
    sonos, device, _ = warm_sonos
    if case == "limit":
        monkeypatch.setattr(warm, "MAX_THINKING", 0.02)
    aioclient_mock.clear_requests()
    aioclient_mock.get(SPEECH, content=FRAME * 1000)
    _prepare(device)
    await device.until("ready")
    await asyncio.sleep(0.01)
    if case == "stop while speaking":
        _send(device)
        await device.until("playing")
    if case != "limit":
        device.stop()
    async with asyncio.timeout(1):
        while async_get_queue(hass).async_get_lock(PLAYER).locked():
            await asyncio.sleep(0.001)
    assert sonos.pressed == 1
    device.stop()
    await device.settled()
