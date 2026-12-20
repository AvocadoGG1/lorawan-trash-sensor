/*
 * BenchTestRAK3172 - serial logging for bench and environmental tests on
 * the rev A board. It does not join LoRaWAN and never transmits.
 * The production sketch in firmware/TrashSensorRAK3172/ is unchanged; flash
 * it again when the test is done.
 *
 * Pick a mode below, compile, upload over J6 and open the port at 115200:
 *
 *   BENCH_MODE = 1 probe log (issues #5, #7). The sensor rail stays on and
 *                 every A02YYUW frame is printed as one CSV row, with the
 *                 board temperature and the distance after the production
 *                 firmware's temperature correction:
 *                   ms,raw_hex,checksum_ok,dist_mm,board_c,comp_mm
 *
 *   BENCH_MODE = 2 temperature log (issues #5, #14). Every LOG_INTERVAL_S
 *                 the rail is switched on just long enough to read the
 *                 TMP1075, then off again:
 *                   ms,board_c,batt_mv,ext_power
 *
 * Lines that start with '#' are comments. tools/bench_log.py reads the
 * output directly, including lines copied from the Arduino serial monitor:
 *   python tools/bench_log.py frames probe.csv
 *   python tools/bench_log.py temp templog.csv --start 2027-07-01T06:00
 *
 * Build (same core and board as the production firmware):
 *   arduino-cli compile -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard firmware/BenchTestRAK3172
 *
 * Pins and conversions are copied from firmware/TrashSensorRAK3172. Keep
 * them in step if the board changes.
 */

#include "battery.h"

static const int BENCH_MODE = 1;     // 1 = probe log, 2 = temperature log
#define LOG_INTERVAL_S      60        // mode 2: seconds between temperature readings
#define STATUS_INTERVAL_MS  10000     // mode 1: how often to print a battery comment line

// ---------------------------------------------- copied from production ----
#define PIN_SENS_EN   PA8             // high = sensor rail (+3V3_SW) on
#define PIN_PGOOD_N   PA9             // low = USB or solar power present (open drain)
#define PIN_LED       PA1             // status LED, active high
#define PIN_VBAT      PB3             // battery / 2
#define PIN_SENSOR_TX PB6             // UART1 TX -> sensor RX
#define PIN_SENSOR_RX PB7             // UART1 RX <- sensor TX
#define PIN_SDA       PA11
#define PIN_SCL       PA12

#define SENSOR_ASSUMED_TEMP_C  20.0f
#define TMP1075_ADDR           0x48
#define VDD_NOMINAL_MV         3300UL   // used only if the VREFINT reading is unusable
#define BATT_SAMPLES           4
#define ADC_PIN_VREFINT        254      // UDRV_ADC_CHANNEL_VREFINT (RUI3 udrv_adc.h)
#define VREFINT_CAL_ADDR       0x1FFF75AAUL

static bool readTemperature(float &tempC)
{
  Wire.beginTransmission(TMP1075_ADDR);
  Wire.write((uint8_t)0x00);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom((uint8_t)TMP1075_ADDR, (uint8_t)2) != 2) return false;
  uint8_t hi = Wire.read();
  uint8_t lo = Wire.read();
  int16_t raw = (int16_t)((hi << 8) | lo);
  float t = (raw >> 4) * 0.0625f;
  if (t <= -55.0f || t >= 125.0f) return false;
  tempC = t;
  return true;
}

static uint16_t readBatteryMv()
{
  uint32_t vref = 0, sense = 0;
  for (uint8_t i = 0; i < BATT_SAMPLES; i++) {
    vref += analogRead(ADC_PIN_VREFINT);
    sense += analogRead(PIN_VBAT);
  }
  uint16_t cal = *(const volatile uint16_t *)VREFINT_CAL_ADDR;
  uint32_t vdda = vddaFromVrefint(vref, BATT_SAMPLES, cal);
  if (vdda == 0) vdda = VDD_NOMINAL_MV;
  return batteryMvFromAdc(sense, BATT_SAMPLES, vdda);
}

static bool externalPower()
{
  pinMode(PIN_PGOOD_N, INPUT_PULLUP);
  delay(2);
  bool present = digitalRead(PIN_PGOOD_N) == LOW;
  pinMode(PIN_PGOOD_N, INPUT);
  return present;
}

// ------------------------------------------------------------- helpers ----
// Prints a value with two decimals without relying on float printf.
static void printCenti(float v)
{
  int32_t c = (int32_t)(v * 100.0f + (v < 0 ? -0.5f : 0.5f));
  if (c < 0) { Serial.print("-"); c = -c; }
  Serial.printf("%ld.%02ld", (long)(c / 100), (long)(c % 100));
}

