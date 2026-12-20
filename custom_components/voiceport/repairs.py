"""Fix repair issues with one click, see docs/checks.md "Stop on Sonos"."""

from typing import override

import probatio

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


class CancelButtonRepairFlow(RepairsFlow):
    """Enable the button that cancels an announcement on Sonos."""

    def __init__(self, entity_id: str) -> None:
        """Remember the button."""
        super().__init__()
        self._entity_id = entity_id

    @override
    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Start with the confirmation."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Enable the button once the user agrees."""
        registry = er.async_get(self.hass)
        button = registry.async_get(self._entity_id)
        if button is None:
            return self.async_abort(reason="button_not_found")
        if user_input is None:
            return self.async_show_form(
                step_id="confirm",
                data_schema=probatio.Schema({}),
                description_placeholders={"entity_id": self._entity_id},
            )
        if button.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            # Home Assistant then reloads Sonos by itself after 30 s.
            registry.async_update_entity(self._entity_id, disabled_by=None)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Return the flow of the only fixable issue."""
    assert data is not None
    return CancelButtonRepairFlow(str(data["entity_id"]))
