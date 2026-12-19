// Hält den Sprachassistenten während der externen Ausgabe im Zustand STREAMING_RESPONSE, wie im Original
// beim internen Player. LED, Ducking, Taste, Wake Word und Rückfrage der Basis laufen dadurch unverändert.
// Greift auf geschützte Felder von ESPHome 2026.6.0 zu, bei jedem ESPHome-Update prüfen (audio.md, „Dialog“).
#pragma once
#include "esphome/components/voice_assistant/voice_assistant.h"

namespace voiceport {

class Dialog : public esphome::voice_assistant::VoiceAssistant {
  using VA = esphome::voice_assistant::VoiceAssistant;
  using State = esphome::voice_assistant::State;

  static void set_state(VA *va, State state) {
    (va->*static_cast<void (VA::*)(State, State)>(&Dialog::set_state_))(state, state);
  }

 public:
  static bool is_held(VA *va) { return va->*(&Dialog::state_) == State::STREAMING_RESPONSE; }

  // Aufruf in on_tts_end. Liefert, ob der Agent eine Rückfrage erwartet. Läuft schon ein neuer Dialog, geschieht nichts.
  static bool hold(VA *va) {
    if (va->is_running())
      return false;
    bool follow_up = va->*(&Dialog::continue_conversation_);
    // voice_assistant.stop löscht dieses Feld. Daran ist der Stopp zu erkennen.
    va->*(&Dialog::continue_conversation_) = true;
    set_state(va, State::STREAMING_RESPONSE);
    return follow_up;
  }

  // Aufruf in on_intent_progress. HA schickt das Ereignis nur, wenn die Antwort schon entsteht, während der Agent noch
  // schreibt. Liefert die Adresse aus RUN_START, unter der sie dann schon abrufbar ist.
  static std::string early_url(VA *va) {
    if (va->*(&Dialog::state_) != State::AWAITING_RESPONSE)
      return "";
    return va->*(&Dialog::tts_response_url_);
  }

  // Während der Agent schreibt, überschreibt INTENT_END die Spur eines Stopps in continue_conversation_. Jedes
  // Stoppsignal an HA löscht aber dest_addr_, und nach der Aufnahme braucht ESPHome dieses Feld nicht mehr.
  static void mark_early(VA *va) { (va->*(&Dialog::dest_addr_)).ss_family = AF_INET; }
  static bool is_early_stopped(VA *va) { return (va->*(&Dialog::dest_addr_)).ss_family == 0; }

  static bool is_stopped(VA *va) { return is_held(va) && !(va->*(&Dialog::continue_conversation_)); }

  // Beendet die Antwort. ESPHome hört danach wieder zu (Rückfrage) oder geht in den Ruhezustand.
  static void release(VA *va, bool follow_up) {
    va->*(&Dialog::continue_conversation_) = follow_up;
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
