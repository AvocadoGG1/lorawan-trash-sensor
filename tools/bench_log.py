"""Summarize serial and logger CSV files from the hardware test procedures.

Three jobs, one per subcommand:

  frames    A02YYUW probe capture (from firmware/BenchTestRAK3172 or
            tools/a02_capture.py): frame count, checksum failures, distance
            spread.
  tempcomp  Fixed-target runs at different air temperatures (issue #7):
            compares the raw distance with the firmware's temperature
            correction and says which one fits.
  temp      Temperature logs from inside the enclosure and from the shade
            (issue #14): peak, time above a limit, inside-minus-air gap,
            optional PNG chart.
  pilot     Listener history (server/ttn_listener.py --db) from a pilot
            (issues #3, #6): uplinks received and missed, gaps, lid-closed
            and no-echo counts, battery and temperature range; --export
            writes a CSV that "temp" can read.

Examples:

  python tools/bench_log.py frames capture.csv
  python tools/bench_log.py tempcomp runs.csv
  python tools/bench_log.py temp inside.csv --ambient shade.csv --plot sun.png
  python tools/bench_log.py pilot pilot.db --interval 15 --export pilot.csv

Standard library only, except --plot, which needs matplotlib.
"""

import argparse
import csv
import io
import json
import math
import re
import sqlite3
import statistics
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Speed of sound in air, m/s, the same linear formula as the rev A firmware.
SOUND_C0 = 331.3
SOUND_PER_C = 0.606
FIRMWARE_ASSUMED_C = 20.0

# Serial monitors may prefix lines, e.g. Arduino IDE "12:00:01.123 -> ".
_MONITOR_PREFIX = re.compile(r"^\s*\d{1,2}:\d{2}:\d{2}(?:\.\d+)?\s*->\s?")


def sound_speed(temp_c):
    return SOUND_C0 + SOUND_PER_C * temp_c


def _clean_lines(text):
    for line in text.splitlines():
        line = _MONITOR_PREFIX.sub("", line).strip()
        if line and not line.startswith("#"):
            yield line


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _delimiter(header):
    if "," in header:
        return ","
    if ";" in header:
        return ";"
    if "\t" in header:
        return "\t"
    return ","


def read_table(text):
    """Find the first header row in noisy serial output and return
    (header, rows). A header is a delimited line with at least two fields,
    at least one of them not a number. Rows are lists of strings with the
    header's length; other lines are skipped."""
    lines = list(_clean_lines(text))
    for i, line in enumerate(lines):
        delim = _delimiter(line)
        fields = next(csv.reader([line], delimiter=delim))
        fields = [f.strip() for f in fields]
        if len(fields) < 2 or all(_number(f) is not None for f in fields):
            continue
        rows = []
        for other in lines[i + 1:]:
            row = [f.strip() for f in next(csv.reader([other], delimiter=delim))]
            if len(row) == len(fields) and row != fields:
                rows.append(row)
        return fields, rows
    raise ValueError("no CSV header found")


def _column(header, wanted, guesses, what):
    lower = [h.lower() for h in header]
    if wanted is not None:
        if wanted.lower() in lower:
            return lower.index(wanted.lower())
        raise ValueError(f"column {wanted!r} not in {header}")
    for guess in guesses:
        for i, name in enumerate(lower):
            if guess(name):
                return i
    raise ValueError(f"cannot tell which column is the {what}; pick one from {header}")


# ------------------------------------------------------------------ frames ----

FRAME_COLUMNS = ("ms", "raw_hex", "checksum_ok", "dist_mm", "board_c", "comp_mm")


def parse_frame_hex(raw_hex):
    """Decode one 4-byte A02YYUW frame written as hex ("FF 03 E8 EA" or
    "FF03E8EA"). Returns (distance_mm, checksum_ok)."""
    digits = re.sub(r"[^0-9A-Fa-f]", "", raw_hex)
    if len(digits) != 8:
        raise ValueError(f"not a 4-byte frame: {raw_hex!r}")
    b = bytes.fromhex(digits)
    return (b[1] << 8) | b[2], b[0] == 0xFF and (b[0] + b[1] + b[2]) & 0xFF == b[3]


