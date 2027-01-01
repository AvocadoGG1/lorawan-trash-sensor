import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(ROOT / "tools"))

import a02_capture  # noqa: E402
import bench_log  # noqa: E402
import check_fab  # noqa: E402


def frame(mm, good=True):
    hi, lo = mm >> 8, mm & 0xFF
    checksum = (0xFF + hi + lo) & 0xFF
    return bytes([0xFF, hi, lo, checksum if good else checksum ^ 1])


def reported(true_mm, air_c, probe_assumes_c):
    """What a probe reports if it converts echo time with a fixed temperature."""
    return true_mm * bench_log.sound_speed(probe_assumes_c) / bench_log.sound_speed(air_c)


class BenchLogTableTests(unittest.TestCase):
    def test_header_found_after_serial_noise_and_monitor_prefixes(self):
        text = ("RAK3172 boot\r\n"
                "12:00:00.001 -> # comment\r\n"
                "12:00:00.002 -> ms,board_c\r\n"
                "12:00:01.000 -> 1000,21.50\r\n"
                "garbage line\r\n"
                "2000,22.00\r\n")
        header, rows = bench_log.read_table(text)
        self.assertEqual(header, ["ms", "board_c"])
        self.assertEqual(rows, [["1000", "21.50"], ["2000", "22.00"]])

    def test_no_header(self):
        with self.assertRaises(ValueError):
            bench_log.read_table("1,2\n3,4\n")


class FramesTests(unittest.TestCase):
    def test_parse_frame_hex(self):
        self.assertEqual(bench_log.parse_frame_hex("FF 03 E8 EA"), (1000, True))
        self.assertEqual(bench_log.parse_frame_hex("ff03e8eb"), (1000, False))
        with self.assertRaises(ValueError):
            bench_log.parse_frame_hex("FF 03")

    def test_capture_rows_round_trip_through_summary(self):
        splitter = a02_capture.FrameSplitter()
        stream = b"\x00\x13" + frame(1000) + frame(1004) + frame(996, good=False) + frame(1002)
        frames = splitter.feed(stream[:7]) + splitter.feed(stream[7:])
        self.assertEqual(len(frames), 4)
        self.assertEqual(splitter.skipped, 2)
        text = a02_capture.HEADER + "\n" + "\n".join(
            a02_capture.frame_row(i * 100, f) for i, f in enumerate(frames))
        summary = bench_log.summarize_frames(text)
        self.assertEqual(summary["frames"], 4)
        self.assertEqual(summary["checksum_failures"], 1)
        self.assertEqual(summary["median_mm"], 1002)
        self.assertEqual((summary["min_mm"], summary["max_mm"]), (1000, 1004))
        self.assertNotIn("median_comp_mm", summary)

    def test_capture_started_mid_frame_finds_the_real_frames(self):
        # Distances whose low byte or checksum is 0xFF used to lock onto that byte.
        # At 511 mm (FF 01 FF FF) a shifted frame even has a valid checksum.
        for mm in range(30, 4501):
            for offset in (1, 2, 3):
                frames = a02_capture.FrameSplitter().feed((frame(mm) * 6)[offset:])
                rows = [bench_log.parse_frame_hex(f.hex()) for f in frames]
                good = [distance for distance, ok in rows if ok]
                self.assertEqual(good, [mm] * 5, f"{mm} mm, offset {offset}")
                self.assertLessEqual(len(rows) - len(good), 1, f"{mm} mm, offset {offset}")

    def test_corrupt_frame_is_reported_and_the_next_frame_kept(self):
        for mm in (255, 511, 1000):
            frames = a02_capture.FrameSplitter().feed(frame(mm) + frame(mm, good=False) + frame(mm) * 2)
            self.assertIn(frame(mm, good=False), frames)
            self.assertEqual(frames.count(frame(mm)), 3)

    def test_sketch_rows_with_temperature(self):
        text = ("# BenchTestRAK3172 probe log\n"
                "ms,raw_hex,checksum_ok,dist_mm,board_c,comp_mm\n"
                "100,FF 03 E8 EA,1,1000,30.00,1010\n"
                "# batt_mv=3900 ext_power=0 temp_ok=1\n"
                "200,FF 03 E8 EA,1,1000,30.50,1010\n")
        summary = bench_log.summarize_frames(text)
        self.assertEqual(summary["valid"], 2)
        self.assertEqual(summary["median_comp_mm"], 1010)
        self.assertAlmostEqual(summary["median_board_c"], 30.25)


