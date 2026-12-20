#undef NDEBUG // the checks below are assert()s
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include "../firmware/TrashSensorRAK3172/battery.h"
#include "../firmware/TrashSensorRAK3172/lorawan_link.h"

static uint16_t simVrefintRaw(uint32_t vddaMv, uint16_t cal)
{
  double raw = (double)cal * (double)VREFINT_CAL_VREF_MV / (double)vddaMv;
  long rounded = lround(raw);
  if (rounded < 0) return 0;
  if (rounded > 4095) return 4095;
  return (uint16_t)rounded;
}

static uint16_t simSenseRaw(uint32_t battMv, uint32_t vddaMv)
{
  double pinMv = (double)battMv / (double)VBAT_DIVIDER;
  double raw = pinMv / (double)vddaMv * (double)ADC_FULL_SCALE_12BIT;
  long rounded = lround(raw);
  if (rounded < 0) return 0;
  if (rounded > 4095) return 4095;
  return (uint16_t)rounded;
}

static void testBattery()
{
  const uint16_t cal = 1510; // typical STM32WL VREFINT_CAL (~1.217 V at 3.3 V)

  // Nominal VDD = 3.3 V with full, nominal, and low-threshold batteries.
  assert(vddaFromVrefint(cal, 1, cal) == 3300);
  const uint32_t nominalBatts[] = { 4200, 3700, 3500 };
  for (size_t i = 0; i < sizeof(nominalBatts) / sizeof(nominalBatts[0]); ++i) {
    uint32_t batt = nominalBatts[i];
    uint16_t vref = simVrefintRaw(3300, cal);
    uint16_t sense = simSenseRaw(batt, 3300);
    uint32_t vdda = vddaFromVrefint(vref, 1, cal);
    assert(vdda == 3300);
    uint16_t mv = batteryMvFromAdc(sense, 1, vdda);
    assert(std::abs((int)mv - (int)batt) <= 3);
  }

  // LDO dropout case: battery = 3.0 V and VDDA drops to 3.0 V.
  // Without VREFINT compensation the reading sticks near 3300 mV; with it,
  // the reading tracks ~3000 mV.
  {
    uint16_t vref = simVrefintRaw(3000, cal);
    uint16_t sense = simSenseRaw(3000, 3000);
    uint32_t vdda = vddaFromVrefint(vref, 1, cal);
    assert(std::abs((int)vdda - 3000) <= 3);
    uint16_t naiveMv = batteryMvFromAdc(sense, 1, 3300);
    assert(naiveMv >= 3295); // uncompensated reading stuck near 3300 mV
    uint16_t compMv = batteryMvFromAdc(sense, 1, vdda);
    assert(std::abs((int)compMv - 3000) <= 5);
  }

  // Sweep battery from 4.2 V down to 2.5 V with a 3.3 V LDO (100 mV dropout).
  for (uint32_t batt = 4200; batt >= 2500; batt -= 50) {
    uint32_t vddaTrue = (batt > 3400) ? 3300 : (batt - 100);
    uint16_t vref = simVrefintRaw(vddaTrue, cal);
    uint16_t sense = simSenseRaw(batt, vddaTrue);
    uint32_t vdda = vddaFromVrefint(vref, 1, cal);
    assert(std::abs((int)vdda - (int)vddaTrue) <= 4);
    uint16_t mv = batteryMvFromAdc(sense, 1, vdda);
    assert(std::abs((int)mv - (int)batt) <= 6);
  }

  // Multi-sample averaging (n = 4).
  {
    uint32_t vrefSum = 1660 + 1661 + 1662 + 1661; // average 1661 -> 3000 mV
    uint32_t vdda = vddaFromVrefint(vrefSum, 4, cal);
    assert(vdda == 3000);
    uint32_t senseSum = 2047 + 2048 + 2048 + 2047; // average 2047.5 -> 3000 mV
    uint16_t mv = batteryMvFromAdc(senseSum, 4, vdda);
    assert(mv == 3000);
  }

  // Invalid inputs.
  assert(vddaFromVrefint(0, 4, cal) == 0);
  assert(vddaFromVrefint(6040, 0, cal) == 0);
  assert(vddaFromVrefint(6040, 4, 0) == 0);
  assert(vddaFromVrefint(6040, 4, 0xFFFF) == 0);

  // Out-of-range VDDA (< 1620 mV or > 3600 mV) is rejected.
  assert(vddaFromVrefint(4095 * 4, 4, cal) == 0);  // ~1217 mV < VDDA_MIN_MV
  assert(vddaFromVrefint(1000 * 4, 4, cal) == 0);  // ~4983 mV > VDDA_MAX_MV
  assert(vddaFromVrefint(simVrefintRaw(1610, cal), 1, cal) == 0);
  assert(vddaFromVrefint(simVrefintRaw(3620, cal), 1, cal) == 0);
  assert(vddaFromVrefint(simVrefintRaw(1650, cal), 1, cal) != 0);
  assert(vddaFromVrefint(simVrefintRaw(3580, cal), 1, cal) != 0);

  assert(batteryMvFromAdc(2048, 0, 3300) == 0);
  assert(batteryMvFromAdc(0, 4, 3300) == 0);
  assert(batteryMvFromAdc(0xFFFFFFFFUL, 1, 3300) == 0xFFFF);
}

