// Ersatz für den Rechner. Die Probe überträgt keinen Ton, daher wird nichts umgerechnet.
#pragma once
#include <cstddef>
#include "gain.h"

namespace esp_audio_libs::pcm_convert {
template<typename... Args> void copy_frames_with_gain(Args &&...) {}
}  // namespace esp_audio_libs::pcm_convert
