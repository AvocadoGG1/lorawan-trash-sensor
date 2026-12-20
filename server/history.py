"""SQLite uplink history, local alert state, and an optional PNG chart."""

import json
import sqlite3
import statistics
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from . import lid_classifier
else:
    import lid_classifier

# Columns added after the first release; ALTER TABLE adds them to older files.
MIGRATIONS = {
    "readings": (("name", "TEXT"), ("fcnt", "INTEGER")),
    "device_state": (("name", "TEXT"), ("missing_after_s", "REAL")),
}
# Gaps between uplinks used to learn each sensor's reporting interval.
INTERVAL_SAMPLES = 10
MIN_INTERVAL_SAMPLES = 3
# Recent per-device rows loaded when classifying a lid-closed reading live.
LID_HISTORY_LIMIT = 500


def migrate(db):
    """Bring an existing history file up to the current schema."""
    for table, columns in MIGRATIONS.items():
        present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        for column, kind in columns:
            if column not in present:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='readings_unique'").fetchone():
        # Older files could hold duplicates from replaying the same messages twice.
        db.execute("""
            DELETE FROM readings WHERE rowid NOT IN (
                SELECT MIN(rowid) FROM readings
                GROUP BY source, device, received_at, COALESCE(fcnt, -1))
        """)
        db.execute("""
            CREATE UNIQUE INDEX readings_unique
                ON readings (source, device, received_at, COALESCE(fcnt, -1))
        """)