def summarize_frames(text):
    header, rows = read_table(text)
    lower = [h.lower() for h in header]
    missing = [c for c in ("raw_hex",) if c not in lower]
    if missing:
        raise ValueError(f"probe capture needs a raw_hex column, got {header}")
    i_raw = lower.index("raw_hex")
    i_comp = lower.index("comp_mm") if "comp_mm" in lower else None
    i_temp = lower.index("board_c") if "board_c" in lower else None
    distances, compensated, temps, bad = [], [], [], 0
    for row in rows:
        try:
            dist, ok = parse_frame_hex(row[i_raw])
        except ValueError:
            bad += 1
            continue
        if not ok:
            bad += 1
            continue
        distances.append(dist)
        if i_comp is not None and _number(row[i_comp]) is not None:
            compensated.append(_number(row[i_comp]))
        if i_temp is not None and _number(row[i_temp]) is not None:
            temps.append(_number(row[i_temp]))
    summary = {"frames": len(distances) + bad, "checksum_failures": bad, "valid": len(distances)}
    if distances:
        summary.update(
            median_mm=statistics.median(distances),
            mean_mm=statistics.fmean(distances),
            stdev_mm=statistics.stdev(distances) if len(distances) > 1 else 0.0,
            min_mm=min(distances),
            max_mm=max(distances),
        )
    if compensated:
        summary["median_comp_mm"] = statistics.median(compensated)
    if temps:
        summary["median_board_c"] = statistics.median(temps)
    return summary


def format_frames(summary):
    out = [f"frames: {summary['frames']}  checksum failures: {summary['checksum_failures']}"]
    if summary["valid"]:
        out.append(
            "distance mm: median {median_mm:.0f}  mean {mean_mm:.1f}  stdev {stdev_mm:.1f}  "
            "min {min_mm}  max {max_mm}".format(**summary))
    else:
        out.append("no valid frames")
    if "median_comp_mm" in summary:
        out.append(f"compensated median mm: {summary['median_comp_mm']:.0f}")
    if "median_board_c" in summary:
        out.append(f"board temperature median C: {summary['median_board_c']:.2f}")
    return "\n".join(out)


# ---------------------------------------------------------------- tempcomp ----

