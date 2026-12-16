# LoRaWAN trash-bin fill sensor

A battery-powered sensor that reports how full the shared trash containers at an apartment complex are. It hangs from a pole or wall above the bin area, looks down, and measures the distance to the trash with a waterproof ultrasonic probe. It sends the fill level over LoRaWAN every 15 minutes and sleeps between readings.

The waste hauler does not allow anything inside or attached to its containers (2026-11-02), so the sensor mounts outside them. From above, a closed bin lid looks like trash, so the sensor reports "lid closed" instead of a fill level when it sees the lid.

![The rev A sensor: case drawing, board layout and firmware feed an exploded assembly, which becomes the finished device on its pole](docs/overview/overview.png)

The picture is drawn from the design files; it is not a photo. The probe's shape, the pole, the hose clamps and the battery pack are stand-ins. [docs/overview/assembly.mp4](docs/overview/assembly.mp4) is a short animation of the parts coming together, and [docs/overview/promo.mp4](docs/overview/promo.mp4) is a 22-second promo-style video.

This repository holds two generations:

- **Rev A board (current).** A custom board around a RAKwireless RAK3172 module, in the v3 enclosure. It is described in the next section. **None of it has been built yet:** the board has not been ordered, the firmware has been compiled but never run on hardware, and the enclosure has not been printed.
- **CubeCell prototype (earlier).** A rebuild of the original green sensor that sat under a bin lid. It is described from "What's in the original" onward.

The project now has two prototypes:

- **Kit prototype.** Built from the kit our professor supplied: a Heltec CubeCell AB02S, an HC-SR04 ultrasonic sensor (the 3.3 V RCWL-9610A version) and a 2000 mAh battery. It reports over The Things Network through our own gateway on a nearby roof. Its firmware behaves like the custom board's (lid check, downlinks on ports 3–6 saved to flash). See [firmware/TrashSensorHeltec/README.md](firmware/TrashSensorHeltec/README.md). It compiles but has not run on hardware yet.
- **Custom board (Rev A).** The RAK3172 board, case and firmware described below. Designed, not yet ordered.

![The kit prototype: the AB02S, the HC-SR04 and the rest of the kit, how they are wired, and the firmware](docs/kit/kit-prototype.png)

All of them send the same 8-byte uplink, so one decoder and one listener serve them all.

## Rev A board

| Block | Part |
|---|---|
| Radio and MCU | RAKwireless RAK3172 (STM32WLE5, US915), FCC-certified module |
| Distance sensor | DFRobot A02YYUW waterproof ultrasonic probe on a 6-way screw terminal |
| Second sensor (optional) | Qwiic connector and a 4-pin header on the switched rail, for a time-of-flight or radar breakout |
| Temperature | TI TMP1075 on the board, used for the speed of sound |
| Power | 1S Li-ion pack (Adafruit 354, 4400 mAh), TI BQ24074 charger fed from USB-C or a 6 V solar panel |
| Sensor rail | TI TPS22917 load switch: the probe, the temperature sensor and the I2C pull-ups are off during sleep |
| Antenna | SMA connector on the underside of the board for an external 915 MHz antenna |
| Programming | 6-pin serial header (J6), SWD header (J7), RESET and BOOT buttons |

The board is 66 x 40 mm, 2 layers, 1.6 mm. The full design notes, pin use and the reasoning behind each part are in [HANDOFF.md](HANDOFF.md).

### Files

| Path | What it is |
|---|---|
| `hardware/gen/design.py` | The single source for the board: every part, net, position and part number. Edit this, never the KiCad files. |
| `hardware/kicad/` | Generated KiCad 10 project. ERC and DRC report 0 errors and 0 warnings. |
| `hardware/fab/` | Manufacturing files: Gerber and drill zip, placement CSV, BOM CSV, schematic PDF, STEP model, top and bottom pictures. Rebuild them with `python hardware/gen/export.py`. |
| `firmware/TrashSensorRAK3172/` | Firmware source (RAK RUI3 Arduino core). |
| `firmware/bin/` | The compiled firmware, `.bin` and `.hex`. |
| `enclosure/v3/` | Enclosure source, STL and 3MF files, pictures. |
| `docs/overview/` | The overview picture above, its four parts as separate files, the assembly animation (MP4 and GIF) and the promo video. `src/` holds the files that made them. |

