# Uplink and downlinks

[Back to the README](../README.md)

The tables distinguish Rev A (RAK3172), the kit prototype (`TrashSensorHeltec`), and the original CubeCell prototype (`TrashSensor`).

## Uplink payload (port 2, 8 bytes)

| Bytes | Field | Notes |
|---|---|---|
| 0–1 | Distance in mm (u16) | 0 means no echo. |
| 2 | Fill % (u8) | 255 means unknown. |
| 3–4 | Battery in mV (u16) | |
| 5 | Flags | See the table below. |
| 6–7 | Temperature (s16, units of 0.1 °C) | |

| Bit | Flag | Firmware |
|---|---|---|
| 0 | Low battery | All three |
| 1 | Lid open | Original CubeCell prototype with tilt switch only |
| 2 | No echo | All three |
| 3 | Temperature valid | Rev A and original CubeCell prototype. The kit sends 20.0 °C with this bit clear. |
| 4 | Lid closed (fill is 255) | Rev A and kit prototype |
| 5 | USB or solar power present | Rev A only. The kit and original CubeCell prototype leave this bit clear. |

`firmware/ttn_decoder.js` decodes it. It works in TTN, and in the Helium console as a "Custom Script" decoder.

## Smart behavior

This table describes the original CubeCell prototype. Rev A keeps the first two rows.

| Feature | Parts needed | How it works |
|---|---|---|
| Low-battery alert | None | Below 3.5 V, each message carries the low-battery flag, the listener prints an alert, and the sensor slows to one report an hour to stretch the battery. |
| Faster reports when nearly full | None | At 80% full or more, it reports every 5 minutes instead of every 15. |
| Skip readings while the lid is open | SW-520D tilt switch between **GPIO3** and **GND**, set `USE_TILT_SWITCH 1` | Mount the switch so it's closed when the lid is shut. If the lid is open, the sensor retries every 60 s. After 5 tries it sends with the lid-open flag. |
| Temperature correction | AHT20 on **SDA/SCL**, powered from **Vext**, set `USE_AHT20 1` | Corrects the speed of sound for air temperature. Without it, 20 °C is assumed, which is about 3% off at 40 °C. |

## Downlinks

| Port | Payload | Effect |
|---|---|---|
| 3 | `00 0F` | All three: set the uplink interval in minutes (this example sets 15). |
| 4 | `03 84` | All three: set the empty-can depth in mm (this example sets 900 mm). |
| 5 | `04 4C` | Rev A and kit prototype: set the distance to the closed lid in mm (this example sets 1100 mm). `00 00` turns the lid check off. |
| 6 | `03 20` | Rev A and kit prototype: set the distance at which the bin counts as full, in mm (this example sets 800 mm). |

To build these payloads in hex and base64, use `python server/downlink.py` ([examples](rev-a-board.md#setting-it-up-on-site)). It reproduces every row of this table.

Rev A and the kit prototype save these settings to flash. The original CubeCell prototype accepts ports 3 and 4 but forgets those settings at reset.
