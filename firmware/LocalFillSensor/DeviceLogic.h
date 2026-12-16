#ifndef LOCAL_FILL_DEVICE_LOGIC_H
#define LOCAL_FILL_DEVICE_LOGIC_H
#include <stdint.h>
#include "CalibrationRecord.h"

// Pure button, schedule and calibration decisions; the sketch supplies time,
// pin levels and distances. All time arithmetic is safe across millis() wrap.
namespace FillSensor {

inline uint32_t remainingMs(uint32_t now, uint32_t since, uint32_t interval) {
  const uint32_t elapsed = now - since;
  return elapsed >= interval ? 0 : interval - elapsed;
}

// ---- One button ----------------------------------------------------------
enum ButtonEvent { ButtonNone = 0, ButtonDown = 1, ButtonShort = 2, ButtonLong = 4 };

struct ButtonState {
  bool raw, down, longSent;
  uint32_t changedAt, pressedAt;
  ButtonState() : raw(false), down(false), longSent(false), changedAt(0), pressedAt(0) {}
};

// Down fires once the contact is stable; Long while still held; Short on
// release. A press never produces both Short and Long.
inline ButtonEvent updateButton(ButtonState &b, bool pressed, uint32_t now,
                                uint32_t debounceMs, uint32_t longMs) {
  if (pressed != b.raw) {
    b.raw = pressed;
    b.changedAt = now;
  }
  if (b.raw != b.down && (uint32_t)(now - b.changedAt) >= debounceMs) {
    b.down = b.raw;
    if (b.down) {
      b.pressedAt = b.changedAt;
      b.longSent = false;
      return ButtonDown;
    }
    if (b.longSent) return ButtonNone;
    return (uint32_t)(b.changedAt - b.pressedAt) >= longMs ? ButtonLong : ButtonShort;
  }
  if (b.down && b.raw && !b.longSent && (uint32_t)(now - b.pressedAt) >= longMs) {
    b.longSent = true;
    return ButtonLong;
  }
  return ButtonNone;
}

// ---- What to do while the screen is on -----------------------------------
enum AwakeAction { AwakeWait, AwakeRead, AwakeCalibrate, AwakeSleep };

inline AwakeAction awakeAction(bool alwaysOn, bool longPress, uint32_t now,
                               uint32_t lastActivity, uint32_t displayOnMs,
                               uint32_t lastReading, uint32_t reportMs) {
  if (longPress) return AwakeCalibrate;
  if (!alwaysOn && remainingMs(now, lastActivity, displayOnMs) == 0) return AwakeSleep;
  return remainingMs(now, lastReading, reportMs) == 0 ? AwakeRead : AwakeWait;
}

// ---- Calibration ---------------------------------------------------------
// Returns the median only if at least four samples agree with it, else -1.
// NoEcho and TooClose are negative, so they can never be captured.
inline int steadyMm(const int *readings, uint8_t count, int median, int toleranceMm) {
  if (median < CalibrationMinMm || median > CalibrationMaxMm) return -1;
  uint8_t agreeing = 0;
  for (uint8_t i = 0; i < count; ++i) {
    const int difference = readings[i] - median;
    if (readings[i] > 0 && difference <= toleranceMm && difference >= -toleranceMm)
      ++agreeing;
  }
  return agreeing >= 4 ? median : -1;
}

enum CalibrationStep { CalEmpty, CalFull, CalReview, CalSave, CalCancelled, CalTimedOut };
enum CalibrationError { CalOk, CalUnsteady, CalSpan };

struct CalibrationFlow {
  CalibrationStep step;
  CalibrationError error;
  int emptyMm, fullMm;
  uint32_t lastInput;
  explicit CalibrationFlow(uint32_t now)
    : step(CalEmpty), error(CalOk), emptyMm(0), fullMm(0), lastInput(now) {}
};

// Short press = capture/confirm, long press = cancel. steady is the steadyMm()
// result taken for this press; it is ignored when there was no short press.
inline CalibrationStep advanceCalibration(CalibrationFlow &f, bool shortPress,
                                          bool longPress, int steady, uint32_t now,
                                          uint32_t timeoutMs, int minSpanMm) {
  if (f.step >= CalSave) return f.step;
  if (longPress) return f.step = CalCancelled;
  if (!shortPress) {
    if (remainingMs(now, f.lastInput, timeoutMs) == 0) f.step = CalTimedOut;
    return f.step;
  }
  f.lastInput = now;
  f.error = CalOk;
  if (f.step == CalReview) return f.step = CalSave;
  if (steady < CalibrationMinMm || steady > CalibrationMaxMm) {
    f.error = CalUnsteady;
  } else if (f.step == CalEmpty) {
    if (validCalibration(steady, CalibrationMinMm, minSpanMm)) {
      f.emptyMm = steady;
      f.step = CalFull;
    } else {
      f.error = CalSpan;
    }
  } else if (validCalibration(f.emptyMm, steady, minSpanMm)) {
    f.fullMm = steady;
    f.step = CalReview;
  } else {
    f.error = CalSpan;
  }
  return f.step;
}
} // namespace FillSensor
#endif
