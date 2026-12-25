// Tells the voice assistant when the external output plays and ends. Otherwise it learns this from the internal player.
// LED, button, wake word, follow-up question and the completion report to HA therefore work as in the original.
// Accesses protected fields of ESPHome 2026.12.2, check with every ESPHome update (audio.md, "Dialog").
#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <string>
#include <vector>
#include "esphome/components/voice_assistant/voice_assistant.h"

namespace voiceport {

using VA = esphome::voice_assistant::VoiceAssistant;
using State = esphome::voice_assistant::State;
using Response = esphome::voice_assistant::MediaPlayerResponseState;

// ESPHome no longer allows a derived class (final). C++ does not check access in explicit instantiations,
// which is how access() reaches protected fields. If one is missing, the build fails.
template<typename Field, typename Field::Type Member> struct Grant {
  friend typename Field::Type access(Field) { return Member; }
};
#define VP_FIELD(Name, ...) \
  struct Name { \
    using Type = __VA_ARGS__; \
    friend Type access(Name); \
  };
VP_FIELD(CurrentState, State VA::*)
VP_FIELD(DesiredState, State VA::*)
VP_FIELD(ContinueConversation, bool VA::*)
VP_FIELD(RunActive, bool VA::*)
VP_FIELD(ResponseState, Response VA::*)
VP_FIELD(SetState, void (VA::*)(State))
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
VP_FIELD(Detection, esphome::voice_assistant::WakeWordDetection VA::*)
#endif
#undef VP_FIELD
template struct Grant<CurrentState, &VA::state_>;
template struct Grant<DesiredState, &VA::desired_state_>;
template struct Grant<ContinueConversation, &VA::continue_conversation_>;
template struct Grant<RunActive, &VA::run_active_>;
template struct Grant<ResponseState, &VA::media_player_response_state_>;
template struct Grant<SetState, &VA::set_state_after_mic_stop_>;
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
template struct Grant<Detection, &VA::detection_>;
#endif

class Dialog {
  static State state(VA *va) { return va->*access(CurrentState{}); }

  // Fast responses arrive while the microphone is still closing. The next state is then in desired_state_.
  static bool is_or_becomes(VA *va, State wanted) {
    bool is_closing = state(va) == State::STOP_MICROPHONE || state(va) == State::STOPPING_MICROPHONE;
    return state(va) == wanted || (is_closing && va->*access(DesiredState{}) == wanted);
  }

 public:
  // The last run is over here and in HA. A late RUN_END would end the next one.
  static bool is_over(VA *va) { return !va->is_running() && !(va->*access(RunActive{})); }

  // The device is in the "responding" state and waits for the end of the output.
  static bool is_held(VA *va) { return is_or_becomes(va, State::STREAMING_RESPONSE); }

  // HA may still send on_tts_end for this run.
  static bool is_open(VA *va) { return va->is_running() && va->*access(RunActive{}); }

  // The external player is playing. ESPHome then no longer aborts because of a missing start.
  static void playing(VA *va) {
    if (is_held(va) && va->*access(ResponseState{}) == Response::URL_SENT)
      va->*access(ResponseState{}) = Response::PLAYING;
  }

  // Ends the response. ESPHome reports the end to HA and then listens again (follow-up question) or goes idle.
  static void finish(VA *va, bool allow_follow_up) {
    if (!allow_follow_up)
      va->*access(ContinueConversation{}) = false;
    va->*access(ResponseState{}) = Response::FINISHED;
  }

  // After an error from HA the device is already idle, but its time limit for the response is still running and would
  // disturb the next dialog. The detour through "responding" makes ESPHome clear it.
  static void abandon(VA *va) {
    if (!is_held(va)) {
      if (!is_or_becomes(va, State::IDLE))
        return;
      (va->*access(SetState{}))(State::STREAMING_RESPONSE);
    }
    finish(va, false);
  }
};

// The wake word during a response ends it and starts the next question (audio.md, "Interrupting").
class Interruption {
  static constexpr uint32_t WINDOW = 1600;      // 100 ms
  static constexpr uint32_t HISTORY = 40;       // 4 s
  static constexpr uint32_t ECHO_MS = 500;      // The player is still audible for this long after its report
  static constexpr uint32_t MAX_AGE_MS = 900;   // ESPHome accepts a detection for 1 s

