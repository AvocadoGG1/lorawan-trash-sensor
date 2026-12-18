# Kit prototype: a fill sensor from the professor's kit

The custom board (Rev A) has not been made yet. This sketch lets the pilot start now with the kit our professor supplied: a Heltec CubeCell AB02S, an HC-SR04 ultrasonic sensor and a 2000 mAh battery. It looks down at a bin from a sheltered spot and reports over The Things Network through our own gateway on a nearby roof.

It sends the same 8-byte uplink and accepts the same downlinks as the Rev A firmware. The decoder, `server/ttn_listener.py` and `server/downlink.py` work with it unchanged. The lid check is the same code: `measurement.h` here is an identical copy of the Rev A file, and CI fails if they drift apart.

The overview sheet is [docs/kit/kit-prototype.png](../../docs/kit/kit-prototype.png).

**Status:** it compiles for the AB02S, AB01 and AB02, and the shared logic passes host tests. It has not run on a board yet.

## The kit

| Part | Use |
|---|---|
| HTCC-AB02S (CubeCell GPS) | **The node.** Its screen shows live readings during setup. The GPS is kept switched off, because bins don't move and it would drain the battery. |
| HC-SR04, RCWL-9610A version (Echo/Tx/SDA and Trig/Rx/SCL printed on the back, 2023) | **The distance sensor.** This version runs on 3.3 V, so it needs no boost board and no resistors. |
| 2000 mAh LiPo | The node's only power. Charge it over the board's USB port first. |
| Antennas (stub on an SMA bulkhead, and a flexible one on a u.FL lead) | The node's LoRa antenna. Never transmit without an antenna attached. |
| HTCC-AB01 (boxed) | A spare or second node. It has no screen (`CubeCell-Board` build). Setup mode still works over USB serial. |
| WiFi LoRa 32 V3 (HTIT-WB32LAF) | **A range tester, not a gateway.** A US915 gateway listens on 8 channels at once, and this board has one radio. It will show signal strength from the roof spot. Its firmware is not written yet. |

Still needed: the gateway on the roof, registered on The Things Network.

## Wiring

| HC-SR04 | AB02S |
|---|---|
| VCC | **Vext** (3.3 V, switched off by the firmware between readings) |
| GND | GND |
| Trig | GPIO2 |
| Echo | GPIO1 |

Leave the M1 and M2 pads on the back of the sensor empty. Empty pads select Trig/Echo mode, which the firmware uses.

If the sensor never gives a reading, it may be an original 5 V-only HC-SR04. Running one on 3.3 V does it no harm, but it won't measure. It then needs a 5 V boost board on VCC and a 1 kΩ / 2 kΩ divider on Echo.

## In the printed case

The kit fits the same v3 case as Rev A (`enclosure/v3`). The box, lid and pole mount print unchanged:

- **AB02S:** lies screen-up on a foam pad in front of the Rev A standoffs, standing clear of them.
- **2000 mAh LiPo:** goes where the Rev A battery pack goes.
- **Antenna:** the stub antenna's SMA bulkhead passes through the SMA hole in the floor, and its u.FL lead plugs into the AB02S.
- **HC-SR04:** sits outside, face down, in **`enclosure/v3/hcsr04_holder.scad`** (STL alongside). That's the only new part: its stem slides into the 22 mm probe clamp. A 4-core cable runs from the sensor's pins through the PG7 gland. Measure your HC-SR04 and set the four sensor values at the top of the file before printing.

The renders are on [the kit sheet](../../docs/kit/kit-prototype.png).

## Before flashing

1. **Charge the battery** over the board's USB port.
2. **Set up the gateway** on The Things Network with the US915 plan **FSB 2** (channels 8–15 + 65). The firmware uses the same channels.
3. **Create an end device** in the TTN console: LoRaWAN 1.0.2, OTAA, frequency plan "United States 902-928 MHz, FSB 2". Copy the DevEUI, JoinEUI/AppEUI and AppKey (MSB) into the three arrays near the top of the sketch.

## Build and upload