static void checkJoinBudget(uint32_t toaMs,
                            uint32_t after11hSec = JOIN_RETRY_AFTER_11H_SEC,
                            uint32_t episodeSec = 0)
{
  JoinBackoff backoff(after11hSec);
  uint64_t tSec = 0;
  uint32_t airtimeFirstHour = 0;
  uint32_t airtimeNext10h = 0;
  uint32_t airtimeDay1 = 0;
  uint32_t airtimeDay2 = 0;

  const uint64_t t1h = 3600ULL;
  const uint64_t t11h = 11ULL * 3600ULL;
  const uint64_t t35h = t11h + 24ULL * 3600ULL;
  const uint64_t t59h = t35h + 24ULL * 3600ULL;
  const uint64_t t83h = t59h + 24ULL * 3600ULL;

  uint64_t times[256];
  size_t count = 0;

  while (tSec < t83h) {
    assert(count < sizeof(times) / sizeof(times[0]));
    times[count++] = tSec;
    if (tSec < t1h) airtimeFirstHour += toaMs;
    else if (tSec < t11h) airtimeNext10h += toaMs;
    else if (tSec < t35h) airtimeDay1 += toaMs;
    else if (tSec < t59h) airtimeDay2 += toaMs;
    tSec += episodeSec + backoff.next();
  }

  assert(airtimeFirstHour > 0 && airtimeFirstHour <= JOIN_BUDGET_FIRST_HOUR_MS);
  assert(airtimeNext10h > 0 && airtimeNext10h <= JOIN_BUDGET_NEXT_10H_MS);
  assert(airtimeDay1 > 0 && airtimeDay1 <= JOIN_BUDGET_PER_DAY_MS);
  assert(airtimeDay2 > 0 && airtimeDay2 <= JOIN_BUDGET_PER_DAY_MS);

  // Sliding-window checks across all three LoRaWAN section 7 regimes.
  for (size_t i = 0; i < count; ++i) {
    uint64_t start = times[i];
    if (start < t1h) {
      uint32_t sum = 0;
      for (size_t j = i; j < count && times[j] < start + t1h && times[j] < t1h; ++j) sum += toaMs;
      assert(sum <= JOIN_BUDGET_FIRST_HOUR_MS);
    } else if (start < t11h) {
      uint32_t sum = 0;
      for (size_t j = i; j < count && times[j] < start + 10ULL * 3600ULL && times[j] < t11h; ++j) sum += toaMs;
      assert(sum <= JOIN_BUDGET_NEXT_10H_MS);
    } else {
      uint32_t sum = 0;
      for (size_t j = i; j < count && times[j] < start + 24ULL * 3600ULL; ++j) sum += toaMs;
      assert(sum <= JOIN_BUDGET_PER_DAY_MS);
    }
  }
}

