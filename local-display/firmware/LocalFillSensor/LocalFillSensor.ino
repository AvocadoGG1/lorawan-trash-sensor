// Functional local-display build for HTCC-AB02. See LOCAL_BUILD_GUIDE.md.
// No LoRaWAN setup, radio transmission or original firmware required.
// The vendor core already puts the unused radio to sleep before setup().
#include <Arduino.h>
#include "HT_SH1107Wire.h"
#include "Config.h"
#include "SensorLogic.h"
#include "DeviceLogic.h"

const uint8_t TRIG_PIN = GPIO5;
const uint8_t ECHO_PIN = GPIO6;
const uint8_t OLED_RESET_PIN = GPIO10;
SH1107Wire display(0x3c, 500000, SDA, SCL, GEOMETRY_128_64, OLED_RESET_PIN);

struct SensorIO {
  uint32_t timeUs() { return micros(); }
  bool echoHigh() { return digitalRead(ECHO_PIN) == HIGH; }
  void trigger(bool high) { digitalWrite(TRIG_PIN, high ? HIGH : LOW); }
  void pauseUs(uint16_t us) { delayMicroseconds(us); }
} sensorIO;

struct Reading {
  int samples[5];
  uint8_t valid;
  int distance; // mm, NoEcho or TooClose
} reading;

// Active calibration: a saved record, otherwise the Config.h values.
int emptyMm = EMPTY_DISTANCE_MM;
int fullMm = FULL_DISTANCE_MM;
bool calibrated = BIN_CALIBRATED;

FillSensor::FullAlertState fullAlert = { false, 0 };
FillSensor::ButtonState button;
uint8_t buttonEvents = 0; // ButtonEvent bits seen but not yet handled
bool screenAwake = false; // user is looking: live readings
bool screenReady = false; // OLED initialised
uint32_t lastActivity = 0;
uint32_t lastReading = 0;
uint32_t sequenceNumber = 0;

TimerEvent_t wakeTimer;
volatile bool timerFired = false;
volatile bool buttonEdge = false;
void onWakeTimer() { timerFired = true; }
void onButtonEdge() { buttonEdge = true; }

// ---- Button --------------------------------------------------------------
// USER_KEY is active low with an external 10k pull-up. While awake it is polled
// here; its interrupt is attached only around sleep. That matters because
// getBatteryVoltage() drives the same pin low (it is also VBAT_ADC_CTL), and
// because the vendor GPIO interrupt steps micros() in the middle of a ping.
void pollDelay(uint32_t ms) {
  const uint32_t start = millis();
  do {
    buttonEvents |= FillSensor::updateButton(button, digitalRead(USER_KEY) == LOW,
      millis(), BUTTON_DEBOUNCE_MS, BUTTON_LONG_PRESS_MS);
    delay(1);
  } while (FillSensor::remainingMs(millis(), start, ms) > 0);
}

uint8_t takeButtonEvents() {
  const uint8_t events = buttonEvents;
  buttonEvents = 0;
  return events;
}

uint16_t readBatteryMv() {
  const uint16_t mv = getBatteryVoltage(); // drives USER_KEY low; not polled now
  pinMode(USER_KEY, INPUT);
  delay(5); // let the pull-up restore the line before the next poll
  return mv;
}

// ---- Power ---------------------------------------------------------------
// Never call pinMode(Vext, OUTPUT) here: it drives the pin low, which turns the
// rail on. The vendor core already made it an output, switched off, at boot.
void powerUp() {
  digitalWrite(TRIG_PIN, LOW);
  pinMode(ECHO_PIN, INPUT);
  pinMode(OLED_RESET_PIN, OUTPUT); // drives low: OLED held in reset until used
  digitalWrite(Vext, LOW); // Powers OLED and external 3.3 V -> 5 V boost.
}

void startScreen() {
  if (screenReady) return;
  delay(100); // OLED supply
  screenReady = display.init();
  display.setTextAlignment(TEXT_ALIGN_LEFT);
  display.setFont(ArialMT_Plain_10);
}

