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
VP_FIELD(StartWithDetection, bool VA::*)
VP_FIELD(BufferDuration, uint32_t VA::*)
VP_FIELD(ClearVerdict, void (VA::*)())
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
template struct Grant<StartWithDetection, &VA::start_with_detection_>;
template struct Grant<BufferDuration, &VA::wake_word_audio_buffer_duration_>;
template struct Grant<ClearVerdict, &VA::clear_wake_word_verdict_>;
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

  // The agent has asked a question, ESPHome listens by itself after the response.
  static bool is_question(VA *va) { return va->*access(ContinueConversation{}); }

  // The run has not reached HA yet.
  static bool is_starting(VA *va) {
    return state(va) == State::START_MICROPHONE || state(va) == State::STARTING_MICROPHONE ||
           state(va) == State::START_PIPELINE;
  }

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
  friend class Continuation;

  static constexpr uint32_t WINDOW = 1600;      // 100 ms
  static constexpr uint32_t HISTORY = 40;       // 4 s
  static constexpr uint32_t ECHO_MS = 500;      // The player is still audible for this long after its report
  static constexpr uint32_t MAX_AGE_MS = 900;   // ESPHome accepts a detection for 1 s

  static inline std::string word_;
  static inline uint32_t heard_at_{0};
  static inline uint32_t silent_at_{0};
  static inline uint32_t heard_window_{0};
  static inline float word_level_{-200};  // Of the wake word, and of the room before it
  static inline float room_level_{-200};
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
    word_level_ = loudest(heard_window_ - 7, heard_window_);
    room_level_ = heard_window_ < 30 ? -200 : loudest(heard_window_ - 25, heard_window_ - 11);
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

// After a response the next question needs no wake word (audio.md, "Keep listening"). The device itself waits for
// somebody to speak. Only then does a run start in HA, with the audio from shortly before.
class Continuation {
  using Level = Interruption;
  static constexpr uint32_t TAIL = 5;     // Windows in which the end of the response may still be audible
  static constexpr uint32_t EARLY = 15;   // The report of the end comes late. Up to this many windows before it count.
  static constexpr uint32_t BEFORE = 3;   // Windows sent from before the first loud one, the buffer holds 2.5 s
  static constexpr uint32_t DECIDE = 12;  // Windows from the first loud one to the decision. A wake word is detected by then.
  static constexpr uint32_t LOUD = 3;     // This many of them have to be loud
  static constexpr uint32_t MAX_ROUNDS = 5;

  static inline uint32_t first_{0};     // First window after the report
  static inline uint32_t checked_{0};   // Everything up to here was not a question
  static inline uint32_t onset_{0};     // First loud window, 0 if none
  static inline uint32_t begin_{0};     // First window to send
  static inline uint32_t skip_from_{0}, skip_to_{0};  // Own sound
  static inline uint32_t rounds_{0};
  static inline uint32_t counted_for_{0};
  static inline uint32_t duration_{0};
  static inline uint32_t wait_until_{0};
  static inline float response_{-200};
  static inline float quiet_{0};
  static inline uint32_t quiet_until_{0};

  // Quietest of the first windows, so the room without the response. Kept, because the history is shorter than the wait.
  static float quiet() {
    for (; quiet_until_ < std::min<uint32_t>(first_ + 7, Level::windows_); quiet_until_++)
      quiet_ = std::min(quiet_, Level::levels_[quiet_until_ % Level::HISTORY]);
    return quiet_;
  }

  // Loudness from which on it can be the person who said the wake word
  static float limit(uint32_t window) {
    float level = quiet() + 10;  // Started with the button: nothing to compare with
    if (Level::word_level_ > -200) {
      level = std::max({Level::word_level_ - 12, Level::room_level_ + 3, quiet() + 8});
      level = std::min(level, Level::word_level_ - 3);
    }
    return window < first_ + TAIL ? std::max(level, response_ + 6) : level;
  }

  static bool is_loud(uint32_t window) {
    bool is_own_sound = window >= skip_from_ && window < skip_to_;
    return !is_own_sound && Level::levels_[window % Level::HISTORY] >= limit(window);
  }

 public:
  // A television must not keep the conversation going forever. The wake word starts a new count.
  static bool is_allowed() {
    if (counted_for_ != Level::heard_at_) {
      counted_for_ = Level::heard_at_;
      rounds_ = 0;
    }
    if (rounds_ < MAX_ROUNDS)
      return true;
    rounds_ = 0;
    ESP_LOGI("voiceport", "no longer listening: %u questions without a wake word", (unsigned) MAX_ROUNDS);
    return false;
  }

