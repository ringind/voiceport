// Replacement for the computer. The probe transfers no audio, so all buffers are empty.
#pragma once
#include <cstddef>
#include <cstdint>
#include <memory>

namespace esphome::ring_buffer {
class RingBuffer {
 public:
  static std::unique_ptr<RingBuffer> create(size_t) { return std::make_unique<RingBuffer>(); }
  size_t write(const void *, size_t len) { return len; }
};
}  // namespace esphome::ring_buffer

namespace esphome::audio {
class RingBufferAudioSource {
 public:
  static std::unique_ptr<RingBufferAudioSource> create(std::shared_ptr<ring_buffer::RingBuffer>, size_t, uint8_t) {
    return std::make_unique<RingBufferAudioSource>();
  }
  const uint8_t *data() const { return nullptr; }
  size_t available() const { return 0; }
  size_t fill(uint32_t, bool = false) { return 0; }
  void consume(size_t) {}
  void clear_buffered_data() {}
  bool has_buffered_data() const { return false; }
};
}  // namespace esphome::audio