void powerDown() {
  if (screenReady) display.stop(); // frees buffers; releases I2C and OLED reset
  screenReady = false;
  pinMode(OLED_RESET_PIN, ANALOG);
  digitalWrite(TRIG_PIN, LOW);  // never drive the unpowered buffer high
  pinMode(ECHO_PIN, ANALOG);    // high impedance; the divider holds it at GND
  digitalWrite(Vext, HIGH);     // OLED, boost, sensor and buffer off
}

// Sleeps until `intervalMs` after `since`. Returns true for a real button press.
bool sleepUntil(uint32_t since, uint32_t intervalMs) {
  Serial.flush();
  delay(2); // flush() leaves the last byte in the shift register
  bool pressed = false;
  uint32_t left;
  buttonEdge = false;
  attachInterrupt(USER_KEY, onButtonEdge, FALLING);
  while (!pressed && (left = FillSensor::remainingMs(millis(), since, intervalMs)) > 0) {
    // button.down here means it has been held since before sleep: a jammed
    // button must not keep the device awake, so only a new edge counts.
    if (buttonEdge || (!button.down && digitalRead(USER_KEY) == LOW)) {
      buttonEdge = false;
      button = FillSensor::ButtonState();
      buttonEvents = 0;
      pollDelay(3 * BUTTON_DEBOUNCE_MS);
      pressed = (buttonEvents & FillSensor::ButtonDown) != 0;
      continue;
    }
    timerFired = false;
    TimerSetValue(&wakeTimer, left);
    TimerStart(&wakeTimer);
    // With interrupts masked, a press or timeout after this check stays pending
    // and makes the sleep instruction return at once, so it cannot be lost.
    const uint8_t saved = CyEnterCriticalSection();
    if (!timerFired && !buttonEdge && (button.down || digitalRead(USER_KEY) == HIGH))
      lowPowerHandler();
    CyExitCriticalSection(saved);
    TimerStop(&wakeTimer);
  }
  detachInterrupt(USER_KEY);
  return pressed;
}

// ---- Calibration storage -------------------------------------------------
// User-flash rows 0 and 1 (the rows the vendor EEPROM library uses). Row 3 holds
// the board licence and must not be touched.
uint32_t slotAddress(uint8_t slot) {
  return CY_SFLASH_USERBASE + (uint32_t)CY_FLASH_SIZEOF_ROW * slot;
}

int8_t readSavedCalibration(FillSensor::CalibrationRecord &record) {
  uint8_t slots[2][FillSensor::CalibrationBytes];
  for (uint8_t i = 0; i < 2; ++i)
    FLASH_read_at(slotAddress(i), slots[i], FillSensor::CalibrationBytes);
  return FillSensor::newestCalibration(slots[0], slots[1], record);
}

void loadCalibration() {
  FillSensor::CalibrationRecord record;
  if (!USE_SAVED_CALIBRATION || readSavedCalibration(record) < 0) return;
  emptyMm = record.emptyMm;
  fullMm = record.fullMm;
  calibrated = true;
}

// Writes the slot not in use, then trusts only what reads back from flash:
// FLASH_update() returns 0 even when the row write fails.
bool saveCalibration(int newEmpty, int newFull) {
  FillSensor::CalibrationRecord record;
  const int8_t current = readSavedCalibration(record);
  if (current < 0 || record.emptyMm != newEmpty || record.fullMm != newFull) {
    record.sequence = current < 0 ? 1 : record.sequence + 1;
    record.emptyMm = newEmpty;
    record.fullMm = newFull;
    uint8_t bytes[FillSensor::CalibrationBytes];
    FillSensor::encodeCalibration(record, bytes);
    FLASH_update(slotAddress(current == 0 ? 1 : 0), bytes, sizeof(bytes));
  }
  return readSavedCalibration(record) >= 0 &&
         record.emptyMm == newEmpty && record.fullMm == newFull;
}

// ---- Measuring and drawing -----------------------------------------------
void measure() {
  for (uint8_t i = 0; i < 5; ++i) {
    reading.samples[i] = FillSensor::measureMm(sensorIO);
    pollDelay(70);
  }
  reading.distance = FillSensor::medianMm(reading.samples, 5, reading.valid);
}

