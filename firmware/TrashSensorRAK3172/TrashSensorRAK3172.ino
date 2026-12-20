/*
 * RecyKOOL trash-bin fill sensor - firmware for the rev A board
 * (RAKwireless RAK3172, STM32WLE5, RUI3 Arduino core).
 *
 * The node hangs above the bins, looking down. Every cycle it:
 *   1. switches the sensor rail on (SENS_EN)
 *   2. reads the board temperature (TMP1075) for the speed of sound
 *   3. reads several A02YYUW ultrasonic frames and keeps the median
 *   4. releases the sensor UART and I2C pins and switches the rail off
 *   5. reads the battery voltage and whether USB or solar power is present
 *   6. sends distance, fill %, battery, temperature and status flags
 *   7. picks the next interval (faster when nearly full, never faster on
 *      low battery, never so fast that the daily airtime budget is exceeded)
 *      and sleeps
 *
 * Build:
 *   arduino-cli compile -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard firmware/TrashSensorRAK3172
 *
 * LoRaWAN: US915 sub-band 2, OTAA, class A, unconfirmed uplinks, ADR on.
 * Join retries back off to stay inside the LoRaWAN join duty cycle, and a
 * LinkCheckReq every LINK_CHECK_EVERY uplinks detects a lost session, after
 * which the node joins again (lorawan_link.h).
 * Keys: either fill in the three OTAA_ lines below, or leave them at zero
 * and set the keys once over the J6 serial port (115200 baud):
 *   AT+DEVEUI=...   AT+APPEUI=...   AT+APPKEY=...   then ATZ
 * The module keeps them in flash, so the prebuilt binary works unchanged.
 *
 * Uplink, port 2, 8 bytes (same layout as the CubeCell firmware):
 *   [0..1] distance mm   (uint16 BE, 0 = no echo)
 *   [2]    fill %        (0-100, 255 = unknown)
 *   [3..4] battery mV    (uint16 BE)
 *   [5]    flags         bit0 low battery, bit1 lid open (not used on this
 *                        board), bit2 no echo, bit3 temperature valid,
 *                        bit4 lid closed, bit5 USB or solar power present
 *   [6..7] temperature   (int16 BE, 0.1 C)
 *
 * Downlinks, 2 bytes big-endian each. They are saved to flash.
 *   port 3  uplink interval in minutes (5-1440)
 *   port 4  distance to the bottom of the empty bin, mm; or 4 bytes:
 *           empty then full, checked together
 *   port 5  distance to the closed lid, mm (0 = lid check off)
 *   port 6  distance at which the bin counts as 100 % full, mm
 * After a downlink, and once after joining, the node sends a settings report
 * on port 7: the result of the last downlink and the settings in use
 * (layout in measurement.h, docs/payloads.md).
 */

#include "measurement.h"
#include "lorawan_link.h"
#include "battery.h"

// ------------------------------------------------------------ LoRaWAN ----
// MSB first, exactly as the network console shows them. All zero = keep
// the keys already stored in the module.
#define OTAA_DEVEUI { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define OTAA_APPEUI { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define OTAA_APPKEY { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, \
                      0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define US915_SUBBAND_MASK  0x0002    // sub-band 2 (channels 8-15): Helium and most private gateways
#define UPLINK_PORT         2
// Join retries back off (10 min, then hourly, then every 6 h; lorawan_link.h).
// Every LINK_CHECK_EVERY uplinks one carries a LinkCheckReq; after
// LINK_CHECK_MAX_MISSED unanswered checks in a row the node joins again.
#define LINK_CHECK_EVERY       16     // 4 h at the 15 min interval
#define LINK_CHECK_MAX_MISSED  3

// ---------------------------------------------------------------- pins ----
// Module pin use is listed in hardware/gen/design.py.
#define PIN_SENS_EN   PA8             // high = sensor rail (+3V3_SW) on
#define PIN_PGOOD_N   PA9             // low = USB or solar power present (open drain)
#define PIN_LED       PA1             // status LED, active high
#define PIN_VBAT      PB3             // battery / 2
#define PIN_SENSOR_TX PB6             // UART1 TX -> sensor RX
#define PIN_SENSOR_RX PB7             // UART1 RX <- sensor TX
#define PIN_SDA       PA11
#define PIN_SCL       PA12

// ------------------------------------------------------------- settings ----
#define TX_INTERVAL_MIN      15       // normal uplink interval
// FULL_INTERVAL_MIN, LOWBAT_INTERVAL_MIN and the airtime budget: measurement.h
#define REPORT_DELAY_MS      30000UL  // downlink -> settings report
#define LOW_BATT_MV          3500

