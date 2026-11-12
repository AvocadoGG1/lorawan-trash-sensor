"""Print fill-level readings from The Things Network as they arrive.

    pip install paho-mqtt
    set TTN_APP_ID=my-app            (e.g. trash-sensors@ttn)
    set TTN_API_KEY=NNSXS....        (API key with "read application traffic")
    set TTN_REGION=nam1              (nam1 / eu1 / au1)
    python ttn_listener.py
"""
import json
import os

import paho.mqtt.client as mqtt

APP_ID = os.environ["TTN_APP_ID"]
API_KEY = os.environ["TTN_API_KEY"]
HOST = f"{os.environ.get('TTN_REGION', 'nam1')}.cloud.thethings.network"


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"connected to {HOST}: {reason_code}")
    client.subscribe(f"v3/{APP_ID}/devices/+/up")


def on_message(client, userdata, msg):
    up = json.loads(msg.payload)
    dev = up["end_device_ids"]["device_id"]
    data = up.get("uplink_message", {}).get("decoded_payload")
    if data is None:
        return
    rssi = up["uplink_message"]["rx_metadata"][0].get("rssi")
    temp = data.get("temperature_c")
    print(
        f"{up['received_at'][:19]}  {dev:<20} "
        f"fill={data['fill_percent']}%  dist={data['distance_mm']}mm  "
        f"batt={data['battery_v']:.2f}V  "
        f"temp={'-' if temp is None else f'{temp:.1f}C'}  rssi={rssi}"
    )
    if data.get("low_battery"):
        print(f"  !! LOW BATTERY on {dev} ({data['battery_v']:.2f} V) - charge or swap soon")
    if data.get("lid_open"):
        print(f"  !! {dev}: lid was open, no reading this time")
    if data.get("lid_closed"):
        print(f"  .. {dev}: bin lid is closed, fill level not measured")
    if data.get("external_power"):
        print(f"  .. {dev}: USB or solar power present")
    if data.get("no_echo"):
        print(f"  !! {dev}: no echo - sensor blocked, dirty or mis-aimed?")


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set(APP_ID, API_KEY)
client.tls_set()
client.on_connect = on_connect
client.on_message = on_message
client.connect(HOST, 8883)
client.loop_forever()
