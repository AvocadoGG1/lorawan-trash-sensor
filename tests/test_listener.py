import copy
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from server.history import History
from server.ttn_listener import mqtt_settings, parse_uplink, post_alert


FIXTURES = Path(__file__).parent / "fixtures"
LISTENER = FIXTURES.parents[1] / "server" / "ttn_listener.py"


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
                self.assertEqual(record(2, fill_percent=0, low_battery=False), [])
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