String gapText() {
  if (reading.distance == FillSensor::TooClose) return "Closer than 2 cm";
  if (reading.distance < 0) return "No reliable echo";
  return "Gap: " + String(reading.distance) + " mm";
}

void takeReading() {
  lastReading = millis();
  measure();
  const int distance = reading.distance;
  const bool tooClose = distance == FillSensor::TooClose;
  const int fill = FillSensor::fillPercent(distance, emptyMm, fullMm, calibrated);
  const bool full = FillSensor::updateFullAlert(fullAlert, distance, fill, calibrated,
    FULL_ALERT_PERCENT, FULL_ALERT_CLEAR_PERCENT, FULL_ALERT_HOLD_CYCLES);
  const uint16_t batteryMv = readBatteryMv();
  const bool lowBattery = batteryMv > 2000 && batteryMv < LOW_BATTERY_MV;

  Serial.print(sequenceNumber++);
  Serial.print(','); Serial.print(distance);
  Serial.print(','); Serial.print(fill);
  Serial.print(','); Serial.print(batteryMv);
  Serial.print(','); Serial.print(reading.valid);
  Serial.print(',');
  Serial.println(tooClose ? "TOO_CLOSE" : distance < 0 ? "NO_ECHO" :
                 !calibrated ? "CALIBRATE" : full ? "FULL" : "OK");

  if (!screenAwake && full && FULL_FLASH_MS > 0) startScreen();
  if (!screenReady) return;
  display.clear();
  display.setFont(ArialMT_Plain_10);
  display.drawString(0, 0, lowBattery ? "BIN FILL - CHARGE" :
                     calibrated ? "BIN FILL" : "Hold USER to calibrate");
  display.setTextAlignment(TEXT_ALIGN_RIGHT);
  display.drawString(127, 20, tooClose ? (full ? "FULL" : "BLOCKED?") :
                     distance < 0 ? (full ? "was FULL" : "NO ECHO") :
                     !calibrated ? "CALIBRATE" : full ? "FULL" : "OK");
  display.setTextAlignment(TEXT_ALIGN_LEFT);
  display.setFont(ArialMT_Plain_24);
  display.drawString(0, 10, tooClose ? String("<2 cm") :
                     fill < 0 ? String("--%") : String(fill) + "%");
  display.setFont(ArialMT_Plain_10);
  display.drawString(0, 38, tooClose ? String("Full or sensor blocked") : gapText());
  char bottom[32];
  snprintf(bottom, sizeof(bottom), "VBAT %u.%02u V   %u/5",
           (unsigned)(batteryMv / 1000), (unsigned)((batteryMv % 1000) / 10),
           (unsigned)reading.valid);
  display.drawString(0, 51, String(bottom));
  display.display();
}

void showText(const String &a, const String &b, const String &c,
              const String &d, const String &e) {
  if (!screenReady) return;
  display.clear();
  display.setFont(ArialMT_Plain_10);
  display.drawString(0, 0, a);
  display.drawString(0, 13, b);
  display.drawString(0, 26, c);
  display.drawString(0, 39, d);
  display.drawString(0, 52, e);
  display.display();
}