#define EMPTY_DEPTH_MM       900      // sensor to the bottom of the empty bin
#define FULL_DEPTH_MM        100      // sensor to the trash when the bin is full
#define LID_DISTANCE_MM      0        // sensor to the closed lid, 0 = lid check off

#define N_SAMPLES            5        // frames per measurement (median is used)
#define SENSOR_WARMUP_MS     300      // rail on -> first read
#define SENSOR_TIMEOUT_MS    2500     // give up waiting for frames after this

// The A02YYUW converts echo time to distance itself. This firmware assumes
// it does so with the speed of sound at SENSOR_ASSUMED_TEMP_C and rescales
// to the measured temperature. That assumption is not confirmed by the
// sensor's documentation; set TEMP_CORRECTION to 0 to send the raw distance.
#define TEMP_CORRECTION        1
#define SENSOR_ASSUMED_TEMP_C  20.0f

#define TMP1075_ADDR         0x48
#define VDD_NOMINAL_MV       3300UL   // used only if the VREFINT reading is unusable
#define BATT_SAMPLES         4
// RUI3 analogRead() passes the pin to udrv_adc_read(), which maps
// UDRV_ADC_CHANNEL_VREFINT (254, udrv_adc.h) to ADC_CHANNEL_VREFINT
// (rak-stm32-rui v4.3.0: cores/STM32WLE/component/udrv/adc/udrv_adc.h,
// component/core/mcu/stm32wle5xx/uhal/uhal_adc.c).
#define ADC_PIN_VREFINT      254
// VREFINT_CAL: 12-bit VREFINT reading at VDDA = 3.3 V, 30 C, written by ST
// (STM32CubeWL stm32wlxx_ll_adc.h, VREFINT_CAL_ADDR).
#define VREFINT_CAL_ADDR     0x1FFF75AAUL

// status flags (payload byte 5)
#define FLAG_LOW_BATT    0x01
#define FLAG_LID_OPEN    0x02         // kept for the decoder; never set on this board
#define FLAG_NO_ECHO     0x04
#define FLAG_TEMP_OK     0x08
#define FLAG_LID_CLOSED  0x10
#define FLAG_EXT_POWER   0x20

// ------------------------------------------------- settings kept in flash ----
#define SETTINGS_MAGIC  0x52424B31UL  // "RBK1"
struct Settings {
  uint32_t magic;
  uint16_t intervalMin;
  uint16_t emptyMm;
  uint16_t fullMm;
  uint16_t lidMm;
  uint16_t sum;
};
static Settings cfg;

static uint16_t settingsSum(const Settings &s)
{
  return (uint16_t)(s.magic + (s.magic >> 16) + s.intervalMin + s.emptyMm + s.fullMm + s.lidMm + 0x5A5A);
}

static void loadSettings()
{
  bool ok = api.system.flash.get(0, (uint8_t *)&cfg, sizeof(cfg));
  if (!ok || cfg.magic != SETTINGS_MAGIC || cfg.sum != settingsSum(cfg) || !settingsValid(cfg)) {
    cfg.magic = SETTINGS_MAGIC;
    cfg.intervalMin = TX_INTERVAL_MIN;
    cfg.emptyMm = EMPTY_DEPTH_MM;
    cfg.fullMm = FULL_DEPTH_MM;
    cfg.lidMm = LID_DISTANCE_MM;
  }
}

static void saveSettings()
{
  cfg.sum = settingsSum(cfg);
  api.system.flash.set(0, (uint8_t *)&cfg, sizeof(cfg));
}

// ---------------------------------------------------------- temperature ----
// TMP1075 register 0: 12-bit result, left-justified, 0.0625 C per count.
// The sensor rail must be on. Returns true and sets tempC on success.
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

// -------------------------------------------------------------- sensor ----
// A02YYUW frame, 9600 baud: 0xFF, high byte, low byte, checksum (low 8 bits
// of the sum of the first three). Distance in mm. Fills out[] with up to
// 'want' valid readings and returns how many it got.
static uint8_t readFrames(uint16_t *out, uint8_t want)
{
  uint8_t n = 0;
  A02FrameParser parser;
  uint32_t t0 = millis();
  while (n < want && millis() - t0 < SENSOR_TIMEOUT_MS) {
    if (!Serial1.available()) { delay(2); continue; }
    if (parser.push(Serial1.read(), out[n])) n++;
  }
  return n;
}

