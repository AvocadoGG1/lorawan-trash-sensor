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

For any MQTT source, `MQTT_USER` and `MQTT_PASSWORD` set credentials, `MQTT_PORT` overrides the port, and `MQTT_TLS=0` disables TLS for a local plaintext test broker (port 1883 by default). Keep broker credentials in the environment. With multiple gateway reports, the displayed RSSI is the strongest.

Replay this example without a broker or an MQTT dependency.

```bash
python server/ttn_listener.py --source chirpstack --replay tests/fixtures/chirpstack.json
```

Add `--db pilot.db` to live or replay mode to store readings and print alerts on threshold crossings, low battery and overdue reports. Defaults are 80% and 150 minutes, configurable with `--full-threshold` and `--missing-minutes`. The missed-report check starts after each device's first uplink. Alert state persists in SQLite. Replay uses saved event timestamps, with an optional `--as-of` time for evaluating overdue sensors. Pilot scope is local terminal alerts, with external delivery awaiting the owner's channel choice.

```bash
python -m pip install matplotlib
python server/ttn_listener.py --db pilot.db --plot pilot.png
```
