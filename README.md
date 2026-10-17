# LoRaWAN trash-can fill sensor (a rebuild of the original)

This is a rebuild of the green 3D-printed sensor from the photos. It mounts under the lid of a trash can with velcro and measures the distance down to the rubbish with an ultrasonic sensor. It sends the fill level over LoRaWAN every 15 minutes and deep-sleeps between readings.

## What's in the original

| Part | Identified from photos | Notes |
|---|---|---|
| MCU + radio | **Heltec CubeCell HTCC-AB02 "Board Plus"** (ASR6502, SX1262 LoRa, built-in OLED) | Arduino-compatible. Has a LiPo connector and charger, micro-USB (CP2102), U.FL antenna port, and low-power sleep. Identified from the numbered header pins (GPIO1–14, RX2/TX2). |
| Distance sensor | **HC-SR04** ultrasonic | The transducers poke through the front face. Range is 2 cm to 4 m. |
| Boost converter | **MT3608** module | Steps 3.3–4.2 V up to the 5 V the HC-SR04 needs. |
| Battery | 1S LiPo pouch (~500–1000 mAh) | Plugs into the CubeCell battery JST (1.25 mm). |
| Antenna | SMA bulkhead + U.FL pigtail + stub antenna | 915 MHz (US) or 868 MHz (EU). The antenna must match your region. |
| Enclosure | 3D-printed box with a sliding back lid | "LoRa" is embossed on the antenna wall, and the micro-USB is exposed for charging. |
| Mount | Velcro square on the lid | Sticks to the underside of the trash-can lid. |

## What we found on the original (2026-10-17)

- **Firmware:** it was running Heltec's stock `LoRaSender` demo. It sent a raw LoRa `"Hello world number…"` packet about once a second, never read the ultrasonic sensor, and didn't use LoRaWAN. No keys or configuration needed saving. The serial capture is in [docs/original_firmware_serial.txt](docs/original_firmware_serial.txt).
- **Wiring:** Trig is GPIO2 and Echo is GPIO1, found with `firmware/PinFinder`.
- **Hardware works:** `firmware/DistanceTest` read steadily (±1 cm) at 18 cm, 50 cm and 88 cm, the last from a shelf about 1 m from a wall. That covers a typical bin depth. The HC-SR04 and MT3608 work.
- **Echo timeout:** this HC-SR04 clone holds Echo high for about 70 ms when it hears no echo. Treat any pulse that long as "no reading".
- **Battery:** it read about 3.3 V, which is low for a LiPo. Charge it fully before field testing.

## Test sketches

| Sketch | What it does |
|---|---|
| `firmware/PinFinder` | Pulses each header pin and reports which pin answers with an echo. |
| `firmware/DistanceTest` | Prints the distance and battery voltage twice a second over USB serial at 115200 baud. |

## BOM for a rebuild (~$30)

- Heltec CubeCell HTCC-AB02 "Board Plus" (an AB01 also works if you change the pins and the board setting)
- HC-SR04 ultrasonic module
- MT3608 boost module
- 3.7 V LiPo with a 1.25 mm JST plug (check the polarity against the CubeCell silkscreen)
- U.FL→SMA-female bulkhead pigtail and an SMA antenna for your band
- 1 kΩ + 2 kΩ resistors (Echo level shifter)
- Velcro, wire, and PETG filament

## Wiring

```
 LiPo ──JST──> CubeCell BAT connector   (CubeCell charges it from USB)

 CubeCell Vext (3.3 V, switched) ──> MT3608 VIN+
 CubeCell GND ─────────────────────> MT3608 VIN-
 MT3608 VOUT+ (set to 5.0 V!) ─────> HC-SR04 Vcc
 MT3608 VOUT- ─────────────────────> HC-SR04 Gnd

 CubeCell GPIO2 ───────────────────> HC-SR04 Trig
 HC-SR04 Echo ──[1 kΩ]──┬──────────> CubeCell GPIO1
                        [2 kΩ]
                         │
                        GND
```

- **Adjust the MT3608 to 5.0 V with a multimeter before connecting the HC-SR04.** New modules often ship set to 12 V or more.
- **Power the boost from Vext, not straight from the battery.** The firmware turns Vext off between readings, so the HC-SR04 and MT3608 draw nothing while the board sleeps. That is the difference between a battery lasting months and one lasting days.
- **Add the Echo divider.** The ASR6502 is a 3.3 V part, and the HC-SR04 drives Echo at 5 V.
- **Trig = GPIO2 and Echo = GPIO1 on the original.** This was confirmed with `firmware/PinFinder`. If you wire a new unit differently, change `PIN_TRIG` and `PIN_ECHO` in the sketch.
- **Or skip the boost entirely.** An **HC-SR04P** or **RCWL-1601** runs at 3.3 V, so you can wire it straight to Vext and leave out both the MT3608 and the divider.

## Firmware — `firmware/TrashSensor/`

1. Install the CubeCell core in the Arduino IDE. Add the board manager URL
   `https://github.com/HelTecAutomation/CubeCell-Arduino/releases/download/V1.5.0/package_CubeCell_index.json`,
   then install **CubeCell Development Framework**.
