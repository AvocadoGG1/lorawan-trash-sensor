#pragma once

#include <stdint.h>

// Join retry back-off and lost-session detection, kept free of any LoRaWAN
// stack so tests/link_battery_test.cpp can run it on a PC.
// Plain C++98 so the same file also builds on the CubeCell core
// (firmware/TrashSensorHeltec keeps an identical copy; CI compares them).

// ------------------------------------------------------- join back-off ----
// LoRaWAN 1.0.3 / 1.0.4 section 7 (retransmission back-off) limits the
// aggregated Join-request airtime, counted from the first attempt, to
//   36 s in the first hour,
//   36 s in the next 10 hours,
//   8.7 s in every 24 hours after that.
static const uint32_t JOIN_BUDGET_FIRST_HOUR_MS = 36000UL;
static const uint32_t JOIN_BUDGET_NEXT_10H_MS = 36000UL;
static const uint32_t JOIN_BUDGET_PER_DAY_MS = 8700UL;

static const uint32_t JOIN_RETRY_FIRST_HOUR_SEC = 10UL * 60UL;
static const uint32_t JOIN_RETRY_TO_11H_SEC = 60UL * 60UL;
static const uint32_t JOIN_RETRY_AFTER_11H_SEC = 6UL * 60UL * 60UL;

// Seconds to wait before the next join attempt, given the seconds since the
// first attempt of this join episode: every 10 min in the first hour, every
// hour until 11 h, then every 6 h. tests/link_battery_test.cpp checks this
// against the budgets above.
static inline uint32_t joinRetryDelaySec(uint32_t sinceFirstSec)
{
  if (sinceFirstSec < 3600UL) return JOIN_RETRY_FIRST_HOUR_SEC;
  if (sinceFirstSec < 11UL * 3600UL) return JOIN_RETRY_TO_11H_SEC;
  return JOIN_RETRY_AFTER_11H_SEC;
}

// Keeps the time since the first attempt by adding up the waits, so it needs
// no wall clock and does not care about millis() wrapping.
class JoinBackoff {
 public:
  JoinBackoff() : elapsedSec(0) {}

  // Call when a join attempt starts. Returns the seconds to wait before the
  // next attempt in case this one fails.
  uint32_t next()
  {
    uint32_t d = joinRetryDelaySec(elapsedSec);
    if (elapsedSec <= 0xFFFFFFFFUL - d) elapsedSec += d;
    return d;
  }

  // Call when a join succeeds; the next episode starts at 10 min again.
  void reset() { elapsedSec = 0; }

 private:
  uint32_t elapsedSec;
};

// ------------------------------------------------- lost-session check ----
// Unconfirmed uplinks never tell the node that the network server forgot
// its session. Every checkEvery uplinks one uplink carries a check (a
// LinkCheckReq on rev A, a confirmed uplink on the CubeCell). A check that
// is not answered by the next uplink counts as missed; after a miss every
// uplink carries a check, and missLimit misses in a row mean the session
// is lost and the node should join again.
class LinkMonitor {
 public:
  LinkMonitor(uint16_t checkEvery, uint8_t missLimit)
    : every(checkEvery ? checkEvery : 1), maxMissed(missLimit ? missLimit : 1),
      sinceCheck(0), missed(0), pending(false) {}

  // Call before each uplink. Returns true if this uplink should carry a check.
  // Check lost() after calling it.
  bool startUplink()
  {
    if (pending) miss();
    if (missed > 0 || ++sinceCheck >= every) {
      sinceCheck = 0;
      pending = true;
      return true;
    }
    return false;
  }

  // The network answered (link check answer or ACK).
  void answered()
  {
    pending = false;
    missed = 0;
  }

  // The stack reported that the check failed.
  void failed()
  {
    if (pending) miss();
  }

  bool lost() const { return missed >= maxMissed; }
  uint8_t missedChecks() const { return missed; }

  // Call after a (re)join.
  void reset()
  {
    sinceCheck = 0;
    missed = 0;
    pending = false;
  }

 private:
  void miss()
  {
    pending = false;
    if (missed < 255) missed++;
  }

  uint16_t every;
  uint8_t maxMissed;
  uint16_t sinceCheck;
  uint8_t missed;
  bool pending;
};