// Measures distance (mm, 0 = no echo) and temperature. Returns true if the
// temperature reading is valid.
static bool measure(uint16_t &distMm, float &tempC)
{
  digitalWrite(PIN_SENS_EN, HIGH);
  Wire.begin();
  Serial1.begin(9600, RAK_CUSTOM_MODE);        // TX idles high: sensor sends its filtered value
  delay(SENSOR_WARMUP_MS);
  while (Serial1.available()) Serial1.read();

  tempC = SENSOR_ASSUMED_TEMP_C;
  bool tempOk = readTemperature(tempC);

  uint16_t s[N_SAMPLES];
  uint8_t n = readFrames(s, N_SAMPLES);

  // release the pins before the rail goes off so nothing is back-powered
  Serial1.end();
  Wire.end();
  pinMode(PIN_SENSOR_TX, INPUT);
  pinMode(PIN_SENSOR_RX, INPUT);
  pinMode(PIN_SDA, INPUT);
  pinMode(PIN_SCL, INPUT);
  digitalWrite(PIN_SENS_EN, LOW);

  if (n == 0) { distMm = 0; return tempOk; }

  // insertion sort, then take the median
  for (uint8_t i = 1; i < n; i++) {
    uint16_t v = s[i];
    int8_t j = i - 1;
    while (j >= 0 && s[j] > v) { s[j + 1] = s[j]; j--; }
    s[j + 1] = v;
  }
  float mm = s[n / 2];
#if TEMP_CORRECTION
  if (tempOk)
    mm *= (331.3f + 0.606f * tempC) / (331.3f + 0.606f * SENSOR_ASSUMED_TEMP_C);
#endif
  distMm = (uint16_t)(mm + 0.5f);
  return tempOk;
}

// Battery voltage in mV: VBAT_SENSE is battery / 2 (1M + 1M, 100 nF).
// The ADC reference is VDDA, which follows the battery down once the LDO
// drops out, so VDDA is measured with VREFINT first (battery.h, issue #23).
static uint16_t readBatteryMv()
{
  uint32_t vref = 0, sense = 0;
  for (uint8_t i = 0; i < BATT_SAMPLES; i++) {
    vref += analogRead(ADC_PIN_VREFINT);
    sense += analogRead(PIN_VBAT);
  }
  uint16_t cal = *(const volatile uint16_t *)VREFINT_CAL_ADDR;
  uint32_t vdda = vddaFromVrefint(vref, BATT_SAMPLES, cal);
  if (vdda == 0) {
    Serial.printf("VREFINT unusable (sum %lu, cal %u), assuming VDDA %lu mV\r\n",
                  (unsigned long)vref, cal, (unsigned long)VDD_NOMINAL_MV);
    vdda = VDD_NOMINAL_MV;
  }
  uint16_t mv = batteryMvFromAdc(sense, BATT_SAMPLES, vdda);
  Serial.printf("VDDA=%lu mV\r\n", (unsigned long)vdda);
  return mv;
}

// The charger's PGOOD output is open drain, so it needs the pull-up while read.
static bool externalPower()
{
  pinMode(PIN_PGOOD_N, INPUT_PULLUP);
  delay(2);
  bool present = digitalRead(PIN_PGOOD_N) == LOW;
  pinMode(PIN_PGOOD_N, INPUT);
  return present;
}

// --------------------------------------------------------------- cycle ----
static void armTimer(uint32_t ms)
{
  api.system.timer.stop(RAK_TIMER_0);
  api.system.timer.start(RAK_TIMER_0, ms, NULL);
}

// settings report (port 7) state
static uint8_t lastDownlinkPort = 0;
static uint8_t lastDownlinkResult = DL_NONE;
static bool reportPending = true;              // one report after joining
static ReportLimiter reports;
static uint16_t intervalInUse = TX_INTERVAL_MIN;
static bool lastLowBattery = false;
static uint8_t lastFill = UNKNOWN_FILL;

static void armReportTimer()
{
  api.system.timer.stop(RAK_TIMER_1);
  api.system.timer.start(RAK_TIMER_1, REPORT_DELAY_MS, NULL);
}

static JoinBackoff joinBackoff;
static LinkMonitor linkMon(LINK_CHECK_EVERY, LINK_CHECK_MAX_MISSED);
static bool needJoin = true;                   // cleared by onJoin() on success