**The board was placed and routed by a script and no person has reviewed it.** Have someone who has built boards look over the schematic PDF and the layout, and order a small prototype batch before anything larger. 15 reference designators had no room on the silkscreen and appear on the fabrication layer only.

The BOM in `hardware/fab/trash-sensor-node-revA-bom.csv` lists a manufacturer part number for every part, and the bought items that are not soldered (battery, probe, antenna, cable gland, programming cable).

See the [Rev A pilot review](docs/pilot-review.md) for the enclosure fit findings, fabrication blockers, gateway survey, and acceptance checklists.

### Cost

Roughly $95 in parts per sensor, at single-unit prices before shipping and tax. Five prices were looked up; the rest are estimates.

| Item | Price | Basis |
|---|---|---|
| RAK3172 radio module | $10.27 | DigiKey, 2026-11-09 |
| Battery pack (Adafruit 354) | $19.95 | Adafruit, 2026-11-12 |
| Ultrasonic probe (DFRobot SEN0311) | $15.90 | DFRobot store, 2026-11-12; $17.88 at DigiKey |
| Antenna (Linx ANT-916-CW-HWR-SMA) | $12.30 | DigiKey, 2026-11-12 |
| SMA connector (Amphenol 132291-12) | $8.20 to $9.36 | Mouser and DigiKey, as listed by a price aggregator, 2026-11-11 |
| Rest of the board parts | about $12 | Estimate. Only the charger was checked (about £2 at DigiKey UK). |
| Bare circuit board | about $3 to $5 | Estimate for a small batch. |
| Printed box, lid and pole mount | about $5 to $7 | Estimate. The three parts are 233 cm³ if printed solid, less with infill. |
| Screws, gland, O-rings, hose clamps, desiccant | about $6 | Estimate. |

Not included: a programming cable (bought once, about $20, an estimate), the optional solar panel, paying a factory to solder the board, and the LoRaWAN gateway or network fees.

### Wiring

Screw terminal J4, from the top of the board:

| Terminal | Connects to | A02YYUW wire |
|---|---|---|
| 3V3 | Switched 3.3 V | red |
| GND | Ground | black |
| RX | Probe RX | yellow |
| TX | Probe TX | white |
| SOL+ | Solar panel + (optional) | |
| SOL- | Solar panel - (optional) | |

- The wire colours are from memory and are printed on the silkscreen. Check them against the probe's own documentation before powering it.
- Cut the plug off the probe cable. A plug will not pass through the PG7 gland.
- The solar panel must be a "6 V" type with an open-circuit voltage of 9 V or less.
- Battery connector J3: pin 1 is minus and pin 2 is plus. Check the keyed pack with a multimeter before connecting it. The reverse-polarity behavior with USB or solar connected is a fabrication blocker.
- The charger uses an on-board thermistor. Verify that the thermistor tracks the cells and that charging stops at the pack's specified temperature limits before use.

### Flashing

The compiled firmware is in `firmware/bin/`. It was built for US915 sub-band 2 with no keys in it. **It has not been run on a board.**

1. Connect a 3.3 V FTDI-style serial cable to J6. Pin 1 is ground, pin 4 goes to the module's RX and pin 5 comes from the module's TX. J6 does not power the board, so plug in the battery or USB-C as well.
2. Upload through the bootloader that RAK ships on the module:

```bash
arduino-cli upload -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard -p COM5 --input-dir firmware/bin firmware/TrashSensorRAK3172
```

3. Open the port at 115200 baud and set the keys from your network server. The module keeps them in flash:

```
AT+DEVEUI=0000000000000000
AT+APPEUI=0000000000000000
AT+APPKEY=00000000000000000000000000000000
ATZ
```

`COM5` stands for whatever port the cable gets. The `.hex` file is for STM32CubeProgrammer; it starts at 0x08006000, above RAK's bootloader, so do not erase the whole chip.

To build the firmware yourself, add RAK's board index to arduino-cli, install the core and compile:

```bash
arduino-cli config add board_manager.additional_urls https://raw.githubusercontent.com/RAKWireless/RAKwireless-Arduino-BSP-Index/main/package_rakwireless_com_rui_index.json
```

```bash
arduino-cli core install rak_rui:stm32
```