```bash
arduino-cli compile -b "CubeCell:CubeCell:CubeCell-GPS:LORAWAN_REGION=9,LORAWAN_AT_SUPPORT=1,LORAWAN_UPLINKMODE=1,LORAWAN_RGB=0" --build-path build/heltec firmware/TrashSensorHeltec
arduino-cli upload  -b "CubeCell:CubeCell:CubeCell-GPS:LORAWAN_REGION=9,LORAWAN_AT_SUPPORT=1,LORAWAN_UPLINKMODE=1,LORAWAN_RGB=0" --build-path build/heltec -p COM7 firmware/TrashSensorHeltec
```

- `LORAWAN_REGION=9` is US915.
- `LORAWAN_AT_SUPPORT=1` turns the AT commands **off**, so the serial port takes the setup commands below.
- `LORAWAN_UPLINKMODE=1` selects unconfirmed uplinks. The core defaults to confirmed, which asks for an ACK on every reading; the sketch sets `isTxConfirmed = false` anyway.
- `LORAWAN_RGB=0` turns the RGB LED off. The core defaults to on, which flashes on every transmission and drains the battery, so the sketch refuses to build with it on.
- Replace `COM7` with the board's port (`arduino-cli board list`).
- For the AB01 use `CubeCell-Board`; for a plain AB02 use `CubeCell-BoardPlus`.

In the Arduino IDE, pick "CubeCell-GPS (HTCC-AB02S)", set LORAWAN_REGION to REGION_US915, LORAWAN_AT_SUPPORT to OFF, LORAWAN_UPLINKMODE to UNCONFIRMED and LORAWAN_RGB to DEACTIVE.

## Setup mode: setting it up at the bin

For 5 minutes after power-on or reset, the sensor stays on and measures about once a second. Each reading shows on the screen and on serial (115200 baud). Then the board joins TTN and reports every 15 minutes.

- **Lid distance:** with the bin lid closed, wait for a steady reading and press **USER**. The screen shows "lid saved".
- **From a laptop**, type these on the serial monitor:

| Command | Effect |
|---|---|
| `lid here` / `lid 1100` / `lid off` | Save the current reading, a number in mm, or turn the lid check off |
| `empty here` / `empty 2400` | Distance to the bottom of the empty bin, lid open |
| `full 800` | Distance at which the bin counts as 100 % full |
| `interval 15` | Minutes between reports |
| `show` | Print the saved settings |
| `go` | Leave setup mode now |

Settings are saved to flash and survive resets and battery changes. They can also be changed later by downlink on ports 3–6, exactly as for Rev A. Use `python server/downlink.py` to build the payloads.

The same 40 mm rule applies as on Rev A: a reading near the lid distance is sent as "lid closed" with fill unknown. A bin heaped to lid height is still misread as closed.

## Limits of this prototype

- **Range.** The firmware ignores anything past 4.5 m, and the sensor reaches less far on 3.3 V than on 5 V. Check the empty-bin reading in setup mode, and aim the sensor straight down at one bin.
- **Weather.** The HC-SR04 is not waterproof. Keep it under shelter with the transducers facing down.
- **Temperature.** There is no temperature sensor, so 20 °C is assumed. Distances read about 3 % short at 40 °C. The uplink always reports 20.0 °C with the "temperature valid" flag clear.
- **USB or solar power flag** (bit 5) is never set on this board.
- **No network means no readings.** Until it joins, the board keeps retrying the join and does not measure. Without the gateway, use setup mode to check the readings.
- **Battery life is not measured.** Measure the current at the battery before promising a figure. Vext powers the screen and the sensor and is switched off between readings. The GPS stays off.

## Files

| File | What it is |
|---|---|
| `TrashSensorHeltec.ino` | The sketch |
| `hcsr04.h` | Echo-to-mm conversion and median filter, tested by `tests/hcsr04_test.cpp` |
| `measurement.h` | Identical copy of `firmware/TrashSensorRAK3172/measurement.h` (lid check, fill %) |
| `lorawan_link.h` | Identical copy of `firmware/TrashSensorRAK3172/lorawan_link.h` (join retry back-off, lost-session check) |
