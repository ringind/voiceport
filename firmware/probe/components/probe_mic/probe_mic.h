#pragma once
#include "esphome/components/microphone/microphone.h"
#include "esphome/core/component.h"

namespace esphome::probe_mic {
class ProbeMic : public microphone::Microphone, public Component {
 public:
  void setup() override { this->audio_stream_info_ = audio::AudioStreamInfo(16, 1, 16000); }
  void start() override { this->state_ = microphone::STATE_RUNNING; }
  void stop() override { this->state_ = microphone::STATE_STOPPED; }
};
}  // namespace esphome::probe_mic
