import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server.history import History
from server.lid_classifier import (FULL_TO_LID, LID_CLOSED, NOT_FLAGGED, UNCERTAIN, Reading,
                                   Settings, classify, classify_series, lid_signature,
                                   readings_from_db)

T0 = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
LID_MM = 1100
SCRIPT = Path(__file__).resolve().parents[1] / "server" / "lid_classifier.py"


def at(hours):
    return T0 + timedelta(hours=hours)


def open_(hours, fill, distance=None):
    return Reading(at(hours), distance or int(2000 - 9 * fill), fill)


def lid(hours, distance=LID_MM):
    return Reading(at(hours), distance, None, lid_closed=True)


def closures(start, count=6, jitter=(0, 2, -1, 3, -2, 1)):
    """Earlier real lid closures, 1 h apart, a few mm apart as a rigid lid would read."""
    return [lid(start + i, LID_MM + jitter[i % len(jitter)]) for i in range(count)]


class SignatureTests(unittest.TestCase):
    def test_needs_enough_samples(self):
        self.assertIsNone(lid_signature(closures(0, 4)))

    def test_learns_tight_window_and_ignores_a_heap(self):
        readings = closures(0, 6) + [lid(7, LID_MM + 30)]
        centre, window = lid_signature(readings)
        self.assertAlmostEqual(centre, LID_MM + 1, delta=1)
        self.assertLess(window, 15)
        self.assertGreaterEqual(window, Settings().min_window_mm)

    def test_ignores_open_and_no_echo_readings(self):
        readings = closures(0, 5) + [open_(6, 40), Reading(at(7), None, None, True)]
        self.assertEqual(lid_signature(readings)[0], LID_MM)


class ClassifyTests(unittest.TestCase):
    def test_unflagged_reading(self):
        self.assertEqual(classify(open_(0, 50), []).label, NOT_FLAGGED)

    def test_no_history_is_uncertain(self):
        result = classify(lid(0), [])
        self.assertEqual(result.label, UNCERTAIN)
        self.assertIn("no history", result.reasons[0])

    def test_lid_closed_soon_after_a_half_full_reading(self):
        # 40 % an hour ago: reaching the lid needs 60 %/h
        result = classify(lid(10), [open_(9, 40)])
        self.assertEqual(result.label, LID_CLOSED)
        self.assertIn("%/h", result.reasons[0])

    def test_lid_closed_soon_after_a_pickup(self):
        result = classify(lid(10), [open_(5, 95)], pickups=[at(8)])
        self.assertEqual(result.label, LID_CLOSED)
        self.assertIn("pickup", result.reasons[0])

    def test_heap_off_the_lid_signature_after_nearly_full(self):
        history = closures(0) + [open_(9, 90)]
        result = classify(lid(10, LID_MM - 25), history)
        self.assertEqual(result.label, FULL_TO_LID)
        self.assertEqual(result.score, 2)

    def test_nearly_full_then_reading_exactly_at_lid_stays_uncertain(self):
        # The case the issue describes: nothing can separate these from the past alone.
        history = closures(0) + [open_(9, 90)]
        self.assertEqual(classify(lid(10, LID_MM + 1), history).label, UNCERTAIN)

    def test_short_intervals_at_high_fill_do_not_penalize_fill_rate(self):
        for interval_min in (5, 15):
            dt = interval_min / 60
            for prior_fill in (85, 90, 95, 97):
                with self.subTest(interval_min=interval_min, prior_fill=prior_fill):
                    history = closures(0) + [open_(9, prior_fill)]
                    off_sig = classify(lid(9 + dt, LID_MM - 25), history)
                    self.assertEqual(off_sig.label, FULL_TO_LID)
                    self.assertEqual(off_sig.score, 2)

                    on_sig = classify(lid(9 + dt, LID_MM + 1), history)
                    self.assertEqual(on_sig.label, UNCERTAIN)
                    self.assertEqual(on_sig.score, 0)

                    no_sig = classify(lid(9 + dt, LID_MM - 25), [open_(9, prior_fill)])
                    self.assertEqual(no_sig.label, UNCERTAIN)
                    self.assertEqual(no_sig.score, 1)

        # Below high_fill, short intervals still trigger the implausible fill-rate penalty.
        below = classify(lid(9 + 15 / 60, LID_MM - 25), closures(0) + [open_(9, 80)])
        self.assertEqual(below.label, LID_CLOSED)

    def test_matching_lid_signature_alone_means_closed(self):
        history = closures(0) + [open_(1.5, 30)]
        self.assertEqual(classify(lid(30), history).label, LID_CLOSED)

    def test_hindsight_low_next_reading_proves_closed(self):
        history = closures(0) + [open_(9, 90)]
        result = classify(lid(10, LID_MM - 25), history, later=[open_(12, 60)])
        self.assertEqual(result.label, LID_CLOSED)
        self.assertIn("next open reading", result.reasons[0])

    def test_hindsight_ignores_next_reading_after_a_pickup(self):
        history = [open_(9, 90)]
        result = classify(lid(10), history, later=[open_(14, 5)], pickups=[at(12)])
        self.assertNotEqual(result.label, LID_CLOSED)

    def test_hindsight_high_both_sides_means_full(self):
        history = [open_(9, 90)]
        result = classify(lid(10), history, later=[open_(11, 95)])
        self.assertEqual(result.label, FULL_TO_LID)

    def test_settling_within_slack_is_not_proof(self):
        history = [open_(9, 90)]
        result = classify(lid(10), history, later=[open_(11, 80)])
        self.assertEqual(result.label, UNCERTAIN)

    def test_future_readings_in_history_are_ignored(self):
        result = classify(lid(10), [open_(11, 40)])
        self.assertEqual(result.label, UNCERTAIN)

    def test_from_decoded(self):
        r = Reading.from_decoded(T0, {"distance_mm": 1102, "fill_percent": None, "lid_closed": True})
        self.assertEqual((r.distance_mm, r.fill_percent, r.lid_closed, r.is_open), (1102, None, True, False))
        r = Reading.from_decoded(T0, {"distance_mm": None, "fill_percent": None, "no_echo": True})
        self.assertFalse(r.is_open)
        self.assertTrue(Reading.from_decoded(T0, {"distance_mm": 900, "fill_percent": 70}).is_open)


