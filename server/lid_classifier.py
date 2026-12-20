"""Second opinion on "lid closed" uplinks: closed lid, or trash up to the lid?

The firmware reports "lid closed" (fill 255) whenever the distance is within
40 mm of the calibrated lid distance. Trash heaped to lid height gives the
same reading. The uplink still carries the raw distance, so the server can
weigh other evidence before trusting the flag. See docs/lid-vs-full.md.

classify() is a pure function: it takes the flagged reading, the device's
earlier readings, optionally later readings and known pickup times, and
returns "lid_closed", "full_to_lid" or "uncertain" with the reasons.

    python server/lid_classifier.py --db pilot.db [--pickup 2026-12-01T07:00]

prints a label for every lid-closed uplink stored by the listener. It can be
run standalone on a saved SQLite database or enabled live via
`server/ttn_listener.py --classify-lid`.
"""

import argparse
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

LID_CLOSED = "lid_closed"
FULL_TO_LID = "full_to_lid"
UNCERTAIN = "uncertain"
NOT_FLAGGED = "not_flagged"


@dataclass(frozen=True)
class Reading:
    time: datetime
    distance_mm: int | None       # None = no echo
    fill_percent: float | None    # None = unknown (lid closed, no echo)
    lid_closed: bool = False

    @property
    def is_open(self):
        """A usable fill reading: not flagged as lid closed, and has an echo."""
        return not self.lid_closed and self.fill_percent is not None and self.distance_mm is not None

    @classmethod
    def from_decoded(cls, time, data):
        """Build from the dict firmware/ttn_decoder.js produces."""
        no_echo = bool(data.get("no_echo"))
        lid = bool(data.get("lid_closed"))
        fill = data.get("fill_percent")
        if no_echo or data.get("lid_open"):
            fill = None
        return cls(time, None if no_echo else data.get("distance_mm"), fill, lid)


@dataclass(frozen=True)
class Settings:
    high_fill: float = 85.0          # an open reading at or above this counts as "nearly full"
    max_fill_rate: float = 25.0      # % per hour; faster rises to lid height are implausible
    drop_slack: float = 10.0         # % a full bin may settle without a pickup
    min_lid_samples: int = 5         # flagged readings needed to learn the lid's distance
    min_window_mm: int = 8           # narrowest learned lid window (± mm)
    window_mads: float = 4.0         # learned window = this many robust standard deviations
    full_score: int = 2              # score at or above this -> full_to_lid
    lid_score: int = -1              # score at or below this -> lid_closed


@dataclass(frozen=True)
class Classification:
    label: str
    score: int
    reasons: list = field(default_factory=list)


def lid_signature(readings, settings=Settings()):
    """Learn (lid_mm, window_mm) from earlier lid-flagged distances, or None.

    A rigid lid on a fixed mount gives nearly the same distance every time it
    is closed, while trash at lid height can sit anywhere inside the
    firmware's ±40 mm band. The median ignores a minority of heaped readings.
    """
    distances = [r.distance_mm for r in readings if r.lid_closed and r.distance_mm is not None]
    if len(distances) < settings.min_lid_samples:
        return None
    centre = median(distances)
    mad = median(abs(d - centre) for d in distances)
    window = max(settings.min_window_mm, settings.window_mads * 1.4826 * mad)
    return centre, window


def _pickup_between(pickups, start, end):
    return any(start < p <= end for p in pickups)


