#pragma once

#include <stdint.h>

// Battery voltage from the STM32WL ADC, kept free of Arduino calls so
// tests/link_battery_test.cpp can run it on a PC.
//
// On the RAK3172 the ADC reference is VDDA, which is fixed to the module
// supply (RUI3 docs, analogReference(): "ADC voltage reference for RAK3172
// is fixed to VDD voltage"). On rev A that is the MCP1700 +3V3 rail. Once
// the battery drops below about 3.4 V the LDO drops out and VDDA follows the
// battery down, so a conversion that assumes VDDA = 3.3 V stops falling
// (issue #23). The internal reference VREFINT does not depend on VDDA, and
// ST measures it in production at VDDA = 3.3 V and stores the 12-bit result
// (VREFINT_CAL) at 0x1FFF75AA. Then
//   VDDA = 3300 mV * VREFINT_CAL / VREFINT_raw
// (STM32CubeWL stm32wlxx_ll_adc.h: VREFINT_CAL_ADDR, VREFINT_CAL_VREF,
// __LL_ADC_CALC_VREFANALOG_VOLTAGE). Full scale is 4095 as in ST's
// __LL_ADC_CALC_DATA_TO_VOLTAGE.

static const uint32_t VREFINT_CAL_VREF_MV = 3300UL;
static const uint32_t ADC_FULL_SCALE_12BIT = 4095UL;
static const uint32_t VDDA_MIN_MV = 1620UL;   // STM32WLE5 minimum VDDA (ADC on)
static const uint32_t VDDA_MAX_MV = 3600UL;
static const uint32_t VBAT_DIVIDER = 2UL;     // VBAT_SENSE = battery / 2 (1M + 1M)

// VDDA in mV from the sum of n 12-bit VREFINT conversions and the factory
// calibration value. Returns 0 when the inputs are unusable (no reading,
// blank calibration word, or a result outside the STM32WL supply range).
static inline uint32_t vddaFromVrefint(uint32_t vrefintSum, uint8_t n, uint16_t vrefintCal)
{
  if (vrefintSum == 0 || n == 0 || vrefintCal == 0 || vrefintCal == 0xFFFF) return 0;
  uint64_t num = (uint64_t)VREFINT_CAL_VREF_MV * vrefintCal * n;
  uint32_t mv = (uint32_t)((num + vrefintSum / 2) / vrefintSum);
  if (mv < VDDA_MIN_MV || mv > VDDA_MAX_MV) return 0;
  return mv;
}

// Battery voltage in mV from the sum of n 12-bit VBAT_SENSE conversions,
// taken with the ADC referenced to vddaMv.
static inline uint16_t batteryMvFromAdc(uint32_t senseSum, uint8_t n, uint32_t vddaMv)
{
  if (n == 0) return 0;
  uint64_t num = (uint64_t)senseSum * vddaMv * VBAT_DIVIDER;
  uint64_t den = (uint64_t)n * ADC_FULL_SCALE_12BIT;
  uint64_t mv = (num + den / 2) / den;
  return mv > 0xFFFF ? 0xFFFF : (uint16_t)mv;
}