class SeriesTests(unittest.TestCase):
    def test_live_and_hindsight(self):
        readings = closures(0) + [open_(9, 90), lid(10, LID_MM + 1), open_(11, 50)]
        live = classify_series(readings)
        self.assertEqual(len(live), 7)
        self.assertEqual(live[-1][1].label, UNCERTAIN)
        self.assertEqual(classify_series(readings, hindsight=True)[-1][1].label, LID_CLOSED)


class DatabaseTests(unittest.TestCase):
    def test_reads_listener_history_and_cli(self):
        from server.ttn_listener import Reading as Uplink

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pilot.db"
            history = History(str(path), 80, 150)
            uplinks = [
                (at(9), {"distance_mm": 1300, "fill_percent": 90, "battery_v": 3.9}),
                (at(10), {"distance_mm": 1101, "fill_percent": None, "battery_v": 3.9, "lid_closed": True}),
            ]
            for time, data in uplinks:
                history.record(Uplink("ttn", "pilot-01", "pilot-01", time, data, -80))
            history.close()

            series = readings_from_db(str(path))
            readings = series[("ttn", "pilot-01")]
            self.assertEqual([r.lid_closed for r in readings], [False, True])
            self.assertEqual(readings[0].time, at(9))

            result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(path)],
                                    capture_output=True, text=True, check=True)
            self.assertIn("pilot-01 (ttn)  1101 mm  uncertain (+1)", result.stdout)
            result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(path),
                                     "--pickup", "2026-12-01T15:30"],
                                    capture_output=True, text=True, check=True)
            self.assertIn("lid_closed", result.stdout)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 2)

    def test_missing_or_invalid_db_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "does-not-exist.db"
            with self.assertRaises(FileNotFoundError):
                readings_from_db(missing)
            self.assertFalse(missing.exists())

            cli = subprocess.run([sys.executable, str(SCRIPT), "--db", str(missing)],
                                 capture_output=True, text=True)
            self.assertNotEqual(cli.returncode, 0)
            self.assertIn("does not exist", cli.stderr)
            self.assertNotIn("Traceback", cli.stderr)
            self.assertFalse(missing.exists())

            corrupt = Path(folder) / "not-a-db.db"
            corrupt.write_text("not sqlite data", encoding="utf-8")
            bad = subprocess.run([sys.executable, str(SCRIPT), "--db", str(corrupt)],
                                 capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertNotIn("Traceback", bad.stderr)

    def test_reads_live_wal_db_readonly(self):
        from server.ttn_listener import Reading as Uplink

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wal.db"
            history = History(str(path), 80, 150)
            try:
                history.record(Uplink("ttn", "pilot-01", "pilot-01", at(9),
                                      {"distance_mm": 1300, "fill_percent": 90, "battery_v": 3.9}, -80))
                series = readings_from_db(path)
                self.assertEqual(len(series[("ttn", "pilot-01")]), 1)
            finally:
                history.close()


if __name__ == "__main__":
    unittest.main()
