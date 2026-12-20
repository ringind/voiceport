// Meldet dem Sprachassistenten, wann die externe Ausgabe spielt und endet. Sonst erfährt er das vom internen Player.
// LED, Taste, Wake Word, Rückfrage und die Fertigmeldung an HA laufen dadurch wie im Original.
// Greift auf geschützte Felder von ESPHome 2026.12.1 zu, bei jedem ESPHome-Update prüfen (audio.md, „Dialog“).
#pragma once
#include "esphome/components/voice_assistant/voice_assistant.h"

namespace voiceport {

using VA = esphome::voice_assistant::VoiceAssistant;
using State = esphome::voice_assistant::State;
using Response = esphome::voice_assistant::MediaPlayerResponseState;

// ESPHome erlaubt keine abgeleitete Klasse mehr (final). Bei expliziter Instanziierung prüft C++ den Zugriff nicht,
// so kommt access() an geschützte Felder. Fehlt eines, scheitert der Build.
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

  // Schnelle Antworten kommen, während das Mikrofon noch schließt. Dann steht der nächste Zustand in desired_state_.
  static bool is_or_becomes(VA *va, State wanted) {
    bool is_closing = state(va) == State::STOP_MICROPHONE || state(va) == State::STOPPING_MICROPHONE;
    return state(va) == wanted || (is_closing && va->*access(DesiredState{}) == wanted);
  }

 public:
  // Das Gerät steht auf „antwortet“ und wartet auf das Ende der Ausgabe.
  static bool is_held(VA *va) { return is_or_becomes(va, State::STREAMING_RESPONSE); }

  // HA kann für diesen Lauf noch on_tts_end schicken.
  static bool is_open(VA *va) { return va->is_running() && va->*access(RunActive{}); }

  // Der externe Player spielt. ESPHome bricht dann nicht mehr wegen eines ausbleibenden Starts ab.
  static void playing(VA *va) {
    if (is_held(va) && va->*access(ResponseState{}) == Response::URL_SENT)
      va->*access(ResponseState{}) = Response::PLAYING;
  }

  // Beendet die Antwort. ESPHome meldet HA das Ende und hört danach wieder zu (Rückfrage) oder geht in Ruhe.
  static void finish(VA *va, bool allow_follow_up) {
    if (!allow_follow_up)
      va->*access(ContinueConversation{}) = false;
    va->*access(ResponseState{}) = Response::FINISHED;
  }

  // Nach einem Fehler von HA ist das Gerät schon in Ruhe, seine Zeitgrenze für die Antwort läuft aber noch und würde
  // den nächsten Dialog stören. Der Umweg über „antwortet“ lässt ESPHome sie löschen.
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
