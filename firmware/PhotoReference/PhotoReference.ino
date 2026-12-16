/* New, receive-free bench reference for HTCC-AB02. NOT recovered firmware.
 * Chosen GPIO5/GPIO6 are NOT claims about the photographed wiring.
 * See RECREATE_GUIDE.md before connecting hardware. No radio transmission.
 */
#include <Arduino.h>
#include "HT_SH1107Wire.h"

const uint8_t TRIG_PIN = GPIO5;
const uint8_t ECHO_PIN = GPIO6;
const uint32_t ECHO_TIMEOUT_US = 30000;
const uint32_t SAMPLE_INTERVAL_MS = 2000;
// Example calibration only. Set these from YOUR bin, sensor face to target.
const int EMPTY_MM = 1000;
const int FULL_MM = 100;
// The ASR650x package uses an older C++ dialect; negative array sizes fail build.
typedef char CalibrationOrderMustBeValid[(EMPTY_MM > FULL_MM) ? 1 : -1];
typedef char CalibrationMustBeInRange[(FULL_MM >= 20 && EMPTY_MM <= 4000) ? 1 : -1];

SH1107Wire display(0x3c, 500000, SDA, SCL, GEOMETRY_128_64, GPIO10);
uint32_t lastSample = 0;
uint32_t sequenceNumber = 0;

// Bounded in every phase; never drives the Echo pin.
// Unsigned differences tolerate the normal micros() wrap.
bool waitForEcho(uint8_t level, uint32_t start) {
  while (digitalRead(ECHO_PIN) != level) {
    if ((uint32_t)(micros() - start) >= ECHO_TIMEOUT_US) return false;
  }
  return true;
}

int measureMillimeters() {
  uint32_t start = micros();
  if (!waitForEcho(LOW, start)) return -1;
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(3);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(12);
  digitalWrite(TRIG_PIN, LOW);
  start = micros();
  if (!waitForEcho(HIGH, start)) return -1;
  const uint32_t rising = micros();
  if (!waitForEcho(LOW, rising)) return -1;
  const uint32_t duration = (uint32_t)(micros() - rising);
  // Nominal room-temperature conversion; no temperature compensation.
  if (duration < 116 || duration > 23200) return -1;
  return (int)((duration * 10UL + 29UL) / 58UL);
}

int medianDistance(uint8_t &validCount) {
  int samples[5];
  validCount = 0;
  for (uint8_t i = 0; i < 5; ++i) {
    const int mm = measureMillimeters();
    if (mm >= 0) samples[validCount++] = mm;
    // More than 60 ms between triggers, including the all-timeout case.
    delay(70);
  }
  if (validCount < 3) return -1;
  for (uint8_t i = 1; i < validCount; ++i) {
    const int value = samples[i];
    int j = i - 1;
    while (j >= 0 && samples[j] > value) {
      samples[j + 1] = samples[j];
      --j;
    }
    samples[j + 1] = value;
  }
  if (validCount % 2) return samples[validCount / 2];
  return (samples[validCount / 2 - 1] + samples[validCount / 2]) / 2;
}

int fillPercent(int mm) {
  if (mm < 0) return -1;
  const int fill = (int)(100L * (EMPTY_MM - mm) / (EMPTY_MM - FULL_MM));
  return constrain(fill, 0, 100);
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  digitalWrite(TRIG_PIN, LOW);
  pinMode(ECHO_PIN, INPUT);
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, LOW); // AB02 OLED supply, active low.
  delay(100);
  display.init();
  display.setFont(ArialMT_Plain_10);
  Serial.println("# NEW BENCH REFERENCE; not original firmware; radio unused");
  Serial.println("sequence,distance_mm,fill_percent,valid_samples,status");
  lastSample = millis() - SAMPLE_INTERVAL_MS;
}

void loop() {
  if ((uint32_t)(millis() - lastSample) < SAMPLE_INTERVAL_MS) {
    delay(1);
    return;
  }
  lastSample = millis();
  uint8_t valid = 0;
  const int mm = medianDistance(valid);
  const int fill = fillPercent(mm);
  Serial.print(sequenceNumber++);
  Serial.print(','); Serial.print(mm);
  Serial.print(','); Serial.print(fill);
  Serial.print(','); Serial.print(valid);
  Serial.print(','); Serial.println(mm < 0 ? "INVALID" : "OK");
  display.clear();
  display.drawString(0, 0, "BENCH / radio unused");
  if (mm < 0) {
    display.drawString(0, 16, "No reliable echo");
    display.drawString(0, 32, "Fill: unknown");
  } else {
    display.drawString(0, 16, String(mm) + " mm");
    display.drawString(0, 32, "Fill: " + String(fill) + "%");
  }
  display.drawString(0, 48, "Valid: " + String(valid) + "/5");
  display.display();
}
