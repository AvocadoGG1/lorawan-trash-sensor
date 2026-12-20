/*
 * RecyKOOL trash-bin fill sensor - kit prototype.
 *
 * Built from the kit our professor supplied, so the pilot can start before the
 * custom board (Rev A) exists: a Heltec HTCC-AB02S, an HC-SR04 on the
 * RCWL-9610A chip (runs on 3.3 V) and a 2000 mAh LiPo. The same sketch also
 * builds for the HTCC-AB02 and the boxed HTCC-AB01; see
 * firmware/TrashSensorHeltec/README.md.
 *
 * It behaves like the rev A firmware (TrashSensorRAK3172), so the decoder,
 * listener and downlink tool work unchanged:
 *   - same 8-byte uplink on port 2 and the same flag bits
 *   - same downlinks on ports 3-6, saved to flash, and the same settings
 *     report on port 7 after each downlink and once after joining
 *   - same interval rules and airtime budget (measurement.h)
 *   - "lid closed" when the reading is within 40 mm of the saved lid distance
 *     (shared logic in measurement.h, a copy of the rev A file)
 *
 * Differences from rev A: an HC-SR04 instead of the A02YYUW, no temperature
 * sensor (20 C is assumed, flag bit 3 stays clear), and no USB/solar detection
 * (flag bit 5 stays clear).
 *
 * After power-on or reset it spends INSTALL_SEC in install mode: the sensor
 * stays on and every reading is shown on the OLED and the serial port, so the
 * lid and bin distances can be read and saved on site. Then it joins LoRaWAN
 * and runs normally.
 *
 * Build (AB02S, US915, AT commands off so the serial port takes install commands,
 * unconfirmed uplinks, RGB LED off):
 *   arduino-cli compile -b "CubeCell:CubeCell:CubeCell-GPS:LORAWAN_REGION=9,LORAWAN_AT_SUPPORT=1,LORAWAN_UPLINKMODE=1,LORAWAN_RGB=0" firmware/TrashSensorHeltec
 * AB01: CubeCell:CubeCell:CubeCell-Board:...   AB02: CubeCell:CubeCell:CubeCell-BoardPlus:...
 */

#include "LoRaWan_APP.h"
#include "Arduino.h"
#include "measurement.h"
#include "hcsr04.h"
#include "lorawan_link.h"

// The CubeCell LoRaWAN library already creates the on-board OLED object.
#if defined(CubeCell_BoardPlus)
#include "HT_SH1107Wire.h"
extern SH1107Wire display;
#define HAS_DISPLAY 1
#elif defined(CubeCell_GPS)
#include "HT_SSD1306Wire.h"
extern SSD1306Wire display;
#define HAS_DISPLAY 1
#else
#define HAS_DISPLAY 0
#endif

// ---------------------------------------------------------------- pins ----
// HC-SR04 (RCWL-9610A version, M1/M2 pads empty = Trig/Echo mode):
//   VCC -> Vext (3.3 V, switched off between readings)   GND -> GND
//   Trig -> GPIO2   Echo -> GPIO1
// On 3.3 V its Echo output is 3.3 V, so no divider is needed. An original
// 5 V-only HC-SR04 gives no readings here and needs a 5 V boost on VCC and a
// 1k/2k divider on Echo.
#define PIN_TRIG GPIO2
#define PIN_ECHO GPIO1

// ------------------------------------------------------------- settings ----
#define TX_INTERVAL_MIN      15       // normal uplink interval
// FULL_INTERVAL_MIN, LOWBAT_INTERVAL_MIN and the airtime budget: measurement.h
#define REPORT_DELAY_MS      30000UL  // downlink -> settings report
#define LOW_BATT_MV          3500

// Defaults until install mode or a downlink saves real values.
#define EMPTY_DEPTH_MM       900      // sensor to the bottom of the empty bin
#define FULL_DEPTH_MM        100      // sensor to the trash when the bin is full
#define LID_DISTANCE_MM      0        // sensor to the closed lid, 0 = lid check off

#define N_SAMPLES            5        // pings per measurement (median is used)
#define MIN_VALID            3        // fewer good pings than this = no echo
#define SENSOR_WARMUP_MS     150      // Vext on -> HC-SR04 settled
#define PING_GAP_MS          60       // let echoes die out between pings
#define ECHO_TIMEOUT_US      30000UL  // ~5 m; this clone holds Echo ~70 ms on a miss
#define ECHO_IDLE_US         100000UL // wait for Echo to drop before a new ping

