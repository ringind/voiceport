"""Stummer Player für den Rechner. Erst mit einem Player merkt sich ESPHome die Adresse aus RUN_START."""

import esphome.codegen as cg
from esphome.components import media_player

ProbePlayer = cg.esphome_ns.namespace("probe_player").class_(
    "ProbePlayer", media_player.MediaPlayer, cg.Component
)

CONFIG_SCHEMA = media_player.media_player_schema(ProbePlayer)


async def to_code(config):
    var = await media_player.new_media_player(config)
    await cg.register_component(var, config)
