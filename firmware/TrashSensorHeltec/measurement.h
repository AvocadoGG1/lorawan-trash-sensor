#pragma once

#include <stdint.h>

// Plain C++98 so the same file also builds on the CubeCell core
// (firmware/TrashSensorHeltec keeps an identical copy).
static const uint16_t SENSOR_MIN_MM = 30;
static const uint16_t SENSOR_MAX_MM = 4500;
static const uint16_t LID_TOLERANCE_MM = 40;
static const uint8_t UNKNOWN_FILL = 255;

// Feed bytes from a single measurement cycle. The first valid in-range
// frame is discarded after warmup.
class A02FrameParser {
 public:
  A02FrameParser() : index(0), first(true) { frame[0] = frame[1] = frame[2] = frame[3] = 0; }

  bool push(uint8_t byte, uint16_t &distance)
  {
    if (index == 0 && byte != 0xFF) return false;
    frame[index++] = byte;
    if (index < sizeof(frame)) return false;
    if (uint8_t(frame[0] + frame[1] + frame[2]) != frame[3]) {
      resync();
      return false;
    }
    uint16_t mm = (uint16_t(frame[1]) << 8) | frame[2];
    if (mm < SENSOR_MIN_MM || mm > SENSOR_MAX_MM) {
      resync();
      return false;
    }
    index = 0;
    if (first) {
      first = false;
      return false;
    }
    distance = mm;
    return true;
  }

 private:
  void resync()
  {
    for (uint8_t i = 1; i < sizeof(frame); i++) {
      if (frame[i] == 0xFF) {
        uint8_t n = uint8_t(sizeof(frame) - i);
        for (uint8_t j = 0; j < n; j++) frame[j] = frame[i + j];
        index = n;
        return;
      }
    }
    index = 0;
  }

  uint8_t frame[4];
  uint8_t index;
  bool first;
};

inline bool isLidClosed(uint16_t distance, uint16_t lid)
{
  int32_t difference = int32_t(distance) - lid;
  return lid != 0 && distance != 0 &&
         difference >= -int32_t(LID_TOLERANCE_MM) && difference <= LID_TOLERANCE_MM;
}

inline uint8_t fillPercent(uint16_t distance, uint16_t empty, uint16_t full)
{
  if (distance == 0) return UNKNOWN_FILL;
  if (distance >= empty) return 0;
  if (distance <= full) return 100;
  return uint8_t(100UL * (empty - distance) / (empty - full));
}

// ------------------------------------------------------ report interval ----
static const uint16_t MIN_INTERVAL_MIN = 5;      // port 3 range
static const uint16_t MAX_INTERVAL_MIN = 1440;
static const uint16_t FULL_INTERVAL_MIN = 5;     // once the bin is >= NEARLY_FULL_PCT
static const uint16_t LOWBAT_INTERVAL_MIN = 60;  // low battery: at least this long
static const uint8_t NEARLY_FULL_PCT = 80;

// Airtime budget: The Things Network fair use, 30 s of uplink a day. Settings
// reports (port 7) get a fixed share of it, MAX_REPORTS_PER_DAY at DR0; the
// periodic readings get the rest.
static const uint32_t DAILY_AIRTIME_MS = 30000;
static const uint8_t UPLINK_BYTES = 8;           // port 2 reading
static const uint8_t SETTINGS_REPORT_PORT = 7;
static const uint8_t SETTINGS_REPORT_BYTES = 11; // fits US915 DR0 (11 bytes max)
static const uint8_t REPORT_BURST = 4;           // reports that may go out back to back
static const uint16_t REPORT_REFILL_MIN = 360;   // one more allowed per 6 h
static const uint8_t MAX_REPORTS_PER_DAY = REPORT_BURST + 1440 / REPORT_REFILL_MIN;