#define INSTALL_SEC          300      // install mode after power-on or reset

// status flags (payload byte 5), same bits as rev A
#define FLAG_LOW_BATT    0x01
#define FLAG_LID_OPEN    0x02         // kept for the decoder; never set here
#define FLAG_NO_ECHO     0x04
#define FLAG_TEMP_OK     0x08         // never set: no temperature sensor
#define FLAG_LID_CLOSED  0x10
#define FLAG_EXT_POWER   0x20         // never set: no power-good input

// ------------------------------------------------------------ LoRaWAN ----
// Fill these in from The Things Network console (end device, OTAA),
// MSB first, exactly as the console shows them.
uint8_t devEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appKey[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                     0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };

// ABP keys (only used if LORAWAN_NETMODE is set to ABP)
uint8_t nwkSKey[16] = { 0 };
uint8_t appSKey[16] = { 0 };
uint32_t devAddr = 0;

// US915 sub-band 2: channels 8-15 plus 500 kHz channel 65, TTN's US plan.
uint16_t userChannelsMask[6] = { 0xFF00, 0x0000, 0x0000, 0x0000, 0x0002, 0x0000 };

LoRaMacRegion_t loraWanRegion = ACTIVE_REGION;
DeviceClass_t loraWanClass = LORAWAN_CLASS;
uint32_t appTxDutyCycle = TX_INTERVAL_MIN * 60UL * 1000UL;
bool overTheAirActivation = LORAWAN_NETMODE;
bool loraWanAdr = LORAWAN_ADR;
bool keepNet = LORAWAN_NET_RESERVE;
// Default to unconfirmed uplinks regardless of the LORAWAN_UPLINKMODE menu;
// LinkMonitor temporarily requests an ACK once every LINK_CHECK_EVERY uplinks
// (single trial) to detect a lost session.
bool isTxConfirmed = false;
uint8_t appPort = 2;
uint8_t confirmedNbTrials = 1;        // one attempt per confirmed link check; LinkMonitor counts misses

// Join retries back off (10 min, then hourly, then every 12 h for CubeCell's
// 16-trial US915 join burst; lorawan_link.h).
// Every LINK_CHECK_EVERY uplinks one is sent confirmed; after
// LINK_CHECK_MAX_MISSED unanswered checks in a row the node joins again.
#define LINK_CHECK_EVERY       16     // 4 h at the 15 min interval
#define LINK_CHECK_MAX_MISSED  3

static JoinBackoff joinBackoff(JOIN_RETRY_AFTER_11H_BURST_SEC);
static LinkMonitor linkMon(LINK_CHECK_EVERY, LINK_CHECK_MAX_MISSED);

extern LoRaMacPrimitives_t LoRaMacPrimitive;
static void (*origMlmeConfirm)(MlmeConfirm_t *) = NULL;

// The LoRaWAN library flashes the RGB LED on every transmission when built with
// LORAWAN_RGB=ACTIVE (the core's default). That wastes battery, so refuse to build.
#if LoraWan_RGB
#error "Set LORAWAN_RGB to DEACTIVE (add LORAWAN_RGB=0 to the FQBN); the RGB LED drains the battery."
#endif

// ------------------------------------------------- settings kept in flash ----
// Main flash row 500: past the program, clear of rows 510-511 that the
// CubeCell AT commands use (see the core's Flash example).
#define SETTINGS_ADDR   (CY_FLASH_BASE + CY_FLASH_SIZEOF_ROW * 500)
#define SETTINGS_MAGIC  0x52424B31UL  // "RBK1", same layout as rev A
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
  FLASH_read_at(SETTINGS_ADDR, (uint8_t *)&cfg, sizeof(cfg));
  if (cfg.magic != SETTINGS_MAGIC || cfg.sum != settingsSum(cfg) || !settingsValid(cfg)) {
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
  FLASH_update(SETTINGS_ADDR, &cfg, sizeof(cfg));
}

// The same checks as the downlinks (measurement.h). Return false to refuse.
static bool setInterval(uint16_t v) { return setIntervalMin(cfg, v) == DL_OK; }
static bool setEmpty(uint16_t v)    { return setEmptyMm(cfg, v) == DL_OK; }
static bool setFull(uint16_t v)     { return setFullMm(cfg, v) == DL_OK; }
static bool setLid(uint16_t v)      { return setLidMm(cfg, v) == DL_OK; }

