"""Print live MQTT or HTTP uplinks, or replay saved JSON uplinks from disk."""

import argparse
import http.client
import json
import math
import os
import queue
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

if __package__:
    from .history import History, plot_history
else:
    from history import History, plot_history


@dataclass(frozen=True)
class Reading:
    source: str
    device: str
    name: str
    timestamp: datetime
    data: dict
    rssi: int | None
    fcnt: int | None = None


@dataclass(frozen=True)
class SettingsReport:
    source: str
    device: str
    name: str
    timestamp: datetime
    data: dict
    rssi: int | None
    fcnt: int | None = None


SETTINGS_INT_FIELDS = (
    "interval_min", "interval_in_use_min", "empty_mm", "full_mm", "lid_mm", "last_downlink_port",
)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _reject_json_constant(constant):
    raise ValueError(f"non-standard JSON constant: {constant}")


def _loads_json(raw):
    return json.loads(raw, parse_constant=_reject_json_constant)


def parse_uplink(source, event):
    if source == "ttn":
        ids = event["end_device_ids"]
        up = event["uplink_message"]
        name = ids.get("device_id")
        device = ids.get("dev_eui") or ids["device_id"]
        timestamp, data = event["received_at"], up.get("decoded_payload")
        receivers = up.get("rx_metadata")
        port = up.get("f_port", 2)
        fcnt = up.get("f_cnt")
    elif source == "chirpstack":
        ids = event["deviceInfo"]
        name = ids.get("deviceName")
        device = ids.get("devEui") or ids["deviceName"]
        timestamp, data = event["time"], event.get("object")
        receivers = event.get("rxInfo")
        port = event.get("fPort")
        fcnt = event.get("fCnt")
    elif source == "helium":
        if event.get("type", "uplink") != "uplink":
            return None
        device = event["dev_eui"]
        name = event.get("name")
        reported_at = event["reported_at"]
        if not _is_number(reported_at):
            raise ValueError("invalid reported_at")
        timestamp = datetime.fromtimestamp(reported_at / 1000, timezone.utc)
        decoded = event.get("decoded") or {}
        data = decoded.get("payload") if decoded.get("status") == "success" else None
        if isinstance(data, str):
            data = _loads_json(data)
        receivers = event.get("hotspots")
        port = event.get("port")
        fcnt = event.get("fcnt")
    else:
        raise ValueError(f"unknown network: {source}")

    if isinstance(port, bool) or port not in (2, 7) or data is None:
        return None
    if not isinstance(timestamp, datetime):
        timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("uplink timestamp needs a timezone")
    if not isinstance(data, dict) or not device:
        raise ValueError("missing decoded fields or device")
    if fcnt is not None and not _is_int(fcnt):
        raise ValueError("invalid frame counter")
    rssi = [receiver["rssi"] for receiver in receivers or [] if _is_int(receiver.get("rssi"))]
    utc_time = timestamp.astimezone(timezone.utc)
    if port == 7:
        for field in SETTINGS_INT_FIELDS:
            if not _is_int(data.get(field)):
                raise ValueError(f"invalid or missing {field}")
        if not isinstance(data.get("last_downlink_result"), str) or not data["last_downlink_result"]:
            raise ValueError("invalid or missing last_downlink_result")
        code = data.get("last_downlink_result_code")
        if code is not None and not _is_int(code):
            raise ValueError("invalid last_downlink_result_code")
        return SettingsReport(source, device.lower(), name or device, utc_time,
                              data, max(rssi, default=None), fcnt)
    if not _is_number(data["battery_v"]):
        raise ValueError("invalid battery voltage")
    for field in ("distance_mm", "fill_percent", "temperature_c"):
        if data.get(field) is not None and not _is_number(data[field]):
            raise ValueError(f"invalid {field}")
    if "distance_mm" not in data or "fill_percent" not in data:
        raise ValueError("missing distance or fill")
    return Reading(source, device.lower(), name or device, utc_time,
                   data, max(rssi, default=None), fcnt)


def print_settings_report(report):
    data = report.data
    lid = "off" if data["lid_mm"] == 0 else f"{data['lid_mm']}mm"
    interval = f"{data['interval_min']}min"
    if data["interval_in_use_min"] != data["interval_min"]:
        interval += f" (in use {data['interval_in_use_min']}min)"
    last_port = data["last_downlink_port"]
    last_result = data["last_downlink_result"]
    if last_result == "none" and last_port == 0:
        downlink = "none"
    else:
        port_label = "15+" if last_port >= 15 else str(last_port)
        downlink = f"port {port_label} {last_result}"
    print(
        f"{report.timestamp.isoformat(timespec='seconds')}  {report.name:<20} "
        f"settings: interval={interval}  empty={data['empty_mm']}mm  "
        f"full={data['full_mm']}mm  lid={lid}  last_downlink={downlink}  rssi={report.rssi}"
    )


