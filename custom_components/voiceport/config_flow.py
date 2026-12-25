"""Config flow for VoicePort."""

from typing import Any, override

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_DEVICE_ID, Platform
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, selector

from .const import (
    CONF_CONFIRMATION,
    CONF_DUCK_ANNOUNCE,
    CONF_DUCK_MUSIC,
    CONF_DUCK_PLAYERS,
    CONF_FALLBACK,
    CONF_MEDIA_PLAYER,
    CONF_MORE_PLAYERS,
    CONF_NOT_UNDERSTOOD,
    CONF_PARDON,
    CONF_SELECTED_PLAYER,
    CONF_WARM_START,
    DOMAIN,
    ESPHOME_DOMAIN,
    VOICE_PE_MANUFACTURER,
    VOICE_PE_MODEL,
)
from .rules import Reply
from .satellite import (
    async_find_satellite,
    async_get_own_players,
    async_get_satellite,
)
from .target import async_target_exists, async_target_supported

USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_DEVICE_ID): selector.DeviceSelector(
            selector.DeviceSelectorConfig(
                filter=selector.DeviceFilterSelectorConfig(
                    integration=ESPHOME_DOMAIN,
                    manufacturer=VOICE_PE_MANUFACTURER,
                    model=VOICE_PE_MODEL,
                ),
                entity=selector.EntityFilterSelectorConfig(
                    integration=ESPHOME_DOMAIN, domain=Platform.ASSIST_SATELLITE
                ),
            )
        ),
    }
)


REPLY_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[reply.value for reply in Reply], translation_key="reply"
    )
)


class VoicePortConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one Voice PE per config entry."""

    VERSION = 1

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: ConfigEntry) -> VoicePortOptionsFlow:
        """Return the flow that selects the media player."""
        return VoicePortOptionsFlow()

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick a Voice PE."""
        errors: dict[str, str] = {}
        if user_input is not None:
            device = dr.async_get(self.hass).async_get(user_input[CONF_DEVICE_ID])
            if device is None:
                errors[CONF_DEVICE_ID] = "device_not_found"
            elif (mac := self._async_voice_pe_mac(device)) is None:
                errors[CONF_DEVICE_ID] = "not_voice_pe"
            else:
                # The MAC survives removing and re-adding the device in HA,
                # the device ID does not.
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=device.name_by_user or device.name or VOICE_PE_MODEL,
                    data={CONF_DEVICE_ID: device.id},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    @callback
    def _async_voice_pe_mac(self, device: dr.DeviceEntry) -> str | None:
        """Return the MAC of a Voice PE with an enabled satellite, else None."""
        if async_get_satellite(self.hass, device) is None:
            return None
        return next(
            (
                dr.format_mac(value)
                for kind, value in device.connections
                if kind == dr.CONNECTION_NETWORK_MAC
            ),
            None,
        )


class VoicePortOptionsFlow(OptionsFlowWithReload):
    """Select the media player of one Voice PE and how to treat its music
    and responses."""

    @override
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick any media player except those of the Voice PE."""
        errors: dict[str, str] = {}
        if user_input is not None:
            # A player can disappear while the form is open.
            for key, players in (
                (CONF_MEDIA_PLAYER, [user_input[CONF_MEDIA_PLAYER]]),
                (CONF_MORE_PLAYERS, user_input[CONF_MORE_PLAYERS]),
            ):
                if not all(async_target_exists(self.hass, p) for p in players):
                    errors[key] = "media_player_not_found"
                elif not all(async_target_supported(self.hass, p) for p in players):
                    errors[key] = "media_player_unsupported"
            if not errors:
                options = {**self.config_entry.options, **user_input}
                if options[CONF_MEDIA_PLAYER] != self.config_entry.options.get(
                    CONF_MEDIA_PLAYER
                ):
                    # Who picks a new player here wants to hear it at once.
                    options.pop(CONF_SELECTED_PLAYER, None)
                return self.async_create_entry(data=options)

        own_players = self._async_own_media_players()
        schema = probatio.Schema(
            {
                probatio.Required(CONF_MEDIA_PLAYER): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=Platform.MEDIA_PLAYER,
                        exclude_entities=own_players,
                    )
                ),
                probatio.Optional(
                    CONF_MORE_PLAYERS, default=list
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=Platform.MEDIA_PLAYER,
                        exclude_entities=own_players,
                        multiple=True,
                    )
                ),
                probatio.Required(
                    CONF_FALLBACK, default=True
                ): selector.BooleanSelector(),
                # On for new entries. Without the option, an entry that already has
                # a player does not lower music, so show it as off.
                probatio.Required(
                    CONF_DUCK_MUSIC,
                    default=CONF_MEDIA_PLAYER not in self.config_entry.options,
                ): selector.BooleanSelector(),
                probatio.Optional(
                    CONF_DUCK_PLAYERS, default=list
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=Platform.MEDIA_PLAYER,
                        exclude_entities=own_players,
                        multiple=True,
                    )
                ),
                probatio.Required(
                    CONF_DUCK_ANNOUNCE, default=False
                ): selector.BooleanSelector(),
                probatio.Required(
                    CONF_WARM_START, default=False
                ): selector.BooleanSelector(),
                probatio.Required(
                    CONF_PARDON, default=True
                ): selector.BooleanSelector(),
                probatio.Required(
                    CONF_NOT_UNDERSTOOD, default=Reply.SPEAK.value
                ): REPLY_SELECTOR,
                probatio.Required(
                    CONF_CONFIRMATION, default=Reply.SPEAK.value
                ): REPLY_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or self.config_entry.options
            ),
            errors=errors,
        )

    @callback
    def _async_own_media_players(self) -> list[str]:
        """Return the players of the Voice PE, they use its internal speaker."""
        assert self.config_entry.unique_id is not None
        found = async_find_satellite(self.hass, self.config_entry.unique_id)
        if found is None:
            return []
        return [
            entity.entity_id for entity in async_get_own_players(self.hass, found[0].id)
        ]