// settings report (port 7) state
static uint8_t lastDownlinkPort = 0;
static uint8_t lastDownlinkResult = DL_NONE;
static bool reportPending = true;               // one report after joining
static bool reportDue = false;                  // the next send is the report
static bool sentReport = false;                 // the last send was the report
static ReportLimiter reports;
static uint16_t intervalInUse = TX_INTERVAL_MIN;
static bool lastLowBattery = false;
static uint8_t lastFill = UNKNOWN_FILL;

// -------------------------------------------------------------- sensor ----
static void sensorPower(bool on)
{
  if (on) {
    pinMode(PIN_TRIG, OUTPUT);
    digitalWrite(PIN_TRIG, LOW);
    pinMode(PIN_ECHO, INPUT);
    digitalWrite(Vext, LOW);        // Vext on (active low): OLED, HC-SR04
    delay(SENSOR_WARMUP_MS);
  } else {
    digitalWrite(PIN_TRIG, LOW);    // don't back-power the HC-SR04 through Trig
    digitalWrite(Vext, HIGH);
  }
}

// One ping. Returns the distance in mm, or 0 on no echo / out of range.
static uint16_t pingOnceMm()
{
  uint32_t t0 = micros();
  while (digitalRead(PIN_ECHO) == HIGH) {         // still busy with the last ping
    if (micros() - t0 > ECHO_IDLE_US) return 0;
  }
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(12);
  digitalWrite(PIN_TRIG, LOW);

  t0 = micros();
  while (digitalRead(PIN_ECHO) == LOW) {
    if (micros() - t0 > ECHO_TIMEOUT_US) return 0;
  }
  uint32_t start = micros();
  while (digitalRead(PIN_ECHO) == HIGH) {
    if (micros() - start > ECHO_TIMEOUT_US) return 0;
  }
  return echoUsToMm(micros() - start);
}

// Median of N_SAMPLES pings in mm, 0 = no echo. The sensor must be powered.
static uint16_t readDistance(uint8_t &valid)
{
  uint16_t s[N_SAMPLES];
  for (uint8_t i = 0; i < N_SAMPLES; i++) {
    s[i] = pingOnceMm();
    delay(PING_GAP_MS);
  }
  return medianMm(s, N_SAMPLES, MIN_VALID, valid);
}

// ------------------------------------------------------- install mode ----
#if HAS_DISPLAY
static void showInstall(uint32_t secsLeft, uint16_t dist, uint8_t valid, uint16_t batt, const char *note)
{
  char line[32];
  display.clear();
  display.setTextAlignment(TEXT_ALIGN_LEFT);
  display.setFont(ArialMT_Plain_10);
  snprintf(line, sizeof(line), "INSTALL  %lu:%02lu", secsLeft / 60, secsLeft % 60);
  display.drawString(0, 0, line);
  display.setFont(ArialMT_Plain_16);
  if (dist) snprintf(line, sizeof(line), "%u mm", dist);
  else      snprintf(line, sizeof(line), "no echo");
  display.drawString(0, 12, line);
  display.setFont(ArialMT_Plain_10);
  snprintf(line, sizeof(line), "%u/%u pings  %u.%02uV", valid, N_SAMPLES, batt / 1000, (batt % 1000) / 10);
  display.drawString(0, 30, line);
  if (cfg.lidMm) snprintf(line, sizeof(line), "lid %u  empty %u", cfg.lidMm, cfg.emptyMm);
  else           snprintf(line, sizeof(line), "lid off  empty %u", cfg.emptyMm);
  display.drawString(0, 41, line);
  display.drawString(0, 52, note);
  display.display();
}
#endif

static void printSettings()
{
  Serial.printf("settings: interval %u min, empty %u mm, full %u mm, lid %u mm%s\r\n",
                cfg.intervalMin, cfg.emptyMm, cfg.fullMm, cfg.lidMm, cfg.lidMm ? "" : " (off)");
}

// Strict unsigned 16-bit decimal parser: rejects empty strings, signs,
// whitespace/trailing non-digits, and values > 65535.
static bool parseUint16(const char *s, uint16_t &out)
{
  if (!s || !*s) return false;
  uint32_t acc = 0;
  for (const char *p = s; *p; p++) {
    if (*p < '0' || *p > '9') return false;
    acc = acc * 10UL + (uint32_t)(*p - '0');
    if (acc > 65535UL) return false;
  }
  out = (uint16_t)acc;
  return true;
}

