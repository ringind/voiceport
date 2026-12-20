"""Silent microphone for the computer."""

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import audio, microphone
from esphome.const import CONF_ID

ProbeMic = cg.esphome_ns.namespace("probe_mic").class_(
    "ProbeMic", microphone.Microphone, cg.Component
)


def _limits(config):
    audio.set_stream_limits(16, 16, 1, 1, 16000, 16000)(config)
    return config


CONFIG_SCHEMA = cv.All(
    microphone.MICROPHONE_SCHEMA.extend({cv.GenerateID(): cv.declare_id(ProbeMic)}),
    _limits,
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await microphone.register_microphone(var, config)
