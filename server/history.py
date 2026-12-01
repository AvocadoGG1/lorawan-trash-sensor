"""SQLite uplink history, local alert state, and an optional PNG chart."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone


class History:
    def __init__(self, path, full_threshold, missing_minutes):
        self.full_threshold = full_threshold
        self.missing_after = timedelta(minutes=missing_minutes)
        self.db = sqlite3.connect(path)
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

    def close(self):
        self.db.close()

    def record(self, reading):
        key = reading.source, reading.device
        timestamp = reading.timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
        data = reading.data
        fill = data["fill_percent"]
        if any(data.get(flag) for flag in ("no_echo", "lid_open", "lid_closed")):
            fill = None
        with self.db:
            self.db.execute("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (*key, timestamp, fill, data["battery_v"], reading.rssi, json.dumps(data)))
            previous = self.db.execute(
                "SELECT last_seen, full, low_battery FROM device_state WHERE source=? AND device=?", key
            ).fetchone()
            if previous and timestamp <= previous[0]:
                return []
            was_full, was_low = previous[1:] if previous else (False, False)
            full = was_full if fill is None else fill >= self.full_threshold
            low = data.get("low_battery", was_low)
            self.db.execute("""
                INSERT INTO device_state VALUES (?, ?, ?, ?, ?, 0)
                ON CONFLICT (source, device) DO UPDATE SET last_seen=excluded.last_seen,
                    full=excluded.full, low_battery=excluded.low_battery, missing=0
            """, (*key, timestamp, full, bool(low)))
            alerts = []
            if full and not was_full:
                alerts.append(f"FULL on {reading.device} ({fill}%)")
            if low and not was_low:
                alerts.append(f"LOW BATTERY on {reading.device} ({data['battery_v']:.2f} V)")
            return alerts

    def check_missing(self, now):
        cutoff = (now.astimezone(timezone.utc) - self.missing_after).isoformat(timespec="microseconds")
        with self.db:
            missed = self.db.execute("""
                UPDATE device_state SET missing=1 WHERE missing=0 AND last_seen <= ?
                RETURNING device, last_seen
            """, (cutoff,)).fetchall()
        return [f"MISSING REPORTS from {device} (last seen {timestamp})" for device, timestamp in missed]


def plot_history(database, output):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.dates import DateFormatter
    from matplotlib.figure import Figure

    series = {}
    with closing(sqlite3.connect(database)) as db:
        for source, device, timestamp, fill in db.execute(
            "SELECT source, device, received_at, fill FROM readings ORDER BY received_at"
        ):
            series.setdefault((source, device), []).append(
                (datetime.fromisoformat(timestamp), float("nan") if fill is None else fill)
            )
    if not series:
        raise ValueError("history has no uplinks to plot")
    figure = Figure(figsize=(9, 4), layout="constrained")
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    for (source, device), points in series.items():
        times, fills = zip(*points)
        axis.plot(times, fills, marker=".", label=f"{device} ({source})")
    axis.set(xlabel="Time (UTC)", ylabel="Fill (%)", ylim=(-2, 102))
    axis.xaxis.set_major_formatter(DateFormatter("%m-%d %H:%M"))
    axis.legend()
    axis.grid(alpha=0.25)
    figure.savefig(output)
