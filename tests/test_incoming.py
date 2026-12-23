"""Checks incoming events of the Voice PE (card 13)."""

import logging
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport.const import EVENT_STOP, EVENT_TTS
from custom_components.voiceport.incoming import SpeechRequest, async_listen

from test_init import OTHER_MAC, _add_voice_pe, _setup

INTERNAL = "http://ha.test:8123"
EXTERNAL = "https://ha.example"
TOKEN = "geheim-Token_123"
PATH = f"/api/tts_proxy/{TOKEN}.mp3"
REQUEST_ID = "0123456789abcdef"
LOGGER = "custom_components.voiceport"


@pytest.fixture(autouse=True)
def _urls(hass: HomeAssistant) -> None:
    hass.config.internal_url = INTERNAL
    hass.config.external_url = EXTERNAL


def _listen(
    hass: HomeAssistant, device_id: str = "eigenes"
) -> tuple[MockConfigEntry, list[SpeechRequest], list[str], list[str]]:
    entry = MockConfigEntry(domain="voiceport", title="Küche")
    entry.add_to_hass(hass)
    speech: list[SpeechRequest] = []
    stops: list[str] = []
    rejected: list[str] = []
    async_listen(
        hass,
        entry,
        device_id,
        speech.append,
        stops.append,
        rejected.append,
        lambda _: None,
    )
    return entry, speech, stops, rejected


def _own_logs(caplog: pytest.LogCaptureFixture) -> list[str]:
    """VoicePort only. HA itself logs every bus event at DEBUG."""
    return [r.getMessage() for r in caplog.records if r.name.startswith(LOGGER)]


@pytest.mark.parametrize("base", [INTERNAL, EXTERNAL, f"{EXTERNAL}:443"])
async def test_valid_events(hass: HomeAssistant, base: str) -> None:
    """Internal and external addresses of this instance are valid, also with the default port."""
    _, speech, stops, rejected = _listen(hass)
    data = {"device_id": "eigenes", "id": REQUEST_ID}
    hass.bus.async_fire(EVENT_TTS, {**data, "url": base + PATH})
    hass.bus.async_fire(EVENT_STOP, data)
    await hass.async_block_till_done()
    assert [(r.device_id, r.request_id) for r in speech] == [("eigenes", REQUEST_ID)]
    assert speech[0].url.startswith(base.removesuffix(":443"))
    assert speech[0].url.endswith(PATH)
    assert stops == [REQUEST_ID]
    assert rejected == []
    assert TOKEN not in repr(speech[0])


@pytest.mark.parametrize("device", [{"device_id": "fremd"}, {"device_id": None}, {}])
async def test_other_satellite(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, device: dict
) -> None:
    """Foreign or missing devices are silently skipped."""
    _, speech, stops, rejected = _listen(hass)
    data = {**device, "id": REQUEST_ID, "url": INTERNAL + PATH}
    hass.bus.async_fire(EVENT_TTS, data)
    hass.bus.async_fire(EVENT_STOP, data)
    await hass.async_block_till_done()
    assert (speech, stops, rejected) == ([], [], [])
    assert _own_logs(caplog) == []


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        (None, "missing URL"),
        ("", "missing URL"),
        (5, "missing URL"),
        (PATH, "does not belong"),
        (" ", "does not belong"),
        ("http://boese.test:8123" + PATH, "does not belong"),
        ("http://ha.test:8124" + PATH, "does not belong"),
        ("https://ha.test:8123" + PATH, "does not belong"),
        ("http://ha.test:8123@boese.test" + PATH, "does not belong"),
        ("http://nutzer:wort@ha.test:8123" + PATH, "does not belong"),
        ("http://ha.test:8123.boese.test" + PATH, "malformed URL"),
        ("http://[" + PATH, "malformed URL"),
        (INTERNAL, "not a TTS stream"),
        (INTERNAL + "/api/tts_proxy/", "not a TTS stream"),
        (INTERNAL + f"/api/media/{TOKEN}.mp3", "not a TTS stream"),
        (INTERNAL + f"/api/tts_proxy/../{TOKEN}.mp3", "not a TTS stream"),
        (INTERNAL + f"/api/tts_proxy/%2e%2e%2f{TOKEN}.mp3", "not a TTS stream"),
        (INTERNAL + PATH + "/mehr", "not a TTS stream"),
        (INTERNAL + PATH + "?x=1", "not a TTS stream"),
        (INTERNAL + PATH + "#x", "not a TTS stream"),
    ],
)
async def test_bad_url(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    url: object,
    reason: str,
) -> None:
    """Foreign origins, other paths and empty values are reported without content."""
    _, speech, _, rejected = _listen(hass)
    hass.bus.async_fire(
        EVENT_TTS, {"device_id": "eigenes", "id": REQUEST_ID, "url": url}
    )
    await hass.async_block_till_done()
    assert speech == []
    # With a valid ID the device learns about it.
    assert rejected == [REQUEST_ID]
    (message,) = _own_logs(caplog)
    assert "Küche" in message
    assert reason in message
    for secret in (TOKEN, "boese", "wort", "http"):
        assert secret not in message
    assert all(r.exc_info is None for r in caplog.records if r.name.startswith(LOGGER))


