#ifndef LOCAL_FILL_SENSOR_LOGIC_H
#define LOCAL_FILL_SENSOR_LOGIC_H
#include <stdint.h>

namespace FillSensor {
const int NoEcho = -1;   // no usable echo
const int TooClose = -2; // completed pulse shorter than the 20 mm limit

const uint32_t EchoTimeoutUs = 30000;

// Echo pulse limits: 58 us per cm of distance.
// Below 30 us (5 mm) is treated as noise: one carrier period is 25 us, and a
// spike of any width can measure as about 10 us because of polling overhead.
// LIMITATION: the HC-SR04 is unreliable below 20 mm. When blocked it may give
// no echo, or a long false one, so TooClose cannot catch every overfull bin.
const uint32_t MinPulseUs = 30;
const uint32_t MinRangePulseUs = 116;   // 20 mm
const uint32_t MaxRangePulseUs = 23200; // 4000 mm

// CubeCell 1.5.0 micros() reads SysTick, divides, then reads the 1 ms counter.
// A tick in between makes that ONE reading about 1000 us too high, so the next
// reading appears to jump back (CubeCell-Arduino issue 287). Ticks lost while
// interrupts are off instead move the clock back permanently.
//
// Poll limit, in case the clock is stuck or runs backward. 60000 polls cut a
// 30 ms wait short only below 24 CPU cycles (0.5 us at 48 MHz) per poll; one
// micros() plus one digitalRead() needs several times that.
const uint32_t MaxEchoPolls = 60000;
// Two adjacent readings must agree to within this; a faulty tick is ~1000 us.
const uint32_t MaxClockGapUs = 500;

inline int pulseToMm(uint32_t pulseUs) {
  if (pulseUs < MinPulseUs || pulseUs > MaxRangePulseUs) return NoEcho;
  if (pulseUs < MinRangePulseUs) return TooClose;
  return (int)((pulseUs * 10UL + 29UL) / 58UL);
}

// IO supplies timeUs(), echoHigh(), trigger(bool), pauseUs(uint16_t).

// Timestamp confirmed by a second reading, which exposes a spike in either one.
template<class IO> bool stableTime(IO &io, uint32_t &time) {
  for (uint8_t tries = 0; tries < 4; ++tries) {
    time = io.timeUs();
    if ((uint32_t)(io.timeUs() - time) < MaxClockGapUs) return true;
  }
  return false;
}

// Waits for Echo to reach a level; bounded by time and by poll count.
// Signed differences stay correct across the 32-bit wrap, and make a small
// backward jump a small negative number, not a huge elapsed time.
// When timing a pulse, pass minElapsed: the wait then also fails if the clock
// really moved back, and returns the time known to have passed.
template<class IO> bool waitEcho(IO &io, bool high, uint32_t start,
                                 int32_t *minElapsed = 0) {
  int32_t previous = 0;
  int32_t confirmed = 0;
  for (uint32_t polls = 0; polls < MaxEchoPolls; ++polls) {
    if (io.echoHigh() == high) {
      if (minElapsed) *minElapsed = confirmed;
      return true;
    }
    const int32_t elapsed = (int32_t)(io.timeUs() - start);
    if (minElapsed && elapsed < confirmed) return false;
    // A spike lasts one reading, so trust only the lower of two in a row.
    const int32_t lower = elapsed < previous ? elapsed : previous;
    if (lower >= (int32_t)EchoTimeoutUs) return false;
    if (lower > confirmed) confirmed = lower;
    previous = elapsed;
  }
  return false;
}

// Not detectable here: a tick lost while interrupts are off for about 1 ms
// (the clock never visibly goes back; reads up to ~170 mm short per tick), or an
// interrupt that delays seeing an edge. The median of five covers isolated cases.
template<class IO> int measureMm(IO &io) {
  uint32_t start, end;
  int32_t minElapsed;
  if (!stableTime(io, start) || !waitEcho(io, false, start)) return NoEcho;
  io.trigger(false);
  io.pauseUs(3);
  io.trigger(true);
  io.pauseUs(12);
  io.trigger(false);
  if (!stableTime(io, start) || !waitEcho(io, true, start)) return NoEcho;
  if (!stableTime(io, start) || !waitEcho(io, false, start, &minElapsed) ||
      !stableTime(io, end)) return NoEcho;
  const uint32_t pulse = end - start;
  if ((int32_t)pulse < minElapsed) return NoEcho; // clock moved back at the end
  return pulseToMm(pulse);
}

// Median of up to five readings. Too-close ones rank below every distance.
// Needs three usable readings; a distance also needs three real distances.
inline int medianMm(const int *readings, uint8_t count, uint8_t &valid) {
  int sorted[5];
  uint8_t used = 0;
  valid = 0;
  if (count > 5) return NoEcho;
  for (uint8_t i = 0; i < count; ++i) {
    const bool inRange = readings[i] >= 20 && readings[i] <= 4000;
    if (!inRange && readings[i] != TooClose) continue;
    int j = used++;
    while (j > 0 && sorted[j - 1] > readings[i]) {
      sorted[j] = sorted[j - 1];
      --j;
    }
    sorted[j] = readings[i];
    if (inRange) ++valid;
  }
  if (used >= 3 && used - valid > valid) return TooClose;
  if (valid < 3) return NoEcho;
  return used % 2 ? sorted[used / 2] :
    (sorted[used / 2 - 1] + sorted[used / 2]) / 2;
}

// -1 for NoEcho, TooClose or uncalibrated: never invents a percentage.
inline int fillPercent(int distanceMm, int emptyMm, int fullMm, bool calibrated) {
  if (!calibrated || distanceMm < 20 || distanceMm > 4000 ||
      fullMm < 20 || emptyMm > 4000 || emptyMm <= fullMm) return -1;
  const int fill = (int)(100L * (emptyMm - distanceMm) / (emptyMm - fullMm));
  return fill < 0 ? 0 : (fill > 100 ? 100 : fill);
}

struct FullAlertState { bool full; uint8_t unknownCycles; };

// Too close counts as full. An unknown reading keeps the previous alert for up
// to holdCycles cycles in a row, then clears it; it never turns an alert on.
inline bool updateFullAlert(FullAlertState &state, int distanceMm, int fill,
                            bool calibrated, int setAt, int clearAt,
                            uint8_t holdCycles) {
  if (calibrated && distanceMm != TooClose && fill < 0) {
    if (state.unknownCycles < holdCycles) ++state.unknownCycles;
    else state.full = false;
    return state.full;
  }
  state.unknownCycles = 0;
  if (!calibrated) state.full = false;
  else if (distanceMm == TooClose) state.full = true;
  else state.full = state.full ? fill > clearAt : fill >= setAt;
  return state.full;
}
} // namespace FillSensor
#endif