// One Join-request now. With auto-join off (2nd argument 0) RUI3 schedules no
// retries of its own (service_lora_schedule_auto_join_retry() in RUI3's
// service_lora.c returns early), so the last two arguments are unused. RUI3's
// MAC also refuses a join that breaks the duty-cycle back-off
// (LORAMAC_STATUS_DUTYCYCLE_RESTRICTED); the schedule below stays inside it.
// cycle() runs again after the back-off delay and retries if still not joined;
// onJoin() replaces that timer when the join succeeds.
static void startJoin()
{
  needJoin = true;
  uint32_t waitSec = joinBackoff.next();
  if (!api.lorawan.join(1, 0, 10, 3)) Serial.println("join request refused");
  Serial.printf("next join attempt in %lu min unless this one succeeds\r\n",
                (unsigned long)(waitSec / 60));
  armTimer(waitSec * 1000UL);
}

static void cycle(void *)
{
  if (needJoin || !api.lorawan.njs.get()) {
    Serial.println("not joined, trying again");
    startJoin();
    return;
  }

  bool linkCheck = linkMon.startUplink();
  if (linkMon.lost()) {
    Serial.printf("%u link checks unanswered, joining again\r\n", linkMon.missedChecks());
    linkMon.reset();
    joinBackoff.reset();
    startJoin();
    return;
  }
  if (linkCheck) api.lorawan.linkcheck.set(1);  // LinkCheckReq on the next uplink only

  digitalWrite(PIN_LED, HIGH);                 // short blink: a reading is starting
  delay(20);
  digitalWrite(PIN_LED, LOW);
  uint16_t dist = 0;
  float tempC = SENSOR_ASSUMED_TEMP_C;
  bool tempOk = measure(dist, tempC);

  uint16_t batt = readBatteryMv();
  uint8_t fill = fillPercent(dist, cfg.emptyMm, cfg.fullMm);

  uint8_t flags = 0;
  if (batt < LOW_BATT_MV) flags |= FLAG_LOW_BATT;
  if (dist == 0)          flags |= FLAG_NO_ECHO;
  if (tempOk)             flags |= FLAG_TEMP_OK;
  if (externalPower())    flags |= FLAG_EXT_POWER;
  if (isLidClosed(dist, cfg.lidMm)) {
    flags |= FLAG_LID_CLOSED;                  // looking at the lid, not at the trash
    fill = UNKNOWN_FILL;
  }

  int16_t t10 = (int16_t)(tempC * 10.0f + (tempC < 0.0f ? -0.5f : 0.5f));
  int16_t tAbs = t10 < 0 ? (int16_t)(-t10) : t10;
  Serial.printf("dist=%u mm fill=%u %% batt=%u mV temp=%s%d.%d C flags=0x%02X\r\n",
                dist, fill, batt, t10 < 0 ? "-" : "", tAbs / 10, tAbs % 10, flags);

  uint8_t p[8];
  p[0] = dist >> 8;
  p[1] = dist & 0xFF;
  p[2] = fill;
  p[3] = batt >> 8;
  p[4] = batt & 0xFF;
  p[5] = flags;
  p[6] = (uint16_t)t10 >> 8;
  p[7] = (uint16_t)t10 & 0xFF;
  if (!api.lorawan.send(sizeof(p), p, UPLINK_PORT, false)) {
    Serial.println("send failed");
    if (linkCheck) {
      api.lorawan.linkcheck.set(0);
      linkMon.cancelPending();
    }
  }

  lastLowBattery = (flags & FLAG_LOW_BATT) != 0;
  lastFill = fill;

  // pick the next interval
  intervalInUse = nextIntervalMin(lastLowBattery, lastFill, cfg.intervalMin, api.lorawan.dr.get());
  reports.elapsed(intervalInUse);
  if (reportPending) armReportTimer();
  armTimer(intervalInUse * 60UL * 1000UL);
}

// Port 7: the result of the last downlink and the settings in use.
static void sendSettingsReport(void *)
{
  if (!reportPending || needJoin || !api.lorawan.njs.get()) return;
  if (!reports.available()) return;            // daily allowance used up; retried after a reading
  uint8_t p[SETTINGS_REPORT_BYTES];
  encodeSettingsReport(p, cfg, lastDownlinkPort, lastDownlinkResult, intervalInUse);
  if (api.lorawan.send(sizeof(p), p, SETTINGS_REPORT_PORT, false)) {
    reports.take();
    reportPending = false;
  } else {
    Serial.println("settings report failed, retrying after the next reading");
  }
}

// ----------------------------------------------------------- callbacks ----
static void onJoin(int32_t status)
{
  Serial.printf("join %s\r\n", status == 0 ? "ok" : "failed");
  if (status != 0) return;                     // cycle() retries after the back-off delay
  needJoin = false;
  joinBackoff.reset();
  linkMon.reset();
  armTimer(2000);                              // first reading right after joining
}

