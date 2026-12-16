#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../firmware/LocalFillSensor/Config.h"
#include "../firmware/LocalFillSensor/DeviceLogic.h"

// Host tests for the button, schedule, calibration and flash-record logic used
// by the sketch. Pins, sleep and real flash are not modelled here.
using namespace FillSensor;

// Feeds one level for `ms` milliseconds, collecting events like pollDelay().
static int hold(ButtonState &b, bool pressed, uint32_t &now, uint32_t ms) {
  int events = 0;
  for (uint32_t i = 0; i < ms; ++i) events |= updateButton(b, pressed, now++, 30, 2000);
  return events;
}

static void testButton(uint32_t start) {
  uint32_t now = start;
  ButtonState b;
  b.changedAt = now;
  assert(hold(b, false, now, 100) == ButtonNone);
  assert(hold(b, true, now, 10) == ButtonNone); // e.g. battery divider on the same pin
  assert(hold(b, false, now, 100) == ButtonNone);
  for (int i = 0; i < 10; ++i) { // contact bounce
    assert(hold(b, true, now, 5) == ButtonNone);
    assert(hold(b, false, now, 5) == ButtonNone);
  }
  assert(hold(b, true, now, 200) == ButtonDown);
  assert(hold(b, false, now, 5) == ButtonNone); // dropout while held
  assert(hold(b, true, now, 200) == ButtonNone);
  assert(hold(b, false, now, 100) == ButtonShort);
  assert(hold(b, true, now, 1990) == ButtonDown);
  assert(hold(b, true, now, 100) == ButtonLong);
  assert(hold(b, true, now, 100000) == ButtonNone); // jammed: reported once
  assert(hold(b, false, now, 100) == ButtonNone);   // long is not also short
  assert(hold(b, true, now, 100) == ButtonDown);
  now += 5000; // not polled while a long press finishes
  assert(hold(b, false, now, 100) == ButtonLong);
}

static void testSchedule() {
  assert(remainingMs(1000, 0, 600000) == 599000);
  assert(remainingMs(600000, 0, 600000) == 0);
  assert(remainingMs(700000, 0, 600000) == 0);
  assert(remainingMs(0x00000010UL, 0xfffffff0UL, 100) == 68);
  assert(remainingMs(0x00000100UL, 0xfffffff0UL, 100) == 0);
  // now, last activity, display time, last reading, report interval
  assert(awakeAction(false, false, 1000, 0, 30000, 0, 2000) == AwakeWait);
  assert(awakeAction(false, false, 2000, 0, 30000, 0, 2000) == AwakeRead);
  assert(awakeAction(false, false, 30000, 0, 30000, 0, 2000) == AwakeSleep);
  assert(awakeAction(false, true, 30000, 0, 30000, 0, 2000) == AwakeCalibrate);
  assert(awakeAction(true, false, 30000, 0, 30000, 0, 2000) == AwakeRead);
  assert(awakeAction(true, false, 30000, 0, 30000, 29000, 2000) == AwakeWait);
  assert(awakeAction(false, false, 5, 0xfffffff0UL, 30000, 0xfffffff0UL, 2000) == AwakeWait);
}

static void testSteady() {
  const int good[] = {500, 502, 498, 501, 500};
  assert(steadyMm(good, 5, 500, 20) == 500);
  const int oneOutlier[] = {500, 502, 3000, 501, 500};
  assert(steadyMm(oneOutlier, 5, 501, 20) == 501);
  const int threeOnly[] = {500, 502, -1, 501, -2};
  assert(steadyMm(threeOnly, 5, 501, 20) == -1);
  const int moving[] = {400, 450, 500, 550, 600};
  assert(steadyMm(moving, 5, 500, 20) == -1);
  const int close[] = {-2, -2, -2, -2, -2};
  assert(steadyMm(close, 5, -2, 20) == -1);
  const int none[] = {-1, -1, -1, -1, -1};
  assert(steadyMm(none, 5, -1, 20) == -1);
}

static CalibrationStep press(CalibrationFlow &f, int mm, uint32_t now) {
  return advanceCalibration(f, true, false, mm, now, 60000, 100);
}
static CalibrationStep idle(CalibrationFlow &f, uint32_t now) {
  return advanceCalibration(f, false, false, -1, now, 60000, 100);
}

