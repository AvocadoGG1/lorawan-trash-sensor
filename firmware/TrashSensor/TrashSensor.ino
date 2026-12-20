/*
 * LoRaWAN trash-can fill-level sensor
 * Recreation of: Heltec CubeCell HTCC-AB02 (Board Plus) + HC-SR04 + MT3608 boost + 1S LiPo
 *
 * Every cycle the node:
 *   1. checks the lid is closed (optional tilt switch) - if open, retries shortly
 *   2. switches on Vext (3.3 V) -> MT3608 boosts to 5 V -> HC-SR04 powers up
 *   3. reads air temperature (optional AHT20) to correct the speed of sound
 *   4. takes N_SAMPLES ultrasonic readings and keeps the median
 *   5. switches Vext off again (sensor + boost draw 0 while asleep)
 *   6. sends distance, fill %, battery, temperature and status flags
 *   7. picks the next interval: faster when nearly full, slower when battery low
 *   8. deep-sleeps
 *
 * Arduino IDE / arduino-cli board settings (Tools menu):
 *   Board:        CubeCell-Board Plus (HTCC-AB02)
 *   LORAWAN_REGION: REGION_US915 (Helium / TTN in the US)
 *   LORAWAN_NETMODE: OTAA
 *   LORAWAN_ADR: ON
 *   LORAWAN_UPLINKMODE: UNCONFIRMED (the sketch forces this anyway)
 *   LORAWAN_RGB:        DEACTIVE (the build stops otherwise)
 *
 * Downlink (port 3, 2 bytes big-endian) sets the normal uplink interval in minutes.
 * Downlink (port 4, 2 bytes big-endian) sets the empty-can depth in mm.
 */

#include "LoRaWan_APP.h"
#include "Arduino.h"
#include <Wire.h>

// ---------------------------------------------------------------- pins ----
// Confirmed on the original unit with firmware/PinFinder (2026-10-17).
#define PIN_TRIG GPIO2
#define PIN_ECHO GPIO1   // HC-SR04 Echo is 5 V: use a 1k/2k divider (see README)

// -------------------------------------------------------- optional parts ----
// Tilt switch (SW-520D) between PIN_TILT and GND. Mount it so the switch is
// CLOSED (reads LOW) when the lid is shut. Set to 0 if not fitted.
#ifndef USE_TILT_SWITCH
#define USE_TILT_SWITCH   0
#endif
#define PIN_TILT          GPIO3

// AHT20 temperature/humidity sensor on SDA/SCL, powered from Vext.
// Set to 0 if not fitted (20 C is assumed instead).
#ifndef USE_AHT20
#define USE_AHT20         0
#endif

// ------------------------------------------------------------- settings ----
#define TX_INTERVAL_MIN      15    // normal uplink interval
#define FULL_INTERVAL_MIN    5     // interval once the can is >= NEARLY_FULL_PCT
#define LOWBAT_INTERVAL_MIN  60    // low battery: at least this long
#define LID_RETRY_SEC        60    // wait this long and retry if the lid is open
#define LID_MAX_RETRIES      5     // then send anyway with the "lid open" flag

#define NEARLY_FULL_PCT      80
#define LOW_BATT_MV          3500  // flag + slow down below this

#define EMPTY_DEPTH_MM    900     // sensor-to-bottom distance of the empty can
#define FULL_DEPTH_MM     100     // distance at which the can counts as 100 % full
#define N_SAMPLES         5       // readings per measurement (median is used)
#define SENSOR_WARMUP_MS  150     // time for MT3608 + HC-SR04 (+ AHT20) to stabilise
#define ECHO_TIMEOUT_US   30000UL // ~5 m; this clone holds Echo ~70 ms on a miss

// status flags (payload byte 5)
#define FLAG_LOW_BATT  0x01
#define FLAG_LID_OPEN  0x02
#define FLAG_NO_ECHO   0x04
#define FLAG_TEMP_OK   0x08

// ------------------------------------------------------------ LoRaWAN ----
// Fill these in from your network server (Helium console / TTN / ChirpStack).
// Byte order: MSB, exactly as shown in the console.
uint8_t devEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appKey[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                     0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };

// ABP keys (only used if LORAWAN_NETMODE is set to ABP)
uint8_t nwkSKey[16] = { 0 };
uint8_t appSKey[16] = { 0 };
uint32_t devAddr = 0;

// US915: sub-band 2 (channels 8-15 plus 500 kHz channel 65), used by TTN and Helium.
uint16_t userChannelsMask[6] = { 0xFF00, 0x0000, 0x0000, 0x0000, 0x0002, 0x0000 };

LoRaMacRegion_t loraWanRegion = ACTIVE_REGION;
DeviceClass_t loraWanClass = LORAWAN_CLASS;
uint32_t appTxDutyCycle = TX_INTERVAL_MIN * 60UL * 1000UL;
bool overTheAirActivation = LORAWAN_NETMODE;
bool loraWanAdr = LORAWAN_ADR;
bool keepNet = LORAWAN_NET_RESERVE;
// Always unconfirmed, whatever the LORAWAN_UPLINKMODE menu says: a confirmed
// uplink asks the network for an ACK every reading and retries without one,
// far past The Things Network's limit of 10 downlinks a day.
bool isTxConfirmed = false;
uint8_t appPort = 2;
uint8_t confirmedNbTrials = 4;

