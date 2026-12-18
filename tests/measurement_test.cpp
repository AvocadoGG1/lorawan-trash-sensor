#include <cassert>
#include <cstring>
#include "../firmware/TrashSensorRAK3172/measurement.h"

struct TestSettings {
  uint16_t intervalMin, emptyMm, fullMm, lidMm;
};

static TestSettings defaults()
{
  TestSettings s = { 15, 900, 100, 0 };
  return s;
}

static uint8_t send(TestSettings &s, uint8_t port, uint16_t v)
{
  uint8_t b[2] = { uint8_t(v >> 8), uint8_t(v & 0xFF) };
  return applyDownlink(s, port, b, 2);
}

static void testIntervals()
{
  // a low battery never shortens the configured interval (issue #20)
  for (uint8_t dr = 0; dr <= 4; dr++) {
    assert(nextIntervalMin(true, 50, 15, dr) == 60);
    assert(nextIntervalMin(true, 50, 60, dr) == 60);
    assert(nextIntervalMin(true, 50, 240, dr) == 240);
    assert(nextIntervalMin(true, 95, 15, dr) == 60);    // nearly full on a low battery
    assert(nextIntervalMin(true, 95, 240, dr) == 240);
    assert(nextIntervalMin(true, UNKNOWN_FILL, 1440, dr) == 1440);
    for (uint16_t configured = MIN_INTERVAL_MIN; configured <= MAX_INTERVAL_MIN; configured++)
      for (uint16_t fill = 0; fill <= 255; fill += 5)
        assert(nextIntervalMin(true, uint8_t(fill), configured, dr) >= configured);
  }
  // nearly full reports faster, at the fastest data rate
  assert(nextIntervalMin(false, 79, 15, 3) == 15);
  assert(nextIntervalMin(false, 80, 15, 3) == 5);
  assert(nextIntervalMin(false, 100, 240, 3) == 5);
  assert(nextIntervalMin(false, UNKNOWN_FILL, 15, 3) == 15);
  assert(nextIntervalMin(false, 50, 1440, 0) == 1440);
}

static void testAirtime()
{
  // an 8-byte reading is a 21-byte frame: ~371 ms at DR0, ~57 ms at DR3
  assert(uplinkAirtimeUs(0, UPLINK_BYTES) == 370688);
  assert(uplinkAirtimeUs(1, UPLINK_BYTES) == 185344);
  assert(uplinkAirtimeUs(2, UPLINK_BYTES) == 102912);
  assert(uplinkAirtimeUs(3, UPLINK_BYTES) == 56576);
  assert(uplinkAirtimeUs(4, UPLINK_BYTES) == 25728);
  assert(uplinkAirtimeUs(9, UPLINK_BYTES) == uplinkAirtimeUs(0, UPLINK_BYTES));
  assert(uplinkAirtimeUs(0, SETTINGS_REPORT_BYTES) == 370688);
  assert(minIntervalForAirtime(0) == 20);
  assert(minIntervalForAirtime(1) == 10);
  assert(minIntervalForAirtime(2) == 6);
  assert(minIntervalForAirtime(3) == 4);
  assert(MAX_REPORTS_PER_DAY == 8);

  // worst case (issue #21): every setting and state, readings plus the most
  // settings reports a day, stays within 30 s at every data rate
  for (uint8_t dr = 0; dr <= 4; dr++)
    for (uint16_t configured = MIN_INTERVAL_MIN; configured <= MAX_INTERVAL_MIN; configured++)
      for (uint8_t low = 0; low < 2; low++)
        for (uint16_t fill = 0; fill <= 255; fill += 5) {
          uint16_t minutes = nextIntervalMin(low != 0, uint8_t(fill), configured, dr);
          uint32_t readings = (1440 + minutes - 1) / minutes;
          uint32_t us = readings * uplinkAirtimeUs(dr, UPLINK_BYTES) +
                        MAX_REPORTS_PER_DAY * uplinkAirtimeUs(0, SETTINGS_REPORT_BYTES);
          assert(us <= DAILY_AIRTIME_MS * 1000UL);
        }
  // the old worst cases: 5 min while full and a 1 min interval, at DR0
  assert(nextIntervalMin(false, 100, 15, 0) == 20);
  assert(nextIntervalMin(false, 50, 1, 0) == 20);

  // at most REPORT_BURST at once, MAX_REPORTS_PER_DAY in any day
  ReportLimiter limiter;
  for (uint8_t i = 0; i < REPORT_BURST; i++) assert(limiter.take());
  assert(!limiter.take());
  limiter.elapsed(REPORT_REFILL_MIN - 1);
  assert(!limiter.take());
  limiter.elapsed(1);
  assert(limiter.take());
  assert(!limiter.take());
  limiter.elapsed(10000);                  // a long quiet spell refills only the burst
  uint8_t sent = 0;
  for (uint16_t minute = 0; minute < 1440; minute += 20) {
    while (limiter.take()) sent++;
    limiter.elapsed(20);
  }
  assert(sent == MAX_REPORTS_PER_DAY);
}

