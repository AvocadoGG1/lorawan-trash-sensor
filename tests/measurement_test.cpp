#undef NDEBUG // the checks below are assert()s
#include <cassert>
#include <cstdio>
#include "../firmware/TrashSensorRAK3172/measurement.h"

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

  // Bad checksums after warmup are dropped and leave the last result alone.
  result = 1234;
  assert(!pushFrame(parser, 800, result, false));
  assert(result == 1234);
  for (uint16_t mm = 30; mm <= 4500; mm += 7) {
    assert(!pushFrame(parser, mm, result, false));
    assert(result == 1234);
  }
  // Garbage between frames is skipped until the next 0xFF header.
  assert(!parser.push(0x12, result));
  assert(!parser.push(0x00, result));
  assert(pushFrame(parser, 800, result) && result == 800);
  // A frame cut short realigns: the checksum fails, then the next frame parses.
  assert(!parser.push(0xFF, result));
  assert(!parser.push(0x03, result));
  assert(!pushFrame(parser, 900, result));
  assert(pushFrame(parser, 900, result) && result == 900);

  // A bad first frame does not use up the warmup discard.
  A02FrameParser fresh;
  assert(!pushFrame(fresh, 500, result, false));
  assert(!pushFrame(fresh, 500, result));
  assert(pushFrame(fresh, 501, result) && result == 501);

  assert(!isLidClosed(0, 40));
  assert(!isLidClosed(35, 0));
  assert(!isLidClosed(1060, 1101));
  assert(isLidClosed(1060, 1100));
  assert(isLidClosed(1100, 1100));
  assert(isLidClosed(1140, 1100));
  assert(!isLidClosed(1141, 1100));
  assert(!isLidClosed(1059, 1100));
  assert(isLidClosed(1061, 1100));
  assert(!isLidClosed(0, 0));
  assert(isLidClosed(30, 40));
  assert(isLidClosed(4500, 4500));
  assert(!isLidClosed(4500, 30));
  assert(fillPercent(0, 900, 100) == UNKNOWN_FILL);
  assert(fillPercent(99, 900, 100) == 100);
  assert(fillPercent(100, 900, 100) == 100);
  assert(fillPercent(500, 900, 100) == 50);
  assert(fillPercent(900, 900, 100) == 0);
  assert(fillPercent(901, 900, 100) == 0);
  assert(fillPercent(101, 900, 100) == 99);
  assert(fillPercent(899, 900, 100) == 0);
  assert(fillPercent(4500, 900, 100) == 0);
  assert(fillPercent(30, 900, 100) == 100);
  // Full never reaches 255, and fill never rises as the distance grows.
  uint8_t previous = 100;
  for (uint32_t d = 1; d <= 65535; ++d) {
    uint8_t fill = fillPercent(uint16_t(d), 900, 100);
    assert(fill <= 100 && fill <= previous);
    previous = fill;
  }
  // Misconfigured limits (full at or beyond empty) must not divide by zero.
  assert(fillPercent(500, 500, 500) == 0);
  assert(fillPercent(499, 500, 500) == 100);
  assert(fillPercent(300, 100, 900) == 0);
  assert(fillPercent(50, 100, 900) == 100);
  std::puts("measurement tests passed");
}