// Time on air in microseconds of an uplink with 'payloadBytes' of application
// data at US915 data rate 'dr' (DR0 SF10 ... DR3 SF7 at 125 kHz, DR4 SF8 at
// 500 kHz). Unknown data rates count as DR0, the slowest. LoRaWAN adds 13
// bytes; 8-symbol preamble, explicit header, CRC on, coding rate 4/5.
inline uint32_t uplinkAirtimeUs(uint8_t dr, uint8_t payloadBytes)
{
  static const uint8_t SF[5] = { 10, 9, 8, 7, 8 };
  uint8_t sf = dr <= 4 ? SF[dr] : 10;
  uint32_t symbolUs = (1UL << sf) * 1000UL / (dr == 4 ? 500UL : 125UL);
  int32_t bits = 8L * (payloadBytes + 13) - 4L * sf + 28 + 16;
  int32_t perBlock = 4L * sf;                    // low data rate optimize is off for all of these
  int32_t blocks = bits > 0 ? (bits + perBlock - 1) / perBlock : 0;
  uint32_t symbols = 8 + uint32_t(blocks) * 5;
  return symbolUs * 49 / 4 + symbols * symbolUs; // preamble is 12.25 symbols
}

// Shortest interval in minutes that keeps the readings inside their share of
// the daily budget at this data rate (DR0: 20, DR3: 4).
inline uint16_t minIntervalForAirtime(uint8_t dr)
{
  uint32_t budgetUs = DAILY_AIRTIME_MS * 1000UL -
                      uint32_t(MAX_REPORTS_PER_DAY) * uplinkAirtimeUs(0, SETTINGS_REPORT_BYTES);
  uint32_t need = uplinkAirtimeUs(dr, UPLINK_BYTES) * 1440UL;
  return uint16_t((need + budgetUs - 1) / budgetUs);
}

// Minutes until the next reading. A low battery never shortens the
// configured interval; a nearly full bin reports faster; the data rate sets
// a floor so the airtime budget holds.
inline uint16_t nextIntervalMin(bool lowBattery, uint8_t fill, uint16_t configured, uint8_t dr)
{
  uint16_t minutes = configured;
  if (lowBattery) {
    if (minutes < LOWBAT_INTERVAL_MIN) minutes = LOWBAT_INTERVAL_MIN;
  } else if (fill != UNKNOWN_FILL && fill >= NEARLY_FULL_PCT && FULL_INTERVAL_MIN < minutes) {
    minutes = FULL_INTERVAL_MIN;
  }
  uint16_t shortest = minIntervalForAirtime(dr);
  return minutes < shortest ? shortest : minutes;
}

// Settings reports: REPORT_BURST at once, then one per REPORT_REFILL_MIN of
// elapsed reading intervals, so never more than MAX_REPORTS_PER_DAY a day.
class ReportLimiter {
 public:
  ReportLimiter() : tokens(REPORT_BURST), minutes(0) {}

  void elapsed(uint16_t m)
  {
    minutes += m;
    while (minutes >= REPORT_REFILL_MIN) {
      minutes -= REPORT_REFILL_MIN;
      if (tokens < REPORT_BURST) tokens++;
    }
  }

  bool available() const { return tokens > 0; }

  bool take()
  {
    if (!tokens) return false;
    tokens--;
    return true;
  }

 private:
  uint8_t tokens;
  uint32_t minutes;
};

// ----------------------------------------------------------- downlinks ----
// Result of the last downlink, sent in the settings report.
enum {
  DL_NONE = 0,          // no downlink since boot
  DL_OK = 1,            // accepted and saved
  DL_OUT_OF_RANGE = 2,  // refused: value outside the allowed range
  DL_CONFLICT = 3,      // refused: full >= empty, or lid >= empty
  DL_BAD_LENGTH = 4,    // refused: wrong payload length
  DL_UNKNOWN_PORT = 5   // refused: no setting on this port
};

inline const char *downlinkResultText(uint8_t result)
{
  switch (result) {
    case DL_NONE:         return "none";
    case DL_OK:           return "accepted";
    case DL_OUT_OF_RANGE: return "refused, out of range";
    case DL_CONFLICT:     return "refused, conflicts with another setting";
    case DL_BAD_LENGTH:   return "refused, wrong length";
    default:              return "refused, unknown port";
  }
}