def analyse_tempcomp(text, min_span_c=10.0):
    """Rows need true_mm, air_c and reported_mm (the probe's raw reading).
    For each row this works out the error of the raw distance, the error
    after the firmware's correction (which assumes the probe uses 20 C), and
    the temperature the probe would have to assume for its reading to be
    exact. If that implied temperature stays put while the air temperature
    changes, the probe does not compensate; if it follows the air, it does."""
    header, rows = read_table(text)
    lower = [h.lower() for h in header]
    for need in ("true_mm", "air_c", "reported_mm"):
        if need not in lower:
            raise ValueError(f"tempcomp needs columns true_mm, air_c, reported_mm; got {header}")
    i_true, i_air, i_rep = (lower.index(c) for c in ("true_mm", "air_c", "reported_mm"))
    i_label = lower.index("label") if "label" in lower else None
    results = []
    for n, row in enumerate(rows, 1):
        true_mm, air_c, rep = _number(row[i_true]), _number(row[i_air]), _number(row[i_rep])
        if None in (true_mm, air_c, rep) or true_mm <= 0 or rep <= 0:
            continue
        c_air = sound_speed(air_c)
        corrected = rep * c_air / sound_speed(FIRMWARE_ASSUMED_C)
        implied = (c_air * rep / true_mm - SOUND_C0) / SOUND_PER_C
        results.append({
            "label": row[i_label] if i_label is not None else str(n),
            "true_mm": true_mm, "air_c": air_c, "reported_mm": rep,
            "raw_err_mm": rep - true_mm, "corrected_mm": corrected,
            "corrected_err_mm": corrected - true_mm, "implied_c": implied,
        })
    if not results:
        raise ValueError("no usable rows")

    def rms(key):
        return math.sqrt(statistics.fmean(r[key] ** 2 for r in results))

    airs = [r["air_c"] for r in results]
    span = max(airs) - min(airs)
    report = {"rows": results, "span_c": span, "rms_raw_mm": rms("raw_err_mm"),
              "rms_corrected_mm": rms("corrected_err_mm"), "slope": None}
    if len(set(airs)) >= 2:
        mean_air = statistics.fmean(airs)
        implied = [r["implied_c"] for r in results]
        mean_imp = statistics.fmean(implied)
        report["slope"] = (sum((a - mean_air) * (t - mean_imp) for a, t in zip(airs, implied))
                           / sum((a - mean_air) ** 2 for a in airs))
        report["mean_implied_c"] = mean_imp
    if span < min_span_c or report["slope"] is None:
        report["verdict"] = "inconclusive"
        report["reason"] = f"air temperatures span {span:.1f} C; need at least {min_span_c:.0f} C"
    elif report["slope"] < 0.3:
        report["verdict"] = "not compensated"
        implied = report["mean_implied_c"]
        if abs(implied - FIRMWARE_ASSUMED_C) <= 3.0:   # about 5 mm at 1 m
            advice = "keep TEMP_CORRECTION 1 and SENSOR_ASSUMED_TEMP_C 20"
        else:
            advice = f"keep TEMP_CORRECTION 1 and set SENSOR_ASSUMED_TEMP_C to about {implied:.0f}"
        report["reason"] = (f"implied probe temperature stays near {implied:.1f} C "
                            f"while the air changes: {advice}")
    elif report["slope"] > 0.7:
        report["verdict"] = "compensated"
        report["reason"] = ("implied probe temperature follows the air: the probe corrects "
                            "itself, set TEMP_CORRECTION 0")
    else:
        report["verdict"] = "inconclusive"
        report["reason"] = (f"slope {report['slope']:.2f} is between 0.3 and 0.7: "
                            "repeat with a wider temperature spread or a better true distance")
    return report


def format_tempcomp(report):
    out = ["label        true_mm  air_C  reported  raw_err  corrected  corr_err  implied_C"]
    for r in report["rows"]:
        out.append(f"{r['label'][:12]:<12} {r['true_mm']:7.0f} {r['air_c']:6.1f} {r['reported_mm']:9.0f} "
                   f"{r['raw_err_mm']:+8.1f} {r['corrected_mm']:10.1f} {r['corrected_err_mm']:+9.1f} "
                   f"{r['implied_c']:10.1f}")
    out.append(f"RMS error, raw (TEMP_CORRECTION 0):       {report['rms_raw_mm']:.1f} mm")
    out.append(f"RMS error, corrected (TEMP_CORRECTION 1): {report['rms_corrected_mm']:.1f} mm")
    if report["slope"] is not None:
        out.append(f"slope of implied vs air temperature: {report['slope']:.2f} "
                   "(0 = probe does not compensate, 1 = it does)")
    out.append(f"verdict: {report['verdict']} ({report['reason']})")
    return "\n".join(out)


# -------------------------------------------------------------------- temp ----

_DATE_FORMATS = ("%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%d.%m.%Y %H:%M:%S",
                 "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M")


def _parse_datetime(value, what="time"):
    if _number(value) is not None:
        raise ValueError(f"{what} must be a date/time, not a number: {value!r}")
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        for fmt in _DATE_FORMATS:
            try:
                stamp = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"unrecognised {what} {value!r}")
    if stamp.tzinfo is not None:
        stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
    return stamp