static void testDownlinks()
{
  TestSettings s = defaults();
  // the issue #24 trap: full 1500 before empty 2000 is refused, and says so
  assert(send(s, 6, 1500) == DL_CONFLICT && s.fullMm == 100);
  assert(send(s, 4, 2000) == DL_OK && s.emptyMm == 2000);
  assert(send(s, 6, 1500) == DL_OK && s.fullMm == 1500);
  // both together in one 4-byte port 4 downlink, from any starting point
  s = defaults();
  const uint8_t both[4] = { 0x05, 0x78, 0x02, 0xEE };   // empty 1400, full 750
  assert(applyDownlink(s, 4, both, 4) == DL_OK && s.emptyMm == 1400 && s.fullMm == 750);
  const uint8_t swapped[4] = { 0x02, 0xEE, 0x05, 0x78 };
  assert(applyDownlink(s, 4, swapped, 4) == DL_CONFLICT && s.emptyMm == 1400 && s.fullMm == 750);
  // empty past the parser's range would read as "no echo"
  s = defaults();
  assert(send(s, 4, 4501) == DL_OUT_OF_RANGE && s.emptyMm == 900);
  assert(send(s, 4, 4500) == DL_OK);
  assert(send(s, 4, 100) == DL_CONFLICT);
  // the lid is above the bottom of the bin
  s = defaults();
  assert(send(s, 5, 900) == DL_CONFLICT && s.lidMm == 0);
  assert(send(s, 5, 4501) == DL_OUT_OF_RANGE);
  assert(send(s, 5, 29) == DL_OUT_OF_RANGE);
  assert(send(s, 5, 600) == DL_OK && s.lidMm == 600);
  assert(send(s, 4, 600) == DL_CONFLICT && s.emptyMm == 900);
  assert(send(s, 5, 0) == DL_OK && s.lidMm == 0);
  // interval range
  assert(send(s, 3, 4) == DL_OUT_OF_RANGE && s.intervalMin == 15);
  assert(send(s, 3, 1441) == DL_OUT_OF_RANGE);
  assert(send(s, 3, 5) == DL_OK && s.intervalMin == 5);
  // lengths and ports
  const uint8_t three[3] = { 0, 30, 0 };
  assert(applyDownlink(s, 3, three, 3) == DL_BAD_LENGTH && s.intervalMin == 5);
  assert(applyDownlink(s, 3, three, 1) == DL_BAD_LENGTH);
  assert(applyDownlink(s, 6, both, 4) == DL_BAD_LENGTH);
  assert(applyDownlink(s, 7, three, 2) == DL_UNKNOWN_PORT);
  assert(applyDownlink(s, 2, three, 2) == DL_UNKNOWN_PORT);
  assert(strcmp(downlinkResultText(DL_CONFLICT), "refused, conflicts with another setting") == 0);
}

static void testSettingsReport()
{
  TestSettings s = { 15, 1400, 750, 600 };
  uint8_t out[SETTINGS_REPORT_BYTES + 1];
  out[SETTINGS_REPORT_BYTES] = 0xAA;
  assert(encodeSettingsReport(out, s, 6, DL_CONFLICT, 20) == 11);
  const uint8_t expected[11] = { 0x36, 0, 15, 0, 20, 0x05, 0x78, 0x02, 0xEE, 0x02, 0x58 };
  assert(memcmp(out, expected, 11) == 0 && out[11] == 0xAA);
  encodeSettingsReport(out, s, 0, DL_NONE, 15);
  assert(out[0] == 0x00);
  encodeSettingsReport(out, s, 200, DL_UNKNOWN_PORT, 15);
  assert(out[0] == 0x5F);
}

static bool pushFrame(A02FrameParser &parser, uint16_t mm, uint16_t &result, bool valid = true)
{
  uint8_t hi = mm >> 8, lo = mm & 255;
  assert(!parser.push(0xFF, result));
  assert(!parser.push(hi, result));
  assert(!parser.push(lo, result));
  return parser.push(uint8_t(0xFF + hi + lo + (valid ? 0 : 1)), result);
}

int main()
{
  A02FrameParser parser;
  uint16_t result = 0;
  assert(!parser.push(0xFE, result));
  assert(!pushFrame(parser, 255, result, false));
  assert(!pushFrame(parser, 800, result));
  assert(!pushFrame(parser, 29, result));
  assert(!pushFrame(parser, 4501, result));
  assert(pushFrame(parser, 30, result) && result == 30);
  assert(pushFrame(parser, 255, result) && result == 255);
  assert(pushFrame(parser, 4500, result) && result == 4500);

  assert(!isLidClosed(0, 40));
  assert(!isLidClosed(35, 0));
  assert(!isLidClosed(1060, 1101));
  assert(isLidClosed(1060, 1100));
  assert(isLidClosed(1100, 1100));
  assert(isLidClosed(1140, 1100));
  assert(!isLidClosed(1141, 1100));
  assert(fillPercent(0, 900, 100) == UNKNOWN_FILL);
  assert(fillPercent(99, 900, 100) == 100);
  assert(fillPercent(100, 900, 100) == 100);
  assert(fillPercent(500, 900, 100) == 50);
  assert(fillPercent(900, 900, 100) == 0);
  assert(fillPercent(901, 900, 100) == 0);

  testIntervals();
  testAirtime();
  testDownlinks();
  testSettingsReport();
}