class TempCompTests(unittest.TestCase):
    def runs(self, assumes):
        lines = ["label,true_mm,air_c,reported_mm"]
        for label, air in (("garage", 15.0), ("indoor", 22.0), ("car", 45.0)):
            probe = air if assumes is None else assumes
            lines.append(f"{label},1000,{air},{reported(1000, air, probe):.0f}")
        return "\n".join(lines)

    def test_uncompensated_probe(self):
        report = bench_log.analyse_tempcomp(self.runs(assumes=20.0))
        self.assertEqual(report["verdict"], "not compensated")
        self.assertLess(report["rms_corrected_mm"], 1.0)
        self.assertGreater(report["rms_raw_mm"], 20.0)
        self.assertAlmostEqual(report["mean_implied_c"], 20.0, delta=1.0)
        self.assertIn("SENSOR_ASSUMED_TEMP_C 20", report["reason"])

    def test_uncompensated_probe_with_other_constant(self):
        report = bench_log.analyse_tempcomp(self.runs(assumes=10.0))
        self.assertEqual(report["verdict"], "not compensated")
        self.assertIn("SENSOR_ASSUMED_TEMP_C to about 10", report["reason"])

    def test_compensated_probe(self):
        report = bench_log.analyse_tempcomp(self.runs(assumes=None))
        self.assertEqual(report["verdict"], "compensated")
        self.assertLess(report["rms_raw_mm"], 1.0)
        self.assertGreater(report["slope"], 0.9)

    def test_small_spread_is_inconclusive(self):
        text = "true_mm,air_c,reported_mm\n1000,20,1000\n1000,24,994\n"
        self.assertEqual(bench_log.analyse_tempcomp(text)["verdict"], "inconclusive")

    def test_missing_columns(self):
        with self.assertRaises(ValueError):
            bench_log.analyse_tempcomp("true_mm,reported_mm\n1000,1000\n")