static void testJoinBackoff()
{
  // Boundary checks on joinRetryDelaySec().
  assert(joinRetryDelaySec(0) == JOIN_RETRY_FIRST_HOUR_SEC);
  assert(joinRetryDelaySec(3599) == JOIN_RETRY_FIRST_HOUR_SEC);
  assert(joinRetryDelaySec(3600) == JOIN_RETRY_TO_11H_SEC);
  assert(joinRetryDelaySec(11UL * 3600UL - 1) == JOIN_RETRY_TO_11H_SEC);
  assert(joinRetryDelaySec(11UL * 3600UL) == JOIN_RETRY_AFTER_11H_SEC);
  assert(joinRetryDelaySec(100UL * 3600UL) == JOIN_RETRY_AFTER_11H_SEC);
  assert(joinRetryDelaySec(11UL * 3600UL, JOIN_RETRY_AFTER_11H_BURST_SEC) == JOIN_RETRY_AFTER_11H_BURST_SEC);

  // Exact JoinBackoff schedule: 6 x 10 min, 10 x 1 h, then 6 h forever.
  JoinBackoff b;
  for (int i = 0; i < 6; ++i) assert(b.next() == 600);
  for (int i = 0; i < 10; ++i) assert(b.next() == 3600);
  for (int i = 0; i < 20; ++i) assert(b.next() == 21600);

  // CubeCell US915 16-trial schedule: 6 x 10 min, 10 x 1 h, then 12 h forever.
  JoinBackoff burst(JOIN_RETRY_AFTER_11H_BURST_SEC);
  for (int i = 0; i < 6; ++i) assert(burst.next() == 600);
  for (int i = 0; i < 10; ++i) assert(burst.next() == 3600);
  for (int i = 0; i < 20; ++i) assert(burst.next() == 43200);
  burst.reset();
  assert(burst.next() == 600);

  // reset() restarts at 10 min.
  b.reset();
  assert(b.next() == 600);
  assert(b.next() == 600);

  // Saturates elapsedSec instead of wrapping back to 10 min after ~136 years.
  b.reset();
  for (int i = 0; i < 6; ++i) assert(b.next() == 600);
  for (int i = 0; i < 10; ++i) assert(b.next() == 3600);
  for (int i = 0; i < 250000; ++i) assert(b.next() == 21600);

  // LoRaWAN 1.0.3 / 1.0.4 section 7 airtime budgets:
  //   US915 DR0 (SF10 / 125 kHz, 23-byte Join-Request): ~371 ms
  //   EU868 DR0 (SF12 / 125 kHz, 23-byte Join-Request): ~1483 ms
  //   CubeCell US915 16-trial burst (8 x DR0 + 8 x DR4): ~3171 ms (issue #38)
  checkJoinBudget(371);
  checkJoinBudget(1483);
  checkJoinBudget(3171, JOIN_RETRY_AFTER_11H_BURST_SEC, 0);
  checkJoinBudget(3171, JOIN_RETRY_AFTER_11H_BURST_SEC, 100);
}