// The LoRaWAN library flashes the RGB LED on every transmission when built with
// LORAWAN_RGB=ACTIVE (the core's default). That wastes battery, so refuse to build.
#if LoraWan_RGB
#error "Set LORAWAN_RGB to DEACTIVE (add LORAWAN_RGB=0 to the FQBN); the RGB LED drains the battery."
#endif

static uint16_t emptyDepthMm = EMPTY_DEPTH_MM;
static uint32_t baseIntervalMs = TX_INTERVAL_MIN * 60UL * 1000UL;
static uint8_t lidRetries = 0;

// ---------------------------------------------------------- lid / tilt ----
static bool lidClosed()
{
#if USE_TILT_SWITCH
  pinMode(PIN_TILT, INPUT_PULLUP);
  delay(2);
  bool closed = digitalRead(PIN_TILT) == LOW;
  pinMode(PIN_TILT, INPUT);         // no pull-up current while asleep
  return closed;
#else
  return true;
#endif
}

// ---------------------------------------------------------- temperature ----
// Returns true and sets tempC on success. Vext must already be on.
static bool readTemperature(float &tempC)
{
#if USE_AHT20
  const uint8_t addr = 0x38;
  Wire.begin();
  Wire.beginTransmission(addr);     // calibrate (harmless if already done)
  Wire.write(0xBE); Wire.write(0x08); Wire.write(0x00);
  Wire.endTransmission();
  delay(10);
  Wire.beginTransmission(addr);     // trigger a measurement
  Wire.write(0xAC); Wire.write(0x33); Wire.write(0x00);
  if (Wire.endTransmission() != 0) { Wire.end(); return false; }
  delay(85);
  if (Wire.requestFrom(addr, (uint8_t)7) != 7) { Wire.end(); return false; }
  uint8_t b[7];
  for (uint8_t i = 0; i < 7; i++) b[i] = Wire.read();
  Wire.end();
  if (b[0] & 0x80) return false;    // still busy
  uint32_t raw = ((uint32_t)(b[3] & 0x0F) << 16) | ((uint32_t)b[4] << 8) | b[5];
  float t = raw * 200.0f / 1048576.0f - 50.0f;
  if (t <= -40.0f || t >= 85.0f) return false;
  tempC = t;
  return true;
#else
  (void)tempC;
  return false;
#endif
}

// -------------------------------------------------------------- sensor ----
// One ping. Returns the echo pulse width in us, or 0 on timeout / no echo.
static uint32_t pingOnceUs()
{
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(4);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(12);
  digitalWrite(PIN_TRIG, LOW);

  // wait for echo to go high
  uint32_t t0 = micros();
  while (digitalRead(PIN_ECHO) == LOW) {
    if (micros() - t0 > ECHO_TIMEOUT_US) return 0;
  }
  // time the high pulse
  uint32_t start = micros();
  while (digitalRead(PIN_ECHO) == HIGH) {
    if (micros() - start > ECHO_TIMEOUT_US) return 0;
  }
  return micros() - start;
}

// Measures distance (mm, 0 = no echo) and temperature. Returns true if the
// temperature reading is valid.
static bool measure(uint16_t &distMm, float &tempC)
{
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  digitalWrite(Vext, LOW);          // Vext on (active low)
  delay(SENSOR_WARMUP_MS);

  tempC = 20.0f;
  bool tempOk = readTemperature(tempC);

  uint32_t s[N_SAMPLES];
  uint8_t n = 0;
  for (uint8_t i = 0; i < N_SAMPLES; i++) {
    uint32_t us = pingOnceUs();
    if (us > 0) s[n++] = us;
    delay(60);                      // let echoes die out between pings
  }

  digitalWrite(Vext, HIGH);         // Vext off
  // don't back-power the HC-SR04 through its I/O pins while it's off
  digitalWrite(PIN_TRIG, LOW);

  if (n == 0) { distMm = 0; return tempOk; }

  // insertion sort, then take the median
  for (uint8_t i = 1; i < n; i++) {
    uint32_t v = s[i];
    int8_t j = i - 1;
    while (j >= 0 && s[j] > v) { s[j + 1] = s[j]; j--; }
    s[j + 1] = v;
  }

  // speed of sound in m/s; halve for the round trip, /1000 for mm per us
  float c = 331.3f + 0.606f * (tempOk ? tempC : 20.0f);
  distMm = (uint16_t)(s[n / 2] * c / 2000.0f);
  return tempOk;
}

static uint8_t fillPercent(uint16_t distMm)
{
  if (distMm == 0) return 0xFF;     // unknown
  if (distMm >= emptyDepthMm) return 0;
  if (distMm <= FULL_DEPTH_MM) return 100;
  return (uint8_t)(100UL * (emptyDepthMm - distMm) / (emptyDepthMm - FULL_DEPTH_MM));
}