def _parse_time(value, unit, start):
    number = _number(value)
    if number is not None:
        seconds = number / 1000.0 if unit == "ms" else number
        if start is None:
            return seconds
        return start + timedelta(seconds=seconds)
    return _parse_datetime(value)


def load_series(text, time_col=None, temp_col=None, unit="s", start=None):
    """Return a time-sorted list of (time, temp_c). Time is a naive UTC
    datetime for dated logs, or seconds since the logger started for logs
    that only count time (unless start is given)."""
    if start is not None and start.tzinfo is not None:
        start = start.astimezone(timezone.utc).replace(tzinfo=None)
    header, rows = read_table(text)
    i_time = _column(header, time_col, (
        lambda h: h in ("ms", "time", "timestamp", "datetime", "date_time"),
        lambda h: "time" in h or "date" in h), "time")
    i_temp = _column(header, temp_col, (
        lambda h: h in ("temp_c", "board_c", "temperature_c", "temperature"),
        lambda h: "temp" in h,
        lambda h: h.endswith("_c")), "temperature")
    if time_col is None and header[i_time].lower() == "ms":
        unit = "ms"
    series = []
    for row in rows:
        temp = _number(row[i_temp])
        if temp is None:
            continue
        try:
            series.append((_parse_time(row[i_time], unit, start), temp))
        except ValueError:
            continue
    if not series:
        raise ValueError("no readings found")
    kinds = {isinstance(t, datetime) for t, _ in series}
    if len(kinds) > 1:
        raise ValueError("log mixes dated and elapsed times")
    series.sort(key=lambda p: p[0])
    return series


def _seconds(a, b):
    delta = b - a
    return delta.total_seconds() if isinstance(delta, timedelta) else float(delta)


def summarize_temp(inside, ambient=None, limit_c=50.0, max_skew_s=None):
    times = [t for t, _ in inside]
    steps = [_seconds(a, b) for a, b in zip(times, times[1:])]
    typical = statistics.median(steps) if steps else 0.0
    cap = 2 * typical
    above_s, run_s, longest_s = 0.0, 0.0, 0.0
    for (t, temp), step in zip(inside, steps + [typical]):
        if temp >= limit_c:
            held = min(step, cap)
            above_s += held
            run_s += held
            longest_s = max(longest_s, run_s)
        else:
            run_s = 0.0
    peak_time, peak = max(inside, key=lambda p: p[1])
    summary = {
        "samples": len(inside), "start": times[0], "end": times[-1],
        "hours": _seconds(times[0], times[-1]) / 3600.0, "interval_s": typical,
        "peak_c": peak, "peak_time": peak_time, "min_c": min(v for _, v in inside),
        "limit_c": limit_c, "minutes_above": above_s / 60.0,
        "longest_minutes_above": longest_s / 60.0,
        "gaps": [s for s in steps if s > cap],
    }
    if ambient:
        if isinstance(inside[0][0], datetime) != isinstance(ambient[0][0], datetime):
            raise ValueError("one log has dates and the other only elapsed time: pass --start")
        amb_steps = [_seconds(a, b) for (a, _), (b, _) in zip(ambient, ambient[1:])]
        skew = max_skew_s if max_skew_s is not None else max(typical, statistics.median(amb_steps)
                                                             if amb_steps else typical)
        pairs, j = [], 0
        for t, temp in inside:
            while j + 1 < len(ambient) and abs(_seconds(t, ambient[j + 1][0])) <= abs(_seconds(t, ambient[j][0])):
                j += 1
            if abs(_seconds(t, ambient[j][0])) <= skew:
                pairs.append((t, temp, ambient[j][1]))
        if not pairs:
            raise ValueError("the two logs do not overlap in time")
        gaps = [(t, i - a) for t, i, a in pairs]
        max_time, max_gap = max(gaps, key=lambda g: g[1])
        summary.update(
            paired=len(pairs), ambient_peak_c=max(v for _, v in ambient),
            max_gap_c=max_gap, max_gap_time=max_time,
            mean_gap_c=statistics.fmean(g for _, g in gaps),
            gap_at_peak_c=next((i - a for t, i, a in pairs if t == peak_time), None),
        )
    return summary


