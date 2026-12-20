// Replacement for the computer: esp-audio-libs only exists for the ESP32.
#pragma once
#include <cstdint>

namespace esp_audio_libs::gain {
struct LinearGain {
  int32_t mantissa_q31;
  int32_t exponent;
};
}  // namespace esp_audio_libs::gain