class TempLogTests(unittest.TestCase):
    def test_sketch_log_with_start_time(self):
        # one reading a minute: 48, then 52 for 30 minutes, then 49
        temps = [48.0] * 10 + [52.0] * 30 + [49.0] * 10
        text = "ms,board_c,batt_mv,ext_power\n" + "\n".join(
            f"{i * 60000},{t:.2f},3900,0" for i, t in enumerate(temps))
        series = bench_log.load_series(text, start=datetime(2027, 7, 1, 6, 0))
        self.assertEqual(series[0][0], datetime(2027, 7, 1, 6, 0))
        summary = bench_log.summarize_temp(series)
        self.assertEqual(summary["peak_c"], 52.0)
        self.assertEqual(summary["peak_time"], datetime(2027, 7, 1, 6, 10))
        self.assertAlmostEqual(summary["minutes_above"], 30.0)
        self.assertAlmostEqual(summary["longest_minutes_above"], 30.0)
        self.assertEqual(summary["gaps"], [])

    def test_gap_is_not_counted_as_time_above(self):
        text = "time,temp_c\n0,55\n60,55\n120,55\n3720,55\n3780,40\n"
        summary = bench_log.summarize_temp(bench_log.load_series(text))
        self.assertAlmostEqual(summary["minutes_above"], 5.0)
        self.assertEqual(len(summary["gaps"]), 1)

    def test_logger_export_and_ambient_pairing(self):
        inside = ("Time,Temperature(C)\n"
                  "2027-07-01T12:00:00Z,40.0\n2027-07-01T12:05:00Z,55.0\n2027-07-01T12:10:00Z,50.0\n")
        shade = ("No.;Date Time;Temp\n1;07/01/2027 12:01:00;30.0\n"
                 "2;07/01/2027 12:06:00;33.0\n3;07/01/2027 12:11:00;34.0\n")
        summary = bench_log.summarize_temp(bench_log.load_series(inside), bench_log.load_series(shade))
        self.assertEqual(summary["paired"], 3)
        self.assertAlmostEqual(summary["max_gap_c"], 22.0)
        self.assertAlmostEqual(summary["gap_at_peak_c"], 22.0)
        self.assertAlmostEqual(summary["ambient_peak_c"], 34.0)

    def test_dated_and_elapsed_logs_cannot_be_paired(self):
        inside = bench_log.load_series("time,temp\n2027-07-01T12:00:00,40\n2027-07-01T12:01:00,41\n")
        shade = bench_log.load_series("time,temp\n0,30\n60,31\n")
        with self.assertRaises(ValueError):
            bench_log.summarize_temp(inside, shade)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            inside = Path(tmp, "inside.csv")
            inside.write_text("time,temp_c\n0,45\n600,51\n1200,47\n", encoding="utf-8")
            args = [sys.executable, str(ROOT / "tools" / "bench_log.py"), "temp", str(inside)]
            if importlib.util.find_spec("matplotlib"):
                args += ["--plot", str(Path(tmp, "chart.png"))]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("inside peak: 51.0 C", result.stdout)
            self.assertIn("time at or above 50 C: 10 min", result.stdout)
            if "--plot" in args:
                self.assertTrue(Path(tmp, "chart.png").stat().st_size > 0)
            bad = subprocess.run([sys.executable, str(ROOT / "tools" / "bench_log.py"), "tempcomp",
                                  str(inside)], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)

    def test_start_with_utc_z_and_offset_pairs_with_dated_ambient(self):
        with tempfile.TemporaryDirectory() as tmp:
            inside = Path(tmp, "inside.csv")
            inside.write_text("ms,board_c\n0,40.0\n300000,52.0\n600000,48.0\n", encoding="utf-8")
            shade = Path(tmp, "shade.csv")
            shade.write_text(
                "time,temp_c\n2027-07-01T05:30:00Z,30.0\n2027-07-01T05:35:00Z,32.0\n2027-07-01T05:40:00Z,33.0\n",
                encoding="utf-8",
            )
            for start_arg in ("2027-07-01T05:30:00Z", "2027-07-01T07:30:00+02:00"):
                with self.subTest(start=start_arg):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "tools" / "bench_log.py"), "temp",
                         str(inside), "--start", start_arg, "--ambient", str(shade)],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("3 paired samples", result.stdout)
                    self.assertIn("inside minus ambient: max +20.0 C", result.stdout)

            # Elapsed ambient log with --ambient-start ...Z also pairs cleanly.
            shade_elapsed = Path(tmp, "shade_elapsed.csv")
            shade_elapsed.write_text("time,temp_c\n0,30.0\n300,32.0\n600,33.0\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "bench_log.py"), "temp",
                 str(inside), "--start", "2027-07-01T05:30:00Z",
                 "--ambient", str(shade_elapsed), "--ambient-start", "2027-07-01T05:30:00Z"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("3 paired samples", result.stdout)


class PilotTests(unittest.TestCase):
    def make_history(self, tmp, readings):
        from server.history import History
        from server.ttn_listener import Reading

        path = Path(tmp, "pilot.db")
        history = History(path, full_threshold=80, missing_minutes=150)
        for minutes, data in readings:
            stamp = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)
            history.record(Reading("ttn", "0102030405060708", "pilot-01", stamp, data, -90))
        history.close()
        return path

    @staticmethod
    def data(fill=40, **flags):
        base = {"distance_mm": 700, "fill_percent": fill, "battery_v": 3.95, "temperature_c": 31.5}
        base.update(flags)
        return base

    def test_history_path_with_uri_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("w#1", "50%25"):
                with self.subTest(folder=name):
                    folder = Path(tmp, name)
                    folder.mkdir()
                    path = self.make_history(folder, [(0, self.data())])
                    self.assertEqual(len(bench_log.load_history(path)[1]), 1)
            # The read-only flag must survive, so no stray "w" file appears.
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["50%25", "w#1"])

    def test_summary_counts_missed_uplinks_by_firmware_interval(self):
        readings = [(0, self.data()), (15, self.data()), (45, self.data()),     # one missed
                    (60, self.data(fill=85)), (65, self.data(fill=90)),         # 5-minute mode
                    (80, self.data(fill=50)),                                   # two missed
                    (95, self.data(fill=None, lid_closed=True)),
                    (110, self.data(temperature_c=48.0, battery_v=3.90))]
        with tempfile.TemporaryDirectory() as tmp:
            device, history = bench_log.load_history(self.make_history(tmp, readings))
            summary = bench_log.summarize_pilot(history, interval=15)
            self.assertEqual(device, "0102030405060708")
            self.assertEqual(summary["received"], 8)
            self.assertEqual(summary["missing"], 3)
            self.assertAlmostEqual(summary["delivery_pct"], 800 / 11)
            self.assertEqual(summary["lid_closed"], 1)
            self.assertEqual(len(summary["outages"]), 2)
            self.assertEqual(summary["temp_max_c"], 48.0)
            self.assertEqual(summary["battery_last_v"], 3.90)

            export = Path(tmp, "pilot.csv")
            bench_log.export_history(history, export)
            series = bench_log.load_series(export.read_text(encoding="utf-8"))
            self.assertEqual(len(series), 8)
            self.assertEqual(series[-1], (datetime(2027, 3, 1, 13, 50), 48.0))

            result = subprocess.run([sys.executable, str(ROOT / "tools" / "bench_log.py"), "pilot",
                                     str(Path(tmp, "pilot.db"))], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("8 uplinks", result.stdout)

    def test_low_battery_interval(self):
        readings = [(0, self.data(low_battery=True)), (60, self.data(low_battery=True))]
        summary = bench_log.summarize_pilot(
            [(datetime(2027, 1, 1) + timedelta(minutes=m), d) for m, d in readings])
        self.assertEqual(summary["missing"], 0)
        self.assertEqual(summary["outages"], [])

    def test_low_battery_never_shortens_long_configured_interval(self):
        self.assertEqual(bench_log.expected_minutes(self.data(low_battery=True), interval=240), 240)
        self.assertEqual(bench_log.expected_minutes(self.data(low_battery=True, fill=95), interval=240), 240)
        self.assertEqual(bench_log.expected_minutes(self.data(low_battery=True), interval=15), 60)
        readings = [(0, self.data(low_battery=True)), (240, self.data(low_battery=True))]
        summary = bench_log.summarize_pilot(
            [(datetime(2027, 1, 1) + timedelta(minutes=m), d) for m, d in readings],
            interval=240,
        )
        self.assertEqual(summary["missing"], 0)
        self.assertEqual(summary["outages"], [])

    def test_nearly_full_and_airtime_floor(self):
        self.assertEqual(bench_log.expected_minutes(self.data(fill=90), interval=3), 3)
        self.assertEqual(bench_log.expected_minutes(self.data(fill=90), interval=15), 5)
        self.assertEqual(bench_log.expected_minutes(self.data(fill=90), interval=15, min_interval=20), 20)
        readings = [(0, self.data(fill=40)), (20, self.data(fill=90)), (40, self.data(fill=90))]
        with tempfile.TemporaryDirectory() as tmp:
            db = self.make_history(tmp, readings)
            for extra_args in (["--dr", "0"], ["--min-interval", "20"]):
                with self.subTest(args=extra_args):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "tools" / "bench_log.py"), "pilot",
                         str(db), "--interval", "15", *extra_args],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("missing (estimated from the firmware's intervals): 0", result.stdout)
                    self.assertIn("delivery: 100.0 %", result.stdout)

    def test_pilot_invalid_interval_and_numeric_since_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self.make_history(tmp, [(0, self.data()), (15, self.data())])
            for bad_args in (["--interval", "0"], ["--interval", "-5"], ["--since", "100"], ["--since", "0"]):
                with self.subTest(args=bad_args):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "tools" / "bench_log.py"), "pilot", str(db), *bad_args],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("error:", result.stderr)


