#ifndef LOCAL_FILL_CONFIG_H
#define LOCAL_FILL_CONFIG_H

// Bin distances from the front of the sensor. Normally set these with the USER
// button (hold it while the screen is on); that calibration is kept in flash
// and takes priority over the three values below.
const int EMPTY_DISTANCE_MM = 1000;
const int FULL_DISTANCE_MM = 100;
const bool BIN_CALIBRATED = false; // true only after measuring both distances above
const bool USE_SAVED_CALIBRATION = true; // false: ignore flash, use the values above

// Power. true keeps the screen, boost and sensor on (USB power, bench tests).
const bool ALWAYS_ON = false;
const uint32_t BACKGROUND_INTERVAL_MS = 600000; // screen-off reading every 10 min
const uint32_t DISPLAY_ON_MS = 30000;  // screen time after the last button press
const uint32_t REPORT_INTERVAL_MS = 2000; // live readings while the screen is on
const uint32_t SENSOR_SETTLE_MS = 1000; // after each Vext power-up
const uint32_t FULL_FLASH_MS = 1500; // show screen after a FULL background reading; 0 = never

const uint16_t LOW_BATTERY_MV = 3500; // advisory; not a battery protection circuit
const int FULL_ALERT_PERCENT = 85;
const int FULL_ALERT_CLEAR_PERCENT = 80;
const uint8_t FULL_ALERT_HOLD_CYCLES = 3; // readings without echo before FULL is dropped

// USER button and on-screen calibration.
const uint32_t BUTTON_DEBOUNCE_MS = 30;
const uint32_t BUTTON_LONG_PRESS_MS = 2000;
const uint32_t CALIBRATION_TIMEOUT_MS = 60000; // without a press: cancel, save nothing
const uint32_t CALIBRATION_CAPTURE_DELAY_MS = 2000; // time to move your hand away
const int CALIBRATION_MIN_SPAN_MM = 100; // smallest accepted empty-to-full difference
const int CALIBRATION_TOLERANCE_MM = 20; // 4 of 5 samples must agree this closely

typedef char ValidBinCalibration[
  EMPTY_DISTANCE_MM > FULL_DISTANCE_MM && FULL_DISTANCE_MM >= 20 &&
  EMPTY_DISTANCE_MM <= 4000 ? 1 : -1];
typedef char ValidReportInterval[REPORT_INTERVAL_MS >= 1000 ? 1 : -1];
typedef char ValidAlertThresholds[
  FULL_ALERT_CLEAR_PERCENT >= 0 && FULL_ALERT_CLEAR_PERCENT < FULL_ALERT_PERCENT &&
  FULL_ALERT_PERCENT <= 100 ? 1 : -1];
// The vendor timer is limited to about 36 hours.
typedef char ValidBackgroundInterval[
  BACKGROUND_INTERVAL_MS >= 10000 && BACKGROUND_INTERVAL_MS <= 86400000 ? 1 : -1];
typedef char ValidDisplayTime[
  DISPLAY_ON_MS >= 5000 && DISPLAY_ON_MS >= REPORT_INTERVAL_MS &&
  DISPLAY_ON_MS <= 3600000 ? 1 : -1];
typedef char ValidSettleTime[
  SENSOR_SETTLE_MS >= 200 && SENSOR_SETTLE_MS <= 5000 ? 1 : -1];
typedef char ValidFullFlash[FULL_FLASH_MS <= 10000 ? 1 : -1];
typedef char ValidButtonTimes[
  BUTTON_DEBOUNCE_MS >= 10 && BUTTON_DEBOUNCE_MS <= 100 &&
  BUTTON_LONG_PRESS_MS >= 1000 && BUTTON_LONG_PRESS_MS <= 10000 ? 1 : -1];
typedef char ValidCalibrationLimits[
  CALIBRATION_TIMEOUT_MS >= 10000 && CALIBRATION_TIMEOUT_MS <= 600000 &&
  CALIBRATION_CAPTURE_DELAY_MS <= 10000 && CALIBRATION_MIN_SPAN_MM >= 50 &&
  CALIBRATION_MIN_SPAN_MM <= 2000 && CALIBRATION_TOLERANCE_MM >= 5 &&
  CALIBRATION_TOLERANCE_MM * 2 < CALIBRATION_MIN_SPAN_MM ? 1 : -1];

#endif