// Serial commands, one per line:
//   lid here | lid <mm> | lid off    empty here | empty <mm>
//   full <mm>    interval <min>      show    go (leave install mode now)
// Returns true on "go".
static bool handleCommand(char *cmd, uint16_t lastDist, const char *&note)
{
  char *arg = strchr(cmd, ' ');
  if (arg) {
    *arg++ = 0;
    while (*arg == ' ') arg++;
  }
  if (!strcmp(cmd, "go")) return true;
  if (!strcmp(cmd, "show")) { printSettings(); return false; }

  uint16_t v = 0;
  bool ok = false;
  if (!strcmp(cmd, "lid")) {
    if (arg && !strcmp(arg, "here")) {
      if (lastDist == 0) { Serial.println("no reading to use"); note = "no reading to use"; return false; }
      ok = setLid(lastDist);
    } else if (arg && !strcmp(arg, "off")) {
      ok = setLid(0);
    } else if (parseUint16(arg, v)) {
      ok = setLid(v);
    }
  } else if (!strcmp(cmd, "empty")) {
    if (arg && !strcmp(arg, "here")) {
      if (lastDist == 0) { Serial.println("no reading to use"); note = "no reading to use"; return false; }
      ok = setEmpty(lastDist);
    } else if (parseUint16(arg, v)) {
      ok = setEmpty(v);
    }
  } else if (!strcmp(cmd, "full")) {
    if (parseUint16(arg, v)) ok = setFull(v);
  } else if (!strcmp(cmd, "interval")) {
    if (parseUint16(arg, v)) ok = setInterval(v);
  } else {
    Serial.println("commands: lid here|<mm>|off, empty here|<mm>, full <mm>, interval <min>, show, go");
    return false;
  }
  if (ok) { saveSettings(); note = "saved"; printSettings(); }
  else    { note = "refused"; Serial.println("refused: out of range or conflicts with another setting"); }
  return false;
}

static void installMode()
{
  Serial.printf("install mode for %u s. Type 'go' to start now, or 'help'.\r\n", INSTALL_SEC);
  printSettings();
  sensorPower(true);
#if HAS_DISPLAY
  display.init();
#endif
  // USER button: one press saves the current reading as the lid distance.
  pinMode(USER_KEY, INPUT_PULLUP);
  bool keyWasUp = false;

  char buf[32];
  uint8_t len = 0;
  const char *note = "USER: save lid";
  uint32_t start = millis();
  uint16_t dist = 0;
  while (millis() - start < INSTALL_SEC * 1000UL) {
    uint8_t valid = 0;
    dist = readDistance(valid);
    uint16_t batt = getBatteryVoltage();
    uint32_t elapsed = (millis() - start) / 1000UL;
    uint32_t left = elapsed < INSTALL_SEC ? INSTALL_SEC - elapsed : 0;
    Serial.printf("install: dist=%u mm (%u/%u) batt=%u mV%s\r\n", dist, valid, N_SAMPLES, batt,
                  isLidClosed(dist, cfg.lidMm) ? " LID" : "");

    bool keyUp = digitalRead(USER_KEY) == HIGH;
    if (keyWasUp && !keyUp) {                     // a fresh press, not a stuck-low pin
      if (dist == 0) {
        note = "no reading to use";
      } else if (setLid(dist)) {
        saveSettings();
        note = "lid saved";
        printSettings();
      } else {
        note = "lid >= empty";
        Serial.println("refused: lid must be < empty");
      }
    }
    keyWasUp = keyUp;

    bool go = false;
    while (Serial.available()) {
      char c = Serial.read();
      if (c == '\r' || c == '\n') {
        if (len) { buf[len] = 0; len = 0; go = handleCommand(buf, dist, note); }
      } else if (len < sizeof(buf) - 1) {
        buf[len++] = c;
      }
    }
#if HAS_DISPLAY
    showInstall(left, dist, valid, batt, note);
#endif
    if (go) break;
  }
  pinMode(USER_KEY, INPUT);                       // no pull-up current while asleep
#if HAS_DISPLAY
  display.stop();
#endif
  sensorPower(false);
  Serial.println("install mode done, joining LoRaWAN");
}

// Data rate the next uplink uses (ADR may change it).
static uint8_t currentDataRate()
{
  MibRequestConfirm_t mib;
  mib.Type = MIB_CHANNELS_DATARATE;
  if (LoRaMacMibGetRequestConfirm(&mib) != LORAMAC_STATUS_OK) return 0;
  return (uint8_t)mib.Param.ChannelsDatarate;
}