def classify(current, history, later=(), pickups=(), settings=Settings()):
    """Label one lid-flagged reading using the device's other readings.

    history: earlier readings of the same device (any order; later ones are ignored).
    later:   readings after `current`, when classifying in hindsight.
    pickups: datetimes when the bin was emptied (known or from the hauler's schedule).
    """
    if not current.lid_closed:
        return Classification(NOT_FLAGGED, 0, ["reading is not flagged as lid closed"])

    t = current.time
    before = sorted((r for r in history if r.time < t), key=lambda r: r.time)
    after = sorted((r for r in later if r.time > t), key=lambda r: r.time)
    pickups = sorted(pickups)
    score = 0
    reasons = []

    # 1. The next open reading. Trash does not shrink without a pickup, so a
    #    bin that is well below full when the lid next opens was not full now.
    nxt = next((r for r in after if r.is_open), None)
    if nxt and not _pickup_between(pickups, t, nxt.time):
        if nxt.fill_percent < settings.high_fill - settings.drop_slack:
            return Classification(LID_CLOSED, -10, [
                f"next open reading ({nxt.time:%m-%d %H:%M}) was only {nxt.fill_percent:g}% with no pickup in between"])
        if nxt.fill_percent >= settings.high_fill:
            score += 1
            reasons.append(f"next open reading was {nxt.fill_percent:g}% with no pickup in between")

    # 2. The last open reading, or a pickup (a known 0 %) if one came later.
    prev = next((r for r in reversed(before) if r.is_open), None)
    last_pickup = next((p for p in reversed(pickups) if p <= t), None)
    if last_pickup and (prev is None or last_pickup > prev.time):
        base_time, base_fill, base = last_pickup, 0.0, "pickup"
    elif prev:
        base_time, base_fill, base = prev.time, prev.fill_percent, "last open reading"
    else:
        base = None
    if base:
        hours = max((t - base_time).total_seconds() / 3600, 1e-6)
        if base_fill >= settings.high_fill:
            score += 1
            reasons.append(f"{base} {hours:.1f} h ago was already {base_fill:g}%")
        else:
            rate = (100.0 - base_fill) / hours
            if rate > settings.max_fill_rate:
                score -= 2
                reasons.append(f"{base} {hours:.1f} h ago was {base_fill:g}%; reaching the lid needs "
                               f"{rate:.0f}%/h (> {settings.max_fill_rate:g})")

    # 3. The lid's own distance, learned from earlier flagged readings.
    sig = lid_signature(before, settings)
    if sig and current.distance_mm is not None:
        lid_mm, window = sig
        off = current.distance_mm - lid_mm
        if abs(off) > window:
            score += 1
            reasons.append(f"distance {current.distance_mm} mm is {off:+.0f} mm from the learned lid "
                           f"({lid_mm:.0f} ± {window:.0f} mm)")
        else:
            score -= 1
            reasons.append(f"distance {current.distance_mm} mm matches the learned lid "
                           f"({lid_mm:.0f} ± {window:.0f} mm)")

    if score >= settings.full_score:
        label = FULL_TO_LID
    elif score <= settings.lid_score:
        label = LID_CLOSED
    else:
        label = UNCERTAIN
    if not reasons:
        reasons.append("no history to decide from")
    return Classification(label, score, reasons)


def classify_series(readings, pickups=(), hindsight=False, settings=Settings()):
    """Classify every lid-flagged reading of one device. Returns (reading, Classification) pairs.

    With hindsight=False each reading sees only the past, as a live listener would.
    """
    readings = sorted(readings, key=lambda r: r.time)
    out = []
    for i, r in enumerate(readings):
        if r.lid_closed:
            later = readings[i + 1:] if hindsight else ()
            out.append((r, classify(r, readings[:i], later, pickups, settings)))
    return out


def readings_from_db(path):
    """Load {(source, device): [Reading, ...]} from the listener's SQLite history."""
    db_path = Path(path)
    if not db_path.is_file():
        raise FileNotFoundError(f"history database does not exist: {path}")
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    series = {}
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA busy_timeout=5000")
        for source, device, timestamp, decoded in db.execute(
            "SELECT source, device, received_at, decoded FROM readings ORDER BY received_at"
        ):
            time = datetime.fromisoformat(timestamp)
            series.setdefault((source, device), []).append(Reading.from_decoded(time, json.loads(decoded)))
    return series


def _utc(text):
    value = datetime.fromisoformat(text)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", required=True, help="SQLite history written by ttn_listener.py --db")
    parser.add_argument("--pickup", action="append", default=[], type=_utc,
                        help="time the bins were emptied (ISO 8601, UTC if no offset); repeatable")
    parser.add_argument("--hindsight", action="store_true", help="also use readings after each one")
    args = parser.parse_args(argv)
    try:
        series = readings_from_db(args.db)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(str(error))
    for (source, device), readings in series.items():
        for reading, result in classify_series(readings, args.pickup, args.hindsight):
            print(f"{reading.time.isoformat()}  {device} ({source})  {reading.distance_mm} mm  "
                  f"{result.label} ({result.score:+d}): {'; '.join(result.reasons)}")


if __name__ == "__main__":
    main()