class A02CaptureTests(unittest.TestCase):
    def test_failed_serial_open_does_not_create_or_truncate_out_file(self):
        class FailingSerial:
            def __init__(self, *args, **kwargs):
                raise OSError("port busy")

        fake_serial = SimpleNamespace(Serial=FailingSerial)
        with tempfile.TemporaryDirectory() as tmp:
            missing_out = Path(tmp, "capture.csv")
            existing_out = Path(tmp, "existing.csv")
            existing_out.write_text("keep-me\n", encoding="utf-8")
            with mock.patch.dict(sys.modules, {"serial": fake_serial}):
                stderr = io.StringIO()
                with mock.patch.object(sys, "stderr", stderr):
                    rc1 = a02_capture.main(["COM99", "--out", str(missing_out)])
                    rc2 = a02_capture.main(["COM99", "--out", str(existing_out)])
            self.assertEqual(rc1, 2)
            self.assertEqual(rc2, 2)
            self.assertFalse(missing_out.exists())
            self.assertEqual(existing_out.read_text(encoding="utf-8"), "keep-me\n")
            self.assertIn("error: port busy", stderr.getvalue())

    def test_unwritable_out_path_exits_cleanly(self):
        closed = []

        class DummyPort:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                closed.append(True)

            def read(self, n):
                return b""

        fake_serial = SimpleNamespace(Serial=DummyPort)
        with tempfile.TemporaryDirectory() as tmp:
            unwritable = Path(tmp, "missing-dir", "capture.csv")
            with mock.patch.dict(sys.modules, {"serial": fake_serial}):
                stderr = io.StringIO()
                with mock.patch.object(sys, "stderr", stderr):
                    rc = a02_capture.main(["COM5", "--seconds", "0.01", "--out", str(unwritable)])
            self.assertEqual(rc, 2)
            self.assertEqual(closed, [True])
            self.assertIn("error:", stderr.getvalue())