// ------------------------------------------------------------- payload ----
// Port 2, 8 bytes, the same layout as rev A:
//   [0..1] distance mm   (uint16 BE, 0 = no echo)
//   [2]    fill %        (0-100, 255 = unknown)
//   [3..4] battery mV    (uint16 BE)
//   [5]    flags
//   [6..7] temperature   (int16 BE, 0.1 C) - 200 (20.0 C, assumed)
static void prepareTxFrame()
{
  sensorPower(true);
  uint8_t valid = 0;
  uint16_t dist = readDistance(valid);
  sensorPower(false);

  uint16_t batt = getBatteryVoltage();
  uint8_t fill = fillPercent(dist, cfg.emptyMm, cfg.fullMm);

  uint8_t flags = 0;
  if (batt < LOW_BATT_MV) flags |= FLAG_LOW_BATT;
  if (dist == 0)          flags |= FLAG_NO_ECHO;
  if (isLidClosed(dist, cfg.lidMm)) {
    flags |= FLAG_LID_CLOSED;                     // looking at the lid, not at the trash
    fill = UNKNOWN_FILL;
  }
  const int16_t t10 = 200;

  Serial.printf("dist=%u mm (%u/%u) fill=%u %% batt=%u mV flags=0x%02X\r\n",
                dist, valid, N_SAMPLES, fill, batt, flags);

  appPort = 2;
  appDataSize = 8;
  appData[0] = dist >> 8;
  appData[1] = dist & 0xFF;
  appData[2] = fill;
  appData[3] = batt >> 8;
  appData[4] = batt & 0xFF;
  appData[5] = flags;
  appData[6] = (uint16_t)t10 >> 8;
  appData[7] = (uint16_t)t10 & 0xFF;

  lastLowBattery = (flags & FLAG_LOW_BATT) != 0;
  lastFill = fill;
  intervalInUse = nextIntervalMin(lastLowBattery, lastFill, cfg.intervalMin, currentDataRate());
  appTxDutyCycle = intervalInUse * 60UL * 1000UL;
}

// Port 7: the result of the last downlink and the settings in use.
static void prepareSettingsReport()
{
  appPort = SETTINGS_REPORT_PORT;
  appDataSize = encodeSettingsReport(appData, cfg, lastDownlinkPort, lastDownlinkResult, intervalInUse);
}

// Books the settings report as the next send if one is wanted and the daily
// allowance has room. A report already booked carries the newest result.
static bool bookReport()
{
  if (!reportDue) {
    if (!reportPending || !reports.take()) return false;
    reportDue = true;
  }
  reportPending = false;
  return true;
}

// --------------------------------------------------------- LoRaWAN link ----
static bool isNetworkJoined()
{
  MibRequestConfirm_t mibReq;
  mibReq.Type = MIB_NETWORK_JOINED;
  return LoRaMacMibGetRequestConfirm(&mibReq) == LORAMAC_STATUS_OK && mibReq.Param.IsNetworkJoined;
}

// Wraps CubeCell's MlmeConfirm() so failed joins use our duty-cycle back-off
// instead of LoRaWan_APP.cpp's fixed 30 s retry timer.
static void onMlmeConfirm(MlmeConfirm_t *mlmeConfirm)
{
  if (origMlmeConfirm) origMlmeConfirm(mlmeConfirm);
  if (mlmeConfirm->MlmeRequest != MLME_JOIN) return;

  if (mlmeConfirm->Status == LORAMAC_EVENT_INFO_STATUS_OK) {
    joinBackoff.reset();
    linkMon.reset();
  } else {
    uint32_t waitSec = joinBackoff.next();
    Serial.printf("join backoff: next attempt in %lu min\r\n", (unsigned long)(waitSec / 60));
    LoRaWAN.cycle(waitSec * 1000UL);
  }
}

static void installJoinHook()
{
  if (LoRaMacPrimitive.MacMlmeConfirm && LoRaMacPrimitive.MacMlmeConfirm != onMlmeConfirm) {
    origMlmeConfirm = LoRaMacPrimitive.MacMlmeConfirm;
    LoRaMacPrimitive.MacMlmeConfirm = onMlmeConfirm;
  }
}

// Called by the LoRaWAN stack when a confirmed uplink is acknowledged.
void downLinkAckHandle()
{
  Serial.println("link check ack");
  linkMon.answered();
}