2. Choose **Tools → Board → CubeCell-Board Plus (HTCC-AB02)**, and set **LORAWAN_REGION** to your region (US915, EU868, etc.).
3. Create a device in The Things Network (or Helium/ChirpStack): LoRaWAN 1.0.2, OTAA. Copy the DevEUI, JoinEUI/AppEUI and AppKey (MSB) into the sketch.
4. Set `EMPTY_DEPTH_MM` to the distance from the sensor to the bottom of your empty can.
5. Upload. The serial monitor at 115200 prints each reading.

The same compile from the command line:

```bash
arduino-cli compile -b "CubeCell:CubeCell:CubeCell-BoardPlus:LORAWAN_REGION=9" firmware/TrashSensor
```

(`LORAWAN_REGION=9` is US915 and `6` is EU868.)

**Uplink payload (port 2, 8 bytes):**

| Bytes | Field | Notes |
|---|---|---|
| 0–1 | Distance in mm (u16) | 0 means no echo. |
| 2 | Fill % (u8) | 255 means unknown. |
| 3–4 | Battery in mV (u16) | |
| 5 | Flags | bit 0 = low battery, bit 1 = lid open, bit 2 = no echo, bit 3 = temperature valid. |
| 6–7 | Temperature (s16, units of 0.1 °C) | |

`firmware/ttn_decoder.js` decodes it. It works in TTN, and in the Helium console as a "Custom Script" decoder.

**Smart behavior:**

| Feature | Parts needed | How it works |
|---|---|---|
| Low-battery alert | None | Below 3.5 V, each message carries the low-battery flag, the listener prints an alert, and the sensor slows to one report an hour to stretch the battery. |
| Faster reports when nearly full | None | At 80% full or more, it reports every 5 minutes instead of every 15. |
| Skip readings while the lid is open | SW-520D tilt switch between **GPIO3** and **GND**, set `USE_TILT_SWITCH 1` | Mount the switch so it's closed when the lid is shut. If the lid is open, the sensor retries every 60 s. After 5 tries it sends with the lid-open flag. |
| Temperature correction | AHT20 on **SDA/SCL**, powered from **Vext**, set `USE_AHT20 1` | Corrects the speed of sound for air temperature. Without it, 20 °C is assumed, which is about 3% off at 40 °C. |

**Downlinks:**

| Port | Payload | Effect |
|---|---|---|
| 3 | `00 0F` | Set the uplink interval in minutes (this example sets 15). |
| 4 | `03 84` | Set the empty-can depth in mm (this example sets 900 mm). |

## Enclosure — `enclosure/`

- `enclosure/v1/`: the first quick recreation of the original green box. It has an open sliding lid and isn't sealed.
- **`enclosure/v2/`: the current design.** It's sealed and sized from caliper measurements of the AB02 and the LiPo.
  - **Box:** pockets for the CubeCell and battery, a pad for the AHT20 and tilt switch, a PG7 cable gland in the floor for the A02YYUW probe, an SMA bulkhead hole and a micro-USB opening.
  - **RecyKOOL bee:** engraved on the outside of the floor, which is the face people see when they lift the bin lid. The side walls read "RecyKOOL" and "FILL SENSOR".
  - **Lid:** screw-down with a gasket groove. The 4 screws sit in corner lobes outside the seal. 4 blind M3 bosses carry a mount that can be swapped once WM decides how sensors may be attached.
  - **Size:** about 88 × 74 × 23 mm for the box body (100 × 86 mm across the screw lobes), plus a 3 mm lid.
  - **Bee artwork:** `art/trace_bee.py` traces it from the standalone RecyKOOL bee image (both hands, no lettering) into `art/bee_lines.svg`.

**Printing:**
- 4+ perimeters, 30%+ infill, no supports.
- Print the box floor-down; the bee prints as a recess in the first layers.
- Print the lid groove-side down.

**PLA is fine for prototypes and the pilot, but it softens at about 55–60 °C.** A closed bin in a Valley summer can get that hot, so for summer deployment:
- print in **PETG or ASA** if possible (a spool is about $20; ask whether the library lets you bring your own filament)
- or use **"PLA+"/high-temperature PLA**, or at least print in a light color and keep the screws only snug

**Gasket:** press **2 mm rubber O-ring cord** or **2 mm foam weatherstrip tape** into the groove on the underside of the lid. No printed gasket is needed.

**USB port:** plug it with a store-bought **silicone micro-USB dust plug**, or set `usb_port = false` and charge by opening the lid.

**Hardware:**
- 4 × M3×16 self-tapping screws
- a PG7 cable gland
- an SMA bulkhead pigtail with an O-ring
- a 1 g desiccant packet
- optionally, conformal-coat spray for the CubeCell

## Seeing the data — `server/ttn_listener.py`

```bash
pip install paho-mqtt
```

Then set `TTN_APP_ID`, `TTN_API_KEY` and `TTN_REGION`, and run `python server/ttn_listener.py`.
