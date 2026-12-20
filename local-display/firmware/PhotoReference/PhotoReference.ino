/* New, receive-free bench reference for HTCC-AB02. NOT recovered firmware.
 * Chosen GPIO5/GPIO6 are NOT claims about the photographed wiring.
 * See RECREATE_GUIDE.md before connecting hardware. No radio transmission.
 */
#include <Arduino.h>
#include "HT_SH1107Wire.h"

const uint8_t TRIG_PIN = GPIO5;
const uint8_t ECHO_PIN = GPIO6;
const uint32_t ECHO_TIMEOUT_US = 30000;
const uint32_t MIN_RANGE_PULSE_US = 116;   // 20 mm
const uint32_t MAX_RANGE_PULSE_US = 23200; // 4000 mm
const uint32_t MAX_ECHO_POLLS = 60000;     // bounds wait if clock stalls or runs back
const uint32_t MAX_CLOCK_GAP_US = 500;     // CubeCell micros() spike is ~1000 us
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

// CubeCell 1.5.0 micros() reads SysTick, divides, then reads the 1 ms counter.
// A tick in between makes one reading ~1000 us too high, so the next reading
// appears to jump back (CubeCell-Arduino issue 287). Confirm each timestamp
// with a second reading, matching LocalFillSensor/SensorLogic.h.
bool stableTime(uint32_t &time) {
  for (uint8_t tries = 0; tries < 4; ++tries) {
    time = micros();
    if ((uint32_t)(micros() - time) < MAX_CLOCK_GAP_US) return true;
  }
  return false;
}

// Bounded by time and poll count; never drives the Echo pin.
// Signed differences stay correct across the 32-bit wrap and treat a small
// backward jump as negative rather than a huge elapsed time.
bool waitForEcho(uint8_t level, uint32_t start, int32_t *minElapsed) {
  int32_t previous = 0;
  int32_t confirmed = 0;
  for (uint32_t polls = 0; polls < MAX_ECHO_POLLS; ++polls) {
    if (digitalRead(ECHO_PIN) == level) {
      if (minElapsed) *minElapsed = confirmed;
      return true;
    }
    const int32_t elapsed = (int32_t)(micros() - start);
    if (minElapsed && elapsed < confirmed) return false;
    // A spike lasts one reading, so trust only the lower of two in a row.
    const int32_t lower = elapsed < previous ? elapsed : previous;
    if (lower >= (int32_t)ECHO_TIMEOUT_US) return false;
    if (lower > confirmed) confirmed = lower;
    previous = elapsed;
  }
  return false;
}

int pulseToMm(uint32_t pulseUs) {
  // Nominal room-temperature conversion; no temperature compensation.
  if (pulseUs < MIN_RANGE_PULSE_US || pulseUs > MAX_RANGE_PULSE_US) return -1;
  return (int)((pulseUs * 10UL + 29UL) / 58UL);
}

int measureMillimeters() {
  uint32_t start = 0, end = 0;
  int32_t minElapsed = 0;
  if (!stableTime(start) || !waitForEcho(LOW, start, 0)) return -1;
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(3);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(12);
  digitalWrite(TRIG_PIN, LOW);
  if (!stableTime(start) || !waitForEcho(HIGH, start, 0)) return -1;
  if (!stableTime(start) || !waitForEcho(LOW, start, &minElapsed) ||
      !stableTime(end)) return -1;
  const uint32_t duration = end - start;
  if ((int32_t)duration < minElapsed) return -1; // clock moved back at the end
  return pulseToMm(duration);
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