static void testCalibration() {
  const uint32_t t = 0xffffff00UL; // also crosses the millis() wrap
  CalibrationFlow f(t);
  assert(idle(f, t + 1000) == CalEmpty);
  assert(press(f, -1, t + 1000) == CalEmpty && f.error == CalUnsteady);
  assert(press(f, -2, t + 1000) == CalEmpty && f.error == CalUnsteady);
  assert(press(f, 4001, t + 1000) == CalEmpty && f.error == CalUnsteady);
  assert(press(f, 119, t + 1000) == CalEmpty && f.error == CalSpan); // no room for full
  assert(press(f, 900, t + 2000) == CalFull && f.error == CalOk);
  assert(press(f, -2, t + 3000) == CalFull && f.error == CalUnsteady);
  assert(press(f, 950, t + 3000) == CalFull && f.error == CalSpan); // reversed
  assert(press(f, 801, t + 3000) == CalFull && f.error == CalSpan); // span 99
  assert(press(f, 800, t + 60000) == CalReview);
  assert(idle(f, t + 119999) == CalReview); // each press restarts the timeout
  assert(press(f, -1, t + 119999) == CalSave);
  assert(f.emptyMm == 900 && f.fullMm == 800);

  for (int stage = 0; stage < 3; ++stage) { // cancel and timeout at every prompt
    for (int timeout = 0; timeout < 2; ++timeout) {
      CalibrationFlow g(t);
      if (stage > 0) press(g, 900, t);
      if (stage > 1) press(g, 200, t);
      const CalibrationStep end = timeout ? idle(g, t + 60000) :
        advanceCalibration(g, true, true, 500, t + 1, 60000, 100); // hold beats press
      assert(end == (timeout ? CalTimedOut : CalCancelled));
      assert(press(g, 500, t + 60001) == end); // finished flows cannot restart
    }
  }
}

static void testRecords() {
  CalibrationRecord r, out;
  uint8_t slot[2][CalibrationBytes];
  memset(slot, 0x00, sizeof(slot)); assert(newestCalibration(slot[0], slot[1], out) == -1);
  memset(slot, 0xff, sizeof(slot)); assert(newestCalibration(slot[0], slot[1], out) == -1);

  r.sequence = 7; r.emptyMm = 1234; r.fullMm = 56;
  encodeCalibration(r, slot[0]);
  assert(newestCalibration(slot[0], slot[1], out) == 0);
  assert(out.sequence == 7 && out.emptyMm == 1234 && out.fullMm == 56);
  for (int bit = 0; bit < CalibrationBytes * 8; ++bit) { // any single-bit corruption
    slot[0][bit / 8] ^= (uint8_t)(1 << (bit % 8));
    assert(!decodeCalibration(slot[0], out));
    slot[0][bit / 8] ^= (uint8_t)(1 << (bit % 8));
  }

  // Write interrupted after any byte, over erased (either polarity) or old data:
  // the other slot must still win.
  CalibrationRecord next;
  next.sequence = 8; next.emptyMm = 2000; next.fullMm = 300;
  CalibrationRecord old;
  old.sequence = 6; old.emptyMm = 900; old.fullMm = 100;
  uint8_t fresh[CalibrationBytes], before[CalibrationBytes];
  encodeCalibration(next, fresh);
  for (int fill = 0; fill < 3; ++fill) {
    if (fill < 2) memset(before, fill ? 0xff : 0x00, sizeof(before));
    else encodeCalibration(old, before);
    for (int cut = 0; cut <= CalibrationBytes; ++cut) {
      memcpy(slot[1], before, sizeof(before));
      memcpy(slot[1], fresh, cut);
      const int8_t used = newestCalibration(slot[0], slot[1], out);
      const bool complete = memcmp(slot[1], fresh, sizeof(fresh)) == 0;
      assert(used == (complete ? 1 : 0));
      assert(out.emptyMm == (complete ? 2000 : 1234));
    }
  }

  r.sequence = 0xffffffffUL; encodeCalibration(r, slot[0]); // sequence wrap
  next.sequence = 0; encodeCalibration(next, slot[1]);
  assert(newestCalibration(slot[0], slot[1], out) == 1);

  // A correct checksum does not excuse impossible distances or a new format.
  r.emptyMm = 100; r.fullMm = 100; encodeCalibration(r, slot[0]); assert(!decodeCalibration(slot[0], out));
  r.emptyMm = 4001; encodeCalibration(r, slot[0]); assert(!decodeCalibration(slot[0], out));
  r.emptyMm = 500; r.fullMm = -1; encodeCalibration(r, slot[0]); assert(!decodeCalibration(slot[0], out));
  r.fullMm = 19; encodeCalibration(r, slot[0]); assert(!decodeCalibration(slot[0], out));
  r.fullMm = 20; encodeCalibration(r, slot[0]); assert(decodeCalibration(slot[0], out));
  slot[0][4] = CalibrationVersion + 1;
  putLe(slot[0] + 14, crc32(slot[0], 14), 4);
  assert(!decodeCalibration(slot[0], out));
  assert(crc32((const uint8_t *)"123456789", 9) == 0xcbf43926UL);
}

int main() {
  testButton(0);
  testButton(0xfffffc00UL);
  testSchedule();
  testSteady();
  testCalibration();
  testRecords();
  puts("PASS: button debounce/short/long, schedule, millis wrap, calibration flow/cancel/timeout, blank/corrupt/torn records");
}
