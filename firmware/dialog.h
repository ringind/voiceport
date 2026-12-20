// Hält den Sprachassistenten während der externen Ausgabe im Zustand STREAMING_RESPONSE, wie im Original
// beim internen Player. LED, Ducking, Taste, Wake Word und Rückfrage der Basis laufen dadurch unverändert.
// Greift auf geschützte Felder von ESPHome 2026.12.1 zu, bei jedem ESPHome-Update prüfen (audio.md, „Dialog“).
#pragma once
#include "esphome/components/voice_assistant/voice_assistant.h"

namespace voiceport {

using VA = esphome::voice_assistant::VoiceAssistant;
using State = esphome::voice_assistant::State;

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
VP_FIELD(ResponseUrl, std::string VA::*)
VP_FIELD(DestAddr, struct sockaddr_storage VA::*)
VP_FIELD(SetState, void (VA::*)(State))
#undef VP_FIELD
template struct Grant<CurrentState, &VA::state_>;
template struct Grant<DesiredState, &VA::desired_state_>;
template struct Grant<ContinueConversation, &VA::continue_conversation_>;
template struct Grant<ResponseUrl, &VA::tts_response_url_>;
template struct Grant<DestAddr, &VA::dest_addr_>;
template struct Grant<SetState, &VA::set_state_after_mic_stop_>;

class Dialog {
  static State state(VA *va) { return va->*access(CurrentState{}); }
  static State desired(VA *va) { return va->*access(DesiredState{}); }

  // Schnelle Antworten kommen, während das Mikrofon noch schließt. Dann steht der nächste Zustand in desired_state_.
  static bool is_closing(VA *va) { return state(va) == State::STOP_MICROPHONE || state(va) == State::STOPPING_MICROPHONE; }
  static bool is_or_becomes(VA *va, State wanted) {
    return state(va) == wanted || (is_closing(va) && desired(va) == wanted);
  }

  static void set_state(VA *va, State state) { (va->*access(SetState{}))(state); }

 public:
  static bool is_held(VA *va) { return is_or_becomes(va, State::STREAMING_RESPONSE); }

  // Aufruf in on_tts_end. Liefert, ob der Agent eine Rückfrage erwartet. Läuft schon ein neuer Dialog, geschieht nichts.
  static bool hold(VA *va) {
    if (!is_or_becomes(va, State::IDLE))
      return false;
    bool follow_up = va->*access(ContinueConversation{});
    // voice_assistant.stop löscht dieses Feld. Daran ist der Stopp zu erkennen.
    va->*access(ContinueConversation{}) = true;
    set_state(va, State::STREAMING_RESPONSE);
    return follow_up;
  }

  // Aufruf in on_intent_progress. HA schickt das Ereignis nur, wenn die Antwort schon entsteht, während der Agent noch
  // schreibt. Liefert die Adresse aus RUN_START, unter der sie dann schon abrufbar ist.
  static std::string early_url(VA *va) {
    if (!is_or_becomes(va, State::AWAITING_RESPONSE))
      return "";
    return va->*access(ResponseUrl{});
  }

  // Während der Agent schreibt, überschreibt INTENT_END die Spur eines Stopps in continue_conversation_. Jedes
  // Stoppsignal an HA löscht aber dest_addr_, und nach der Aufnahme braucht ESPHome dieses Feld nicht mehr.
  static void mark_early(VA *va) { (va->*access(DestAddr{})).ss_family = AF_INET; }
  static bool is_early_stopped(VA *va) { return (va->*access(DestAddr{})).ss_family == 0; }

  static bool is_stopped(VA *va) { return is_held(va) && !(va->*access(ContinueConversation{})); }

  // Beendet die Antwort. ESPHome hört danach wieder zu (Rückfrage) oder geht in den Ruhezustand.
  static void release(VA *va, bool follow_up) {
    va->*access(ContinueConversation{}) = follow_up;
    if (auto *client = va->get_api_connection(); client != nullptr) {
      // Damit wechselt der Satellit in HA von „antwortet“ auf „bereit“.
      esphome::api::VoiceAssistantAnnounceFinished msg;
      msg.success = true;
      client->send_message(msg);
    }
    set_state(va, State::RESPONSE_FINISHED);
  }
};

}  // namespace voiceport