@pytest.mark.parametrize(
    "request_id",
    [None, "", 5, "geheim", REQUEST_ID[:-1], REQUEST_ID + "0", REQUEST_ID + "\n"],
)
async def test_bad_id(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, request_id: object
) -> None:
    """Both events need a valid ID, the value is not in the log."""
    _, speech, stops, rejected = _listen(hass)
    data = {"device_id": "eigenes", "id": request_id, "url": INTERNAL + PATH}
    hass.bus.async_fire(EVENT_TTS, data)
    hass.bus.async_fire(EVENT_STOP, data)
    await hass.async_block_till_done()
    assert (speech, stops, rejected) == ([], [], [])
    messages = _own_logs(caplog)
    assert len(messages) == 2
    assert all(m.endswith("missing or malformed ID") for m in messages)


async def test_entry_receives_only_its_device(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """In the loaded entry: own device, once after a reload, never after unloading."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    device_id, _ = _add_voice_pe(hass)
    other_id, _ = _add_voice_pe(hass, OTHER_MAC)
    entry = await _setup(hass, device_id)
    ids = iter(("1" * 16, "2" * 16, "3" * 16, "4" * 16))

    async def _fire(device: str) -> list[str]:
        caplog.clear()
        data = {"device_id": device, "id": next(ids)}
        hass.bus.async_fire(EVENT_TTS, {**data, "url": INTERNAL + PATH})
        hass.bus.async_fire(EVENT_STOP, data)
        await hass.async_block_till_done()
        return _own_logs(caplog)

    # Without a target player nothing is queued.
    assert (await _fire(device_id))[0] == (f"No media player for response {'1' * 16}")
    assert await _fire(other_id) == []
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert (await _fire(device_id))[0] == (f"No media player for response {'3' * 16}")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await _fire(device_id) == []


async def test_local_ip_accepted(hass: HomeAssistant) -> None:
    """Without configured addresses HA uses the local IP, which is valid too."""
    hass.config.internal_url = hass.config.external_url = None
    _, speech, _, rejected = _listen(hass)
    with patch.object(hass.config, "api") as api:
        api.local_ip, api.port, api.use_ssl = "192.0.2.5", 8123, False
        for host in ("192.0.2.5", "192.0.2.6"):
            hass.bus.async_fire(
                EVENT_TTS,
                {
                    "device_id": "eigenes",
                    "id": REQUEST_ID,
                    "url": f"http://{host}:8123{PATH}",
                },
            )
        await hass.async_block_till_done()
    assert rejected == [REQUEST_ID]
    assert [r.url for r in speech] == [f"http://192.0.2.5:8123{PATH}"]


MEDIA_PATH = f"/api/esphome/ffmpeg_proxy/{{}}/{TOKEN}.mp3"


async def test_announcement_media(hass: HomeAssistant) -> None:
    """Media of an announcement are only valid for the own device."""
    _, speech, _, rejected = _listen(hass)
    data = {"device_id": "eigenes"}
    own = INTERNAL + MEDIA_PATH.format("eigenes")
    other = INTERNAL + MEDIA_PATH.format("fremd")
    hass.bus.async_fire(EVENT_TTS, {**data, "id": "0" * 16, "url": own})
    hass.bus.async_fire(EVENT_TTS, {**data, "id": "1" * 16, "url": INTERNAL + PATH})
    hass.bus.async_fire(EVENT_TTS, {**data, "id": "2" * 16, "url": other})
    hass.bus.async_fire(EVENT_TTS, {**data, "id": "3" * 16, "url": own + "?x=1"})
    await hass.async_block_till_done()
    assert [(r.request_id, r.is_media) for r in speech] == [
        ("0" * 16, True),
        ("1" * 16, False),
    ]
    assert rejected == ["2" * 16, "3" * 16]
