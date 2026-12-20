"""Silent player: accepts responses and announcements from voice_assistant and passes on their addresses.

Only with a player does ESPHome tell HA that the device supports announcements and conversations. Explanation: audio.md, "Announcements".
"""

import esphome.codegen as cg
from esphome import automation
from esphome.components import media_player
import esphome.config_validation as cv

CONF_ON_CHIME = "on_chime"
CONF_ON_SPEECH = "on_speech"
CONF_ON_CANCEL = "on_cancel"

Relay = cg.esphome_ns.namespace("voiceport_relay").class_(
    "Relay", media_player.MediaPlayer, cg.Component
)

CONFIG_SCHEMA = media_player.media_player_schema(Relay).extend(
    {
        cv.Optional(CONF_ON_CHIME): automation.validate_automation(single=True),
        cv.Optional(CONF_ON_SPEECH): automation.validate_automation(single=True),
        cv.Optional(CONF_ON_CANCEL): automation.validate_automation(single=True),
    }
)


async def to_code(config):
    var = await media_player.new_media_player(config)
    await cg.register_component(var, config)
    for key, trigger, args in (
        (CONF_ON_CHIME, var.get_chime_trigger(), [(cg.std_string, "url")]),
        (CONF_ON_SPEECH, var.get_speech_trigger(), [(cg.std_string, "url")]),
        (CONF_ON_CANCEL, var.get_cancel_trigger(), []),
    ):
        if key in config:
            await automation.build_automation(trigger, args, config[key])
