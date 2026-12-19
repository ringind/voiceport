"""Constants for VoicePort."""

DOMAIN = "voiceport"
ESPHOME_DOMAIN = "esphome"

# Key in entry.options: entity ID of the media player for Assist responses.
CONF_MEDIA_PLAYER = "media_player"

# Key in entry.options: speech volume in percent, 0 to 100. Missing until the user
# sets one. Check for None, because 0 is a valid volume.
CONF_SPEECH_VOLUME = "speech_volume"

# Key in entry.options: lower the music of the player while the Voice PE listens.
# Missing in entries from before this option, which counts as off.
CONF_DUCK_MUSIC = "duck_music"

# Set by ESPHome from the firmware's project name "Nabu Casa.Home Assistant Voice PE".
# Custom firmware has to keep that project name.
VOICE_PE_MANUFACTURER = "Nabu Casa"
VOICE_PE_MODEL = "Home Assistant Voice PE"

# Events of the Voice PE, see docs/protocol.md.
EVENT_TTS = "esphome.voiceport_tts"
EVENT_STOP = "esphome.voiceport_stop"