def _when(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return f"{value / 3600.0:.2f} h"


def format_temp(s):
    out = [
        f"samples: {s['samples']} over {s['hours']:.1f} h ({_when(s['start'])} to {_when(s['end'])}), "
        f"typical interval {s['interval_s']:.0f} s",
        f"inside peak: {s['peak_c']:.1f} C at {_when(s['peak_time'])}  minimum: {s['min_c']:.1f} C",
        f"time at or above {s['limit_c']:.0f} C: {s['minutes_above']:.0f} min "
        f"(longest stretch {s['longest_minutes_above']:.0f} min)",
    ]
    if s["gaps"]:
        out.append(f"warning: {len(s['gaps'])} gap(s) in the inside log, longest {max(s['gaps']) / 60:.0f} min")
    if "paired" in s:
        out.append(f"ambient peak: {s['ambient_peak_c']:.1f} C  ({s['paired']} paired samples)")
        out.append(f"inside minus ambient: max {s['max_gap_c']:+.1f} C at {_when(s['max_gap_time'])}, "
                   f"mean {s['mean_gap_c']:+.1f} C")
        if s["gap_at_peak_c"] is not None:
            out.append(f"gap at the inside peak: {s['gap_at_peak_c']:+.1f} C")
    return "\n".join(out)


def plot_temp(inside, ambient, limit_c, output):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    def xs(series):
        if isinstance(series[0][0], datetime):
            return [t for t, _ in series]
        return [t / 3600.0 for t, _ in series]

    figure = Figure(figsize=(10, 4.5))
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.plot(xs(inside), [v for _, v in inside], label="inside enclosure")
    if ambient:
        axes.plot(xs(ambient), [v for _, v in ambient], label="shade (air)")
    axes.axhline(limit_c, linestyle="--", linewidth=1, color="grey", label=f"{limit_c:.0f} C")
    axes.set_ylabel("temperature (C)")
    axes.set_xlabel("time" if isinstance(inside[0][0], datetime) else "hours since start")
    axes.grid(True, alpha=0.3)
    axes.legend()
    figure.autofmt_xdate()
    figure.tight_layout()
    figure.savefig(output, dpi=120)


# ------------------------------------------------------------------- pilot ----

def load_history(database, device=None):
    """Read uplinks from the listener's SQLite history (server/history.py).
    Returns (device, [(utc datetime, decoded dict)])."""
    with closing(sqlite3.connect(f"{Path(database).resolve().as_uri()}?mode=ro", uri=True)) as db:
        devices = [d for (d,) in db.execute("SELECT DISTINCT device FROM readings ORDER BY device")]
        if not devices:
            raise ValueError("history has no readings")
        if device is None:
            if len(devices) > 1:
                raise ValueError(f"several devices, pick one with --device: {', '.join(devices)}")
            device = devices[0]
        elif device.lower() not in devices:
            raise ValueError(f"device {device} not in history: {', '.join(devices)}")
        rows = db.execute("SELECT received_at, decoded FROM readings WHERE device=? ORDER BY received_at",
                          (device.lower(),)).fetchall()
    out = []
    for stamp, decoded in rows:
        t = datetime.fromisoformat(stamp).astimezone(timezone.utc).replace(tzinfo=None)
        out.append((t, json.loads(decoded)))
    return device.lower(), out


# US915 data-rate airtime floors from firmware/TrashSensorRAK3172/measurement.h
# (minIntervalForAirtime(dr), minutes).
US915_DR_MIN_INTERVAL = {0: 20, 1: 10, 2: 6, 3: 4, 4: 2}


def expected_minutes(data, interval, nearly_full=80, low_battery_min=60, full_min=5, min_interval=0):
    """The rev A firmware's next interval after this uplink (measurement.h)."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("interval must be greater than 0")
    if not math.isfinite(min_interval) or min_interval < 0:
        raise ValueError("min_interval must not be negative")
    minutes = interval
    if data.get("low_battery"):
        minutes = max(minutes, low_battery_min)
    else:
        fill = data.get("fill_percent")
        if fill is not None and fill >= nearly_full and not data.get("lid_closed"):
            minutes = min(minutes, full_min)
    return max(minutes, min_interval)


def summarize_pilot(readings, interval=15, min_interval=0, dr=None):
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("interval must be greater than 0")
    if not math.isfinite(min_interval) or min_interval < 0:
        raise ValueError("min_interval must not be negative")
    if dr is not None:
        if dr not in US915_DR_MIN_INTERVAL:
            raise ValueError(f"unsupported US915 data rate {dr!r} (expected 0-4)")
        min_interval = max(min_interval, US915_DR_MIN_INTERVAL[dr])
    if not readings:
        raise ValueError("no readings")
    missing, longest, outages = 0, 0.0, []
    for (t0, d0), (t1, _) in zip(readings, readings[1:]):
        gap = _seconds(t0, t1) / 60.0
        expect = expected_minutes(d0, interval, min_interval=min_interval)
        missing += max(0, round(gap / expect) - 1)
        longest = max(longest, gap)
        if gap > 1.5 * expect:
            outages.append((t0, gap))
    received = len(readings)
    temps = [d["temperature_c"] for _, d in readings if d.get("temperature_c") is not None]
    batts = [d["battery_v"] for _, d in readings if d.get("battery_v") is not None]
    return {
        "received": received, "missing": missing,
        "delivery_pct": 100.0 * received / (received + missing),
        "start": readings[0][0], "end": readings[-1][0],
        "days": _seconds(readings[0][0], readings[-1][0]) / 86400.0,
        "longest_gap_min": longest, "outages": outages,
        "lid_closed": sum(1 for _, d in readings if d.get("lid_closed")),
        "no_echo": sum(1 for _, d in readings if d.get("no_echo")),
        "low_battery": sum(1 for _, d in readings if d.get("low_battery")),
        "battery_first_v": batts[0] if batts else None, "battery_last_v": batts[-1] if batts else None,
        "battery_min_v": min(batts) if batts else None,
        "temp_max_c": max(temps) if temps else None, "temp_min_c": min(temps) if temps else None,
    }


def format_pilot(device, s):
    out = [
        f"device {device}: {s['received']} uplinks over {s['days']:.1f} days "
        f"({_when(s['start'])} to {_when(s['end'])} UTC)",
        f"missing (estimated from the firmware's intervals): {s['missing']}  "
        f"delivery: {s['delivery_pct']:.1f} %  longest gap: {s['longest_gap_min']:.0f} min",
        f"lid closed: {s['lid_closed']}  no echo: {s['no_echo']}  low battery: {s['low_battery']}",
    ]
    if s["battery_first_v"] is not None:
        out.append(f"battery: first {s['battery_first_v']:.3f} V, last {s['battery_last_v']:.3f} V, "
                   f"lowest {s['battery_min_v']:.3f} V")
    if s["temp_max_c"] is not None:
        out.append(f"board temperature: {s['temp_min_c']:.1f} to {s['temp_max_c']:.1f} C")
    for t, gap in s["outages"][:20]:
        out.append(f"  gap of {gap:.0f} min after {_when(t)}")
    if len(s["outages"]) > 20:
        out.append(f"  ... {len(s['outages']) - 20} more gaps")
    return "\n".join(out)


def export_history(readings, path):
    fields = ("distance_mm", "fill_percent", "battery_v", "temperature_c", "lid_closed", "no_echo",
              "low_battery", "external_power")
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("time",) + fields)
        for t, d in readings:
            writer.writerow([t.isoformat()] + ["" if d.get(k) is None else d.get(k) for k in fields])


# --------------------------------------------------------------------- CLI ----

def _read(path):
    with io.open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("frames", help="summarize an A02YYUW probe capture")
    p.add_argument("log")

    p = sub.add_parser("tempcomp", help="decide whether the probe compensates for temperature")
    p.add_argument("runs", help="CSV with true_mm, air_c, reported_mm (and optional label)")
    p.add_argument("--min-span", type=float, default=10.0, help="minimum air temperature spread, C")

    p = sub.add_parser("temp", help="summarize enclosure and shade temperature logs")
    p.add_argument("inside")
    p.add_argument("--ambient", help="second log, from the shade")
    p.add_argument("--limit", type=float, default=50.0, help="threshold in C (default 50, charger cut-off)")
    p.add_argument("--time-col")
    p.add_argument("--temp-col")
    p.add_argument("--time-unit", choices=("s", "ms"), default="s",
                   help="unit of numeric times (a column named ms is read as ms)")
    p.add_argument("--start", help="ISO time at which numeric times are zero, e.g. 2027-07-01T06:00")
    p.add_argument("--ambient-start", help="same as --start for the ambient log (defaults to --start)")
    p.add_argument("--max-skew", type=float, help="max seconds between paired samples")
    p.add_argument("--plot", help="write a PNG chart (needs matplotlib)")

    p = sub.add_parser("pilot", help="summarize a listener history database")
    p.add_argument("db")
    p.add_argument("--device", help="DevEUI as stored by the listener (needed if there are several)")
    p.add_argument("--interval", type=float, default=15, help="configured uplink interval, minutes")
    p.add_argument("--dr", type=int, choices=sorted(US915_DR_MIN_INTERVAL),
                   help="US915 data rate (0-4) for the firmware's airtime floor (DR0=20, DR1=10, DR2=6, DR3=4, DR4=2 min)")
    p.add_argument("--min-interval", type=float, default=None,
                   help="minimum interval floor in minutes (e.g. airtime floor)")
    p.add_argument("--since", help="ignore uplinks before this ISO time (UTC)")
    p.add_argument("--export", help="write the uplinks to CSV")

    args = parser.parse_args(argv)
    try:
        if args.command == "frames":
            print(format_frames(summarize_frames(_read(args.log))))
        elif args.command == "tempcomp":
            print(format_tempcomp(analyse_tempcomp(_read(args.runs), args.min_span)))
        elif args.command == "pilot":
            if not math.isfinite(args.interval) or args.interval <= 0:
                raise ValueError("--interval must be greater than 0")
            min_interval = 0.0
            if args.min_interval is not None:
                if not math.isfinite(args.min_interval) or args.min_interval < 0:
                    raise ValueError("--min-interval must not be negative")
                min_interval = args.min_interval
            since = _parse_datetime(args.since, "--since") if args.since is not None else None
            device, readings = load_history(args.db, args.device)
            if since is not None:
                readings = [r for r in readings if r[0] >= since]
            print(format_pilot(device, summarize_pilot(readings, args.interval,
                                                       min_interval=min_interval, dr=args.dr)))
            if args.export:
                export_history(readings, args.export)
                print(f"exported: {args.export}")
        else:
            start = _parse_datetime(args.start, "--start") if args.start is not None else None
            amb_start = (_parse_datetime(args.ambient_start, "--ambient-start")
                         if args.ambient_start is not None else start)
            inside = load_series(_read(args.inside), args.time_col, args.temp_col, args.time_unit, start)
            ambient = None
            if args.ambient:
                ambient = load_series(_read(args.ambient), None, None, args.time_unit, amb_start)
            print(format_temp(summarize_temp(inside, ambient, args.limit, args.max_skew)))
            if args.plot:
                plot_temp(inside, ambient, args.limit, args.plot)
                print(f"chart: {args.plot}")
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
