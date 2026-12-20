"""Watch the media player that VoicePort plays Assist responses on."""

from typing import TYPE_CHECKING

from homeassistant.core import (
    CoreState,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.event import (
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started

from .announce import async_get_cancel_button
from .const import (
    CONF_DUCK_PLAYERS,
    CONF_MEDIA_PLAYER,
    CONF_MORE_PLAYERS,
    CONF_SELECTED_PLAYER,
    DOMAIN,
)
from .player_state import async_capture_player
from .strategy import UNDECIDED, UNSUPPORTED, SkipReason, check_player

if TYPE_CHECKING:
    from . import VoicePortConfigEntry

# Options with the entity ID of a player, and with a list of them.
PLAYER_KEYS = (CONF_MEDIA_PLAYER, CONF_SELECTED_PLAYER)
PLAYER_LIST_KEYS = (CONF_MORE_PLAYERS, CONF_DUCK_PLAYERS)


@callback
def async_target_exists(hass: HomeAssistant, entity_id: str) -> bool:
    """Return whether the media player exists and is enabled.

    An unavailable player still exists. Players without a unique ID are not in
    the registry and only have a state.
    """
    if (entry := er.async_get(hass).entities.get(entity_id)) is not None:
        return not entry.disabled
    return hass.states.get(entity_id) is not None


@callback
def async_target_supported(hass: HomeAssistant, entity_id: str) -> bool:
    """Return False if the player can never play a response.

    In doubt it counts as supported, for example while it is off or unavailable.
    """
    return check_player(async_capture_player(hass, entity_id), None) not in UNSUPPORTED


@callback
def async_check_support(
    hass: HomeAssistant,
    entry: VoicePortConfigEntry,
    entity_id: str,
    speech_volume: int | None,
) -> None:
    """Report a player that does not support responses as a repair issue.

    Called for each response, because players can change what they support.
    """
    issue_id = f"media_player_unsupported_{entry.entry_id}"
    result = check_player(async_capture_player(hass, entity_id), speech_volume)
    placeholders = {"title": entry.title, "entity_id": entity_id}
    if result in UNSUPPORTED:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="media_player_unsupported",
            translation_placeholders=placeholders,
        )
    elif result is SkipReason.NO_VOLUME_SET:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="media_player_no_volume",
            translation_placeholders=placeholders,
        )
    elif result not in UNDECIDED:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


def _cancel_issue_id(entry_id: str) -> str:
    return f"sonos_cancel_disabled_{entry_id}"


@callback
def async_delete_cancel_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Remove the repair issue, for example because the entry is removed."""
    ir.async_delete_issue(hass, DOMAIN, _cancel_issue_id(entry_id))


@callback
def async_watch_cancel_button(
    hass: HomeAssistant, entry: VoicePortConfigEntry, players: list[str]
) -> None:
    """Offer to enable the button that a stop on Sonos needs.

    With several players one button after the other. The issue is not deleted on
    unload. Otherwise one that the user ignored would return with every reload.
    """

    @callback
    def _async_check(
        _event: Event[er.EventEntityRegistryUpdatedData] | None = None,
    ) -> None:
        for player in players:
            button = async_get_cancel_button(hass, player)
            # A button that the user disabled stays as it is.
            if (
                button is not None
                and button.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            ):
                break
        else:
            async_delete_cancel_issue(hass, entry.entry_id)
            return
        ir.async_create_issue(
            hass,
            DOMAIN,
            _cancel_issue_id(entry.entry_id),
            data={"entity_id": button.entity_id},
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="sonos_cancel_disabled",
            translation_placeholders={"title": entry.title},
        )

    _async_check()
    for player in players:
        if (button := async_get_cancel_button(hass, player)) is not None:
            entry.async_on_unload(
                async_track_entity_registry_updated_event(
                    hass, button.entity_id, _async_check
                )
            )


@callback
def async_follow_rename(
    hass: HomeAssistant, entry: VoicePortConfigEntry, entity_id: str
) -> None:
    """Replace the player everywhere in the options when its entity ID changes."""

    @callback
    def _async_updated(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        if event.data["action"] != "update" or "entity_id" not in event.data["changes"]:
            return
        new_id = event.data["entity_id"]
        options = dict(entry.options)
        for key in PLAYER_KEYS:
            if options.get(key) == entity_id:
                options[key] = new_id
        for key in PLAYER_LIST_KEYS:
            if key in options:
                options[key] = [
                    new_id if player == entity_id else player
                    for player in options[key]
                ]
        hass.config_entries.async_update_entry(entry, options=options)
        hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(
        async_track_entity_registry_updated_event(hass, entity_id, _async_updated)
    )


@callback
def async_watch_target(
    hass: HomeAssistant, entry: VoicePortConfigEntry, entity_id: str
) -> None:
    """Report a missing media player as a repair issue and follow renames."""
    issue_id = f"media_player_missing_{entry.entry_id}"
    if entity_id != entry.options.get(CONF_MEDIA_PLAYER):
        issue_id += f"_{entity_id}"

    @callback
    def _async_check(_hass: HomeAssistant | None = None) -> None:
        if async_target_exists(hass, entity_id):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
            return
        # Players without a unique ID can appear late during startup.
        if hass.state is not CoreState.running:
            return
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="media_player_missing",
            translation_placeholders={"title": entry.title, "entity_id": entity_id},
        )

    @callback
    def _async_registry_updated(
        event: Event[er.EventEntityRegistryUpdatedData],
    ) -> None:
        # A rename reloads the entry instead.
        if event.data["action"] != "update" or "entity_id" not in event.data["changes"]:
            _async_check()

    @callback
    def _async_state_changed(event: Event[EventStateChangedData]) -> None:
        if event.data["old_state"] is None or event.data["new_state"] is None:
            _async_check()

    async_follow_rename(hass, entry, entity_id)
    entry.async_on_unload(
        async_track_entity_registry_updated_event(
            hass, entity_id, _async_registry_updated
        )
    )
    entry.async_on_unload(
        async_track_state_change_event(hass, entity_id, _async_state_changed)
    )
    entry.async_on_unload(async_at_started(hass, _async_check))
    entry.async_on_unload(lambda: ir.async_delete_issue(hass, DOMAIN, issue_id))
    entry.async_on_unload(
        lambda: ir.async_delete_issue(
            hass, DOMAIN, f"media_player_unsupported_{entry.entry_id}"
        )
    )
