#pragma once
#include "esphome/components/media_player/media_player.h"
#include "esphome/core/component.h"

namespace esphome::probe_player {
class ProbePlayer : public media_player::MediaPlayer, public Component {
 public:
  media_player::MediaPlayerTraits get_traits() override { return {}; }

 protected:
  void control(const media_player::MediaPlayerCall &call) override {}
};
}  // namespace esphome::probe_player