// ------------------------------------------------------------- payload ----
// Port 2, 8 bytes:
//   [0..1] distance mm   (uint16 BE, 0 = no echo)
//   [2]    fill %        (0-100, 255 = unknown)
//   [3..4] battery mV    (uint16 BE)
//   [5]    flags         (bit0 low batt, bit1 lid open, bit2 no echo, bit3 temp valid)
//   [6..7] temperature   (int16 BE, 0.1 C)
static void prepareTxFrame(uint8_t port, bool lidOpen)
{
  uint16_t dist = 0;
  float tempC = 20.0f;
  bool tempOk = false;
  if (!lidOpen) tempOk = measure(dist, tempC);

  uint8_t fill = fillPercent(dist);
  uint16_t batt = getBatteryVoltage();

  uint8_t flags = 0;
  if (batt < LOW_BATT_MV) flags |= FLAG_LOW_BATT;
  if (lidOpen)            flags |= FLAG_LID_OPEN;
  if (!lidOpen && !dist)  flags |= FLAG_NO_ECHO;
  if (tempOk)             flags |= FLAG_TEMP_OK;

  int16_t t10 = (int16_t)(tempC * 10.0f + (tempC < 0.0f ? -0.5f : 0.5f));
  int16_t tAbs = t10 < 0 ? (int16_t)(-t10) : t10;

  Serial.printf("dist=%u mm fill=%u %% batt=%u mV temp=%s%d.%d C flags=0x%02X\r\n",
                dist, fill, batt, t10 < 0 ? "-" : "", tAbs / 10, tAbs % 10, flags);

  appDataSize = 8;
  appData[0] = dist >> 8;
  appData[1] = dist & 0xFF;
  appData[2] = fill;
  appData[3] = batt >> 8;
  appData[4] = batt & 0xFF;
  appData[5] = flags;
  appData[6] = (uint16_t)t10 >> 8;
  appData[7] = (uint16_t)t10 & 0xFF;

  // pick the next interval
  if (flags & FLAG_LOW_BATT) {
    uint32_t lowBatMs = LOWBAT_INTERVAL_MIN * 60UL * 1000UL;
    appTxDutyCycle = baseIntervalMs > lowBatMs ? baseIntervalMs : lowBatMs;
  } else if (fill != 0xFF && fill >= NEARLY_FULL_PCT) {
    uint32_t fullMs = FULL_INTERVAL_MIN * 60UL * 1000UL;
    appTxDutyCycle = baseIntervalMs < fullMs ? baseIntervalMs : fullMs;
  } else {
    appTxDutyCycle = baseIntervalMs;
  }
}

// Called by the LoRaWAN stack when a downlink arrives.
void downLinkDataHandle(McpsIndication_t *mcpsIndication)
{
  if (mcpsIndication->BufferSize < 2) return;
  uint16_t v = (mcpsIndication->Buffer[0] << 8) | mcpsIndication->Buffer[1];

  switch (mcpsIndication->Port) {
    case 3:
      if (v >= 1 && v <= 1440) {
        baseIntervalMs = v * 60UL * 1000UL;
        Serial.printf("interval -> %u min\r\n", v);
      }
      break;
    case 4:
      if (v > FULL_DEPTH_MM && v < 5000) {
        emptyDepthMm = v;
        Serial.printf("empty depth -> %u mm\r\n", v);
      }
      break;
  }
}

// ---------------------------------------------------------------- main ----
void setup()
{
  Serial.begin(115200);
  pinMode(Vext, OUTPUT);
  digitalWrite(Vext, HIGH);         // sensor off until needed
#if (AT_SUPPORT)
  enableAt();
#endif
  deviceState = DEVICE_STATE_INIT;
  LoRaWAN.ifskipjoin();
}

void loop()
{
  switch (deviceState) {
    case DEVICE_STATE_INIT:
#if (LORAWAN_DEVEUI_AUTO)
      LoRaWAN.generateDeveuiByChipID();
#endif
#if (AT_SUPPORT)
      getDevParam();
#endif
      printDevParam();
      LoRaWAN.init(loraWanClass, loraWanRegion);
      deviceState = DEVICE_STATE_JOIN;
      break;

    case DEVICE_STATE_JOIN:
      LoRaWAN.join();
      break;

    case DEVICE_STATE_SEND: {
      bool closed = lidClosed();
      if (!closed && lidRetries < LID_MAX_RETRIES) {
        // lid open (being emptied / filled): don't measure, try again soon
        lidRetries++;
        Serial.printf("lid open, retry %u in %u s\r\n", lidRetries, LID_RETRY_SEC);
        LoRaWAN.cycle(LID_RETRY_SEC * 1000UL);
        deviceState = DEVICE_STATE_SLEEP;
        break;
      }
      lidRetries = 0;
      prepareTxFrame(appPort, !closed);
      LoRaWAN.send();
      deviceState = DEVICE_STATE_CYCLE;
      break;
    }

    case DEVICE_STATE_CYCLE:
      txDutyCycleTime = appTxDutyCycle + randr(0, APP_TX_DUTYCYCLE_RND);
      LoRaWAN.cycle(txDutyCycleTime);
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