```bash
arduino-cli compile -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard firmware/TrashSensorRAK3172
```

The keys can also be compiled in: fill in the three `OTAA_` lines at the top of the sketch.

**Network:** the LoRaWAN network is not decided. The candidates are Helium and our own gateway; TTN has no coverage at the site. The firmware uses US915 sub-band 2. Change `US915_SUBBAND_MASK` if the gateway uses another sub-band.

### Setting it up on site

The sensor measures from above, so it needs three distances. Send them as downlinks (table below) once the unit is mounted; each uplink reports the distance it measured, which is the number to send.

| Setting | Port | How to find it |
|---|---|---|
| Lid distance | 5 | The reported distance while the bin lid is closed. |
| Empty depth | 4 | The reported distance into the empty bin with the lid open. |
| Full depth | 6 | The distance at which the bin counts as full, for example to its rim. |

- A reading within 40 mm of the lid distance is sent as "lid closed" with fill 255 (unknown). **A bin heaped exactly to lid height is misread as closed.** This is an open problem.
- The lid check is off until a lid distance is sent.
- The A02YYUW converts echo time to distance itself. The firmware assumes it does so for 20 C and rescales to the measured temperature. That assumption is not confirmed; set `TEMP_CORRECTION` to 0 in the sketch to send the raw distance.
- The temperature comes from the board inside the box, which in direct sun is warmer than the air.

Generate hex and base64 from the measured settings with the [offline downlink utility](server/downlink.py). The commands below reproduce the payload table.

```bash
python server/downlink.py interval 15
python server/downlink.py empty 900 --full 800
python server/downlink.py lid 1100
python server/downlink.py full 800 --empty 900
python server/downlink.py lid off
```

The optional `--empty` and `--full` values check that the full distance is shorter than the empty distance. Supply the other value currently on the node when preparing each command, because the firmware validates updates against its saved settings. Send each payload on its displayed port and verify the resulting readings.

### Not yet verified

Confirm these before ordering parts or relying on them:

