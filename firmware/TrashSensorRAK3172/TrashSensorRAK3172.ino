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
 *   7. picks the next interval (faster when nearly full, slower on low
 *      battery) and sleeps
 *
 * Build:
 *   arduino-cli compile -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard firmware/TrashSensorRAK3172
 *
 * LoRaWAN: US915 sub-band 2, OTAA, class A, unconfirmed uplinks, ADR on.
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
 *   port 3  uplink interval in minutes (1-1440)
 *   port 4  distance to the bottom of the empty bin, mm
 *   port 5  distance to the closed lid, mm (0 = lid check off)
 *   port 6  distance at which the bin counts as 100 % full, mm
 */

// ------------------------------------------------------------ LoRaWAN ----
// MSB first, exactly as the network console shows them. All zero = keep
// the keys already stored in the module.
#define OTAA_DEVEUI { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define OTAA_APPEUI { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define OTAA_APPKEY { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, \
                      0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 }
#define US915_SUBBAND_MASK  0x0002    // sub-band 2 (channels 8-15): Helium and most private gateways
#define UPLINK_PORT         2
#define JOIN_RETRY_MIN      10        // wait between join attempts while there is no network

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
#define FULL_INTERVAL_MIN    5        // interval once the bin is >= NEARLY_FULL_PCT
#define LOWBAT_INTERVAL_MIN  60       // interval when the battery is low
#define NEARLY_FULL_PCT      80
#define LOW_BATT_MV          3500

#define EMPTY_DEPTH_MM       900      // sensor to the bottom of the empty bin
#define FULL_DEPTH_MM        100      // sensor to the trash when the bin is full
#define LID_DISTANCE_MM      0        // sensor to the closed lid, 0 = lid check off
#define LID_TOLERANCE_MM     40       // a reading this close to the lid distance means "lid closed"

#define N_SAMPLES            5        // frames per measurement (median is used)
#define SENSOR_WARMUP_MS     300      // rail on -> first read
#define SENSOR_TIMEOUT_MS    2500     // give up waiting for frames after this
#define SENSOR_MIN_MM        30       // A02YYUW blind zone
#define SENSOR_MAX_MM        4500

// The A02YYUW converts echo time to distance itself. This firmware assumes
// it does so with the speed of sound at SENSOR_ASSUMED_TEMP_C and rescales
// to the measured temperature. That assumption is not confirmed by the
// sensor's documentation; set TEMP_CORRECTION to 0 to send the raw distance.
#define TEMP_CORRECTION        1
#define SENSOR_ASSUMED_TEMP_C  20.0f

#define TMP1075_ADDR         0x48
#define VDD_MV               3300UL   // ADC reference = the 3.3 V rail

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
  if (!ok || cfg.magic != SETTINGS_MAGIC || cfg.sum != settingsSum(cfg)) {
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
  tempC = (raw >> 4) * 0.0625f;
  return tempC > -55.0f && tempC < 125.0f;
}

