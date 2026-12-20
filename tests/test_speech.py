"""Prüft den ganzen Durchlauf vom Ereignis bis zur Meldung an das Gerät (Karte 22)."""

import asyncio
import logging
from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState as S,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.voiceport import playback, speech, status, strategy
from custom_components.voiceport.const import EVENT_STOP, EVENT_TTS
from custom_components.voiceport.satellite import async_get_node_name

from test_duration import wav
from test_incoming import INTERNAL, LOGGER, PATH, TOKEN, _own_logs
from test_init import MAC, _add_voice_pe
from test_restore import (
    MUSIC,
    PLAY_MUSIC,
    PLAYER,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)

ID = "a" * 16
SPEECH = INTERNAL + PATH


class Device:
    """Der Voice PE: löst Ereignisse aus und hält jede Statusmeldung fest."""

    def __init__(self, hass: HomeAssistant, device_id: str) -> None:
        self.hass = hass
        self.device_id = device_id
        self.statuses: list[tuple[str, str]] = []
        self.on_status: Callable[[str], Any] | None = None
        self.register()

    def register(self) -> None:
        self.hass.services.async_register(
            "esphome", "voice_pe_01_voiceport_status", self._status
        )

    async def _status(self, call: ServiceCall) -> None:
        self.statuses.append((call.data["id"], call.data["status"]))
        if self.on_status is not None:
            await self.on_status(call.data["status"])

    def send(self, name: str = ID, url: str = SPEECH) -> None:
        self.hass.bus.async_fire(
            EVENT_TTS, {"device_id": self.device_id, "id": name, "url": url}
        )

    def stop(self, name: str = ID) -> None:
        self.hass.bus.async_fire(EVENT_STOP, {"device_id": self.device_id, "id": name})

    async def until(self, value: str, name: str = ID) -> None:
        async with asyncio.timeout(3):
            while (name, value) not in self.statuses:
                await asyncio.sleep(0.001)

    async def settled(self) -> list[str]:
        """Wartet alle Aufgaben ab, damit auch eine zweite Meldung auffiele."""
        await self.hass.async_block_till_done(wait_background_tasks=True)
        return [value for _, value in self.statuses]


