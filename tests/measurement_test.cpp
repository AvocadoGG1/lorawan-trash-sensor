#include <cassert>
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
}
