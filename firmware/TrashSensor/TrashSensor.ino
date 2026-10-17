/*
 * LoRaWAN trash-can fill-level sensor
 * Recreation of: Heltec CubeCell HTCC-AB02 (Board Plus) + HC-SR04 + MT3608 boost + 1S LiPo
 *
 * Every TX_INTERVAL_MIN minutes the node:
 *   1. switches on Vext (3.3 V) -> MT3608 boosts to 5 V -> HC-SR04 powers up
 *   2. takes N_SAMPLES ultrasonic readings and keeps the median
 *   3. switches Vext off again (sensor + boost draw 0 while asleep)
 *   4. sends distance, fill %, and battery voltage over LoRaWAN
 *   5. deep-sleeps (~10 uA on the CubeCell)
 *
 * Arduino IDE / arduino-cli board settings (Tools menu):
 *   Board:        CubeCell-Board Plus (HTCC-AB02)
 *   LORAWAN_REGION: your region (e.g. REGION_US915 / REGION_EU868)
 *   LORAWAN_NETMODE: OTAA
 *   LORAWAN_ADR: ON
 *   LORAWAN_UPLINKMODE: UNCONFIRMED
 *
 * Downlink (port 3, 2 bytes big-endian) sets the uplink interval in minutes.
 * Downlink (port 4, 2 bytes big-endian) sets the empty-can depth in mm.
 */

#include "LoRaWan_APP.h"
#include "Arduino.h"

// ---------------------------------------------------------------- pins ----
// Confirmed on the original unit with firmware/PinFinder (2026-10-17).
#define PIN_TRIG GPIO2
#define PIN_ECHO GPIO1   // HC-SR04 Echo is 5 V: use a 1k/2k divider (see README)

// ------------------------------------------------------------- settings ----
#define TX_INTERVAL_MIN   15      // default uplink interval
#define EMPTY_DEPTH_MM    900     // sensor-to-bottom distance of the empty can
#define FULL_DEPTH_MM     100     // distance at which the can counts as 100 % full
#define N_SAMPLES         5       // readings per measurement (median is used)
#define SENSOR_WARMUP_MS  150     // time for MT3608 + HC-SR04 to stabilise
#define ECHO_TIMEOUT_US   30000UL // ~5 m; this clone holds Echo ~70 ms on a miss

// ------------------------------------------------------------ LoRaWAN ----
// Fill these in from your network server (TTN / Helium / ChirpStack).
// Byte order: MSB, exactly as shown in the TTN console.
uint8_t devEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appEui[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };
uint8_t appKey[] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                     0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };

// ABP keys (only used if LORAWAN_NETMODE is set to ABP)
uint8_t nwkSKey[16] = { 0 };
uint8_t appSKey[16] = { 0 };
uint32_t devAddr = 0;

// US915/AU915: sub-band 2 (channels 8-15), used by TTN and most gateways.
uint16_t userChannelsMask[6] = { 0xFF00, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000 };

LoRaMacRegion_t loraWanRegion = ACTIVE_REGION;
DeviceClass_t loraWanClass = LORAWAN_CLASS;
uint32_t appTxDutyCycle = TX_INTERVAL_MIN * 60UL * 1000UL;
bool overTheAirActivation = LORAWAN_NETMODE;
bool loraWanAdr = LORAWAN_ADR;
bool keepNet = LORAWAN_NET_RESERVE;
bool isTxConfirmed = LORAWAN_UPLINKMODE;
uint8_t appPort = 2;
uint8_t confirmedNbTrials = 4;

static uint16_t emptyDepthMm = EMPTY_DEPTH_MM;

// -------------------------------------------------------------- sensor ----
// One ping. Returns distance in mm, or 0 on timeout / no echo.
static uint16_t pingOnce()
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
  uint32_t us = micros() - start;

  // speed of sound ~343 m/s at 20 C -> 0.1715 mm per us (round trip / 2)
  return (uint16_t)((us * 1715UL) / 10000UL);
}

static uint16_t measureDistanceMm()
{
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  digitalWrite(Vext, LOW);          // Vext on (active low)
  delay(SENSOR_WARMUP_MS);

  uint16_t s[N_SAMPLES];
  uint8_t n = 0;
  for (uint8_t i = 0; i < N_SAMPLES; i++) {
    uint16_t d = pingOnce();
    if (d > 0) s[n++] = d;
    delay(60);                      // let echoes die out between pings
  }

  digitalWrite(Vext, HIGH);         // Vext off
  // don't back-power the HC-SR04 through its I/O pins while it's off
  digitalWrite(PIN_TRIG, LOW);

  if (n == 0) return 0;

  // insertion sort, then take the median
  for (uint8_t i = 1; i < n; i++) {
    uint16_t v = s[i];
    int8_t j = i - 1;
    while (j >= 0 && s[j] > v) { s[j + 1] = s[j]; j--; }
    s[j + 1] = v;
  }
  return s[n / 2];
}

static uint8_t fillPercent(uint16_t distMm)
{
  if (distMm == 0) return 0xFF;     // unknown
  if (distMm >= emptyDepthMm) return 0;
  if (distMm <= FULL_DEPTH_MM) return 100;
  return (uint8_t)(100UL * (emptyDepthMm - distMm) / (emptyDepthMm - FULL_DEPTH_MM));
}

// ------------------------------------------------------------- payload ----
// Port 2, 5 bytes:
//   [0..1] distance mm (uint16 BE, 0 = no echo)
//   [2]    fill %      (0-100, 255 = unknown)
//   [3..4] battery mV  (uint16 BE)
static void prepareTxFrame(uint8_t port)
{
  uint16_t dist = measureDistanceMm();
  uint8_t fill = fillPercent(dist);
  uint16_t batt = getBatteryVoltage();

  Serial.printf("dist=%u mm fill=%u %% batt=%u mV\r\n", dist, fill, batt);

  appDataSize = 5;
  appData[0] = dist >> 8;
  appData[1] = dist & 0xFF;
  appData[2] = fill;
  appData[3] = batt >> 8;
  appData[4] = batt & 0xFF;
}

// Called by the LoRaWAN stack when a downlink arrives.
void downLinkDataHandle(McpsIndication_t *mcpsIndication)
{
  if (mcpsIndication->BufferSize < 2) return;
  uint16_t v = (mcpsIndication->Buffer[0] << 8) | mcpsIndication->Buffer[1];

  switch (mcpsIndication->Port) {
    case 3:
      if (v >= 1 && v <= 1440) {
        appTxDutyCycle = v * 60UL * 1000UL;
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

    case DEVICE_STATE_SEND:
      prepareTxFrame(appPort);
      LoRaWAN.send();
      deviceState = DEVICE_STATE_CYCLE;
      break;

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