// Called by the LoRaWAN stack when a downlink arrives.
void downLinkDataHandle(McpsIndication_t *d)
{
  if (d->Port == 0 || d->BufferSize == 0) return;   // MAC commands only
  uint8_t result = applyDownlink(cfg, d->Port, d->Buffer, d->BufferSize);
  Serial.printf("downlink port %u: %s\r\n", d->Port, downlinkResultText(result));
  if (result == DL_OK) {
    saveSettings();
    if (d->Port == 3) {
      intervalInUse = nextIntervalMin(lastLowBattery, lastFill, cfg.intervalMin, currentDataRate());
      appTxDutyCycle = intervalInUse * 60UL * 1000UL;
    }
  }
  lastDownlinkPort = d->Port;
  lastDownlinkResult = result;
  reportPending = true;
  if (bookReport()) LoRaWAN.cycle(REPORT_DELAY_MS);
  else if (result == DL_OK && d->Port == 3) LoRaWAN.cycle(appTxDutyCycle + randr(0, APP_TX_DUTYCYCLE_RND));
}

// ---------------------------------------------------------------- main ----
void setup()
{
  Serial.begin(115200);
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, HIGH);                       // sensor off until needed
#if defined(CubeCell_GPS)
  pinMode(GPIO14, OUTPUT);                        // AB02S GPS power (active low):
  digitalWrite(GPIO14, HIGH);                     // keep it off, bins don't move
#endif
  delay(200);
  Serial.println("RecyKOOL fill sensor, Heltec CubeCell prototype");
  loadSettings();
  intervalInUse = cfg.intervalMin;
  appTxDutyCycle = intervalInUse * 60UL * 1000UL;
  installMode();
  intervalInUse = cfg.intervalMin;
  appTxDutyCycle = intervalInUse * 60UL * 1000UL;
  deviceState = DEVICE_STATE_INIT;
  LoRaWAN.ifskipjoin();
  installJoinHook();
}

void loop()
{
  switch (deviceState) {
    case DEVICE_STATE_INIT:
#if (LORAWAN_DEVEUI_AUTO)
      LoRaWAN.generateDeveuiByChipID();
#endif
      printDevParam();
      LoRaWAN.init(loraWanClass, loraWanRegion);
      installJoinHook();
      deviceState = DEVICE_STATE_JOIN;
      break;

    case DEVICE_STATE_JOIN:
      LoRaWAN.join();
      break;

    case DEVICE_STATE_SEND: {
      sentReport = reportDue;
      reportDue = false;
      if (sentReport) {
        isTxConfirmed = false;
        prepareSettingsReport();
      } else {
        bool check = false;
        if (overTheAirActivation) {
          check = linkMon.startUplink();
          if (linkMon.lost()) {
            Serial.printf("%u link checks unanswered, joining again\r\n", linkMon.missedChecks());
            linkMon.reset();
            joinBackoff.reset();
            MibRequestConfirm_t mibReq;
            mibReq.Type = MIB_NETWORK_JOINED;
            mibReq.Param.IsNetworkJoined = false;
            LoRaMacMibSetRequestConfirm(&mibReq);
            deviceState = DEVICE_STATE_JOIN;
            break;
          }
        }
        isTxConfirmed = check;
        prepareTxFrame();
      }
      LoRaWAN.send();
      isTxConfirmed = false;
      deviceState = DEVICE_STATE_CYCLE;
      break;
    }

    case DEVICE_STATE_CYCLE:
      if (overTheAirActivation && !isNetworkJoined()) {
        uint32_t waitSec = joinBackoff.next();
        Serial.printf("join request refused, next attempt in %lu min\r\n",
                      (unsigned long)(waitSec / 60));
        LoRaWAN.cycle(waitSec * 1000UL);
      } else {
        if (!sentReport) reports.elapsed(intervalInUse);
        if (bookReport())
          txDutyCycleTime = REPORT_DELAY_MS;        // settings report, then the normal interval
        else
          txDutyCycleTime = appTxDutyCycle + randr(0, APP_TX_DUTYCYCLE_RND);
        LoRaWAN.cycle(txDutyCycleTime);
      }
      deviceState = DEVICE_STATE_SLEEP;
      break;

    case DEVICE_STATE_SLEEP:
      LoRaWAN.sleep();
      break;

    default:
      deviceState = DEVICE_STATE_INIT;
      break;
  }
}
