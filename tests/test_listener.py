import copy
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from datetime import timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from server.history import History, plot_history
from server.ttn_listener import SettingsReport, make_http_server, mqtt_settings, parse_uplink, post_alert


FIXTURES = Path(__file__).parent / "fixtures"
LISTENER = FIXTURES.parents[1] / "server" / "ttn_listener.py"


PILOT = sorted(str(path) for path in (FIXTURES / "pilot").glob("*.json"))


def run_listener(*args, env=None):
    return subprocess.run([sys.executable, str(LISTENER), *args],
                          capture_output=True, text=True, check=True, env=env).stdout


def alerts_in(output):
    return [line.strip()[3:] for line in output.splitlines() if "!!" in line]


def fixture(source):
    return json.loads((FIXTURES / f"{source}.json").read_text(encoding="utf-8"))


class ListenerTests(unittest.TestCase):
    def test_replay_three_networks(self):
        lines = []
        for source in ("ttn", "chirpstack", "helium"):
            result = subprocess.run(
                [sys.executable, str(LISTENER), "--source", source, "--replay", str(FIXTURES / f"{source}.json")],
                capture_output=True, text=True, check=True,
            )
            lines.append(result.stdout)
        self.assertEqual(len(set(lines)), 1)
        self.assertIn("2026-11-27T12:00:00+00:00", lines[0])
        self.assertIn("fill=50%  dist=500mm  batt=3.70V  temp=-12.5C  rssi=-82", lines[0])

    def test_optional_receivers_and_non_sensor_messages(self):
        event = fixture("ttn")
        event["uplink_message"].pop("rx_metadata")
        self.assertIsNone(parse_uplink("ttn", event).rssi)
        event["uplink_message"]["f_port"] = 3
        self.assertIsNone(parse_uplink("ttn", event))
        self.assertIsNone(parse_uplink("helium", {"type": "join"}))
        event = fixture("helium")
        event["decoded"]["payload"] = json.dumps(event["decoded"]["payload"])
        self.assertEqual(parse_uplink("helium", event).data["fill_percent"], 50)
        event["decoded"]["status"] = "error"
        self.assertIsNone(parse_uplink("helium", event))
        with self.assertRaises(KeyError):
            parse_uplink("chirpstack", {})

    def test_mqtt_settings(self):
        self.assertEqual(mqtt_settings("ttn", {"TTN_APP_ID": "app", "TTN_API_KEY": "key"}),
                         ("nam1.cloud.thethings.network", 8883, "v3/app/devices/+/up", True, "app", "key"))
        self.assertEqual(mqtt_settings("chirpstack", {"MQTT_HOST": "localhost", "MQTT_TOPIC": "up", "MQTT_TLS": "0"}),
                         ("localhost", 1883, "up", False, None, None))
        with self.assertRaises(ValueError):
            mqtt_settings("ttn", {"TTN_APP_ID": "app", "MQTT_PORT": "65536"})

    def test_history_preserves_readings_and_alert_state(self):
        event = fixture("chirpstack")
        reading = parse_uplink("chirpstack", event)
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "test.db"
            history = History(db_path, 80, 60)
            self.assertEqual(history.record(reading), [])
            history.close()

            history = History(db_path, 80, 60)
            try:
                def record(minute, **data):
                    next_event = copy.deepcopy(event)
                    next_event["time"] = (reading.timestamp + timedelta(minutes=minute)).isoformat()
                    next_event["object"].update(data)
                    return history.record(parse_uplink("chirpstack", next_event))

                self.assertEqual(len(record(1, fill_percent=90, low_battery=True)), 2)
                self.assertEqual(record(2, fill_percent=None, lid_closed=True), [])
                self.assertEqual(record(3, fill_percent=95, low_battery=True), [])
                self.assertEqual(record(2.5, fill_percent=0, low_battery=False), [])
                late = reading.timestamp + timedelta(minutes=63)
                self.assertEqual(len(history.check_missing(late.astimezone(timezone(timedelta(hours=-8))))), 1)
                self.assertEqual(history.check_missing(late), [])
                self.assertEqual(record(64, fill_percent=40, low_battery=False), [])
                self.assertEqual(len(record(65, fill_percent=90, low_battery=True)), 2)
                self.assertEqual(len(history.check_missing(late + timedelta(minutes=62))), 1)
                self.assertEqual(history.db.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 7)
            finally:
                history.close()
            with sqlite3.connect(db_path) as saved:
                rows = saved.execute("SELECT fill FROM readings ORDER BY rowid").fetchall()
            saved.close()
            self.assertEqual(rows, [(50,), (90,), (None,), (95,), (0,), (40,), (90,)])

    def test_replayed_reading_triggers_alerts_and_creates_chart(self):
        event = fixture("chirpstack")
        event["object"].update(fill_percent=90, battery_v=3.4, low_battery=True)
        with tempfile.TemporaryDirectory() as directory:
            sample = Path(directory) / "uplink.json"
            sample.write_text(json.dumps(event), encoding="utf-8")
            db_path = Path(directory) / "replay.db"
            chart = Path(directory) / "replay.png"
            result = subprocess.run(
                [sys.executable, str(LISTENER), "--source", "chirpstack", "--replay", str(sample),
                 "--db", str(db_path), "--plot", str(chart), "--as-of", "2026-11-27T15:00:00Z"],
                capture_output=True, text=True, check=True,
            )
            for alert in ("FULL on", "LOW BATTERY on", "MISSING REPORTS from"):
                self.assertIn(alert, result.stdout)
            self.assertTrue(db_path.is_file())
            self.assertTrue(chart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_saved_pilot_uplinks_replay_to_history_chart_and_alerts(self):
        received = []

        class Webhook(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(204)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Webhook)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        samples = sorted(str(path) for path in (FIXTURES / "pilot").glob("*.json"))
        env = dict(os.environ)
        env.pop("ALERT_WEBHOOK_URL", None)
        try:
            for webhook in (None, f"http://127.0.0.1:{server.server_port}/alerts"):
                with self.subTest(webhook=webhook), tempfile.TemporaryDirectory() as directory:
                    if webhook:
                        env["ALERT_WEBHOOK_URL"] = webhook
                    db_path = Path(directory) / "pilot.db"
                    chart = Path(directory) / "pilot.png"
                    result = subprocess.run(
                        [sys.executable, str(LISTENER), "--source", "chirpstack", "--replay", *samples,
                         "--db", str(db_path), "--plot", str(chart), "--as-of", "2026-11-27T15:30:00Z"],
                        capture_output=True, text=True, check=True, env=env,
                    )
                    alerts = [line.strip()[3:] for line in result.stdout.splitlines() if "!!" in line]
                    self.assertEqual([alert.split(" ")[0] for alert in alerts], ["FULL", "LOW", "MISSING"])
                    with closing(sqlite3.connect(db_path)) as saved:
                        rows = saved.execute("SELECT fill FROM readings ORDER BY received_at").fetchall()
                    self.assertEqual(rows, [(50,), (85,), (90,)])
                    self.assertTrue(chart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual(received, [{"text": alert} for alert in alerts] if webhook else [])
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_rejects_non_http_urls(self):
        with self.assertRaises(ValueError):
            post_alert("file:///etc/passwd", "FULL on test")


class FollowUpTests(unittest.TestCase):
    def test_alerts_and_chart_use_device_name(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "pilot.db"
            output = run_listener("--source", "chirpstack", "--replay", *PILOT, "--db", str(db_path),
                                  "--as-of", "2026-11-27T15:30:00Z")
            alerts = alerts_in(output)
            self.assertEqual(len(alerts), 3)
            for alert in alerts:
                self.assertIn("pilot-01", alert)
                self.assertNotIn("0102030405060708", alert)
            self.assertEqual(plot_history(db_path, Path(directory) / "chart.png"), ["pilot-01 (chirpstack)"])

    def test_existing_database_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "old.db"
            with closing(sqlite3.connect(db_path)) as old, old:
                old.executescript("""
                    CREATE TABLE readings (
                        source TEXT NOT NULL, device TEXT NOT NULL, received_at TEXT NOT NULL,
                        fill REAL, battery REAL NOT NULL, rssi INTEGER, decoded TEXT NOT NULL);
                    CREATE TABLE device_state (
                        source TEXT NOT NULL, device TEXT NOT NULL, last_seen TEXT NOT NULL,
                        full INTEGER NOT NULL, low_battery INTEGER NOT NULL, missing INTEGER NOT NULL,
                        PRIMARY KEY (source, device));
                    INSERT INTO readings VALUES ('chirpstack', 'old-eui', '2026-11-27T10:00:00.000000+00:00',
                        10, 3.7, -80, '{}');
                    INSERT INTO readings VALUES ('chirpstack', 'old-eui', '2026-11-27T10:00:00.000000+00:00',
                        10, 3.7, -80, '{}');
                    INSERT INTO device_state VALUES ('chirpstack', 'old-eui',
                        '2026-11-27T10:00:00.000000+00:00', 0, 0, 0);
                """)
            history = History(db_path, 80, 150)
            try:
                columns = {row[1] for row in history.db.execute("PRAGMA table_info(readings)")}
                self.assertLessEqual({"name", "fcnt"}, columns)
                self.assertEqual(history.db.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 1)
                event = fixture("chirpstack")
                event["object"]["fill_percent"] = 90
                self.assertEqual(history.record(parse_uplink("chirpstack", event)), ["FULL on pilot-01 (90%)"])
                self.assertEqual(history.check_missing(parse_uplink("chirpstack", event).timestamp + timedelta(minutes=31)),
                                 ["MISSING REPORTS from old-eui (last seen 2026-11-27T10:00:00.000000+00:00)"])
            finally:
                history.close()
            self.assertEqual(sorted(plot_history(db_path, Path(directory) / "chart.png")),
                             ["old-eui (chirpstack)", "pilot-01 (chirpstack)"])

    def test_replaying_twice_does_not_duplicate_rows_or_alerts(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "pilot.db"
            first = run_listener("--source", "chirpstack", "--replay", *PILOT, "--db", str(db_path))
            again = run_listener("--source", "chirpstack", "--replay", *PILOT, *PILOT, "--db", str(db_path))
            self.assertEqual([alert.split(" ")[0] for alert in alerts_in(first)], ["FULL", "LOW"])
            self.assertEqual(alerts_in(again), [])
            with closing(sqlite3.connect(db_path)) as saved:
                self.assertEqual(saved.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 3)

    def test_frame_counter_separates_same_timestamp_uplinks(self):
        event = fixture("ttn")
        event["uplink_message"]["f_cnt"] = 7
        self.assertEqual(parse_uplink("ttn", event).fcnt, 7)
        history = History(":memory:", 80, 150)
        try:
            history.record(parse_uplink("ttn", event))
            history.record(parse_uplink("ttn", event))
            event["uplink_message"]["f_cnt"] = 8
            history.record(parse_uplink("ttn", event))
            self.assertEqual(history.db.execute("SELECT fcnt FROM readings").fetchall(), [(7,), (8,)])
        finally:
            history.close()
        event["uplink_message"]["f_cnt"] = "8"
        with self.assertRaises(ValueError):
            parse_uplink("ttn", event)

    def test_low_battery_alerts_once_without_database(self):
        with tempfile.TemporaryDirectory() as directory:
            samples = []
            for minute in range(3):
                event = json.loads(Path(PILOT[-1]).read_text(encoding="utf-8"))
                event["time"] = f"2026-11-27T12:2{minute + 1}:00Z"
                sample = Path(directory) / f"{minute}.json"
                sample.write_text(json.dumps(event), encoding="utf-8")
                samples.append(str(sample))
            output = run_listener("--source", "chirpstack", "--replay", PILOT[-1], *samples)
        self.assertEqual([alert.split(" ")[0] for alert in alerts_in(output)], ["FULL", "LOW"])

    def test_missing_threshold_follows_reporting_interval(self):
        start = parse_uplink("chirpstack", fixture("chirpstack")).timestamp

        def history_with_reports(factor, reports=4):
            history = History(":memory:", 80, 150, factor)
            for index in range(reports):
                event = fixture("chirpstack")
                event["time"] = (start + timedelta(minutes=240 * index)).isoformat()
                history.record(parse_uplink("chirpstack", event))
            return history

        last = start + timedelta(minutes=240 * 3)
        history = history_with_reports(2.5)
        try:
            self.assertEqual(history.check_missing(last + timedelta(minutes=250)), [])
            self.assertEqual(history.check_missing(last + timedelta(minutes=599)), [])
            self.assertEqual(len(history.check_missing(last + timedelta(minutes=600))), 1)
        finally:
            history.close()
        for factor, reports in ((0, 4), (2.5, 3)):
            with self.subTest(factor=factor, reports=reports):
                history = history_with_reports(factor, reports)
                quiet = start + timedelta(minutes=240 * (reports - 1) + 150)
                try:
                    self.assertEqual(len(history.check_missing(quiet)), 1)
                finally:
                    history.close()

    def test_http_receiver_accepts_helium_posts(self):
        readings = []
        server = make_http_server("127.0.0.1", 0, lambda event: readings.append(parse_uplink("helium", event)))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/uplink"
        try:
            body = (FIXTURES / "helium.json").read_bytes()
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=5) as response:
                self.assertEqual(response.status, 204)
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(urllib.request.Request(url, data=b"{not json"), timeout=5)
            self.assertEqual(error.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual([(reading.name, reading.data["fill_percent"]) for reading in readings], [("pilot-01", 50)])
        self.assertEqual(server.server_address[0], "127.0.0.1")

    def test_http_mode_end_to_end(self):
        process = subprocess.Popen(
            [sys.executable, "-u", str(LISTENER), "--source", "helium", "--http-port", "0"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            line = process.stderr.readline()
            self.assertTrue(line.startswith("listening on http://127.0.0.1:"), line)
            url = line.split(" ")[-1].strip()
            body = (FIXTURES / "helium.json").read_bytes()
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10) as response:
                self.assertEqual(response.status, 204)
        finally:
            process.terminate()
            output, _ = process.communicate(timeout=10)
        self.assertIn("pilot-01", output)
        self.assertIn("fill=50%", output)
        with self.assertRaises(subprocess.CalledProcessError):
            run_listener("--http-port", "0", "--replay", str(FIXTURES / "ttn.json"))


class SettingsReportTests(unittest.TestCase):
    PAYLOAD = {
        "last_downlink_result": "conflict",
        "last_downlink_result_code": 3,
        "last_downlink_port": 6,
        "interval_min": 15,
        "interval_in_use_min": 20,
        "empty_mm": 1400,
        "full_mm": 750,
        "lid_mm": 600,
    }

    def settings_event(self, source, **overrides):
        payload = {**self.PAYLOAD, **overrides}
        event = fixture(source)
        if source == "ttn":
            event["uplink_message"]["f_port"] = 7
            event["uplink_message"]["decoded_payload"] = payload
        elif source == "chirpstack":
            event["fPort"] = 7
            event["object"] = payload
        elif source == "helium":
            event["port"] = 7
            event["decoded"]["payload"] = payload
        return event

    def test_port_7_parsed_and_printed_across_three_networks(self):
        outputs = []
        with tempfile.TemporaryDirectory() as directory:
            for source in ("ttn", "chirpstack", "helium"):
                event = self.settings_event(source)
                report = parse_uplink(source, event)
                self.assertIsInstance(report, SettingsReport)
                self.assertEqual(report.data["empty_mm"], 1400)
                self.assertEqual(report.data["last_downlink_result"], "conflict")
                sample = Path(directory) / f"{source}-settings.json"
                sample.write_text(json.dumps(event), encoding="utf-8")
                outputs.append(run_listener("--source", source, "--replay", str(sample)))
        self.assertEqual(len(set(outputs)), 1)
        self.assertIn("settings: interval=15min (in use 20min)  empty=1400mm  full=750mm  lid=600mm", outputs[0])
        self.assertIn("last_downlink=port 6 conflict  rssi=-82", outputs[0])

    def test_port_7_boot_and_clamped_port_formatting(self):
        with tempfile.TemporaryDirectory() as directory:
            boot = Path(directory) / "boot.json"
            boot.write_text(json.dumps(self.settings_event(
                "ttn", last_downlink_result="none", last_downlink_result_code=0,
                last_downlink_port=0, interval_in_use_min=15, lid_mm=0,
            )), encoding="utf-8")
            clamped = Path(directory) / "clamped.json"
            clamped.write_text(json.dumps(self.settings_event(
                "ttn", last_downlink_result="unknown_port", last_downlink_result_code=5,
                last_downlink_port=15, interval_in_use_min=15,
            )), encoding="utf-8")
            out = run_listener("--source", "ttn", "--replay", str(boot), str(clamped))
        self.assertIn("interval=15min  empty=1400mm  full=750mm  lid=off  last_downlink=none", out)
        self.assertIn("last_downlink=port 15+ unknown_port", out)

    def test_port_7_does_not_record_fill_readings_in_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            settings_file = Path(directory) / "settings.json"
            settings_file.write_text(json.dumps(self.settings_event("chirpstack")), encoding="utf-8")
            db_path = Path(directory) / "history.db"
            out = run_listener("--source", "chirpstack", "--replay", PILOT[0], str(settings_file), PILOT[1],
                               "--db", str(db_path))
            self.assertIn("settings: interval=15min (in use 20min)", out)
            with closing(sqlite3.connect(db_path)) as saved:
                rows = saved.execute("SELECT fill FROM readings ORDER BY received_at").fetchall()
            self.assertEqual(rows, [(50,), (85,)])

    def test_port_7_validation_errors(self):
        bad = self.settings_event("ttn")
        bad["uplink_message"]["decoded_payload"].pop("empty_mm")
        with self.assertRaises(ValueError):
            parse_uplink("ttn", bad)
        bad_result = self.settings_event("ttn", last_downlink_result=3)
        with self.assertRaises(ValueError):
            parse_uplink("ttn", bad_result)
        bad_bool = self.settings_event("ttn", lid_mm=True)
        with self.assertRaises(ValueError):
            parse_uplink("ttn", bad_bool)
