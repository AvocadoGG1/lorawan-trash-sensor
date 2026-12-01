#pragma once

#include <stdint.h>

constexpr uint16_t SENSOR_MIN_MM = 30;
constexpr uint16_t SENSOR_MAX_MM = 4500;
constexpr uint16_t LID_TOLERANCE_MM = 40;
constexpr uint8_t UNKNOWN_FILL = 255;

// Feed bytes from a single measurement cycle. The first checksum-valid
// frame is discarded after warmup, regardless of the distance it reports.
class A02FrameParser {
 public:
  bool push(uint8_t byte, uint16_t &distance)
  {
    if (index == 0 && byte != 0xFF) return false;
    frame[index++] = byte;
    if (index < sizeof(frame)) return false;
    index = 0;
    if (uint8_t(frame[0] + frame[1] + frame[2]) != frame[3]) return false;
    if (first) {
      first = false;
      return false;
    }
    uint16_t mm = (uint16_t(frame[1]) << 8) | frame[2];
    if (mm < SENSOR_MIN_MM || mm > SENSOR_MAX_MM) return false;
    distance = mm;
    return true;
  }

 private:
  uint8_t frame[4] = {};
  uint8_t index = 0;
  bool first = true;
};

inline bool isLidClosed(uint16_t distance, uint16_t lid)
{
  int32_t difference = int32_t(distance) - lid;
  return lid != 0 && distance != 0 &&
         difference >= -int32_t(LID_TOLERANCE_MM) && difference <= LID_TOLERANCE_MM;
}

inline uint8_t fillPercent(uint16_t distance, uint16_t empty, uint16_t full)
{
  if (distance == 0) return UNKNOWN_FILL;
  if (distance >= empty) return 0;
  if (distance <= full) return 100;
  return uint8_t(100UL * (empty - distance) / (empty - full));
}
