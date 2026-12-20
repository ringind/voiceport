// Tells the voice assistant when the external output plays and ends. Otherwise it learns this from the internal player.
// LED, button, wake word, follow-up question and the completion report to HA therefore work as in the original.
// Accesses protected fields of ESPHome 2026.12.1, check with every ESPHome update (audio.md, "Dialog").
#pragma once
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
#undef VP_FIELD
template struct Grant<CurrentState, &VA::state_>;
template struct Grant<DesiredState, &VA::desired_state_>;
template struct Grant<ContinueConversation, &VA::continue_conversation_>;
template struct Grant<RunActive, &VA::run_active_>;
template struct Grant<ResponseState, &VA::media_player_response_state_>;
template struct Grant<SetState, &VA::set_state_after_mic_stop_>;

class Dialog {
  static State state(VA *va) { return va->*access(CurrentState{}); }

  // Fast responses arrive while the microphone is still closing. The next state is then in desired_state_.
  static bool is_or_becomes(VA *va, State wanted) {
    bool is_closing = state(va) == State::STOP_MICROPHONE || state(va) == State::STOPPING_MICROPHONE;
    return state(va) == wanted || (is_closing && va->*access(DesiredState{}) == wanted);
  }

 public:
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

}  // namespace voiceport