// State 0 = the network answered the LinkCheckReq; anything else (including a
// failed uplink) is a failure. RUI3 docs: AT+LINKCHECK, registerLinkCheckCallback().
static void onLinkCheck(SERVICE_LORA_LINKCHECK_T *d)
{
  Serial.printf("link check state %u, %u gateway(s)\r\n", d->State, d->NbGateways);
  if (d->State == 0) linkMon.answered();
  else linkMon.failed();
}

static void onSend(int32_t status)
{
  if (status != RAK_LORAMAC_STATUS_OK) Serial.printf("uplink status %d\r\n", (int)status);
}

// Checks and applies the setting (measurement.h), then reports the result
// and the active settings on port 7.
static void onDownlink(SERVICE_LORA_RECEIVE_T *d)
{
  if (d->Port == 0 || d->BufferSize == 0) return;   // MAC commands only
  uint8_t result = applyDownlink(cfg, d->Port, d->Buffer, d->BufferSize);
  Serial.printf("downlink port %u: %s\r\n", d->Port, downlinkResultText(result));
  if (result == DL_OK) {
    saveSettings();
    if (d->Port == 3) {
      intervalInUse = nextIntervalMin(lastLowBattery, lastFill, cfg.intervalMin, api.lorawan.dr.get());
      armTimer(intervalInUse * 60UL * 1000UL);
    }
  }
  lastDownlinkPort = d->Port;
  lastDownlinkResult = result;
  reportPending = true;
  armReportTimer();
}

// ---------------------------------------------------------------- main ----
static bool allZero(const uint8_t *b, uint8_t n)
{
  for (uint8_t i = 0; i < n; i++) if (b[i]) return false;
  return true;
}

void setup()
{
  pinMode(PIN_SENS_EN, OUTPUT);
  digitalWrite(PIN_SENS_EN, LOW);              // sensor rail off until needed
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, HIGH);

  Serial.begin(115200, RAK_AT_MODE);           // UART2 on J6: log and AT commands
  delay(500);
  Serial.println("RecyKOOL fill sensor, rev A board");
  analogReadResolution(12);
  loadSettings();
  intervalInUse = cfg.intervalMin;

  // The module stores its LoRaWAN settings in flash; write only what differs.
  if (api.lorawan.nwm.get() != 1) {
    api.lorawan.nwm.set();
    api.system.reboot();
  }
  uint8_t deui[8] = OTAA_DEVEUI, aeui[8] = OTAA_APPEUI, akey[16] = OTAA_APPKEY;
  if (!allZero(deui, 8)) {
    api.lorawan.deui.set(deui, 8);
    api.lorawan.appeui.set(aeui, 8);
    api.lorawan.appkey.set(akey, 16);
  }
  if (api.lorawan.band.get() != RAK_REGION_US915) api.lorawan.band.set(RAK_REGION_US915);
  uint16_t mask = 0;
  api.lorawan.mask.get(&mask);
  if (mask != US915_SUBBAND_MASK) {
    mask = US915_SUBBAND_MASK;
    api.lorawan.mask.set(&mask);
  }
  if (api.lorawan.deviceClass.get() != RAK_LORA_CLASS_A) api.lorawan.deviceClass.set(RAK_LORA_CLASS_A);
  if (api.lorawan.njm.get() != RAK_LORA_OTAA) api.lorawan.njm.set(RAK_LORA_OTAA);
  if (!api.lorawan.adr.get()) api.lorawan.adr.set(true);
  if (api.lorawan.cfm.get()) api.lorawan.cfm.set(false);
  if (api.system.lpm.get() != 1) api.system.lpm.set(1);
  if (api.system.lpmlvl.get() != 2) api.system.lpmlvl.set(2);

  api.lorawan.registerRecvCallback(onDownlink);
  api.lorawan.registerJoinCallback(onJoin);
  api.lorawan.registerSendCallback(onSend);
  api.lorawan.registerLinkCheckCallback(onLinkCheck);

  api.system.timer.create(RAK_TIMER_0, (RAK_TIMER_HANDLER)cycle, RAK_TIMER_ONESHOT);
  api.system.timer.create(RAK_TIMER_1, (RAK_TIMER_HANDLER)sendSettingsReport, RAK_TIMER_ONESHOT);
  startJoin();                                 // arms the retry timer; onJoin() replaces it
  digitalWrite(PIN_LED, LOW);
}

void loop()
{
  api.system.sleep.all();                      // everything happens in cycle() and the callbacks
}