static void testLinkMonitor()
{
  // Normal operation: check every 16 uplinks; answered resets misses.
  LinkMonitor mon(16, 3);
  for (int cycle = 0; cycle < 3; ++cycle) {
    for (int i = 0; i < 15; ++i) {
      assert(!mon.startUplink());
      assert(!mon.lost());
      assert(mon.missedChecks() == 0);
    }
    assert(mon.startUplink());
    assert(!mon.lost());
    mon.answered();
    assert(mon.missedChecks() == 0);
  }

  // Silent misses (no callback, e.g. unacknowledged confirmed uplink on CubeCell):
  // after 1 miss every uplink carries a check; 3 misses in a row -> lost().
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink()); // check #1 sent
  assert(!mon.lost() && mon.missedChecks() == 0);

  assert(mon.startUplink()); // check #1 missed -> check #2 sent
  assert(!mon.lost() && mon.missedChecks() == 1);

  assert(mon.startUplink()); // check #2 missed -> check #3 sent
  assert(!mon.lost() && mon.missedChecks() == 2);

  assert(mon.startUplink()); // check #3 missed -> lost!
  assert(mon.lost() && mon.missedChecks() == 3);

  // reset() clears state and restarts the 16-uplink cadence.
  mon.reset();
  assert(!mon.lost() && mon.missedChecks() == 0);
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink());

  // Recovery after 2 misses restores the normal cadence.
  assert(mon.startUplink()); // miss 1
  assert(mon.missedChecks() == 1);
  assert(mon.startUplink()); // miss 2
  assert(mon.missedChecks() == 2 && !mon.lost());
  mon.answered();
  assert(mon.missedChecks() == 0 && !mon.lost());
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink());

  // Explicit failed() callback (e.g. RUI3 onLinkCheck non-zero state) marks a
  // miss immediately without double-counting on the next startUplink() or on
  // duplicate failed() calls.
  mon.reset();
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink());
  mon.failed();
  assert(mon.missedChecks() == 1 && !mon.lost());
  mon.failed(); // ignored: no check pending
  assert(mon.missedChecks() == 1);

  assert(mon.startUplink()); // still 1 miss; does not double-count
  assert(mon.missedChecks() == 1 && !mon.lost());
  mon.failed();
  assert(mon.missedChecks() == 2 && !mon.lost());

  assert(mon.startUplink());
  assert(mon.missedChecks() == 2 && !mon.lost());
  mon.failed();
  assert(mon.missedChecks() == 3 && mon.lost());

  // Zero arguments clamp to 1.
  LinkMonitor deg(0, 0);
  assert(deg.startUplink());
  assert(!deg.lost());
  deg.failed();
  assert(deg.lost());

  // Issue #40: cancelPending() rolls back an unsent link check (e.g. send()
  // returned false) without counting a miss, and retries the check next uplink.
  mon.reset();
  mon.cancelPending(); // no-op when no check is pending
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink()); // 16th uplink wants a check
  mon.cancelPending();       // send() failed: roll back
  mon.cancelPending();       // duplicate cancel is a no-op
  assert(mon.missedChecks() == 0 && !mon.lost());
  assert(mon.startUplink()); // retried on the very next uplink without a false miss
  assert(mon.missedChecks() == 0 && !mon.lost());
  mon.answered();
  for (int i = 0; i < 15; ++i) assert(!mon.startUplink());
  assert(mon.startUplink()); // back on normal 16-uplink cadence

  // Rollback while already in miss recovery does not advance missedChecks().
  assert(mon.startUplink()); // previous check unanswered -> missed == 1, new check pending
  assert(mon.missedChecks() == 1 && !mon.lost());
  mon.cancelPending();       // send() failed on recovery check
  assert(mon.missedChecks() == 1 && !mon.lost());
  assert(mon.startUplink()); // retries without bumping missed to 2
  assert(mon.missedChecks() == 1 && !mon.lost());
  mon.failed();
  assert(mon.missedChecks() == 2 && !mon.lost());
  assert(mon.startUplink());
  mon.failed();
  assert(mon.missedChecks() == 3 && mon.lost());

  // Rollback with checkEvery == 1.
  LinkMonitor everyOne(1, 2);
  assert(everyOne.startUplink());
  everyOne.cancelPending();
  assert(everyOne.missedChecks() == 0 && !everyOne.lost());
  assert(everyOne.startUplink());
  assert(everyOne.missedChecks() == 0 && !everyOne.lost());
}

int main()
{
  testBattery();
  testJoinBackoff();
  testLinkMonitor();
  std::puts("link and battery tests passed");
  return 0;
}
