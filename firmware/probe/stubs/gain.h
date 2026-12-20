// Ersatz für den Rechner: esp-audio-libs gibt es nur für den ESP32.
#pragma once
#include <cstdint>

namespace esp_audio_libs::gain {
struct LinearGain {
  int32_t mantissa_q31;
  int32_t exponent;
};
}  // namespace esp_audio_libs::gain