// -------------------------------------------------------------- sensor ----
// A02YYUW frame, 9600 baud: 0xFF, high byte, low byte, checksum (low 8 bits
// of the sum of the first three). Distance in mm. Fills out[] with up to
// 'want' valid readings and returns how many it got.
static uint8_t readFrames(uint16_t *out, uint8_t want)
{
  uint8_t n = 0, idx = 0, buf[4];
  bool first = true;
  uint32_t t0 = millis();
  while (n < want && millis() - t0 < SENSOR_TIMEOUT_MS) {
    if (!Serial1.available()) { delay(2); continue; }
    uint8_t b = Serial1.read();
    if (idx == 0 && b != 0xFF) continue;       // wait for the header
    buf[idx++] = b;
    if (idx < 4) continue;
    idx = 0;
    if (((buf[0] + buf[1] + buf[2]) & 0xFF) != buf[3]) continue;
    if (first) { first = false; continue; }    // drop the first frame after power-up
    uint16_t mm = ((uint16_t)buf[1] << 8) | buf[2];
    if (mm >= SENSOR_MIN_MM && mm <= SENSOR_MAX_MM) out[n++] = mm;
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

static uint8_t fillPercent(uint16_t distMm)
{
  if (distMm == 0) return 0xFF;                // unknown
  if (distMm >= cfg.emptyMm) return 0;
  if (distMm <= cfg.fullMm) return 100;
  return (uint8_t)(100UL * (cfg.emptyMm - distMm) / (cfg.emptyMm - cfg.fullMm));
}

// Battery voltage in mV: VBAT_SENSE is battery / 2 (1M + 1M, 100 nF).
static uint16_t readBatteryMv()
{
  uint32_t sum = 0;
  for (uint8_t i = 0; i < 4; i++) sum += analogRead(PIN_VBAT);
  return (uint16_t)(sum * VDD_MV * 2 / (4UL * 4096UL));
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

static void startJoin()
{
  // join now, 3 attempts 10 s apart; cycle() tries again later if they all fail
  api.lorawan.join(1, 0, 10, 3);
}

static void cycle(void *)
{
  if (!api.lorawan.njs.get()) {
    Serial.println("not joined, trying again");
    startJoin();
    armTimer(JOIN_RETRY_MIN * 60UL * 1000UL);
    return;
  }

  digitalWrite(PIN_LED, HIGH);                 // short blink: a reading is starting
  delay(20);
  digitalWrite(PIN_LED, LOW);
  uint16_t dist = 0;
  float tempC = SENSOR_ASSUMED_TEMP_C;
  bool tempOk = measure(dist, tempC);

  uint16_t batt = readBatteryMv();
  uint8_t fill = fillPercent(dist);

  uint8_t flags = 0;
  if (batt < LOW_BATT_MV) flags |= FLAG_LOW_BATT;
  if (dist == 0)          flags |= FLAG_NO_ECHO;
  if (tempOk)             flags |= FLAG_TEMP_OK;
  if (externalPower())    flags |= FLAG_EXT_POWER;
  if (cfg.lidMm != 0 && dist != 0 &&
      abs((int)dist - (int)cfg.lidMm) <= LID_TOLERANCE_MM) {
    flags |= FLAG_LID_CLOSED;                  // looking at the lid, not at the trash
    fill = 0xFF;
  }

  int16_t t10 = (int16_t)(tempC * 10.0f);
  Serial.printf("dist=%u mm fill=%u %% batt=%u mV temp=%d.%d C flags=0x%02X\r\n",
                dist, fill, batt, t10 / 10, abs(t10 % 10), flags);

  uint8_t p[8];
  p[0] = dist >> 8;
  p[1] = dist & 0xFF;
  p[2] = fill;
  p[3] = batt >> 8;
  p[4] = batt & 0xFF;
  p[5] = flags;
  p[6] = (uint16_t)t10 >> 8;
  p[7] = (uint16_t)t10 & 0xFF;
  if (!api.lorawan.send(sizeof(p), p, UPLINK_PORT, false))
    Serial.println("send failed");

  // pick the next interval
  uint32_t minutes = cfg.intervalMin;
  if (flags & FLAG_LOW_BATT)
    minutes = LOWBAT_INTERVAL_MIN;
  else if (fill != 0xFF && fill >= NEARLY_FULL_PCT)
    minutes = FULL_INTERVAL_MIN;
  armTimer(minutes * 60UL * 1000UL);
}

// ----------------------------------------------------------- callbacks ----
static void onJoin(int32_t status)
{
  Serial.printf("join %s\r\n", status == 0 ? "ok" : "failed");
  if (status == 0) armTimer(2000);             // first reading right after joining
}

static void onSend(int32_t status)
{
  if (status != RAK_LORAMAC_STATUS_OK) Serial.printf("uplink status %d\r\n", (int)status);
}

static void onDownlink(SERVICE_LORA_RECEIVE_T *d)
{
  if (d->BufferSize < 2) return;
  uint16_t v = ((uint16_t)d->Buffer[0] << 8) | d->Buffer[1];
  switch (d->Port) {
    case 3:
      if (v < 1 || v > 1440) return;
      cfg.intervalMin = v;
      Serial.printf("interval -> %u min\r\n", v);
      break;
    case 4:
      if (v <= cfg.fullMm || v >= 5000) return;
      cfg.emptyMm = v;
      Serial.printf("empty depth -> %u mm\r\n", v);
      break;
    case 5:
      if (v != 0 && (v < SENSOR_MIN_MM || v > SENSOR_MAX_MM)) return;
      cfg.lidMm = v;
      Serial.printf("lid distance -> %u mm\r\n", v);
      break;
    case 6:
      if (v < SENSOR_MIN_MM || v >= cfg.emptyMm) return;
      cfg.fullMm = v;
      Serial.printf("full depth -> %u mm\r\n", v);
      break;
    default:
      return;
  }
  saveSettings();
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

  api.system.timer.create(RAK_TIMER_0, (RAK_TIMER_HANDLER)cycle, RAK_TIMER_ONESHOT);
  startJoin();
  armTimer(JOIN_RETRY_MIN * 60UL * 1000UL);    // replaced by onJoin() when the join succeeds
  digitalWrite(PIN_LED, LOW);
}

void loop()
{
  api.system.sleep.all();                      // everything happens in cycle() and the callbacks
}