BOM = """Reference,Qty,Value,Footprint,Manufacturer,MPN,LCSC,Description,DNP
R1 R2,2,10k,R_0603,Yageo,RC0603FR-0710KL,C98220,Resistor,
U1,1,MCU,QFN,Acme,ACME-1,C12345,Chip,
C9,1,DNP,C_0603,,,,Not fitted,DNP

Off-board items (not soldered)
Item,Qty,,,Manufacturer,MPN,LCSC,Description,
Battery,1,,,Adafruit,354,,pack,
"""
POS = """Ref,Val,Package,PosX,PosY,Rot,Side
"R1","10k","R_0603",1,-1,0,top
"R2","10k","R_0603",2,-1,0,top
"U1","MCU","QFN",3,-1,0,bottom
"FID1","FID","Fiducial",4,-1,0,top
"""
JOB = {"FilesAttributes": [{"Path": "b-F_Cu.gbr"}]}


class CheckFabTests(unittest.TestCase):
    def make(self, tmp, bom=BOM, pos=POS, loose_change=None, extra_zip=None):
        fab = Path(tmp)
        (fab / "b-bom.csv").write_text(bom, encoding="utf-8")
        (fab / "b-pos.csv").write_text(pos, encoding="utf-8")
        files = {"b-F_Cu.gbr": b"G04 top*\r\nM02*\r\n", "b-PTH.drl": b"M48\r\nM30\r\n",
                 "b-job.gbrjob": json.dumps(JOB).encode()}
        (fab / "gerbers").mkdir()
        for name, data in files.items():
            (fab / "gerbers" / name).write_bytes(data.replace(b"\r\n", b"\n"))
        if loose_change:
            (fab / "gerbers" / loose_change).write_bytes(b"changed\n")
        with zipfile.ZipFile(fab / "b-gerbers.zip", "w") as z:
            for name, data in {**files, **(extra_zip or {})}.items():
                z.writestr(name, data)
        return fab

    def run_check(self, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            return check_fab.check(self.make(tmp, **kw))

    def test_consistent_package(self):
        errors, warnings, info = self.run_check()
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(info["fitted"], 3)
        self.assertEqual(info["dnp"], ["C9"])
        self.assertEqual(info["fiducials"], ["FID1"])
        self.assertEqual(info["bottom"], ["U1"])

    def test_missing_dnp_and_unknown_parts(self):
        pos = POS.replace('"R2","10k","R_0603",2,-1,0,top\n', '"C9","DNP","C_0603",2,-1,0,top\n')
        pos += '"Q7","X","SOT",5,-1,0,top\n'
        errors, _, _ = self.run_check(pos=pos)
        text = "\n".join(errors)
        self.assertIn("R2 is fitted in the BOM but missing", text)
        self.assertIn("C9 is DNP in the BOM but in the placement file", text)
        self.assertIn("Q7 is placed but not in the BOM", text)

    def test_bom_row_problems_and_value_mismatch(self):
        bom = BOM.replace("R1 R2,2,", "R1 R2,3,").replace("Acme,ACME-1", "Acme,")
        pos = POS.replace('"U1","MCU"', '"U1","CPU"')
        errors, warnings, _ = self.run_check(bom=bom, pos=pos)
        self.assertIn("BOM row R1 R2: Qty 3 but 2 references", errors)
        self.assertIn("BOM row U1: fitted but no MPN", errors)
        self.assertIn("U1: placement value 'CPU', BOM value 'MCU'", warnings)

    def test_gerber_mismatches(self):
        errors, _, _ = self.run_check(loose_change="b-PTH.drl")
        self.assertIn("b-PTH.drl: zip copy differs from gerbers/b-PTH.drl", errors)
        errors, warnings, _ = self.run_check(extra_zip={"b-B_Cu.gbr": b"x"})
        self.assertEqual(errors, [])
        self.assertIn("b-B_Cu.gbr is in the zip but not in gerbers/", warnings)

    def test_job_file_lists_missing_layer(self):
        global JOB
        saved = JOB
        JOB = {"FilesAttributes": [{"Path": "b-F_Cu.gbr"}, {"Path": "b-Edge_Cuts.gbr"}]}
        try:
            errors, _, _ = self.run_check()
        finally:
            JOB = saved
        self.assertIn("job file lists b-Edge_Cuts.gbr, which is not in the zip", errors)

    def test_cli_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            fab = self.make(tmp)
            out = io.StringIO()
            sys.stdout, saved = out, sys.stdout
            try:
                self.assertEqual(check_fab.main([str(fab)]), 0)
                (fab / "b-pos.csv").write_text(POS.replace('"R1"', '"R9"'), encoding="utf-8")
                self.assertEqual(check_fab.main([str(fab)]), 1)
            finally:
                sys.stdout = saved
            self.assertIn("ERROR: R1 is fitted", out.getvalue())


class RevABomTests(unittest.TestCase):
    def test_committed_fab_passes_with_no_value_warnings(self):
        errors, warnings, info = check_fab.check(check_fab.DEFAULT_FAB)
        self.assertEqual(errors, [])
        value_warnings = [w for w in warnings if "placement value" in w]
        self.assertEqual(value_warnings, [])
        self.assertEqual(info["fitted"], 57)
        self.assertEqual(info["dnp"], ["C13", "C14", "J8", "TH1"])

    def test_bom_matches_generator_and_verified_skus(self):
        gen_dir = str(Path(__file__).resolve().parents[1] / "hardware" / "gen")
        if gen_dir not in sys.path:
            sys.path.insert(0, gen_dir)
        import design
        import export

        bom_path = check_fab.DEFAULT_FAB / "trash-sensor-node-revA-bom.csv"
        rows = check_fab.read_bom(bom_path.read_text(encoding="utf-8"))
        by_ref = {}
        for row in rows:
            lcsc = row.get("LCSC", "").strip()
            if lcsc:
                self.assertRegex(lcsc, r"^C\d+$")
            for ref in row["Reference"].split():
                by_ref[ref] = row

        # Issue #53: SW1/SW2 split, D1/D2 merged desc, 0R jumper without 1%, verified SKUs
        self.assertEqual(by_ref["SW1"]["Reference"], "SW1")
        self.assertEqual(by_ref["SW1"]["Value"], "RESET")
        self.assertEqual(by_ref["SW2"]["Reference"], "SW2")
        self.assertEqual(by_ref["SW2"]["Value"], "BOOT")
        self.assertEqual(by_ref["R19"]["Description"], "Resistor 0R jumper 0603")
        self.assertIn("306041", by_ref["U4"]["Description"])
        self.assertEqual(by_ref["U4"]["LCSC"], "C18548052")
        self.assertIn("C2680344", by_ref["U3"]["Description"])

        # Issue #52: Q1+Q2 reverse-battery, J2 pack NTC + DNP active TH1, R7=68k1, D1/D2=MBR120VLSFT1G
        self.assertEqual(by_ref["D1"]["MPN"], "MBR120VLSFT1G")
        self.assertEqual(by_ref["D1"]["LCSC"], "C223608")
        self.assertIn("USB input; solar input", by_ref["D1"]["Description"])
        self.assertEqual(by_ref["R7"]["Value"], "68k1")
        self.assertEqual(by_ref["R7"]["LCSC"], "C185315")  # C245997 is 681 ohm
        self.assertEqual(by_ref["J2"]["MPN"], "B2B-ZR")
        self.assertEqual(by_ref["J2"]["LCSC"], "C158011")
        self.assertEqual(by_ref["TH1"]["MPN"], "NTCG163JF103FT1")
        self.assertEqual(by_ref["TH1"]["DNP"], "DNP")
        self.assertEqual(by_ref["Q2"]["MPN"], "BSS138LT1G")
        self.assertEqual(by_ref["Q2"]["LCSC"], "C82045")
        self.assertEqual(by_ref["R11"]["Value"], "4M7")
        self.assertEqual(by_ref["R21"]["Value"], "10M")

        # Every fitted non-THT-connector part in design.PARTS has an LCSC SKU
        tht_external = {"J4", "J6", "J7", "J8", "J9"}
        for p in design.PARTS:
            if not p["bom"] or p["dnp"] or p["ref"] in tht_external:
                continue
            self.assertIn(p["mpn"], design.LCSC, f"missing LCSC for {p['ref']} ({p['mpn']})")
            self.assertEqual(by_ref[p["ref"]]["LCSC"], design.LCSC[p["mpn"]])

        # Verify _merge_desc merges parenthetical suffixes cleanly
        self.assertEqual(
            export._merge_desc([{"desc": "Schottky (USB)"}, {"desc": "Schottky (solar)"}]),
            "Schottky (USB; solar)",
        )


if __name__ == "__main__":
    unittest.main()
