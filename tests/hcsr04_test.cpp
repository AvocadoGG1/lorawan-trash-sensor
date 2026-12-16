#include <cassert>
#include "../firmware/TrashSensorHeltec/hcsr04.h"

int main()
{
  // conversion at 20 C, and the range limits from measurement.h
  assert(echoUsToMm(0) == 0);
  assert(echoUsToMm(171) == 0);        // 29.4 mm, below SENSOR_MIN_MM
  assert(echoUsToMm(172) == 30);       // 29.5 mm rounds to 30
  assert(echoUsToMm(5824) == 1000);    // 1 m
  assert(echoUsToMm(26208) == 4500);
  assert(echoUsToMm(26215) == 0);      // 4501 mm, above SENSOR_MAX_MM
  assert(echoUsToMm(70000) == 0);      // this HC-SR04 clone's ~70 ms "no echo" pulse

  uint8_t valid = 0;
  uint16_t a[5] = {1200, 0, 1100, 1150, 5};
  assert(medianMm(a, 5, 3, valid) == 1150 && valid == 4);

  uint16_t b[5] = {900, 0, 0, 0, 910};
  assert(medianMm(b, 5, 3, valid) == 0 && valid == 2);   // too few echoes

  uint16_t c[5] = {0, 0, 0, 0, 0};
  assert(medianMm(c, 5, 0, valid) == 0 && valid == 0);

  uint16_t d[3] = {300, 100, 200};
  assert(medianMm(d, 3, 1, valid) == 200 && valid == 3);
}