void runCalibration() {
  using namespace FillSensor;
  CalibrationFlow flow(millis());
  takeButtonEvents();
  while (flow.step < CalSave) {
    if (flow.step == CalReview) {
      showText("SAVE CALIBRATION?", "Empty gap: " + String(flow.emptyMm) + " mm",
               "Full gap: " + String(flow.fullMm) + " mm", "", "Press=save  Hold=cancel");
      pollDelay(100);
    } else {
      measure();
      showText(flow.step == CalEmpty ? "1/2 EMPTY BIN" : "2/2 FULL LINE",
               flow.step == CalEmpty ? "Empty the bin" : "Put target at full line",
               gapText(),
               flow.error == CalUnsteady ? "Not steady - try again" :
               flow.error == CalSpan ? "Empty/full too similar" : "",
               "Press=set  Hold=cancel");
    }
    uint8_t events = takeButtonEvents();
    int steady = -1;
    if ((events & ButtonShort) && flow.step != CalReview) {
      showText("MEASURING", "Keep clear of sensor", "", "", "");
      pollDelay(CALIBRATION_CAPTURE_DELAY_MS);
      measure(); // fresh samples, not the ones taken before the press
      steady = steadyMm(reading.samples, 5, reading.distance, CALIBRATION_TOLERANCE_MM);
      events |= takeButtonEvents() & ButtonLong; // a hold meanwhile still cancels
    }
    advanceCalibration(flow, (events & ButtonShort) != 0, (events & ButtonLong) != 0,
                       steady, millis(), CALIBRATION_TIMEOUT_MS, CALIBRATION_MIN_SPAN_MM);
  }

  const char *result = flow.step == CalTimedOut ? "Timed out" : "Cancelled";
  bool saved = false;
  if (flow.step == CalSave) {
    saved = saveCalibration(flow.emptyMm, flow.fullMm);
    result = saved ? "SAVED" : "SAVE FAILED";
    if (saved) {
      emptyMm = flow.emptyMm;
      fullMm = flow.fullMm;
      calibrated = true;
      fullAlert.full = false;
      fullAlert.unknownCycles = 0;
    }
  }
  Serial.print("# calibration: "); Serial.print(result);
  Serial.print(" empty_mm="); Serial.print(emptyMm);
  Serial.print(" full_mm="); Serial.println(fullMm);
  showText("CALIBRATION", result, saved ? "Verified in flash" : "Nothing changed",
           saved && !USE_SAVED_CALIBRATION ? "Config.h ignores it on reset" : "", "");
  pollDelay(2500);
  takeButtonEvents();
}

// ---- Main ----------------------------------------------------------------
void wakeScreen() {
  screenAwake = true;
  startScreen();
  lastActivity = millis();
}

void settleSensor(uint32_t poweredAt) {
  while (FillSensor::remainingMs(millis(), poweredAt, SENSOR_SETTLE_MS) > 0) pollDelay(1);
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT); // drives low
  pinMode(USER_KEY, INPUT);
  TimerInit(&wakeTimer, onWakeTimer);
  loadCalibration();
  powerUp();
  const uint32_t poweredAt = millis();
  wakeScreen();
  showText("BIN FILL", "Starting sensor...", "", "", "");
  settleSensor(poweredAt);
  Serial.println("# LocalFillSensor v2: local display; no RF; VBAT is not charge %");
  Serial.print("# calibrated="); Serial.print(calibrated ? 1 : 0);
  Serial.print(" empty_mm="); Serial.print(emptyMm);
  Serial.print(" full_mm="); Serial.println(fullMm);
  Serial.println("sequence,distance_mm,fill_percent,battery_mv,valid_samples,status");
  lastReading = millis() - REPORT_INTERVAL_MS;
}

void backgroundCycle() {
  const bool pressed = sleepUntil(lastReading, BACKGROUND_INTERVAL_MS);
  buttonEvents = 0; // the wake press itself is not a command, but may become a hold
  powerUp();
  const uint32_t poweredAt = millis();
  if (pressed) {
    wakeScreen();
    showText("BIN FILL", "Starting sensor...", "", "", "");
    settleSensor(poweredAt);
    lastReading = millis() - REPORT_INTERVAL_MS;
    return;
  }
  settleSensor(poweredAt);
  takeReading(); // also shows the screen if FULL and FULL_FLASH_MS is not 0
  if (screenReady) pollDelay(FULL_FLASH_MS);
  if (buttonEvents & FillSensor::ButtonDown) wakeScreen();
  else powerDown();
}

void loop() {
  if (!screenAwake) {
    backgroundCycle();
    return;
  }
  const uint8_t events = takeButtonEvents();
  if (events) lastActivity = millis();
  switch (FillSensor::awakeAction(ALWAYS_ON, (events & FillSensor::ButtonLong) != 0,
                                  millis(), lastActivity, DISPLAY_ON_MS,
                                  lastReading, REPORT_INTERVAL_MS)) {
    case FillSensor::AwakeCalibrate:
      runCalibration();
      lastActivity = millis();
      lastReading = millis() - REPORT_INTERVAL_MS;
      break;
    case FillSensor::AwakeRead:
      takeReading();
      break;
    case FillSensor::AwakeSleep:
      screenAwake = false;
      powerDown();
      break;
    default:
      pollDelay(5);
  }
}
