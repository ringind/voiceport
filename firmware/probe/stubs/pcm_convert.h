// Replacement for the computer. The probe transfers no audio, so nothing is converted.
#pragma once
#include <cstddef>
#include "gain.h"

namespace esp_audio_libs::pcm_convert {
template<typename... Args> void copy_frames_with_gain(Args &&...) {}
}  // namespace esp_audio_libs::pcm_convert
