/*
 * PinFinder: work out which CubeCell pins the HC-SR04 Trig/Echo are on.
 *
 * Turns Vext on, then for each candidate pin: sends a 10 us trigger pulse
 * on it and watches every other candidate for an echo pulse. A pair that
 * answers with a sensible pulse width is the Trig/Echo pair.
 * Open the serial monitor at 115200 baud.
 */
#include "Arduino.h"

struct Cand { const char *name; uint8_t pin; };
// HTCC-AB02 (CubeCell Board Plus) header pins. Skips UART1 (USB serial),
// Vext, and the user key / battery-sense pin.
static const Cand cands[] = {
  {"GPIO1", GPIO1},   {"GPIO2", GPIO2},   {"GPIO3", GPIO3},   {"GPIO4", GPIO4},
  {"GPIO5", GPIO5},   {"GPIO6", GPIO6},   {"GPIO7", GPIO7},   {"GPIO8", GPIO8},
  {"GPIO9", GPIO9},   {"GPIO10", GPIO10}, {"GPIO11", GPIO11}, {"GPIO12", GPIO12},
  {"GPIO14", GPIO14}, {"RX2", UART_RX2},  {"TX2", UART_TX2},  {"SDA", SDA},
  {"SCL", SCL},       {"ADC2", ADC2},     {"ADC3", ADC3},     {"GPIO13", GPIO13},
};
static const uint8_t N = sizeof(cands) / sizeof(cands[0]);

static void allInputs()
{
  for (uint8_t i = 0; i < N; i++) pinMode(cands[i].pin, INPUT);
}

static void tryTrig(uint8_t t)
{
  allInputs();
  delay(2);
  // skip pins that already sit high (e.g. I2C pull-ups) as echo candidates
  bool idleHigh[N];
  for (uint8_t i = 0; i < N; i++) idleHigh[i] = digitalRead(cands[i].pin);

  pinMode(cands[t].pin, OUTPUT);
  digitalWrite(cands[t].pin, LOW);
  delayMicroseconds(4);
  digitalWrite(cands[t].pin, HIGH);
  delayMicroseconds(10);
  digitalWrite(cands[t].pin, LOW);

  uint32_t rise[N] = {0}, fall[N] = {0};
  uint32_t t0 = micros();
  while (micros() - t0 < 40000UL) {
    uint32_t now = micros() - t0;
    for (uint8_t i = 0; i < N; i++) {
      if (i == t || idleHigh[i]) continue;
      bool v = digitalRead(cands[i].pin);
      if (v && !rise[i]) rise[i] = now ? now : 1;
      if (!v && rise[i] && !fall[i]) fall[i] = now;
    }
  }
  pinMode(cands[t].pin, INPUT);

  for (uint8_t i = 0; i < N; i++) {
    if (!rise[i]) continue;
    uint32_t w = fall[i] ? fall[i] - rise[i] : 0;
    Serial.printf("  trig %-6s -> echo %-6s  pulse %lu us  (~%lu mm)%s\r\n",
                  cands[t].name, cands[i].name, w, (w * 1715UL) / 10000UL,
                  fall[i] ? "" : "  [no falling edge]");
  }
  delay(60);
}

void setup()
{
  Serial.begin(115200);
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, LOW);   // Vext on
  delay(500);
  Serial.println("\r\nPinFinder start");
}

void loop()
{
  Serial.printf("\r\n--- scan (batt %u mV) ---\r\n", getBatteryVoltage());
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, LOW);   // getBatteryVoltage may toggle shared pins
  delay(200);
  for (uint8_t t = 0; t < N; t++) tryTrig(t);
  delay(3000);
}