@pytest.fixture
async def entry(
    hass: HomeAssistant, player: FakePlayer, aioclient_mock: AiohttpClientMocker
) -> MockConfigEntry:
    hass.config.internal_url = INTERNAL
    aioclient_mock.get(SPEECH, content=wav(None, 3200))
    device_id, _ = _add_voice_pe(hass)
    entry = MockConfigEntry(
        domain="voiceport",
        unique_id=MAC,
        data={"device_id": device_id},
        options={"media_player": PLAYER, "speech_volume": 45},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def device(hass: HomeAssistant, entry: MockConfigEntry) -> Device:
    return Device(hass, entry.data["device_id"])


async def test_acceptance_success(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """Abnahme: genau eine Endmeldung, und zwar erst nach der Rückkehr."""
    at_end: list[Any] = []

    async def _note(value: str) -> None:
        if value == "finished":
            at_end.extend(player.calls)

    device.on_status = _note
    device.send()
    await device.until("playing")
    state = hass.states.get(PLAYER)
    assert state.attributes["volume_level"] == 0.45
    assert state.attributes["media_content_id"] == SPEECH
    device.send()
    player.change(state=S.IDLE)
    await device.until("finished")
    assert at_end[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]
    assert await device.settled() == ["accepted", "playing", "finished"]


async def test_acceptance_error(
    player: FakePlayer, device: Device, caplog: pytest.LogCaptureFixture
) -> None:
    """Abnahme: Ein Fehler des Players ergibt genau eine Fehlermeldung."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    player.fail["play_media"] = 1
    device.send()
    await device.until("error")
    assert await device.settled() == ["accepted", "error"]
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]
    assert all(TOKEN not in m and MUSIC not in m for m in _own_logs(caplog))


async def test_stop_by_device(player: FakePlayer, device: Device) -> None:
    """Stopp am Voice PE: Die Musik kommt zurück, erst danach „stopped“."""
    device.send()
    await device.until("playing")
    device.stop()
    device.stop()
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]


async def test_stop_at_player(
    player: FakePlayer, device: Device, aioclient_mock: AiohttpClientMocker
) -> None:
    """Stopp am Player: Die Musik bleibt aus."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(SPEECH, content=wav(None, 32000 * 60))
    device.send()
    await device.until("playing")
    await asyncio.sleep(0.02)
    player.change(state=S.IDLE)
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert player.calls[-1] == ("volume", 0.22)


@pytest.mark.parametrize(
    ("change", "end"),
    [({"state": S.OFF}, "stopped"), ({"available": False}, "error"), ({}, "error")],
)
async def test_other_ends(
    player: FakePlayer, device: Device, change: dict[str, Any], end: str
) -> None:
    """Ausschalten ist ein Wunsch. Verschwinden und Zeitgrenze sind Fehler."""
    device.send()
    await device.until("playing")
    player.change(**change)
    assert await device.settled() == ["accepted", "playing", end]


async def test_skipped(
    player: FakePlayer, device: Device, caplog: pytest.LogCaptureFixture
) -> None:
    """Nicht wiederherstellbare Musik bleibt unberührt, das Gerät erfährt es."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    player.change(supported_features=player.supported_features | Feature.NEXT_TRACK)
    device.send()
    assert await device.settled() == ["accepted", "error"]
    player.change(available=False)
    device.send("b" * 16)
    assert await device.settled() == ["accepted", "error"] * 2
    assert player.calls == []
    assert len(_own_logs(caplog)) == 2


async def test_rejected(
    hass: HomeAssistant, entry: MockConfigEntry, device: Device
) -> None:
    """Unbrauchbare URL und fehlender Player: sofort genau ein Fehler."""
    for _ in range(2):
        device.send(url="http://boese.test" + PATH)
    assert await device.settled() == ["error"]
    hass.config_entries.async_update_entry(entry, options={})
    assert await hass.config_entries.async_reload(entry.entry_id)
    device.send("b" * 16)
    device.send("b" * 16)
    await device.settled()
    assert device.statuses == [(ID, "error"), ("b" * 16, "error")]


async def test_volume_is_read_late(
    hass: HomeAssistant, player: FakePlayer, entry: MockConfigEntry, device: Device
) -> None:
    """Eine wartende Antwort nutzt die Lautstärke, die beim Abspielen gilt."""
    second = "b" * 16
    device.send()
    device.send(second)
    await device.until("playing")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "speech_volume": 60}
    )
    player.change(state=S.IDLE)
    await device.until("playing", second)
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.6
    player.change(state=S.IDLE)
    await device.settled()
    assert player.calls.count(("volume", 0.22)) == 2


async def test_unload_stops(
    hass: HomeAssistant, player: FakePlayer, entry: MockConfigEntry, device: Device
) -> None:
    """Entladen bricht ab, stellt wieder her und meldet es noch."""
    device.send()
    await device.until("playing")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert PLAY_MUSIC in player.calls


@pytest.mark.parametrize(
    ("content", "end"), [(wav(None, 3200), "finished"), (b"fLaC", "error")]
)
async def test_sonos(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
    content: bytes,
    end: str,
) -> None:
    """Native Ansage: Dauer begrenzt die Belegung, der Pegel bleibt unberührt."""
    # Der nachgebildete Player steht nicht in der Registry, also ohne Plattform.
    monkeypatch.setattr(strategy, "ANNOUNCE_PLATFORMS", {None})
    monkeypatch.setattr(playback, "ANNOUNCE_MARGIN", 0.01)
    player.change(supported_features=player.supported_features | Feature.MEDIA_ANNOUNCE)
    aioclient_mock.clear_requests()
    aioclient_mock.get(SPEECH, content=content)
    begin = hass.loop.time()
    device.send()
    assert await device.settled() == ["accepted", "playing", end]
    # 0,1 s Ton, ohne bekannte Dauer die längste Wiedergabe von 0,3 s.
    assert (hass.loop.time() - begin < 0.28) is (end == "finished")
    assert player.calls == [("play_media", SPEECH)]


@pytest.mark.parametrize("case", ["pressed", "failing", "disabled"])
async def test_sonos_stop(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    """Stopp am Voice PE bricht die Ansage über die Taste von HA ab (Karte 27)."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    monkeypatch.setattr(strategy, "ANNOUNCE_PLATFORMS", {"sonos"})
    monkeypatch.setattr(playback, "MAX_PLAYBACK", 30)
    aioclient_mock.clear_requests()
    aioclient_mock.get(SPEECH, content=wav(None, 32000 * 10))

    config = MockConfigEntry(domain="sonos")
    config.add_to_hass(hass)
    sonos = dr.async_get(hass).async_get_or_create(
        config_entry_id=config.entry_id, identifiers={("sonos", "RINCON_1")}
    )
    registry = er.async_get(hass)
    # Der Player ist schon da. Erst ohne Zustand ist seine ID für den Eintrag frei.
    hass.states.async_remove(PLAYER)
    registry.async_get_or_create(
        "media_player",
        "sonos",
        "RINCON_1",
        suggested_object_id="kueche",
        device_id=sonos.id,
        config_entry=config,
    )
    button = registry.async_get_or_create(
        "button",
        "sonos",
        "RINCON_1-cancel_announcement",
        device_id=sonos.id,
        config_entry=config,
        translation_key="cancel_announcement",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION
        if case == "disabled"
        else None,
    )
    player.change(supported_features=player.supported_features | Feature.MEDIA_ANNOUNCE)
    pressed: list[Any] = []

    async def _press(call: ServiceCall) -> None:
        pressed.append(call.data["entity_id"])
        if case == "failing":
            raise HomeAssistantError(SPEECH)

    hass.services.async_register("button", "press", _press)
    device.send()
    await device.until("playing")
    device.stop()
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert pressed == ([] if case == "disabled" else [button.entity_id])
    logs = _own_logs(caplog)
    assert all(TOKEN not in m for m in logs)
    assert any("Cannot cancel" in m for m in logs) is (case == "failing")
    assert any("plays to its end" in m for m in logs) is (case == "disabled")


async def test_status_problems_do_not_stop_playback(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Abgelehnte, hängende oder unmögliche Meldungen halten nichts auf."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    monkeypatch.setattr(status, "SEND_TIMEOUT", 0.02)

    async def _fail(value: str) -> None:
        if value == "accepted":
            await asyncio.Event().wait()
        raise HomeAssistantError("unknown_id")

    device.on_status = _fail
    device.send()
    await device.until("playing")
    player.change(state=S.IDLE)
    assert await device.settled() == ["accepted", "playing", "finished"]
    undelivered = [m for m in _own_logs(caplog) if "not delivered" in m]
    assert [m.rsplit(" ", 1)[1] for m in undelivered] == [
        "TimeoutError",
        "HomeAssistantError",
        "HomeAssistantError",
    ]

    hass.services.async_remove("esphome", "voice_pe_01_voiceport_status")
    caplog.clear()
    device.send("b" * 16, "http://boese.test" + PATH)
    await device.settled()
    assert "is offline" in _own_logs(caplog)[-1]


async def test_node_name(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """Ohne Gerät, Satellit oder ESPHome-Eintrag gibt es keinen Empfänger."""
    device_id, entity_id = _add_voice_pe(hass)
    entities = er.async_get(hass)
    assert async_get_node_name(hass, device_id) == "voice-pe-01"
    assert async_get_node_name(hass, "fremd") is None
    entities.async_update_entity(entity_id, config_entry_id=None)
    assert async_get_node_name(hass, device_id) is None
    entities.async_remove(entity_id)
    assert async_get_node_name(hass, device_id) is None

    dr.async_get(hass).async_remove_device(device_id)
    status.StatusReporter(hass, device_id, ID)(status.Status.ERROR)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _own_logs(caplog) == [f"Cannot report {ID}: Voice PE not found"]


@pytest.mark.parametrize("known", [True, False])
async def test_announcement_media_is_measured_first(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    monkeypatch: pytest.MonkeyPatch,
    known: bool,
) -> None:
    """HA wandelt Medien je Abruf neu um, Messung und Player dürfen sich nicht stören."""
    order: list[str] = []

    async def _measure(*args: Any) -> float | None:
        try:
            await asyncio.sleep(0.01 if known else 60)
            return 0.01
        finally:
            order.append("gemessen")

    async def _play(*args: Any) -> playback.Outcome:
        order.append("gespielt")
        assert args[-1].done()
        assert args[-1].result() == (0.01 if known else None)
        return playback.Outcome.FINISHED

    monkeypatch.setattr(speech, "async_measure_duration", _measure)
    monkeypatch.setattr(speech, "async_play_and_restore", _play)
    monkeypatch.setattr(speech, "MEDIA_TIMEOUT", 0.05)
    device.send(url=f"{INTERNAL}/api/esphome/ffmpeg_proxy/{device.device_id}/x.mp3")
    await device.until("finished")
    assert order == ["gemessen", "gespielt"]


class MusicAssistant:
    """Die Aktion von Music Assistant, die erst am Ende der Durchsage zurückkehrt."""

    def __init__(self, hass: HomeAssistant, player: FakePlayer) -> None:
        self.calls: list[dict[str, Any]] = []
        self.volumes: list[float] = []
        self.end = asyncio.Event()
        self.error: Exception | None = None
        self.hass = hass
        hass.states.async_remove(PLAYER)
        er.async_get(hass).async_get_or_create(
            "media_player", "music_assistant", "ma_1", suggested_object_id="kueche"
        )
        player.change(
            supported_features=player.supported_features
            | Feature.MEDIA_ANNOUNCE
            | Feature.NEXT_TRACK
        )
        hass.services.async_register(
            "music_assistant", "play_announcement", self._announce
        )

    async def _announce(self, call: ServiceCall) -> None:
        self.calls.append(dict(call.data))
        self.volumes.append(self.hass.states.get(PLAYER).attributes["volume_level"])
        if self.error is not None:
            raise self.error
        await self.end.wait()


async def test_music_assistant(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """Karte 42: Antwort bei laufender Musik, „finished“ erst mit deren Ende."""
    mass = MusicAssistant(hass, player)
    device.send()
    await device.until("playing")
    assert mass.calls == [
        {
            "entity_id": PLAYER,
            "url": SPEECH,
            "use_pre_announce": False,
            "announce_volume": 45,
        }
    ]
    await asyncio.sleep(0.02)
    assert device.statuses[-1] == (ID, "playing")
    mass.end.set()
    assert await device.settled() == ["accepted", "playing", "finished"]
    assert player.calls == []


async def test_music_assistant_error(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    mass = MusicAssistant(hass, player)
    mass.error = HomeAssistantError(SPEECH)
    device.send()
    assert (await device.settled())[-1] == "error"
    assert player.calls == []
    assert all(TOKEN not in m for m in _own_logs(caplog))


async def test_music_assistant_stop(
    hass: HomeAssistant,
    player: FakePlayer,
    device: Device,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Music Assistant kann nicht abbrechen. Die Musik darf nicht gestoppt werden."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    MusicAssistant(hass, player)
    device.send()
    await device.until("playing")
    device.stop()
    assert await device.settled() == ["accepted", "playing", "stopped"]
    assert player.calls == []
    assert any("plays to its end" in m for m in _own_logs(caplog))