class History:
    """Uplink history and alert state. Use path ":memory:" to keep state only while running."""

    def __init__(self, path, full_threshold, missing_minutes, missing_factor=2.5, classify_lid=False):
        self.full_threshold = full_threshold
        self.missing_floor = timedelta(minutes=missing_minutes)
        self.missing_factor = missing_factor
        self.use_lid_classifier = classify_lid
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA busy_timeout=5000")
        if str(path) != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
        with self.db:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS readings (
                    source TEXT NOT NULL, device TEXT NOT NULL, received_at TEXT NOT NULL,
                    fill REAL, battery REAL NOT NULL, rssi INTEGER, decoded TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS readings_by_device
                    ON readings (source, device, received_at);
                CREATE TABLE IF NOT EXISTS device_state (
                    source TEXT NOT NULL, device TEXT NOT NULL, last_seen TEXT NOT NULL,
                    full INTEGER NOT NULL, low_battery INTEGER NOT NULL, missing INTEGER NOT NULL,
                    PRIMARY KEY (source, device)
                );
            """)
            migrate(self.db)

    def close(self):
        self.db.close()

    def missing_after(self, source, device):
        """Quiet time before MISSING REPORTS: the floor, or factor x the median gap if longer."""
        if self.missing_factor <= 0:
            return self.missing_floor
        times = [datetime.fromisoformat(row[0]) for row in self.db.execute(
            "SELECT received_at FROM readings WHERE source=? AND device=? "
            "ORDER BY received_at DESC LIMIT ?", (source, device, INTERVAL_SAMPLES + 1))]
        gaps = [(newer - older).total_seconds() for newer, older in zip(times, times[1:])]
        gaps = [gap for gap in gaps if gap > 0]
        if len(gaps) < MIN_INTERVAL_SAMPLES:
            return self.missing_floor
        return max(self.missing_floor, timedelta(seconds=self.missing_factor * statistics.median(gaps)))

    def classify_lid(self, reading, settings=None):
        """Classify one lid-closed reading against earlier stored readings for the same device."""
        timestamp = reading.timestamp.astimezone(timezone.utc)
        current = lid_classifier.Reading.from_decoded(timestamp, reading.data)
        cutoff = timestamp.isoformat(timespec="microseconds")
        rows = self.db.execute(
            "SELECT received_at, decoded FROM readings WHERE source=? AND device=? AND received_at <= ? "
            "ORDER BY received_at DESC LIMIT ?",
            (reading.source, reading.device, cutoff, LID_HISTORY_LIMIT),
        ).fetchall()
        prior = [
            lid_classifier.Reading.from_decoded(datetime.fromisoformat(ts), json.loads(raw))
            for ts, raw in reversed(rows)
        ]
        if settings is None:
            return lid_classifier.classify(current, prior)
        return lid_classifier.classify(current, prior, settings=settings)

    def record(self, reading, lid_result=None):
        key = reading.source, reading.device
        timestamp = reading.timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
        data = reading.data
        fill = data["fill_percent"]
        if any(data.get(flag) for flag in ("no_echo", "lid_open", "lid_closed")):
            fill = None
        with self.db:
            inserted = self.db.execute(
                "INSERT OR IGNORE INTO readings (source, device, received_at, fill, battery, rssi, "
                "decoded, name, fcnt) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (*key, timestamp, fill, data["battery_v"], reading.rssi, json.dumps(data),
                 reading.name, reading.fcnt),
            ).rowcount
            if not inserted:
                return []
            missing_after = self.missing_after(*key).total_seconds()
            previous = self.db.execute(
                "SELECT last_seen, full, low_battery FROM device_state WHERE source=? AND device=?", key
            ).fetchone()
            if previous and timestamp <= previous[0]:
                self.db.execute(
                    "UPDATE device_state SET missing_after_s=? WHERE source=? AND device=?",
                    (missing_after, *key),
                )
                return []
            was_full, was_low = previous[1:] if previous else (False, False)
            if data.get("lid_closed") and lid_result is None and self.use_lid_classifier:
                lid_result = self.classify_lid(reading)
            full_to_lid = (
                bool(data.get("lid_closed"))
                and lid_result is not None
                and lid_result.label == lid_classifier.FULL_TO_LID
            )
            if full_to_lid:
                full = True
            else:
                full = was_full if fill is None else fill >= self.full_threshold
            low = data.get("low_battery", was_low)
            self.db.execute("""
                INSERT INTO device_state
                    (source, device, last_seen, full, low_battery, missing, name, missing_after_s)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                ON CONFLICT (source, device) DO UPDATE SET last_seen=excluded.last_seen,
                    full=excluded.full, low_battery=excluded.low_battery, missing=0,
                    name=excluded.name, missing_after_s=excluded.missing_after_s
            """, (*key, timestamp, full, bool(low), reading.name, missing_after))
            alerts = []
            if full and not was_full:
                if full_to_lid:
                    dist = data.get("distance_mm")
                    detail = "full to lid" if dist is None else f"full to lid, {dist}mm"
                    alerts.append(f"FULL on {reading.name} ({detail})")
                else:
                    alerts.append(f"FULL on {reading.name} ({fill}%)")
            if low and not was_low:
                alerts.append(f"LOW BATTERY on {reading.name} ({data['battery_v']:.2f} V)")
            return alerts

    def check_missing(self, now):
        now = now.astimezone(timezone.utc)
        alerts = []
        with self.db:
            quiet = self.db.execute(
                "SELECT source, device, COALESCE(name, device), last_seen "
                "FROM device_state WHERE missing=0"
            ).fetchall()
            for source, device, name, last_seen in quiet:
                missing_after = self.missing_after(source, device)
                if datetime.fromisoformat(last_seen) <= now - missing_after:
                    self.db.execute("UPDATE device_state SET missing=1 WHERE source=? AND device=?",
                                    (source, device))
                    alerts.append(f"MISSING REPORTS from {name} (last seen {last_seen})")
        return alerts


def _load_plot_series(database):
    db_path = Path(database)
    if not db_path.is_file():
        raise FileNotFoundError(f"history database does not exist: {database}")
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    series, names = {}, {}
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA busy_timeout=5000")
        columns = {row[1] for row in db.execute("PRAGMA table_info(readings)")}
        if not columns:
            raise ValueError("history database has no readings table")
        has_name = "name" in columns
        has_unique = bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='readings_unique'").fetchone())
        if has_name and has_unique:
            query = "SELECT source, device, name, received_at, fill FROM readings ORDER BY received_at"
        else:
            name_col = "name" if has_name else "NULL"
            query = f"SELECT DISTINCT source, device, {name_col}, received_at, fill FROM readings ORDER BY received_at"
        for source, device, name, timestamp, fill in db.execute(query):
            series.setdefault((source, device), []).append(
                (datetime.fromisoformat(timestamp), float("nan") if fill is None else fill)
            )
            if name:
                names[source, device] = name
    return series, names


def plot_history(database, output):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.dates import DateFormatter
    from matplotlib.figure import Figure

    series, names = _load_plot_series(database)
    if not series:
        raise ValueError("history has no uplinks to plot")
    figure = Figure(figsize=(9, 4), layout="constrained")
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    labels = []
    for (source, device), points in series.items():
        times, fills = zip(*points)
        labels.append(f"{names.get((source, device), device)} ({source})")
        axis.plot(times, fills, marker=".", label=labels[-1])
    axis.set(xlabel="Time (UTC)", ylabel="Fill (%)", ylim=(-2, 102))
    axis.xaxis.set_major_formatter(DateFormatter("%m-%d %H:%M"))
    axis.legend()
    axis.grid(alpha=0.25)
    figure.savefig(output)
    return labels