// S is any struct with uint16_t intervalMin, emptyMm, fullMm and lidMm.
// The geometry rule: 0 < lid < empty and full < empty, all within the
// sensor's range. Each setter changes nothing unless it returns DL_OK.
template <class S> bool settingsValid(const S &s)
{
  if (s.intervalMin < MIN_INTERVAL_MIN || s.intervalMin > MAX_INTERVAL_MIN) return false;
  if (s.emptyMm <= SENSOR_MIN_MM || s.emptyMm > SENSOR_MAX_MM) return false;
  if (s.fullMm < SENSOR_MIN_MM || s.fullMm >= s.emptyMm) return false;
  if (s.lidMm != 0 && (s.lidMm < SENSOR_MIN_MM || s.lidMm >= s.emptyMm)) return false;
  return true;
}

template <class S> uint8_t setIntervalMin(S &s, uint16_t v)
{
  if (v < MIN_INTERVAL_MIN || v > MAX_INTERVAL_MIN) return DL_OUT_OF_RANGE;
  s.intervalMin = v;
  return DL_OK;
}

template <class S> uint8_t setDepthsMm(S &s, uint16_t empty, uint16_t full)
{
  if (empty <= SENSOR_MIN_MM || empty > SENSOR_MAX_MM) return DL_OUT_OF_RANGE;
  if (full < SENSOR_MIN_MM || full > SENSOR_MAX_MM) return DL_OUT_OF_RANGE;
  if (full >= empty || (s.lidMm != 0 && s.lidMm >= empty)) return DL_CONFLICT;
  s.emptyMm = empty;
  s.fullMm = full;
  return DL_OK;
}

template <class S> uint8_t setEmptyMm(S &s, uint16_t v) { return setDepthsMm(s, v, s.fullMm); }
template <class S> uint8_t setFullMm(S &s, uint16_t v)  { return setDepthsMm(s, s.emptyMm, v); }

template <class S> uint8_t setLidMm(S &s, uint16_t v)
{
  if (v != 0 && (v < SENSOR_MIN_MM || v > SENSOR_MAX_MM)) return DL_OUT_OF_RANGE;
  if (v != 0 && v >= s.emptyMm) return DL_CONFLICT;
  s.lidMm = v;
  return DL_OK;
}

// Ports 3-6 take one big-endian uint16. Port 4 also takes 4 bytes, empty
// then full, checked together so the order of the two no longer matters.
template <class S> uint8_t applyDownlink(S &s, uint8_t port, const uint8_t *b, uint8_t len)
{
  if (port < 3 || port > 6) return DL_UNKNOWN_PORT;
  if (port == 4 && len == 4)
    return setDepthsMm(s, uint16_t((b[0] << 8) | b[1]), uint16_t((b[2] << 8) | b[3]));
  if (len != 2) return DL_BAD_LENGTH;
  uint16_t v = uint16_t((b[0] << 8) | b[1]);
  switch (port) {
    case 3:  return setIntervalMin(s, v);
    case 4:  return setEmptyMm(s, v);
    case 5:  return setLidMm(s, v);
    default: return setFullMm(s, v);
  }
}

// Settings report, port 7, SETTINGS_REPORT_BYTES bytes:
//   [0]     high nibble: result of the last downlink (DL_*)
//           low nibble:  its port (0 = none since boot, 15 = 15 or higher)
//   [1..2]  configured interval, min    [3..4]  interval in use, min
//   [5..6]  empty mm   [7..8]  full mm   [9..10] lid mm (0 = off)
template <class S>
uint8_t encodeSettingsReport(uint8_t *out, const S &s, uint8_t lastPort, uint8_t lastResult,
                             uint16_t intervalInUse)
{
  const uint16_t v[5] = { s.intervalMin, intervalInUse, s.emptyMm, s.fullMm, s.lidMm };
  out[0] = uint8_t((lastResult << 4) | (lastPort > 15 ? 15 : lastPort));
  for (uint8_t i = 0; i < 5; i++) {
    out[1 + 2 * i] = uint8_t(v[i] >> 8);
    out[2 + 2 * i] = uint8_t(v[i] & 0xFF);
  }
  return SETTINGS_REPORT_BYTES;
}