  static inline std::string word_;
  static inline uint32_t heard_at_{0};
  static inline uint32_t silent_at_{0};
  static inline uint32_t heard_window_{0};
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
  static inline esphome::voice_assistant::WakeWordDetection detection_;
#endif

  // Level of the last windows in dB. Written by the task of the microphone.
  static inline float levels_[HISTORY];
  static inline std::atomic<uint32_t> windows_{0};

  // Loudest window from first up to and including last
  static float loudest(uint32_t first, uint32_t last) {
    float level = -200;
    for (uint32_t i = first; i <= last && i < windows_; i++)
      level = std::max(level, levels_[i % HISTORY]);
    return level;
  }

  // Somebody goes on speaking after the wake word: about as loud as the wake word, and louder than the response was.
  static bool is_speaking() { return heard_window_ >= 30 && spoken() >= limit(); }

  static float limit() {
    float wake_word = loudest(heard_window_ - 7, heard_window_);
    float response = loudest(heard_window_ - 25, heard_window_ - 11);
    return std::min(std::max(wake_word - 12, response + 3), wake_word - 3);
  }

  // The first window after the wake word can still contain its end.
  static float spoken() { return loudest(heard_window_ + 2, heard_window_ + HISTORY - 30); }

  static bool is_recent() { return esphome::millis() - heard_at_ < MAX_AGE_MS; }

 public:
  // Called in the task of the microphone with 32 bit stereo. The second channel has no automatic gain.
  static void listen(const std::vector<uint8_t> &data) {
    static float sum = 0;
    static uint32_t count = 0;
    const auto *samples = reinterpret_cast<const int32_t *>(data.data());
    for (size_t i = 1; i < data.size() / sizeof(int32_t); i += 2) {
      float sample = samples[i] / 2147483648.0f;
      sum += sample * sample;
      if (++count == WINDOW) {
        uint32_t window = windows_;
        levels_[window % HISTORY] = 10 * std::log10(sum / WINDOW + 1e-20f);
        windows_ = window + 1;
        sum = 0;
        count = 0;
      }
    }
  }

  // Called for every wake word, right before the base ends the response. ESPHome forgets the detection when stopping.
  static void heard(VA *va, const std::string &word) {
    word_ = word;
    heard_at_ = esphome::millis();
    silent_at_ = 0;
    heard_window_ = windows_;
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
    detection_ = va->*access(Detection{});
#endif
  }

  // Whether the response is ending because of a wake word and not because of the button or the stop word
  static bool is_cause() { return !word_.empty() && esphome::millis() - heard_at_ < 100; }

  static const std::string &word() { return word_; }

  // Whether the device can listen now: the question has already begun, or the response is no longer audible.
  static bool is_ready(VA *va, bool is_stopped) {
    if (!va->is_wake_word_audio_active())
      return is_stopped;
    if (is_speaking())
      return true;
    if (!is_stopped)
      return false;
    if (silent_at_ == 0)
      silent_at_ = esphome::millis();
    return esphome::millis() - silent_at_ >= ECHO_MS;
  }

  // Right before voice_assistant.start. If the question has already begun, it starts with the wake word.
  static void prepare(VA *va) {
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
    bool has_begun = is_speaking() && is_recent();
    if (has_begun)
      va->*access(Detection{}) = detection_;
    ESP_LOGI("voiceport", "interrupted: %s, %.0f dB, limit %.0f dB", has_begun ? "goes on speaking" : "pause", spoken(),
             limit());
#endif
  }
};

}  // namespace voiceport