  // The device is still idle and may listen.
  static bool is_free(VA *va, bool is_blocked) { return !va->is_running() && !is_blocked; }

  static void begin() {
    first_ = std::max<uint32_t>(Level::windows_, Level::HISTORY);
    onset_ = skip_from_ = skip_to_ = 0;
    quiet_ = 0;
    quiet_until_ = first_ - TAIL;
    response_ = Level::loudest(first_ - Level::HISTORY + 1, first_ - EARLY - 1);
  }

  // The own sound plays from now on for this many windows.
  static void skip(uint32_t count) {
    skip_from_ = Level::windows_;
    skip_to_ = skip_from_ + count;
  }

  // The response is no longer audible, and nobody speaks.
  static bool is_quiet() {
    uint32_t end = Level::windows_;
    return end >= Level::HISTORY && Level::loudest(end - TAIL, end - 1) < limit(end) - 6;
  }

  // Somebody may be speaking.
  static bool has_onset() {
    uint32_t end = Level::windows_;
    if (onset_ != 0) {
      if (end < onset_ + DECIDE || is_question())
        return true;
      onset_ = 0;  // Only a short noise
      checked_ += DECIDE / 2;
    }
    for (uint32_t i = std::max(first_ - EARLY, end - DECIDE - EARLY + 1); i + 1 < end; i++) {
      // Before the report, only after a pause. Otherwise it is the response itself.
      bool may_begin = i >= first_ || Level::loudest(i - 3, i - 1) < limit(i) - 12;
      if (i > checked_ && may_begin && is_loud(i) && is_loud(i + 1)) {
        onset_ = checked_ = i;
        // Somebody may have begun during the own sound.
        begin_ = (i == skip_to_ && i > skip_from_ ? skip_from_ : i) - BEFORE;
        return true;
      }
    }
    return false;
  }

  // Somebody has been speaking for long enough, and it was not the wake word.
  static bool is_question() {
    if (onset_ == 0 || Level::windows_ < onset_ + DECIDE)
      return false;
    uint32_t count = 0;
    for (uint32_t i = onset_; i < onset_ + DECIDE; i++)
      count += is_loud(i);
    return count >= LOUD;
  }

  static void wait(uint32_t duration) { wait_until_ = esphome::millis() + duration; }

  // Somebody has asked something, or the time is over. A short noise in between does not end the wait.
  static bool is_decided() {
    if (has_onset())
      return is_question();
    return static_cast<int32_t>(esphome::millis() - wait_until_) >= 0;
  }

  static void silent() {
    rounds_ = 0;
    uint32_t end = Level::windows_;
    ESP_LOGI("voiceport", "nobody spoke: %.0f dB, limit %.0f dB", Level::loudest(std::max(first_ + TAIL, end - 35), end - 1),
             limit(end));
  }

  // Starts the run. With the audio buffer it begins shortly before the first loud window. Without the ID of a wake word,
  // HA does not look for one.
  static void start(VA *va) {
    rounds_++;
    va->set_wake_word(Level::word_);
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
    if (va->is_wake_word_audio_active() && onset_ != 0) {
      uint32_t age = std::min<uint32_t>(Level::windows_ - begin_, 24) * 100;
      va->request_start(false, true);
      auto &detection = va->*access(Detection{});
      detection = {};
      detection.detected_at = esphome::millis() - age;
      if (duration_ == 0)
        duration_ = va->*access(BufferDuration{});
      va->*access(BufferDuration{}) = 0;
      va->*access(StartWithDetection{}) = true;
      ESP_LOGI("voiceport", "goes on speaking: %.0f dB, limit %.0f dB, %u ms", Level::loudest(onset_, onset_ + DECIDE - 1),
               limit(onset_), (unsigned) age);
      return;
    }
#endif
    va->request_start(false, true);
  }

  // The request is out. HA will not send a verdict about a wake word, so do not wait for one.
  static void started(VA *va) {
#ifdef USE_VOICE_ASSISTANT_WAKE_WORD_AUDIO
    if (duration_ == 0)
      return;
    va->*access(BufferDuration{}) = duration_;
    duration_ = 0;
    (va->*access(ClearVerdict{}))();
#endif
  }
};

}  // namespace voiceport