def print_reading(reading, lid_result=None):
    data = reading.data
    fill = data["fill_percent"]
    dist = data["distance_mm"]
    temp = data.get("temperature_c")
    print(
        f"{reading.timestamp.isoformat(timespec='seconds')}  {reading.name:<20} "
        f"fill={'-' if fill is None else f'{fill}%'}  "
        f"dist={'-' if dist is None else f'{dist}mm'}  "
        f"batt={data['battery_v']:.2f}V  "
        f"temp={'-' if temp is None else f'{temp:.1f}C'}  rssi={reading.rssi}"
    )
    for flag, message in (
        ("lid_open", "lid was open, no reading this time"),
        ("lid_closed", "bin lid is closed, fill level not measured"),
        ("external_power", "USB or solar power present"),
        ("no_echo", "no echo"),
    ):
        if data.get(flag):
            print(f"  {reading.name}: {message}")
    if lid_result is not None:
        reasons = "; ".join(lid_result.reasons)
        print(f"  {reading.name}: lid classifier: {lid_result.label} ({lid_result.score:+d}): {reasons}")


def post_alert(url, alert, timeout=10, attempts=3, backoff=0.5):
    """POST one alert as JSON to a generic webhook. Off unless ALERT_WEBHOOK_URL is set."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("ALERT_WEBHOOK_URL must start with http:// or https://")
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    payload = json.dumps({"text": alert}).encode()
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(url, data=payload,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout):
                return
        except urllib.error.HTTPError as error:
            retryable = error.code >= 500 or error.code == 429
            if not retryable or attempt == attempts:
                raise
            print(f"Alert webhook attempt {attempt}/{attempts} failed (HTTP {error.code}); retrying",
                  file=sys.stderr)
            error.close()
        except (http.client.InvalidURL, OverflowError):
            # The original message can quote a password or token from the URL.
            raise ValueError("ALERT_WEBHOOK_URL is not a valid URL; check the host, port and path") from None
        except (OSError, http.client.HTTPException) as error:
            if attempt == attempts:
                raise
            print(f"Alert webhook attempt {attempt}/{attempts} failed ({error}); retrying",
                  file=sys.stderr)
        if backoff > 0:
            time.sleep(backoff * attempt)


def mqtt_settings(source, env):
    app_id = env.get("TTN_APP_ID")
    ttn = source == "ttn"
    region = env.get("TTN_REGION", "nam1")
    host = env.get("MQTT_HOST", f"{region}.cloud.thethings.network" if ttn else "")
    topic = env.get("MQTT_TOPIC", f"v3/{app_id}/devices/+/up" if ttn and app_id else "")
    if not host or not topic:
        raise ValueError("set MQTT_HOST and MQTT_TOPIC, or TTN_APP_ID for TTN defaults")
    tls_flag = env.get("MQTT_TLS", "1")
    if tls_flag not in ("0", "1"):
        raise ValueError("MQTT_TLS must be 0 or 1")
    tls = tls_flag == "1"
    port = int(env.get("MQTT_PORT", 8883 if tls else 1883))
    if not 1 <= port <= 65535:
        raise ValueError("MQTT_PORT must be 1–65535")
    user = env.get("MQTT_USER", app_id if ttn else None)
    password = env.get("MQTT_PASSWORD", env.get("TTN_API_KEY") if ttn else None)
    if password and not user:
        raise ValueError("set MQTT_USER when using MQTT_PASSWORD")
    return host, port, topic, tls, user, password


MAX_HTTP_BODY = 64 * 1024


def make_http_server(host, port, process, timeout=10):
    """HTTP receiver for LNS webhooks (e.g. Helium HTTP integration): POST one JSON uplink."""
    handler_timeout = timeout

    class Receiver(BaseHTTPRequestHandler):
        timeout = handler_timeout

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 < length <= MAX_HTTP_BODY:
                    raise ValueError("body must be 1 byte to 64 KiB")
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError(f"truncated body: expected {length} bytes, got {len(body)}")
                process(_loads_json(body))
            except TimeoutError:
                print("Skipping uplink: client timed out", file=sys.stderr)
                self.close_connection = True
                return
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
                print(f"Skipping uplink: {error}", file=sys.stderr)
                self._safe_send_error(400, str(error))
                return
            except sqlite3.Error as error:
                print(f"Storage error handling uplink: {error}", file=sys.stderr)
                self._safe_send_error(503, "storage error")
                return
            except OSError as error:
                print(f"Server error handling uplink: {error}", file=sys.stderr)
                self._safe_send_error(500, "internal error")
                return
            self.send_response(204)
            self.end_headers()

        def _safe_send_error(self, code, message):
            try:
                self.send_error(code, message)
            except OSError:
                self.close_connection = True

        def log_message(self, *args):
            pass

    return HTTPServer((host, port), Receiver)


def serve_http(server, tick):
    """Handle one request at a time so uplinks and alert checks never run concurrently."""
    host, port = server.server_address[:2]
    print(f"listening on http://{host}:{port}/", file=sys.stderr, flush=True)
    server.timeout = 1
    try:
        while True:
            server.handle_request()
            try:
                tick(datetime.now(timezone.utc))
            except sqlite3.Error as error:
                print(f"Skipping missed-report check: {error}", file=sys.stderr)
    finally:
        server.server_close()


def listen(source, process, tick):
    import paho.mqtt.client as mqtt

    host, port, topic, tls, user, password = mqtt_settings(source, os.environ)
    messages = queue.Queue()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if user:
        client.username_pw_set(user, password)
    if tls:
        client.tls_set()

    def on_connect(client, userdata, flags, reason_code, properties):
        print(f"connected to {host}: {reason_code}", file=sys.stderr)
        if not reason_code.is_failure:
            client.subscribe(topic)

    client.on_connect = on_connect
    client.on_message = lambda client, userdata, msg: messages.put(msg.payload)
    client.connect_async(host, port)
    client.loop_start()
    try:
        while True:
            try:
                process(_loads_json(messages.get(timeout=1)))
            except queue.Empty:
                pass
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError, sqlite3.Error) as error:
                print(f"Skipping uplink: {error}", file=sys.stderr)
            try:
                tick(datetime.now(timezone.utc))
            except sqlite3.Error as error:
                print(f"Skipping missed-report check: {error}", file=sys.stderr)
    finally:
        client.disconnect()
        client.loop_stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("ttn", "chirpstack", "helium"),
                        default=os.environ.get("UPLINK_SOURCE", "ttn"))
    parser.add_argument("--replay", type=Path, nargs="+", help="JSON event files in receive order")
    parser.add_argument("--as-of", help="evaluate missed reports after replay at this ISO 8601 time")
    parser.add_argument("--db", type=Path, help="SQLite history path")
    parser.add_argument("--plot", type=Path, help="write a history chart and exit (requires --db)")
    parser.add_argument("--full-threshold", type=int, default=80)
    parser.add_argument("--missing-minutes", type=int, default=150,
                        help="minimum quiet time before a MISSING REPORTS alert")
    parser.add_argument("--missing-factor", type=float, default=2.5,
                        help="alert after this many median reporting intervals if longer; 0 disables")
    parser.add_argument("--http-port", type=int,
                        help="receive uplinks as HTTP POSTs on this port instead of MQTT")
    parser.add_argument("--http-host", default="127.0.0.1",
                        help="address for --http-port (default 127.0.0.1, local only)")
    parser.add_argument("--classify-lid", action="store_true",
                        help="classify lid-closed uplinks against history and alert on full_to_lid")
    args = parser.parse_args(argv)
    if not 1 <= args.full_threshold <= 100 or args.missing_minutes < 1 or args.missing_factor < 0:
        parser.error("threshold must be 1–100, missing minutes positive and missing factor not negative")
    if (args.plot and not args.db) or (args.as_of and not args.replay):
        parser.error("--plot requires --db and --as-of requires --replay")
    if args.http_port is not None and (args.replay or not 0 <= args.http_port <= 65535):
        parser.error("--http-port must be 0–65535 and cannot be combined with --replay")
    history = None
    webhook = os.environ.get("ALERT_WEBHOOK_URL")

    def emit(alerts):
        for alert in alerts:
            print(f"  !! {alert}")
            if webhook:
                try:
                    post_alert(webhook, alert)
                except (ValueError, OSError, http.client.HTTPException) as error:
                    print(f"Alert webhook failed: {error}", file=sys.stderr)

    def tick(now):
        emit(history.check_missing(now))

    def process(event):
        uplink = parse_uplink(args.source, event)
        if isinstance(uplink, Reading):
            lid_result = None
            if args.classify_lid and uplink.data.get("lid_closed"):
                lid_result = history.classify_lid(uplink)
            print_reading(uplink, lid_result=lid_result)
            emit(history.record(uplink, lid_result=lid_result))
        elif isinstance(uplink, SettingsReport):
            print_settings_report(uplink)

    try:
        if args.plot and not args.replay:
            if not args.db.is_file():
                parser.error("history database does not exist")
            plot_history(args.db, args.plot)
            return
        # Without --db, alert state lives in memory and is lost on exit.
        history = History(args.db or ":memory:", args.full_threshold, args.missing_minutes,
                          args.missing_factor, classify_lid=args.classify_lid)
        if args.replay:
            for path in args.replay:
                process(_loads_json(path.read_text(encoding="utf-8")))
            if args.as_of:
                now = datetime.fromisoformat(args.as_of.replace("Z", "+00:00"))
                if now.tzinfo is None:
                    raise ValueError("--as-of needs a timezone")
                tick(now)
            if args.plot:
                plot_history(args.db, args.plot)
        elif args.http_port is not None:
            serve_http(make_http_server(args.http_host, args.http_port, process), tick)
        else:
            listen(args.source, process, tick)
    except KeyboardInterrupt:
        pass
    except (ValueError, TypeError, KeyError, AttributeError, ImportError, OSError, sqlite3.Error) as error:
        parser.error(str(error))
    finally:
        if history:
            history.close()


if __name__ == "__main__":
    main()
