#include <stdint.h>
#include <stdio.h>
#include "../firmware/LocalFillSensor/SensorLogic.h"

// Unlike assert(): never compiled out, and lists every failure in one run.
static int failures = 0;
#define CHECK(x) do { if (!(x)) { ++failures; \
  printf("FAIL line %d: %s\n", __LINE__, #x); } } while (0)

enum EchoMode { Normal, NoPulse, StuckHigh, NeverFalls };
enum Phase { BeforeTrigger, BeforeRise, DuringPulse, AfterFall, AnyPhase };
enum Glitch { NoGlitch,
  Spike,  // one reading too high, then normal: the CubeCell micros() race
  Step,   // clock permanently moved by glitchUs
  Stuck,  // clock stops advancing
  Reverse // every reading is lower than the one before
};
struct Hang {};

// Deterministic sensor/time model. Executes the same header used by the sketch.
// Real time is kept in ns, separately from what the (faulty) clock reports.
struct FakeIO {
  uint64_t ns;       // real time since start
  uint64_t echoStart;
  uint32_t clockAt0; // clock reading at real time 0
  uint32_t pulse, echoDelay, readNs, echoNs;
  EchoMode mode;
  bool triggered, wasHigh;
  Glitch glitch;
  Phase glitchPhase;
  uint32_t glitchAt; // which reading within that phase, from 0
  int32_t glitchUs;
  bool active;
  uint32_t phaseReads, reads, frozen, calls;
  FakeIO(uint32_t width, EchoMode behavior = Normal, uint32_t start = 0)
    : ns(0), echoStart(0), clockAt0(start), pulse(width), echoDelay(100),
      readNs(2000), echoNs(500), mode(behavior), triggered(false), wasHigh(false),
      glitch(NoGlitch), glitchPhase(AnyPhase), glitchAt(0), glitchUs(0),
      active(false), phaseReads(0), reads(0), frozen(0), calls(0) {}
  uint32_t realUs() const { return (uint32_t)(ns / 1000); }
  void tick(uint32_t cost) { ns += cost; if (++calls > 2000000UL) throw Hang(); }
  Phase phase() const {
    if (!triggered) return BeforeTrigger;
    if (ns < echoStart) return BeforeRise;
    return ns < echoStart + pulse * (uint64_t)1000 ? DuringPulse : AfterFall;
  }
  uint32_t timeUs() {
    tick(readNs);
    ++reads;
    uint32_t t = clockAt0 + realUs();
    if (glitch == NoGlitch) return t;
    const bool hit = (glitchPhase == AnyPhase || glitchPhase == phase()) &&
                     phaseReads++ == glitchAt;
    if (glitch == Spike) return hit ? t + glitchUs : t;
    if (hit) { active = true; frozen = t; }
    if (!active) return t;
    if (glitch == Step) return t + glitchUs;
    if (glitch == Reverse) frozen -= 3;
    return frozen;
  }
  bool echoHigh() {
    tick(echoNs);
    if (mode == StuckHigh) return true;
    if (mode == NoPulse || !triggered || ns < echoStart) return false;
    return mode == NeverFalls || ns < echoStart + pulse * (uint64_t)1000;
  }
  void trigger(bool high) {
    if (wasHigh && !high) { triggered = true; echoStart = ns + echoDelay * (uint64_t)1000; }
    wasHigh = high;
  }
  void pauseUs(uint16_t us) { ns += us * (uint64_t)1000; }
};

const int Hung = -99;
static int run(FakeIO &io) {
  try { return FillSensor::measureMm(io); } catch (const Hang &) { return Hung; }
}
static int runGlitch(uint32_t pulse, Glitch glitch, Phase phase, uint32_t at,
                     int32_t us, uint32_t start = 0) {
  FakeIO io(pulse, Normal, start);
  io.glitch = glitch; io.glitchPhase = phase; io.glitchAt = at; io.glitchUs = us;
  return run(io);
}
static bool near(int got, int want) { return got >= want - 3 && got <= want + 3; }

using namespace FillSensor;

static void testPulse() {
  CHECK(pulseToMm(0) == NoEcho);
  CHECK(pulseToMm(29) == NoEcho);   // electrical noise
  CHECK(pulseToMm(30) == TooClose);
  CHECK(pulseToMm(115) == TooClose);
  CHECK(pulseToMm(116) == 20);
  CHECK(pulseToMm(5800) == 1000);
  CHECK(pulseToMm(23200) == 4000);
  CHECK(pulseToMm(23201) == NoEcho);
  CHECK(pulseToMm(0xffffffffUL) == NoEcho);
}

static void testMeasure() {
  FakeIO good(5800); CHECK(near(run(good), 1000));
  FakeIO close(80); CHECK(run(close) == TooClose);
  FakeIO spike(3); CHECK(run(spike) == NoEcho);
  FakeIO absent(0, NoPulse); CHECK(run(absent) == NoEcho); CHECK(absent.realUs() < 31000);
  FakeIO stuck(0, StuckHigh); CHECK(run(stuck) == NoEcho); CHECK(stuck.realUs() < 31000);
  FakeIO endless(0, NeverFalls); CHECK(run(endless) == NoEcho); CHECK(endless.realUs() < 31000);
  FakeIO tooFar(24000); CHECK(run(tooFar) == NoEcho);
  // Wrap before trigger, before the rise, during the pulse and near its end.
  const uint32_t lead[] = {1, 10, 60, 130, 2000, 5900};
  for (int i = 0; i < 6; ++i) {
    FakeIO wrap(5800, Normal, uint32_t(0) - lead[i]);
    CHECK(near(run(wrap), 1000));
  }
  // At 1 us/poll (faster than the MCU can go) the poll limit must not cut a
  // wait short: an echo after 29 ms still counts and a timeout still takes 30 ms.
  FakeIO late(5800); late.readNs = 700; late.echoNs = 300; late.echoDelay = 29000;
  CHECK(near(run(late), 1000));
  FakeIO full(0, NeverFalls); full.readNs = 700; full.echoNs = 300;
  CHECK(run(full) == NoEcho); CHECK(full.realUs() >= 30000);
}

static void testClock() {
  // One named case per phase, then every reading of a whole measurement.
  CHECK(near(runGlitch(5800, Step, BeforeTrigger, 1, -997), 1000));
  CHECK(near(runGlitch(5800, Step, BeforeRise, 5, -997), 1000));
  CHECK(near(runGlitch(5800, Spike, BeforeRise, 0, 1000), 1000));
  CHECK(near(runGlitch(5800, Spike, DuringPulse, 0, 1000), 1000)); // start stamp
  CHECK(near(runGlitch(5800, Spike, DuringPulse, 100, 1000), 1000));
  CHECK(near(runGlitch(5800, Spike, AfterFall, 0, 1000), 1000));   // end stamp
  CHECK(runGlitch(5800, Step, DuringPulse, 100, -997) == NoEcho);
  CHECK(runGlitch(5800, Step, AfterFall, 0, -997) == NoEcho);

  const uint32_t widths[] = {80, 580, 1740, 5800};
  const int32_t steps[] = {-133, -997, -1000, -50000};
  const uint32_t starts[] = {0, uint32_t(0) - 1000, uint32_t(0) - 130};
  int badSpikes = 0, badSteps = 0;
  for (int w = 0; w < 4; ++w) for (int s = 0; s < 3; ++s) {
    const int want = widths[w] < 116 ? TooClose : (int)(widths[w] * 10 / 58);
    FakeIO clean(widths[w]); run(clean);
    for (uint32_t k = 0; k < clean.reads; ++k) {
      const int got = runGlitch(widths[w], Spike, AnyPhase, k, 1000, starts[s]);
      if (want == TooClose ? got != want : !near(got, want)) ++badSpikes;
      for (int j = 0; j < 4; ++j) {
        const int moved = runGlitch(widths[w], Step, AnyPhase, k, steps[j], starts[s]);
        // A real step may cost the sample but may never yield a wrong distance.
        if (moved != NoEcho && (want == TooClose ? moved != want : !near(moved, want)))
          ++badSteps;
      }
    }
  }
  CHECK(badSpikes == 0);
  CHECK(badSteps == 0);

  // A spike on the reading just below the limit must not end the wait early.
  for (uint32_t k = 11580; k < 11620; ++k) {
    FakeIO io(5800); io.echoDelay = 29500;
    io.glitch = Spike; io.glitchPhase = BeforeRise; io.glitchAt = k; io.glitchUs = 1000;
    CHECK(near(run(io), 1000));
  }

  // Broken clocks, starting in each phase, with each echo behaviour.
  const Glitch broken[] = {Stuck, Reverse};
  for (int g = 0; g < 2; ++g) for (int p = BeforeTrigger; p <= AnyPhase; ++p)
    for (int m = Normal; m <= NeverFalls; ++m) for (uint32_t k = 0; k < 3; ++k) {
      FakeIO io(m == NeverFalls ? 100000000UL : 5800, (EchoMode)m);
      io.glitch = broken[g]; io.glitchPhase = (Phase)p; io.glitchAt = k;
      const int got = run(io);
      CHECK(got != Hung);
      CHECK(got == NoEcho || near(got, 1000)); // breaks after the last reading
      CHECK(io.realUs() < 400000UL);
    }
}

static int median5(int a, int b, int c, int d, int e, int wantValid) {
  const int r[] = {a, b, c, d, e};
  uint8_t valid = 99;
  const int result = medianMm(r, 5, valid);
  CHECK(valid == wantValid);
  return result;
}

static void testMedian() {
  const int N = NoEcho, C = TooClose;
  CHECK(median5(550, 552, 4000, 548, 551, 5) == 551);
  CHECK(median5(N, 550, 552, N, 548, 3) == 550);
  CHECK(median5(N, 550, N, N, 548, 2) == N);
  CHECK(median5(100, 300, 200, 400, N, 4) == 250);
  CHECK(median5(C, C, C, C, C, 0) == C);
  CHECK(median5(C, N, C, N, C, 0) == C);
  CHECK(median5(C, 25, C, 4000, C, 2) == C);
  CHECK(median5(C, N, C, 22, N, 1) == C);
  CHECK(median5(C, C, N, N, N, 0) == N);     // two readings are not evidence enough
  CHECK(median5(C, C, 30, 32, N, 2) == N);   // tie
  CHECK(median5(C, 30, 32, N, N, 2) == N);
  CHECK(median5(C, 30, 32, 34, N, 3) == 31); // even count: mean of 30 and 32
  CHECK(median5(30, C, 4000, C, 3900, 3) == 30); // too close ranks below 20 mm
  CHECK(median5(5, 4001, 550, 551, 552, 3) == 551); // out of range is ignored
  uint8_t valid = 99;
  const int six[6] = {500, 500, 500, 500, 500, 500};
  CHECK(medianMm(six, 6, valid) == N && valid == 0);
  CHECK(medianMm(six, 0, valid) == N && valid == 0);
}

static void testFill() {
  CHECK(fillPercent(1000, 1000, 100, true) == 0);
  CHECK(fillPercent(550, 1000, 100, true) == 50);
  CHECK(fillPercent(100, 1000, 100, true) == 100);
  CHECK(fillPercent(50, 1000, 100, true) == 100);
  CHECK(fillPercent(1500, 1000, 100, true) == 0);
  CHECK(fillPercent(NoEcho, 1000, 100, true) == -1);
  CHECK(fillPercent(TooClose, 1000, 100, true) == -1);
  CHECK(fillPercent(550, 1000, 100, false) == -1);
  CHECK(fillPercent(550, 100, 100, true) == -1);
  CHECK(fillPercent(550, 100, 1000, true) == -1);
}

static FullAlertState alertState = {false, 0};
static bool alertStep(int distance, int fill, bool calibrated = true, uint8_t hold = 3) {
  const bool result = updateFullAlert(alertState, distance, fill, calibrated, 85, 80, hold);
  CHECK(result == alertState.full);
  return result;
}

static void testAlert() {
  CHECK(!alertStep(200, 84)); CHECK(alertStep(200, 85));
  CHECK(alertStep(200, 81)); CHECK(!alertStep(200, 80)); CHECK(!alertStep(200, 84));
  // The reported bug: one missed reading at 81-84% must not drop the alert.
  alertStep(200, 85); CHECK(alertStep(NoEcho, -1)); CHECK(alertStep(200, 82));
  CHECK(alertState.unknownCycles == 0);
  // Held for exactly three consecutive cycles, then cleared and not revived.
  CHECK(alertStep(NoEcho, -1)); CHECK(alertStep(NoEcho, -1)); CHECK(alertStep(NoEcho, -1));
  CHECK(!alertStep(NoEcho, -1)); CHECK(!alertStep(NoEcho, -1)); CHECK(!alertStep(200, 84));
  for (int i = 0; i < 300; ++i) CHECK(!alertStep(NoEcho, -1)); // no counter wrap
  alertStep(200, 85);
  CHECK(!alertStep(NoEcho, -1, true, 0));
  // 255 is the largest hold: it must still expire.
  alertStep(200, 85);
  for (int i = 0; i < 255; ++i) CHECK(alertStep(NoEcho, -1, true, 255));
  CHECK(!alertStep(NoEcho, -1, true, 255));
  // Too close means full, and restarts the hold.
  alertStep(200, 0); CHECK(alertStep(TooClose, -1));
  alertStep(NoEcho, -1); alertStep(NoEcho, -1);
  CHECK(alertStep(TooClose, -1)); CHECK(alertState.unknownCycles == 0);
  CHECK(alertStep(200, 83)); CHECK(!alertStep(200, 50));
  // Uncalibrated is never full.
  CHECK(!alertStep(TooClose, -1, false));
  alertStep(200, 90); CHECK(!alertStep(200, -1, false)); CHECK(!alertStep(NoEcho, -1));
}

int main() {
  testPulse(); testMeasure(); testClock(); testMedian(); testFill(); testAlert();
  if (failures) { printf("%d check(s) FAILED\n", failures); return 1; }
  puts("PASS: pulse limits, too close, timeouts, micros wrap/spike/step/stuck/reverse, median, calibration, alert hold");
  return 0;
}
