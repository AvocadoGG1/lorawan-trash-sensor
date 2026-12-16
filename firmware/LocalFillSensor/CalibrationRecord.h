#ifndef LOCAL_FILL_CALIBRATION_RECORD_H
#define LOCAL_FILL_CALIBRATION_RECORD_H
#include <stdint.h>

// Pure storage format: no Arduino or flash calls. Two slots, each in its own
// flash row, are written alternately. An interrupted write can only damage the
// older slot; its checksum then fails and the previous calibration stays in use.
namespace FillSensor {
const int CalibrationMinMm = 20;
const int CalibrationMaxMm = 4000;
const uint8_t CalibrationBytes = 18;

struct CalibrationRecord { uint32_t sequence; int emptyMm; int fullMm; };

inline bool validCalibration(int emptyMm, int fullMm, int minSpanMm) {
  return fullMm >= CalibrationMinMm && emptyMm <= CalibrationMaxMm &&
         emptyMm > fullMm && emptyMm - fullMm >= minSpanMm;
}

inline uint32_t crc32(const uint8_t *data, uint8_t size) {
  uint32_t crc = 0xffffffffUL;
  for (uint8_t i = 0; i < size; ++i) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; ++bit)
      crc = (crc >> 1) ^ ((crc & 1) ? 0xedb88320UL : 0);
  }
  return ~crc;
}

inline void putLe(uint8_t *out, uint32_t value, uint8_t size) {
  for (uint8_t i = 0; i < size; ++i) out[i] = (uint8_t)(value >> (8 * i));
}

inline uint32_t getLe(const uint8_t *in, uint8_t size) {
  uint32_t value = 0;
  for (uint8_t i = 0; i < size; ++i) value |= (uint32_t)in[i] << (8 * i);
  return value;
}

// Layout: magic(4) version(2) sequence(4) empty(2) full(2) crc32(4).
const uint32_t CalibrationMagic = 0x4c4c4946UL; // "FILL"
const uint16_t CalibrationVersion = 1;

inline void encodeCalibration(const CalibrationRecord &record, uint8_t *out) {
  putLe(out, CalibrationMagic, 4);
  putLe(out + 4, CalibrationVersion, 2);
  putLe(out + 6, record.sequence, 4);
  putLe(out + 10, (uint32_t)record.emptyMm, 2);
  putLe(out + 12, (uint32_t)record.fullMm, 2);
  putLe(out + 14, crc32(out, 14), 4);
}

inline bool decodeCalibration(const uint8_t *in, CalibrationRecord &record) {
  if (getLe(in, 4) != CalibrationMagic ||
      getLe(in + 4, 2) != CalibrationVersion ||
      getLe(in + 14, 4) != crc32(in, 14)) return false;
  record.sequence = getLe(in + 6, 4);
  record.emptyMm = (int)getLe(in + 10, 2);
  record.fullMm = (int)getLe(in + 12, 2);
  return validCalibration(record.emptyMm, record.fullMm, 1);
}

// Returns the slot (0 or 1) holding the newest valid record, or -1 if neither
// is usable. Sequence comparison survives wraparound.
inline int8_t newestCalibration(const uint8_t *slot0, const uint8_t *slot1,
                                CalibrationRecord &record) {
  CalibrationRecord a, b;
  const bool okA = decodeCalibration(slot0, a);
  const bool okB = decodeCalibration(slot1, b);
  if (!okA && !okB) return -1;
  const bool useB = okB && (!okA || (int32_t)(b.sequence - a.sequence) > 0);
  record = useB ? b : a;
  return useB ? 1 : 0;
}
} // namespace FillSensor
#endif
