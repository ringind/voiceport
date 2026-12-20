"""Checks the native announcement on Sonos (card 17) and Music Assistant (card 42)."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature as Feature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import setup_test_component_platform

from custom_components.voiceport.announce import (
    async_announce_music_assistant,
    async_announce_sonos,
)

PLAYER = "media_player.wohnzimmer"
URL = "http://ha.local:8123/api/tts_proxy/abc.mp3"


class FakeSonos(MediaPlayerEntity):
    """Player with music playing. The schema of the action is the real one from HA."""

    _attr_name = "Wohnzimmer"
    _attr_state = MediaPlayerState.PLAYING
    _attr_volume_level = 0.22
    _attr_supported_features = (
        Feature.PLAY_MEDIA | Feature.MEDIA_ANNOUNCE | Feature.VOLUME_SET
    )

    def __init__(self) -> None:
        self.played: list[tuple[str, str, dict[str, Any]]] = []
        self.volumes: list[float] = []
        self.error: Exception | None = None

    async def async_play_media(
        self, media_type: str, media_id: str, **kwargs: Any
    ) -> None:
        self.played.append((media_type, media_id, kwargs))
        if self.error is not None:
            raise self.error

    async def async_set_volume_level(self, volume: float) -> None:
        self.volumes.append(volume)


@pytest.fixture
async def player(hass: HomeAssistant) -> FakeSonos:
    entity = FakeSonos()
    setup_test_component_platform(hass, "media_player", [entity])
    assert await async_setup_component(
        hass, "media_player", {"media_player": {"platform": "test"}}
    )
    await hass.async_block_till_done()
    return entity


@pytest.mark.parametrize(
    ("speech_volume", "extra"),
    [(45, {"volume": 45}), (1, {"volume": 1}), (100, {"volume": 100}), (None, {})],
)
async def test_announce(
    hass: HomeAssistant,
    player: FakeSonos,
    speech_volume: int | None,
    extra: dict[str, int],
) -> None:
    """Acceptance: correct action data, the music volume stays the same."""
    calls = []
    hass.bus.async_listen("call_service", lambda event: calls.append(event.data))

    await async_announce_sonos(hass, PLAYER, URL, speech_volume)
    await hass.async_block_till_done()

    [(media_type, media_id, kwargs)] = player.played
    # With "music", HA would replace the music if announcements are not supported.
    assert media_type == "url"
    assert media_id == URL
    assert kwargs["announce"] is True
    assert kwargs.get("extra", {}) == extra
    assert "enqueue" not in kwargs

    assert [call["service"] for call in calls] == ["play_media"]
    assert player.volumes == []
    state = hass.states.get(PLAYER)
    assert state is not None
    assert state.state == "playing"
    assert state.attributes["volume_level"] == 0.22


async def test_volume_zero_is_never_sent(
    hass: HomeAssistant, player: FakeSonos
) -> None:
    """Sonos ignores volume 0 and would speak audibly."""
    with pytest.raises(ValueError):
        await async_announce_sonos(hass, PLAYER, URL, 0)
    assert player.played == []


async def test_error_is_passed_on(hass: HomeAssistant, player: FakeSonos) -> None:
    """A rejected announcement does not count as success and changes nothing on the player."""
    player.error = HomeAssistantError("abgelehnt")
    with pytest.raises(HomeAssistantError):
        await async_announce_sonos(hass, PLAYER, URL, 45)
    assert len(player.played) == 1
    assert player.volumes == []


@pytest.mark.parametrize(
    ("speech_volume", "extra"), [(45, {"announce_volume": 45}), (None, {})]
)
async def test_music_assistant(
    hass: HomeAssistant, speech_volume: int | None, extra: dict[str, int]
) -> None:
    """Without Music Assistant's own chime, and only returning at the end."""
    calls: list[dict[str, Any]] = []
    end = asyncio.Event()

    async def _announce(call: ServiceCall) -> None:
        calls.append(dict(call.data))
        await end.wait()

    hass.services.async_register("music_assistant", "play_announcement", _announce)
    task = hass.async_create_task(
        async_announce_music_assistant(hass, PLAYER, URL, speech_volume)
    )
    await asyncio.sleep(0.01)
    assert calls == [
        {"entity_id": PLAYER, "url": URL, "use_pre_announce": False, **extra}
    ]
    assert not task.done()
    end.set()
    await task


async def test_music_assistant_volume_zero(hass: HomeAssistant) -> None:
    """Music Assistant would raise 0 to the minimum volume of the player."""
    with pytest.raises(ValueError):
        await async_announce_music_assistant(hass, PLAYER, URL, 0)
