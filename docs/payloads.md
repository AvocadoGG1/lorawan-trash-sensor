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

`firmware/ttn_decoder.js` decodes both port 2 readings and port 7 settings reports. It works in TTN, and in the Helium console as a "Custom Script" decoder.

## Settings report (port 7, 11 bytes)

Rev A and the kit prototype send an 11-byte settings report on port 7 once after joining and 30 seconds after each downlink, so you can see whether a downlink was accepted or why it was refused, along with the active settings. Reports are rate-limited to a burst of 4, refilling 1 every 6 hours (at most 8 a day) so they fit inside the daily airtime budget even at US915 DR0 (11 bytes max).

| Bytes | Field | Notes |
|---|---|---|
| 0 | Last downlink status | High nibble: result code (table below). Low nibble: port (`0` = none since boot, `15` = port 15 or higher). |
| 1–2 | Configured interval in min (u16) | Saved port 3 setting. |
| 3–4 | Interval in use in min (u16) | Active interval after low-battery, nearly-full, and airtime-floor rules. |
| 5–6 | Empty depth in mm (u16) | |
| 7–8 | Full depth in mm (u16) | |
| 9–10 | Closed-lid distance in mm (u16) | `0` means the lid check is off. |

| Result code | Decoded name | Meaning |
|---|---|---|
| 0 | `none` | No downlink received since boot |
| 1 | `accepted` | Accepted and saved to flash |
| 2 | `out_of_range` | Refused: value outside the allowed range |
| 3 | `conflict` | Refused: `full >= empty` or `lid >= empty` |
| 4 | `bad_length` | Refused: wrong payload length |
| 5 | `unknown_port` | Refused: no setting on that port |

## Smart behavior

This table describes the original CubeCell prototype. Rev A and the kit prototype keep the first two rows and add the airtime budget below.

| Feature | Parts needed | How it works |
|---|---|---|
| Low-battery alert | None | Below 3.5 V, each message carries the low-battery flag, the listener prints an alert, and the sensor slows to at least an hour between reports (never shortening a longer configured interval). |
| Faster reports when nearly full | None | At 80% full or more, it reports every 5 minutes instead of a longer normal interval (clamped by the airtime floor below on Rev A and the kit prototype). |
| Skip readings while the lid is open | SW-520D tilt switch between **GPIO3** and **GND**, set `USE_TILT_SWITCH 1` | Mount the switch so it's closed when the lid is shut. If the lid is open, the sensor retries every 60 s. After 5 tries it sends with the lid-open flag. |
| Temperature correction | AHT20 on **SDA/SCL**, powered from **Vext**, set `USE_AHT20 1` | Corrects the speed of sound for air temperature. Without it, 20 °C is assumed, which is about 3% off at 40 °C. |

### Airtime budget (Rev A and kit prototype)

Rev A and the kit prototype keep total daily uplink airtime within The Things Network's 30 s/day fair-use budget, reserving room for up to 8 port 7 settings reports a day at DR0. Both normal readings and the 5-minute nearly-full rate are clamped up to the data-rate floor below:

| US915 data rate | Spreading factor / bandwidth | Minimum reading interval |
|---|---|---|
| DR0 | SF10 / 125 kHz | 20 min |
| DR1 | SF9 / 125 kHz | 10 min |
| DR2 | SF8 / 125 kHz | 6 min |
| DR3 | SF7 / 125 kHz | 5 min (port 3 minimum; raw airtime floor is 4 min) |
| DR4 | SF8 / 500 kHz | 5 min (port 3 minimum) |

## Downlinks

The distance examples below describe one real bin mounted below the sensor: closed lid at 600 mm, full at 750 mm, and empty bottom at 1400 mm (`lid < empty` and `full < empty`).

| Port | Payload | Effect |
|---|---|---|
| 3 | `00 0F` | All three: set the uplink interval in minutes, 5–1440 on Rev A and kit, 1–1440 on original CubeCell (this example sets 15). |
| 4 | `05 78` | All three: set the empty-can depth in mm, 31–4500 on Rev A and kit (this example sets 1400 mm). |
| 4 | `05 78 02 EE` | Rev A and kit prototype: set empty and full depths together in mm, checked as a pair (this example sets 1400 mm empty and 750 mm full). |
| 5 | `02 58` | Rev A and kit prototype: set the distance to the closed lid in mm, must be shorter than empty (this example sets 600 mm). `00 00` turns the lid check off. |
| 6 | `02 EE` | Rev A and kit prototype: set the distance at which the bin counts as full in mm, must be shorter than empty (this example sets 750 mm). |

To build these payloads in hex and base64, use `python server/downlink.py` ([examples](rev-a-board.md#setting-it-up-on-site)). It reproduces every row of this table.

Rev A and the kit prototype save these settings to flash and send a [settings report](#settings-report-port-7-11-bytes) on port 7 after each downlink. The original CubeCell prototype accepts 2-byte downlinks on ports 3 and 4, forgets those settings at reset, and does not send port 7 reports.
