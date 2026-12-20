"""Checks the action "stop" and the repair of the Sonos button."""

import asyncio
from typing import Any

import pytest
from homeassistant.components.repairs import DOMAIN as REPAIRS_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voiceport.const import DOMAIN
from custom_components.voiceport.repairs import async_create_fix_flow

from test_restore import (
    PLAY_MUSIC,
    FakePlayer,
    player as player,  # noqa: PLC0414
    short_limits as short_limits,  # noqa: PLC0414
)
from test_speech import (
    Device,
    device as device,  # noqa: PLC0414
    entry as entry,  # noqa: PLC0414
)

SECOND = "b" * 16
DISABLED = er.RegistryEntryDisabler


@pytest.mark.parametrize("selected", [True, False])
async def test_stop_returns_after_restore(
    hass: HomeAssistant, player: FakePlayer, device: Device, selected: bool
) -> None:
    """Running and waiting responses end, and the music is back when it returns."""
    device.send()
    device.send(SECOND)
    await device.until("playing")
    data = {"device_id": device.device_id} if selected else {}
    await hass.services.async_call(DOMAIN, "stop", data, blocking=True)
    assert player.calls[-3:] == [("volume", 0.22), PLAY_MUSIC, ("seek", 50)]
    await device.settled()
    stopped = {name for name, status in device.statuses if status == "stopped"}
    assert stopped == {"a" * 16, SECOND}


async def test_stop_without_response(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    async with asyncio.timeout(1):
        await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)
    assert player.calls == []


async def test_stop_unknown_device(
    hass: HomeAssistant, player: FakePlayer, device: Device
) -> None:
    """A wrong device is an error, and nothing is stopped."""
    device.send()
    await device.until("playing")
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN, "stop", {"device_id": [device.device_id, "fremd"]}, blocking=True
        )
    assert error.value.translation_key == "device_not_set_up"
    assert device.statuses[-1][1] == "playing"


async def test_stop_stays_after_unload(
    hass: HomeAssistant, entry: MockConfigEntry, device: Device
) -> None:
    """Automations keep a valid action while the entry is reloaded."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.services.has_service(DOMAIN, "stop")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "stop", {"device_id": device.device_id}, blocking=True
        )


def _add_sonos(
    hass: HomeAssistant, disabled_by: DISABLED | None, platform: str = "sonos"
) -> tuple[str, str]:
    """Register a speaker with its button. Returns both entity IDs."""
    config = MockConfigEntry(domain=platform)
    config.add_to_hass(hass)
    speaker = dr.async_get(hass).async_get_or_create(
        config_entry_id=config.entry_id, identifiers={(platform, "RINCON_1")}
    )
    common: dict[str, Any] = {"device_id": speaker.id, "config_entry": config}
    registry = er.async_get(hass)
    return (
        registry.async_get_or_create(
            "media_player", platform, "RINCON_1", **common
        ).entity_id,
        registry.async_get_or_create(
            "button",
            platform,
            "RINCON_1-cancel_announcement",
            translation_key="cancel_announcement",
            disabled_by=disabled_by,
            **common,
        ).entity_id,
    )


async def _select(hass: HomeAssistant, entry: MockConfigEntry, target: str) -> None:
    hass.config_entries.async_update_entry(entry, options={"media_player": target})
    assert await hass.config_entries.async_reload(entry.entry_id)


def _issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"sonos_cancel_disabled_{entry.entry_id}"
    )


async def test_repair_enables_button(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Acceptance: one click, and the issue is gone."""
    target, button = _add_sonos(hass, DISABLED.INTEGRATION)
    await _select(hass, entry, target)
    assert (issue := _issue(hass, entry)) is not None
    assert issue.is_fixable

    manager = hass.data[REPAIRS_DOMAIN].flow_manager
    result = await manager.async_init(DOMAIN, data={"issue_id": issue.issue_id})
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"] == {"entity_id": button}
    assert er.async_get(hass).async_get(button).disabled

    result = await manager.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert not er.async_get(hass).async_get(button).disabled
    assert _issue(hass, entry) is None


async def test_repair_without_button(hass: HomeAssistant) -> None:
    """The speaker was removed while the dialog was open."""
    flow = await async_create_fix_flow(hass, "x", {"entity_id": "button.weg"})
    flow.hass = hass
    assert (await flow.async_step_init())["reason"] == "button_not_found"


@pytest.mark.parametrize(
    ("disabled_by", "platform"),
    [(None, "sonos"), (DISABLED.USER, "sonos"), (DISABLED.INTEGRATION, "andere")],
)
async def test_no_issue(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    disabled_by: DISABLED | None,
    platform: str,
) -> None:
    """The choice of the user stays, other integrations are left alone."""
    await _select(hass, entry, _add_sonos(hass, disabled_by, platform)[0])
    assert _issue(hass, entry) is None


async def test_issue_stays_ignored(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """An ignored issue does not return with a reload, and goes with the entry."""
    target, _ = _add_sonos(hass, DISABLED.INTEGRATION)
    await _select(hass, entry, target)
    ir.async_ignore_issue(hass, DOMAIN, _issue(hass, entry).issue_id, True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert _issue(hass, entry).dismissed_version is not None

    await hass.config_entries.async_remove(entry.entry_id)
    assert _issue(hass, entry) is None


async def test_issue_follows_player(
    hass: HomeAssistant, entry: MockConfigEntry, player: FakePlayer
) -> None:
    """Another player does not need the button."""
    target, _ = _add_sonos(hass, DISABLED.INTEGRATION)
    await _select(hass, entry, target)
    assert _issue(hass, entry) is not None
    await _select(hass, entry, player.entity_id)
    assert _issue(hass, entry) is None
