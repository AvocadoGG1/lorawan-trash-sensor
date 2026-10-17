/*
 * DistanceTest: print HC-SR04 distance twice a second (115200 baud).
 * Board: CubeCell-Board Plus (HTCC-AB02). Trig = GPIO2, Echo = GPIO1.
 */
#include "Arduino.h"

#define PIN_TRIG GPIO2
#define PIN_ECHO GPIO1
#define TIMEOUT_US 250000UL   // some HC-SR04 clones hold Echo high ~200 ms on a miss

void setup()
{
  Serial.begin(115200);
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, LOW);    // Vext on
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  delay(500);
  Serial.println("\r\nDistanceTest start");
}

void loop()
{
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(4);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(12);
  digitalWrite(PIN_TRIG, LOW);

  uint32_t t0 = micros();
  while (!digitalRead(PIN_ECHO)) {
    if (micros() - t0 > TIMEOUT_US) { Serial.println("echo never went high"); delay(500); return; }
  }
  uint32_t start = micros();
  while (digitalRead(PIN_ECHO)) {
    if (micros() - start > TIMEOUT_US) break;
  }
  uint32_t us = micros() - start;
  Serial.printf("echo %6lu us  ->  %5lu mm   (batt %u mV)\r\n",
                us, (us * 1715UL) / 10000UL, getBatteryVoltage());
  pinMode(Vext, OUTPUT);      // getBatteryVoltage can touch shared pins
  digitalWrite(Vext, LOW);
  delay(500);
}