static void blink()
{
  digitalWrite(PIN_LED, HIGH);
  delay(10);
  digitalWrite(PIN_LED, LOW);
}

// ------------------------------------------------------- mode 1: probe ----
static uint8_t frame[4];
static uint8_t frameLen = 0;
static float lastTemp = SENSOR_ASSUMED_TEMP_C;
static bool lastTempOk = false;
static uint32_t lastTempMs = 0, lastStatusMs = 0;

static void resyncFrame()
{
  for (uint8_t i = 1; i < sizeof(frame); i++) {
    if (frame[i] == 0xFF) {
      uint8_t n = (uint8_t)(sizeof(frame) - i);
      for (uint8_t j = 0; j < n; j++) frame[j] = frame[i + j];
      frameLen = n;
      return;
    }
  }
  frameLen = 0;
}

static bool printFrame()
{
  uint16_t mm = ((uint16_t)frame[1] << 8) | frame[2];
  bool ok = (uint8_t)(frame[0] + frame[1] + frame[2]) == frame[3];
  Serial.printf("%lu,%02X %02X %02X %02X,%d,%u,", (unsigned long)millis(),
                frame[0], frame[1], frame[2], frame[3], ok ? 1 : 0, mm);
  if (lastTempOk) printCenti(lastTemp);
  Serial.print(",");
  if (ok && lastTempOk) {
    float comp = mm * (331.3f + 0.606f * lastTemp) / (331.3f + 0.606f * SENSOR_ASSUMED_TEMP_C);
    Serial.printf("%u", (unsigned)(comp + 0.5f));
  }
  Serial.print("\r\n");
  blink();
  return ok && mm <= 4500;
}

static void setupProbe()
{
  digitalWrite(PIN_SENS_EN, HIGH);
  Wire.begin();
  Serial1.begin(9600, RAK_CUSTOM_MODE);       // TX idles high: the probe sends its processed value
  delay(300);
  Serial.println("# BenchTestRAK3172 probe log: rail on, raw A02YYUW frames");
  Serial.println("ms,raw_hex,checksum_ok,dist_mm,board_c,comp_mm");
}

static void loopProbe()
{
  uint32_t now = millis();
  if (now - lastTempMs >= 1000 || lastTempMs == 0) {
    lastTempOk = readTemperature(lastTemp);
    lastTempMs = now;
  }
  if (now - lastStatusMs >= STATUS_INTERVAL_MS) {
    lastStatusMs = now;
    Serial.printf("# batt_mv=%u ext_power=%d temp_ok=%d\r\n",
                  readBatteryMv(), externalPower() ? 1 : 0, lastTempOk ? 1 : 0);
  }
  while (Serial1.available()) {
    uint8_t b = Serial1.read();
    if (frameLen == 0 && b != 0xFF) continue;  // wait for a frame start
    frame[frameLen++] = b;
    if (frameLen == 4) {
      if (printFrame()) frameLen = 0;
      else resyncFrame();
    }
  }
  delay(2);
}

// ------------------------------------------------- mode 2: temperature ----
static void setupTemp()
{
  digitalWrite(PIN_SENS_EN, LOW);
  Serial.printf("# BenchTestRAK3172 temperature log every %d s\r\n", LOG_INTERVAL_S);
  Serial.println("ms,board_c,batt_mv,ext_power");
}

static void loopTemp()
{
  uint32_t started = millis();
  digitalWrite(PIN_SENS_EN, HIGH);
  Wire.begin();
  delay(100);                                 // TMP1075 needs one conversion after power-up
  float tempC = 0;
  bool ok = readTemperature(tempC);
  Wire.end();
  pinMode(PIN_SDA, INPUT);
  pinMode(PIN_SCL, INPUT);
  digitalWrite(PIN_SENS_EN, LOW);

  Serial.printf("%lu,", (unsigned long)started);
  if (ok) printCenti(tempC);
  Serial.printf(",%u,%d\r\n", readBatteryMv(), externalPower() ? 1 : 0);
  blink();

  uint32_t spent = millis() - started;
  uint32_t wait = LOG_INTERVAL_S * 1000UL;
  delay(spent < wait ? wait - spent : 0);
}

// ---------------------------------------------------------------- main ----
void setup()
{
  pinMode(PIN_SENS_EN, OUTPUT);
  digitalWrite(PIN_SENS_EN, LOW);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  pinMode(PIN_SENSOR_TX, INPUT);
  pinMode(PIN_SENSOR_RX, INPUT);

  Serial.begin(115200, RAK_AT_MODE);          // UART2 on J6; AT commands still work for re-flashing
  delay(500);
  analogReadResolution(12);
  if (BENCH_MODE == 1) setupProbe(); else setupTemp();
}

void loop()
{
  if (BENCH_MODE == 1) loopProbe(); else loopTemp();
}