- **Nothing has run on hardware.** The firmware compiles, and its frame parser and fill calculation pass a test on a PC. Joining, sleeping, the sensor rail, the battery reading and the downlinks are untested.
- **A02YYUW wire colours** are from memory. The frame format (0xFF, high byte, low byte, checksum; millimetres; 9600 baud) matches DFRobot's wiki.
- **A02YYUW probe mount.** V3 assumes a 22 mm cylindrical body. The specified DFRobot SEN0311 has a rectangular housing with mounting ears. Confirm the part in hand and fit a compatible bracket before printing deployment cases. See the [fit review](docs/pilot-review.md#1-enclosure-v3).
- **Battery plug polarity** (see Wiring).
- **Part numbers.** These were looked up and exist as described: Phoenix 1984659, Amphenol 132291-12 (ships with a nut and lock washer), Linx ANT-916-CW-HWR-SMA (the tilt-and-swivel version), GCT USB4125-GF-A, Diodes DMG2305UX-7, Murata NCP18XH103F03RB, Lite-On LTST-C191KFKT, Littelfuse SP0502BAHTG, Wurth 61300611121, Samsung CL21A226MPQNNNE. The RAK3172 was checked on DigiKey on 2026-11-09. The remaining passives, the green LED, the other two pin headers, the buttons, the diodes, the JST connectors and the TI and Microchip parts were not looked up one by one.
- **The Murata thermistor** is marked "not recommended for new designs" by some distributors. It is still stocked; any 10 k NTC with a B value near 3380 in 0603 replaces it.
- **RF performance.** The 51 ohm antenna trace is a formula result. Nothing was simulated or measured.
- **Battery life.** The estimate is 2 to 2.5 mAh a day at 15-minute readings, plus self-discharge, which fits the 4400 mAh pack for more than a year. Nothing was measured.
- **SMA thread.** The KiCad model shows 9.7 mm of the connector outside the floor. How much of that is thread was not checked.

## The CubeCell prototype

### What's in the original

| Part | Identified from photos | Notes |
|---|---|---|
| MCU + radio | **Heltec CubeCell HTCC-AB02 "Board Plus"** (ASR6502, SX1262 LoRa, built-in OLED) | Arduino-compatible. Has a LiPo connector and charger, micro-USB (CP2102), U.FL antenna port, and low-power sleep. Identified from the numbered header pins (GPIO1–14, RX2/TX2). |
| Distance sensor | **HC-SR04** ultrasonic | The transducers poke through the front face. Range is 2 cm to 4 m. |
| Boost converter | **MT3608** module | Steps 3.3–4.2 V up to the 5 V the HC-SR04 needs. |
| Battery | 1S LiPo pouch (~500–1000 mAh) | Plugs into the CubeCell battery JST (1.25 mm). |
| Antenna | SMA bulkhead + U.FL pigtail + stub antenna | 915 MHz (US) or 868 MHz (EU). The antenna must match your region. |
| Enclosure | 3D-printed box with a sliding back lid | "LoRa" is embossed on the antenna wall, and the micro-USB is exposed for charging. |
| Mount | Velcro square on the lid | Sticks to the underside of the trash-can lid. |

### What we found on the original (2026-10-17)

- **Firmware:** it was running Heltec's stock `LoRaSender` demo. It sent a raw LoRa `"Hello world number…"` packet about once a second, never read the ultrasonic sensor, and didn't use LoRaWAN. No keys or configuration needed saving. The serial capture is in [docs/original_firmware_serial.txt](docs/original_firmware_serial.txt).
- **Wiring:** Trig is GPIO2 and Echo is GPIO1, found with `firmware/PinFinder`.
- **Hardware works:** `firmware/DistanceTest` read steadily (±1 cm) at 18 cm, 50 cm and 88 cm, the last from a shelf about 1 m from a wall. That covers a typical bin depth. The HC-SR04 and MT3608 work.
- **Echo timeout:** this HC-SR04 clone holds Echo high for about 70 ms when it hears no echo. Treat any pulse that long as "no reading".
- **Battery:** it read about 3.3 V, which is low for a LiPo. Charge it fully before field testing.

### Test sketches

| Sketch | What it does |
|---|---|
| `firmware/PinFinder` | Pulses each header pin and reports which pin answers with an echo. |
| `firmware/DistanceTest` | Prints the distance and battery voltage twice a second over USB serial at 115200 baud. |

### BOM for a rebuild (~$30)

- Heltec CubeCell HTCC-AB02 "Board Plus" (an AB01 also works if you change the pins and the board setting)
- HC-SR04 ultrasonic module
- MT3608 boost module
- 3.7 V LiPo with a 1.25 mm JST plug (check the polarity against the CubeCell silkscreen)
- U.FL→SMA-female bulkhead pigtail and an SMA antenna for your band
- 1 kΩ + 2 kΩ resistors (Echo level shifter)
- Velcro, wire, and PETG filament

### Wiring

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

### Firmware — `firmware/TrashSensor/`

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

## Uplink and downlinks (both generations)

**Uplink payload (port 2, 8 bytes):**

| Bytes | Field | Notes |
|---|---|---|
| 0–1 | Distance in mm (u16) | 0 means no echo. |
| 2 | Fill % (u8) | 255 means unknown. |
| 3–4 | Battery in mV (u16) | |
| 5 | Flags | bit 0 = low battery, bit 1 = lid open (CubeCell tilt switch only), bit 2 = no echo, bit 3 = temperature valid, bit 4 = lid closed (rev A only; fill is 255), bit 5 = USB or solar power present (rev A only). |
| 6–7 | Temperature (s16, units of 0.1 °C) | |

`firmware/ttn_decoder.js` decodes it. It works in TTN, and in the Helium console as a "Custom Script" decoder.

**Smart behavior (CubeCell firmware; the rev A firmware keeps the first two rows):**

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
| 5 | `04 4C` | Rev A only: set the distance to the closed lid in mm (this example sets 1100 mm). `00 00` turns the lid check off. |
| 6 | `03 20` | Rev A only: set the distance at which the bin counts as full, in mm (this example sets 800 mm). |

The rev A firmware saves these settings to flash. The CubeCell firmware forgets them at reset.

## Enclosure — `enclosure/`

- **`enclosure/v3/`: the current design, for the rev A board.** See "Enclosure v3" below.
- `enclosure/v1/`: the first quick recreation of the original green box. It has an open sliding lid and isn't sealed.
- `enclosure/v2/`: the sealed box for the CubeCell prototype, sized from caliper measurements of the AB02 and the LiPo.
  - **Box:** pockets for the CubeCell and battery, a pad for the AHT20 and tilt switch, a PG7 cable gland in the floor for the A02YYUW probe, an SMA bulkhead hole and a micro-USB opening.
  - **RecyKOOL bee:** engraved on the outside of the floor, which is the face people see when they lift the bin lid. The side walls read "RecyKOOL" and "FILL SENSOR".
  - **Lid:** screw-down with a gasket groove. The 4 screws sit in corner lobes outside the seal. 4 blind M3 bosses carry a mount that can be swapped once WM decides how sensors may be attached.
  - **Size:** about 88 × 74 × 23 mm for the box body (100 × 86 mm across the screw lobes), plus a 3 mm lid.
  - **Bee artwork:** `art/trace_bee.py` traces it from the standalone RecyKOOL bee image (both hands, no lettering) into `art/bee_lines.svg`.

**Printing (v2 and v3):**
- 4+ perimeters, 30%+ infill, no supports.
- Print the box floor-down; the bee prints as a recess in the first layers.
- Print the lid groove-side down.

**PLA is fine for prototypes and the pilot, but it softens at about 55–60 °C.** A closed bin in a Valley summer can get that hot, so for summer deployment:
- print in **PETG or ASA** if possible (a spool is about $20; ask whether the library lets you bring your own filament)
- or use **"PLA+"/high-temperature PLA**, or at least print in a light color and keep the screws only snug

**Gasket:** press **2 mm rubber O-ring cord** or **2 mm foam weatherstrip tape** into the groove on the underside of the lid. No printed gasket is needed.

**USB port:** plug it with a store-bought **silicone micro-USB dust plug**, or set `usb_port = false` and charge by opening the lid.

**Hardware (v2):**
- 4 × M3×16 self-tapping screws
- a PG7 cable gland
- an SMA bulkhead pigtail with an O-ring
- a 1 g desiccant packet
- optionally, conformal-coat spray for the CubeCell

### Enclosure v3

![Enclosure v3 on its pole mount](enclosure/v3/preview.png)

The box hangs with its floor facing the bins. Other views: [from below](enclosure/v3/preview_bottom.png), [inside](enclosure/v3/preview_inside.png), [wall mount](enclosure/v3/preview_wall.png). **It has not been printed.** The board's 3D model from KiCad was checked against the box mesh and nothing collides.

- **Box:** about 100 × 88 × 27 mm (112 × 100 mm across the screw lobes, 143 mm long with the probe clamp). Inside are four 5 mm standoffs for the board, a wiring bay beside the screw terminal, and a bay for the battery pack.
- **Antenna:** the board's SMA connector passes down through the floor. An O-ring and the connector's own nut seal it from outside, and the nut also clamps that corner of the board.
- **Probe:** a PG7 gland in the end wall takes the cable. The modeled split clamp holds a cylindrical probe 104 mm from the antenna. Fit a two-ear bracket for the listed DFRobot SEN0311 before deployment.
- **Lid:** screw-down with a gasket groove, and four blind M3 bosses for the mount.
- **Mounts:** `mount_pole` has a V saddle and slots for two hose clamps; it fits round and square poles. `mount_wall` has four screw holes. Both are L-shaped, so the box stays level, and their top plate shades the box and the probe.
- **USB-C** is inside; charge with the lid off. `usb_port = true` adds an opening in line with the socket, which then needs a plug.

Print the mounts on their side, as exported, with a brim. They stand 150 mm tall. Use ASA or PETG in a light colour.

Hardware:
- 4 × M3×16 self-tapping screws (lid), 4 × M3×6 (board), 4 × M3×10 (mount to lid)
- 1 × M3×16 machine screw and nut (probe clamp)
- a PG7 cable gland, 2 mm O-ring cord for the lid
- a 6 × 1.5 mm O-ring and an M6 flat washer for the SMA connector
- two hose clamps (pole mount) or four screws up to 5 mm (wall mount)
- a desiccant packet

Assembly:
1. Press the O-ring cord into the lid groove.
2. Lower the board into the box so the SMA connector goes through the floor, and fix it with the four M3×6 screws.
3. From outside, put the O-ring, the washer, the lock washer and the nut on the SMA connector. Tighten until snug.
4. Fit the gland. Feed the probe cable through it and wire it to J4 (see Wiring).
5. Fit the probe facing down in its validated bracket. For a cylindrical alternate, verify fit in the clamp before tightening its screw.
6. Check the battery polarity, plug it into J3 and lay it in its bay with the desiccant.
7. Screw the lid on.
8. Fix the mount to the pole or wall first. Then hang the box under it with the four M3×10 screws, and screw the antenna on from below.

![Animation: the board and battery drop into the box, the antenna and probe go on, the lid and mount follow, and the unit ends up on a pole](docs/overview/assembly.gif)

The animation shows how the parts stack. It does not follow the working order above: on site the mount goes on the pole before the box hangs from it.

Mount the box so the pole is behind the long wall on the battery side (the mount does this). That keeps the antenna about 85 mm from a metal pole. Tilt the antenna away from the probe's 60 degree beam.

To change a dimension, edit `enclosure/v3/trash_sensor_v3.scad` and run `python enclosure/v3/export.py`, which writes the STL, 3MF and picture files. It needs OpenSCAD.
Setting up The Things Stack

This section connects a gateway and a rev A sensor to The Things Stack (Community Edition). The gateway steps follow the demo in the video LoRa & LoRaWAN Explained! TTN Gateway & Device Setup - Cicerone Board Demo. The device steps come from this project's firmware and have not been tested on hardware yet, because the rev A board has not been built.

### 1. Add the gateway

These steps are for The Things Indoor Gateway. You may not need your own gateway if one is already in range, so check The Things Network map first. Avoid single-channel boards sold as "gateways": they are not LoRaWAN compliant and are not supported by The Things Network.

1. Power up the gateway. Hold the **reset** button on the bottom for 5 seconds, then hold the **setup** button on top for 10 seconds. This creates a Wi-Fi access point.
2. Join that access point, using the password on the back of the gateway.
3. Open a browser and go to `192.168.4.1`. Select your own Wi-Fi network, enter its password, and choose **Save and reboot**.
4. Create or sign in to a free Community Edition account. Pick the region closest to you and open the **Console**.
5. Go to **Gateways** and add a gateway.
6. Enter the **gateway EUI** from the back of the unit. Add `FF` after the first six digits so it is the correct length.
7. Enter the **claim ID**, which is the gateway's Wi-Fi password.
8. Choose a **gateway ID** of your own.
9. Choose the **frequency plan**. This project uses **US915, sub-band 2**.
10. Select **Claim gateway**. When the light on top turns solid green and "connect gateway" appears in **Live data**, the gateway is ready.
11. https://www.youtube.com/watch?v=XvrVjpQBSL0&t=467s Video for Reference 

### 2. Add the end device

1. In the Console, create an **application**.
2. Open **Payload formatters → Uplink**, choose **Custom Javascript formatter**, paste the contents of `firmware/ttn_decoder.js`, and save.
3. Register an **end device** manually with these settings:
   - Activation mode: **OTAA**
   - Frequency plan: the same **US915, sub-band 2** plan as the gateway
   - LoRaWAN version: the one RAK documents for the RAK3172 firmware
4. Copy the **DevEUI**, **JoinEUI** and **AppKey** that the Console shows.
5. Connect a 3.3 V serial cable to header **J6**, power the board from the battery or USB-C, and open the port at **115200 baud**. Enter your keys (the module keeps them in flash):

   ```
   AT+DEVEUI=<16 hex characters>
   AT+APPEUI=<16 hex characters>
   AT+APPKEY=<32 hex characters>
   ATZ
   ```

6. Open the device's **Live data** tab. You should see a join, then an 8-byte uplink on port 2 with the decoded fill level.
## Seeing the data — `server/ttn_listener.py`

Use Python 3.12 or later. Load [the uplink formatter](firmware/ttn_decoder.js) in the LNS and run the listener by source. MQTT connections require Paho 2.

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

## Contributor checks

GitHub Actions runs these host checks and builds the Rev A sketch. Run the host checks from the repository root with Node, Python and a C++ compiler.

```bash
node tests/decoder.test.js
g++ -std=c++11 -Wall -Wextra -Werror tests/measurement_test.cpp -o measurement_test
./measurement_test
python -m pip install matplotlib
python -m unittest discover -s tests
```
