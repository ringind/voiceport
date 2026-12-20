#pragma once
#include "esphome/components/microphone/microphone.h"
#include "esphome/core/component.h"

namespace esphome::probe_mic {
class ProbeMic : public microphone::Microphone, public Component {
 public:
  void setup() override { this->audio_stream_info_ = audio::AudioStreamInfo(16, 1, 16000); }
  void start() override {
    this->cancel_timeout("stop");
    this->state_ = microphone::STATE_RUNNING;
  }
  // As on the device, does not close immediately, so that fast responses fall into this time.
  void stop() override {
    this->state_ = microphone::STATE_STOPPING;
    this->set_timeout("stop", 150, [this]() { this->state_ = microphone::STATE_STOPPED; });
  }
};
}  // namespace esphome::probe_mic
