import copy
import io
import json
import os
import socket
import socketserver
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing, redirect_stdout
from datetime import timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from server.history import History, _load_plot_series, plot_history
from server.ttn_listener import (
    SettingsReport,
    make_http_server,
    mqtt_settings,
    parse_uplink,
    post_alert,
    print_reading,
)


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

    def test_bad_webhook_reply_or_url_is_logged_and_does_not_stop_the_listener(self):
        connections = []

        class NotHttp(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.recv(65536)
                connections.append(1)
                self.request.sendall(b"this is not HTTP\r\n\r\n")

        samples = sorted(str(path) for path in (FIXTURES / "pilot").glob("*.json"))
        with socketserver.TCPServer(("127.0.0.1", 0), NotHttp) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                for webhook in (
                    f"http://127.0.0.1:{server.server_address[1]}/secret-token",
                    "http://127.0.0.1:80a80/secret-token",
                    "http://127.0.0.1:99999/secret-token",
                    "http://127.0.0.1/secret-token with spaces",
                    "http://user:secret-token@127.0.0.1/",
                ):
                    with self.subTest(webhook=webhook):
                        result = subprocess.run(
                            [sys.executable, str(LISTENER), "--source", "chirpstack", "--replay", *samples,
                             "--as-of", "2026-11-27T15:30:00Z"],
                            capture_output=True, text=True, env={**os.environ, "ALERT_WEBHOOK_URL": webhook},
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("MISSING REPORTS", result.stdout)
                        self.assertEqual(result.stderr.count("Alert webhook failed"), 3, result.stderr)
                        self.assertNotIn("secret-token", result.stderr)
            finally:
                server.shutdown()
        # A junk reply is retried like a dropped connection: 3 alerts x 3 attempts.
        self.assertEqual(len(connections), 9)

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


class ReliabilityAndClassifierTests(unittest.TestCase):
    def test_classify_lid_flag_prints_note_and_alerts_full_to_lid(self):
        start = parse_uplink("chirpstack", fixture("chirpstack")).timestamp
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "lid.db"
            history = History(db_path, 95, 150)
            try:
                for i, jitter in enumerate((0, 2, -1, 3, -2, 1)):
                    event = fixture("chirpstack")
                    event["time"] = (start + timedelta(hours=i)).isoformat()
                    event["object"].update(distance_mm=1100 + jitter, fill_percent=None, lid_closed=True)
                    history.record(parse_uplink("chirpstack", event))
                open_event = fixture("chirpstack")
                open_event["time"] = (start + timedelta(hours=9)).isoformat()
                open_event["object"].update(distance_mm=1250, fill_percent=90)
                history.record(parse_uplink("chirpstack", open_event))
            finally:
                history.close()

            heap = fixture("chirpstack")
            heap["time"] = (start + timedelta(hours=9, minutes=15)).isoformat()
            heap["object"].update(distance_mm=1075, fill_percent=None, lid_closed=True)
            heap_file = Path(directory) / "heap.json"
            heap_file.write_text(json.dumps(heap), encoding="utf-8")

            # Without --classify-lid, default behavior is unchanged (no classifier note or FULL alert).
            plain_db = Path(directory) / "plain.db"
            plain_db.write_bytes(db_path.read_bytes())
            plain_out = run_listener("--source", "chirpstack", "--replay", str(heap_file),
                                     "--db", str(plain_db), "--full-threshold", "95")
            self.assertNotIn("lid classifier:", plain_out)
            self.assertEqual(alerts_in(plain_out), [])

            # With --classify-lid, off-signature heap 15 min after 90% classifies full_to_lid and alerts FULL.
            classified_out = run_listener("--source", "chirpstack", "--replay", str(heap_file),
                                          "--db", str(db_path), "--full-threshold", "95", "--classify-lid")
            self.assertIn("lid classifier: full_to_lid (+2):", classified_out)
            self.assertEqual(alerts_in(classified_out), ["FULL on pilot-01 (full to lid, 1075mm)"])

            # On-signature reading after 90% stays uncertain and does not fire FULL.
            on_sig = fixture("chirpstack")
            on_sig["time"] = (start + timedelta(hours=9, minutes=10)).isoformat()
            on_sig["object"].update(distance_mm=1101, fill_percent=None, lid_closed=True)
            on_sig_file = Path(directory) / "on_sig.json"
            on_sig_file.write_text(json.dumps(on_sig), encoding="utf-8")
            uncertain_out = run_listener("--source", "chirpstack", "--replay", str(on_sig_file),
                                         "--db", str(plain_db), "--full-threshold", "95", "--classify-lid")
            self.assertIn("lid classifier: uncertain (+0):", uncertain_out)
            self.assertEqual(alerts_in(uncertain_out), [])

    def test_http_stalled_client_times_out_and_next_post_succeeds(self):
        readings = []
        server = make_http_server(
            "127.0.0.1", 0, lambda event: readings.append(parse_uplink("helium", event)), timeout=0.25,
        )
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/uplink"
        body = (FIXTURES / "helium.json").read_bytes()
        stalled_sockets = []
        try:
            # 1. Client connects and sends nothing at all.
            s1 = socket.create_connection(("127.0.0.1", server.server_port), timeout=5)
            stalled_sockets.append(s1)
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=5) as response:
                self.assertEqual(response.status, 204)

            # 2. Client sends headers with Content-Length but stalls mid-body.
            s2 = socket.create_connection(("127.0.0.1", server.server_port), timeout=5)
            stalled_sockets.append(s2)
            s2.sendall(b"POST /uplink HTTP/1.1\r\nHost: localhost\r\nContent-Length: 100\r\n\r\n{")
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=5) as response:
                self.assertEqual(response.status, 204)
        finally:
            for sock in stalled_sockets:
                sock.close()
            server.shutdown()
            server.server_close()
        self.assertEqual(len(readings), 2)

    def test_http_truncated_body_returns_400(self):
        readings = []
        server = make_http_server("127.0.0.1", 0, readings.append, timeout=1)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            with socket.create_connection(("127.0.0.1", server.server_port), timeout=5) as sock:
                sock.sendall(b'POST /uplink HTTP/1.0\r\nContent-Length: 50\r\n\r\n{"short":1}')
                sock.shutdown(socket.SHUT_WR)
                response = sock.recv(4096)
            self.assertTrue(response.startswith(b"HTTP/1.0 400"), response)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(readings, [])

    def test_http_storage_error_returns_503_and_keeps_serving(self):
        calls = []

        def flaky_process(event):
            calls.append(event)
            if len(calls) == 1:
                raise sqlite3.OperationalError("database is locked")

        server = make_http_server("127.0.0.1", 0, flaky_process, timeout=1)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/uplink"
        body = (FIXTURES / "helium.json").read_bytes()
        try:
            with self.assertRaises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=5)
            self.assertEqual(err.exception.code, 503)
            err.exception.close()
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=5) as response:
                self.assertEqual(response.status, 204)
            # NaN in JSON body must be rejected with 400.
            with self.assertRaises(urllib.error.HTTPError) as nan_err:
                urllib.request.urlopen(urllib.request.Request(url, data=b'{"fill": NaN}'), timeout=5)
            self.assertEqual(nan_err.exception.code, 400)
            nan_err.exception.close()
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(len(calls), 2)

    def test_post_alert_retries_transient_5xx_and_succeeds(self):
        statuses = [503, 204]
        seen = []

        class FlakyWebhook(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                code = statuses.pop(0) if statuses else 500
                self.send_response(code)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), FlakyWebhook)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/alerts"
        try:
            post_alert(url, "FULL on pilot-01 (90%)", attempts=3, backoff=0)
            self.assertEqual(len(seen), 2)
            self.assertEqual(seen[0], {"text": "FULL on pilot-01 (90%)"})

            # Non-retryable 400 fails on first attempt without retrying.
            seen.clear()
            statuses[:] = [400, 204]
            with self.assertRaises(urllib.error.HTTPError) as err:
                post_alert(url, "FULL on pilot-01", attempts=3, backoff=0)
            self.assertEqual(err.exception.code, 400)
            err.exception.close()
            self.assertEqual(len(seen), 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_parse_uplink_rejects_bool_and_non_finite_values(self):
        for field in ("battery_v", "distance_mm", "fill_percent", "temperature_c"):
            for bad_value in (True, False, float("nan"), float("inf"), float("-inf")):
                with self.subTest(field=field, bad_value=bad_value):
                    event = fixture("ttn")
                    event["uplink_message"]["decoded_payload"][field] = bad_value
                    with self.assertRaises(ValueError):
                        parse_uplink("ttn", event)

        # Boolean RSSI must be ignored, not treated as int 1.
        event = fixture("ttn")
        event["uplink_message"]["rx_metadata"] = [{"rssi": True}]
        self.assertIsNone(parse_uplink("ttn", event).rssi)

        # Helium string payload with NaN must be rejected.
        helium = fixture("helium")
        helium["decoded"]["payload"] = '{"distance_mm": 500, "fill_percent": NaN, "battery_v": 3.7}'
        with self.assertRaises(ValueError):
            parse_uplink("helium", helium)

        # Helium reported_at bool/NaN must be rejected.
        for bad_ts in (True, float("nan"), float("inf")):
            helium = fixture("helium")
            helium["reported_at"] = bad_ts
            with self.assertRaises(ValueError):
                parse_uplink("helium", helium)

    def test_print_reading_formats_none_values_cleanly(self):
        event = fixture("chirpstack")
        event["object"].update(distance_mm=None, fill_percent=None, temperature_c=None, no_echo=True)
        reading = parse_uplink("chirpstack", event)
        buf = io.StringIO()
        with redirect_stdout(buf):
            print_reading(reading)
        output = buf.getvalue()
        self.assertIn("fill=-  dist=-  batt=3.70V  temp=-", output)
        self.assertNotIn("None%", output)
        self.assertNotIn("Nonemm", output)

    def test_history_wal_and_readonly_plot_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "wal.db"
            history = History(db_path, 80, 150)
            try:
                mode = history.db.execute("PRAGMA journal_mode").fetchone()[0]
                timeout = history.db.execute("PRAGMA busy_timeout").fetchone()[0]
                self.assertEqual(mode.lower(), "wal")
                self.assertEqual(timeout, 5000)
                history.record(parse_uplink("chirpstack", fixture("chirpstack")))
                # Read-only plot loader succeeds while live WAL writer is still open.
                series, names = _load_plot_series(db_path)
                self.assertEqual(len(series[("chirpstack", "0102030405060708")]), 1)
                self.assertEqual(names[("chirpstack", "0102030405060708")], "pilot-01")
            finally:
                history.close()

            # Legacy DB without name column or readings_unique index is read without mutating schema.
            old_path = Path(directory) / "legacy.db"
            with closing(sqlite3.connect(old_path)) as old, old:
                old.executescript("""
                    CREATE TABLE readings (
                        source TEXT NOT NULL, device TEXT NOT NULL, received_at TEXT NOT NULL,
                        fill REAL, battery REAL NOT NULL, rssi INTEGER, decoded TEXT NOT NULL);
                    INSERT INTO readings VALUES ('chirpstack', 'old-eui', '2026-11-27T10:00:00+00:00',
                        25, 3.7, -80, '{}');
                    INSERT INTO readings VALUES ('chirpstack', 'old-eui', '2026-11-27T10:00:00+00:00',
                        25, 3.7, -80, '{}');
                """)
            series, names = _load_plot_series(old_path)
            self.assertEqual(len(series[("chirpstack", "old-eui")]), 1)
            self.assertEqual(names, {})
            with closing(sqlite3.connect(old_path)) as check:
                cols = {row[1] for row in check.execute("PRAGMA table_info(readings)")}
            self.assertNotIn("name", cols)

    def test_restart_missing_factor_zero_and_lowered_factor(self):
        start = parse_uplink("chirpstack", fixture("chirpstack")).timestamp
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "factor.db"
            history = History(db_path, 80, 150, missing_factor=2.5)
            try:
                for index in range(4):
                    event = fixture("chirpstack")
                    event["time"] = (start + timedelta(minutes=240 * index)).isoformat()
                    history.record(parse_uplink("chirpstack", event))
            finally:
                history.close()

            last = start + timedelta(minutes=240 * 3)

            # Restarting with lowered factor (1.5 -> 360 min) ignores stale 600 min cache.
            lowered_db = Path(directory) / "lowered.db"
            lowered_db.write_bytes(db_path.read_bytes())
            history = History(lowered_db, 80, 150, missing_factor=1.5)
            try:
                self.assertEqual(history.check_missing(last + timedelta(minutes=359)), [])
                self.assertEqual(len(history.check_missing(last + timedelta(minutes=360))), 1)
            finally:
                history.close()

            # Restarting with --missing-factor 0 immediately uses the 150 min floor.
            history = History(db_path, 80, 150, missing_factor=0)
            try:
                self.assertEqual(history.check_missing(last + timedelta(minutes=149)), [])
                self.assertEqual(len(history.check_missing(last + timedelta(minutes=150))), 1)
            finally:
                history.close()

    def test_migrated_db_with_null_missing_after_computes_from_readings(self):
        start = parse_uplink("chirpstack", fixture("chirpstack")).timestamp
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "migrated.db"
            with closing(sqlite3.connect(db_path)) as old, old:
                old.executescript("""
                    CREATE TABLE readings (
                        source TEXT NOT NULL, device TEXT NOT NULL, received_at TEXT NOT NULL,
                        fill REAL, battery REAL NOT NULL, rssi INTEGER, decoded TEXT NOT NULL);
                    CREATE TABLE device_state (
                        source TEXT NOT NULL, device TEXT NOT NULL, last_seen TEXT NOT NULL,
                        full INTEGER NOT NULL, low_battery INTEGER NOT NULL, missing INTEGER NOT NULL,
                        PRIMARY KEY (source, device));
                """)
                for index in range(4):
                    ts = (start + timedelta(minutes=240 * index)).isoformat(timespec="microseconds")
                    old.execute(
                        "INSERT INTO readings VALUES ('chirpstack', 'dev-1', ?, 40, 3.7, -80, '{}')",
                        (ts,),
                    )
                last = start + timedelta(minutes=240 * 3)
                old.execute(
                    "INSERT INTO device_state VALUES ('chirpstack', 'dev-1', ?, 0, 0, 0)",
                    (last.isoformat(timespec="microseconds"),),
                )

            history = History(db_path, 80, 150, missing_factor=2.5)
            try:
                cached = history.db.execute(
                    "SELECT missing_after_s FROM device_state WHERE device='dev-1'"
                ).fetchone()[0]
                self.assertIsNone(cached)
                self.assertEqual(history.check_missing(last + timedelta(minutes=250)), [])
                self.assertEqual(history.check_missing(last + timedelta(minutes=599)), [])
                self.assertEqual(len(history.check_missing(last + timedelta(minutes=600))), 1)
            finally:
                history.close()

    def test_out_of_order_reading_preserves_newer_device_name(self):
        start = parse_uplink("chirpstack", fixture("chirpstack")).timestamp
        history = History(":memory:", 80, 150)
        try:
            newer = fixture("chirpstack")
            newer["deviceInfo"]["deviceName"] = "bin-new"
            newer["time"] = (start + timedelta(hours=2)).isoformat()
            history.record(parse_uplink("chirpstack", newer))

            older = fixture("chirpstack")
            older["deviceInfo"]["deviceName"] = "bin-old"
            older["time"] = (start + timedelta(hours=1)).isoformat()
            self.assertEqual(history.record(parse_uplink("chirpstack", older)), [])

            saved_name = history.db.execute(
                "SELECT name FROM device_state WHERE source='chirpstack' AND device='0102030405060708'"
            ).fetchone()[0]
            self.assertEqual(saved_name, "bin-new")
            alerts = history.check_missing(start + timedelta(hours=5))
            self.assertEqual(len(alerts), 1)
            self.assertIn("bin-new", alerts[0])
            self.assertNotIn("bin-old", alerts[0])
        finally:
            history.close()
