#pragma once
#include "esphome/components/media_player/media_player.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"

namespace esphome::voiceport_relay {

// Spielt selbst nichts. voice_assistant ruft control() für jede Antwort und jede Ansage auf.
class Relay : public media_player::MediaPlayer, public Component {
 public:
  media_player::MediaPlayerTraits get_traits() override { return {}; }
  Trigger<std::string> *get_chime_trigger() { return &this->chime_trigger_; }
  Trigger<std::string> *get_speech_trigger() { return &this->speech_trigger_; }
  Trigger<> *get_cancel_trigger() { return &this->cancel_trigger_; }

 protected:
  void control(const media_player::MediaPlayerCall &call) override {
    const auto &url = call.get_media_url();
    if (!url.has_value()) {
      if (call.get_command() == media_player::MEDIA_PLAYER_COMMAND_STOP)
        this->cancel_trigger_.trigger();
      return;
    }
    // ESPHome reiht Ansagen ein (ENQUEUE) und spielt ihren Hinweiston davor ohne Befehl. Auch Antworten kommen ohne
    // Befehl, aber immer von der Sprachausgabe. HA leitet den Hinweiston dagegen über den Umwandler von ESPHome.
    if (!call.get_command().has_value() && url->find("/api/tts_proxy/") == std::string::npos) {
      this->chime_trigger_.trigger(*url);
    } else {
      this->speech_trigger_.trigger(*url);
    }
  }

  Trigger<std::string> chime_trigger_;
  Trigger<std::string> speech_trigger_;
  Trigger<> cancel_trigger_;
};

}  // namespace esphome::voiceport_relay
