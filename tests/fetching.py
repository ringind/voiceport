"""Lets a simulated player load the address it gets, as every real one does."""

from homeassistant.core import HomeAssistant

from custom_components.voiceport.relay import DATA_RELAYS


def fetch(hass: HomeAssistant, url: str) -> str:
    """Ask for the sound and return the address it originally comes from."""
    relay = hass.data.get(DATA_RELAYS, {}).get(url.rpartition("/")[2])
    if relay is None:
        return url
    assert relay.url == url
    relay.async_note_fetch()
    assert relay.source is not None
    return relay.source
