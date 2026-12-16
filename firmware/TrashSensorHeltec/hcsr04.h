#pragma once

#include <stdint.h>
#include "measurement.h"

// HC-SR04 helpers, kept free of Arduino calls so tests/hcsr04_test.cpp can
// run them on a PC.

// Echo pulse width (round trip, microseconds) to distance in mm at 20 C
// (343.4 m/s). Returns 0 when the result is outside the range that
// measurement.h accepts.
inline uint16_t echoUsToMm(uint32_t us)
{
  uint32_t mm = (us * 1717UL + 5000UL) / 10000UL;   // us * 0.1717 mm, rounded
  if (mm < SENSOR_MIN_MM || mm > SENSOR_MAX_MM) return 0;
  return uint16_t(mm);
}

// Median of the non-zero readings. Returns 0 (no echo) when fewer than
// minValid readings are non-zero. Sorts 'mm' in place; n must be <= 16.
inline uint16_t medianMm(uint16_t *mm, uint8_t n, uint8_t minValid, uint8_t &valid)
{
  valid = 0;
  if (n > 16) return 0;
  for (uint8_t i = 0; i < n; i++) {
    uint16_t v = mm[i];
    if (v == 0) continue;
    int8_t j = int8_t(valid) - 1;
    while (j >= 0 && mm[j] > v) { mm[j + 1] = mm[j]; j--; }
    mm[j + 1] = v;
    valid++;
  }
  if (valid == 0 || valid < minValid) return 0;
  return mm[valid / 2];
}
