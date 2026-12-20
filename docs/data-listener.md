# Seeing the data

[Back to the README](../README.md)

The listener is `server/ttn_listener.py`.

Use Python 3.12 or later. Load [the uplink formatter](../firmware/ttn_decoder.js) in the LNS and run the listener by source. MQTT connections require Paho 2.

```bash
python -m pip install 'paho-mqtt>=2'
```

- **TTN** defaults to TLS on port 8883. Set `TTN_APP_ID`, `TTN_API_KEY` and optionally `TTN_REGION` (default `nam1`), then run `python server/ttn_listener.py`.
- **ChirpStack v4**, including a Helium-connected ChirpStack LNS, uses `python server/ttn_listener.py --source chirpstack`. Set `MQTT_HOST` and `MQTT_TOPIC` to `application/<application-id>/device/+/event/up` for your application and broker. [ChirpStack MQTT](https://www.chirpstack.io/docs/chirpstack/integrations/mqtt.html) · [Helium ChirpStack configuration](https://docs.helium.com/iot/run-an-lns/configure-chirpstack/)
- **Helium Router-format LNS** uses `python server/ttn_listener.py --source helium`. Configure the LNS MQTT integration to send decoded uplink JSON to your broker and set `MQTT_HOST` and `MQTT_TOPIC` to match. Confirm the chosen provider's schema during the site test. [Router event format](https://github.com/helium/router#data-payload-example-sent-to-integrations)

- **Helium HTTP integration** (or any LNS webhook that POSTs one uplink as JSON) uses `python server/ttn_listener.py --source helium --http-port 8080`. The receiver is off unless `--http-port` is given and binds to `127.0.0.1` by default; `--http-host 0.0.0.0` listens on every interface. It has no TLS or authentication, so expose it only through a reverse proxy or tunnel that adds both. Each POST body is parsed exactly like an MQTT message. The listener answers 204 when it accepts the body, including non-sensor events such as joins, 400 when the body is invalid or truncated, and 503/500 on a storage or server error without stopping the server loop. Client sockets time out after 10 s so a stalled connection cannot block later uplinks or missed-report checks. Bodies are capped at 64 KiB. `--source ttn` or `--source chirpstack` works the same way for their webhook integrations.

For any MQTT source, `MQTT_USER` and `MQTT_PASSWORD` set credentials, `MQTT_PORT` overrides the port, and `MQTT_TLS=0` disables TLS for a local plaintext test broker (port 1883 by default). Keep broker credentials in the environment. With multiple gateway reports, the displayed RSSI is the strongest.

Replay this example without a broker or an MQTT dependency.

```bash
python server/ttn_listener.py --source chirpstack --replay tests/fixtures/chirpstack.json
```

The listener prints alerts on threshold crossings, low battery and overdue reports in every mode. It also prints [port 7 settings reports](payloads.md#settings-report-port-7-11-bytes) from Rev A and the kit prototype — showing the active interval, depths, lid setting and last downlink result — without recording them as fill readings in SQLite history. Add `--db pilot.db` to store readings (in SQLite WAL mode) and keep alert state across restarts. Without `--db`, the same state lives in memory and is lost on exit. The full threshold defaults to 80% (`--full-threshold`). Alerts and the chart legend name each sensor by its LNS device name, with the DevEUI as a fallback. Older history files gain the new columns automatically when opened. Pass `--classify-lid` to run [the lid classifier](lid-vs-full.md) on every `lid_closed` uplink using stored history; it prints the classification note and raises a `FULL` alert when a reading classifies as `full_to_lid` (use with `--db` so learned lid signatures persist across restarts).

The missed-report check starts after each device's first uplink. A sensor counts as missing once it has been quiet for `--missing-minutes` (default 150), or for `--missing-factor` (default 2.5) times its median gap over the last 10 uplinks, whichever is longer. The learned interval applies once a sensor has at least 3 gaps on record, so a sensor that reports every 240 minutes is flagged after 600 quiet minutes. `--missing-factor 0` uses the fixed `--missing-minutes` for every sensor, and changing `--missing-factor` on restart takes effect immediately against existing history.

Each uplink is stored once. A message with the same source, device, receive time and frame counter is skipped and does not re-fire alerts, so saved messages can be replayed into an existing history file safely. Replay uses saved event timestamps, with an optional `--as-of` time for evaluating overdue sensors. Pilot scope is local terminal alerts, with external delivery awaiting the owner's channel choice.

To chart fill over time for every sensor in a history file:

```bash
python -m pip install matplotlib
python server/ttn_listener.py --db pilot.db --plot pilot.png
```

Each alert is printed once when it starts: FULL when fill reaches the threshold, LOW BATTERY when the sensor sets its low-battery flag, and MISSING REPORTS when a sensor goes quiet. The same alert comes back only after the condition has cleared, for example after the bin is emptied or the sensor reports again.

These saved uplinks from one sensor produce all three alerts, a three-row history and a chart:

```bash
python server/ttn_listener.py --source chirpstack --replay tests/fixtures/pilot/*.json \
    --db pilot.db --plot pilot.png --as-of 2026-11-27T15:30:00Z
```

To also send alerts somewhere, set `ALERT_WEBHOOK_URL` to an `http://` or `https://` address. Each alert is then POSTed as JSON, `{"text": "FULL on ..."}`, which many chat webhooks accept. It is off when the variable is unset; transient 5xx, 429 and connection errors are retried up to 3 times with short backoff before logging the failure without stopping the listener.
