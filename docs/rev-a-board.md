# Custom board (Rev A)

[Back to the README](../README.md)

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

The board is 66 x 40 mm, 2 layers, 1.6 mm. The full design notes, pin use and the reasoning behind each part are in [HANDOFF.md](../HANDOFF.md).

## Files

| Path | What it is |
|---|---|
| `hardware/gen/design.py` | The single source for the board: every part, net, position and part number. Edit this, never the KiCad files. |
| `hardware/kicad/` | Generated KiCad 10 project. ERC and DRC report 0 errors and 0 warnings. |
| `hardware/fab/` | Manufacturing files: Gerber and drill zip, placement CSV, BOM CSV, schematic PDF, STEP model, top and bottom pictures. Rebuild them with `python hardware/gen/export.py`. |
| `firmware/TrashSensorRAK3172/` | Firmware source (RAK RUI3 Arduino core). |
| `rev-a-firmware` CI artifact | The compiled firmware, `.bin` and `.hex`, with `BUILD.txt` naming the source commit and core version. Built by CI on every push; not committed. |
| `enclosure/v3/` | Enclosure source, STL and 3MF files, pictures. |
| `docs/overview/` | The overview picture above, its four parts as separate files, the assembly animation (MP4 and GIF) and the promo video. `src/` holds the files that made them. |

**The board was placed and routed by a script and no person has reviewed it.** Have someone who has built boards look over the schematic PDF and the layout, and order a small prototype batch before anything larger. 15 reference designators had no room on the silkscreen and appear on the fabrication layer only.

The BOM in `hardware/fab/trash-sensor-node-revA-bom.csv` lists a manufacturer part number for every board part and an LCSC number for SMT parts plus J2/J3 , plus the bought items that are not soldered (battery, pack thermistor lead, probe, antenna, cable gland, programming cable).

**Do not order yet:** the [2026-12-31 desk review](rev-a-review.md) lists four must-fix items. The fixes are drafted in the design files, but no person who designs boards has signed them off. See also the [earlier automated review](revA-review.md) for the resolved electrical findings (#52, #53) and remaining human sign-off requirement, and the [Rev A pilot review](pilot-review.md) for the enclosure fit findings, gateway survey, and acceptance checklists.

## Cost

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

## Wiring

Screw terminal J4, from the top of the board. The silkscreen numbers the end positions 6 (top) and 1 (bottom).

| J4 pin | Terminal | Connects to | A02YYUW pin | A02YYUW wire (unverified) |
|---|---|---|---|---|
| 6 | 3V3 | Switched 3.3 V | 1 VCC | red |
| 5 | GND | Ground | 2 GND | black |
| 4 | RX | Probe RX (mode select), via R13 from module UART1 TX | 3 RX | yellow |
| 3 | TX | Probe TX (UART out), via R14 to module UART1 RX | 4 TX | white |
| 2 | SOL+ | Solar panel + (optional) | | |
| 1 | SOL- | Solar panel - (optional) | | |

- The probe pin numbers are from the pin table on DFRobot's SEN0311 wiki and are printed on the silkscreen (`A02YYUW 1-4 = J4 6-3`). The wire colours are from memory: the wiki gives them only in a picture. Tag each wire with its probe pin number from DFRobot's numbered plug drawing before cutting the plug off.
- Cut the plug off the probe cable. A plug will not pass through the PG7 gland.
- The solar panel must be a "6 V" type with an open-circuit voltage of 9 V or less.
- Battery connector J3: pin 1 is minus and pin 2 is plus. Check the keyed pack with a multimeter before connecting it. Q1+Q2+R11+C15+R21 blocks a reversed pack with or without USB/solar attached; note that a pack whose internal BMS has tripped open (0 V) must be woken externally.
- Pack thermistor connector J2 (JST-ZH 2-pin): plug in a 10 kΩ NTC lead taped to the Adafruit 354 cells (`Semitec 103AT-2` with two sleeved wires and a JST `ZHR-2` plug, either way round; the older `Murata NXFT15XH103FA2B100` lead also works but is obsolete). On-board `TH1` is left DNP by default; never populate `TH1` while `J2` is used. Leaving `J2` unplugged fails safe (charging disabled).

## Flashing

The compiled firmware is not committed. CI builds it from the current source on every push and pull request with `rak_rui:stm32@4.3.0`: open the latest green [Sensor CI run on `main`](https://github.com/AvocadoGG1/lorawan-trash-sensor/actions/workflows/sensor-ci.yml?query=branch%3Amain+is%3Asuccess), download the `rev-a-firmware` artifact and unzip it into a folder, for example `rev-a-bin/`. Its `BUILD.txt` names the source commit, core version and FQBN that produced the `.bin` and `.hex`. GitHub keeps artifacts for 90 days; if none is left, build it yourself (below). It is built for US915 sub-band 2 with no keys in it. **It has not been run on a board.**

1. Connect a 3.3 V FTDI-style serial cable to J6. Pin 1 is ground, pin 4 goes to the module's RX and pin 5 comes from the module's TX. J6 does not power the board, so plug in the battery or USB-C as well.
2. Upload through the bootloader that RAK ships on the module:

```bash
arduino-cli upload -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard -p COM5 --input-dir rev-a-bin firmware/TrashSensorRAK3172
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
arduino-cli core install rak_rui:stm32@4.3.0
```

```bash
arduino-cli compile -b rak_rui:stm32:WisDuoRAK3172EvaluationBoard --output-dir rev-a-bin firmware/TrashSensorRAK3172
```

This writes the `.bin` and `.hex` to `rev-a-bin/`, ready for the upload command above.

The keys can also be compiled in: fill in the three `OTAA_` lines at the top of the sketch.

**Network:** the LoRaWAN network is not decided. The candidates are Helium and our own gateway; TTN has no coverage at the site. The firmware uses US915 sub-band 2. Change `US915_SUBBAND_MASK` if the gateway uses another sub-band.

## Setting it up on site

The sensor measures from above, so it needs three distances. Send them as downlinks ([port table](payloads.md#downlinks)) once the unit is mounted; each uplink reports the distance it measured, which is the number to send.

| Setting | Port | How to find it |
|---|---|---|
| Lid distance | 5 | The reported distance while the bin lid is closed. |
| Empty depth | 4 | The reported distance into the empty bin with the lid open. |
| Full depth | 6 | The distance at which the bin counts as full, for example to its rim. |

- A reading within 40 mm of the lid distance is sent as "lid closed" with fill 255 (unknown). **A bin heaped exactly to lid height is misread as closed.** This is an open problem.
- The lid check is off until a lid distance is sent.
- The A02YYUW converts echo time to distance itself. The firmware assumes it does so for 20 C and rescales to the measured temperature. That assumption is not confirmed; set `TEMP_CORRECTION` to 0 in the sketch to send the raw distance.
- The temperature comes from the board inside the box, which in direct sun is warmer than the air.

Generate hex and base64 from the measured settings with the [offline downlink utility](../server/downlink.py). The commands below use one consistent bin (closed lid at 600 mm, full at 750 mm, empty bottom at 1400 mm) and reproduce the [payload table](payloads.md#downlinks).

```bash
python server/downlink.py interval 15
python server/downlink.py depths 1400 750 --lid 600
python server/downlink.py empty 1400 --full 750 --lid 600
python server/downlink.py lid 600 --empty 1400
python server/downlink.py full 750 --empty 1400
python server/downlink.py lid off
```

`depths <empty> <full>` packs empty and full together into one 4-byte port 4 downlink so the firmware validates them as a pair and the order of updates never causes a conflict. The optional `--empty`, `--full` and `--lid` flags check locally that both `full < empty` and `lid < empty` hold before you queue the downlink. After each downlink, the node replies with a [port 7 settings report](payloads.md#settings-report-port-7-11-bytes) confirming whether the change was accepted or why it was refused, along with the active settings.

## Not yet verified

Confirm these before ordering parts or relying on them:

- **Nothing has run on hardware.** The firmware compiles, and its frame parser and fill calculation pass a test on a PC. Joining, sleeping, the sensor rail, the battery reading and the downlinks are untested.
- **A02YYUW wire colours** are from memory. The frame format (0xFF, high byte, low byte, checksum; millimetres; 9600 baud) matches DFRobot's wiki.
- **A02YYUW probe mount.** V3 assumes a 22 mm cylindrical body. The specified DFRobot SEN0311 has a rectangular housing with mounting ears. Confirm the part in hand and fit a compatible bracket before printing deployment cases. See the [fit review](pilot-review.md#1-enclosure-v3).
- **Battery plug polarity** (see [Wiring](#wiring)).
- **Part numbers.** Every board part has an MPN, and all SMT parts (plus `J2`/`J3`) have LCSC numbers in `hardware/gen/design.py`. All were compared with LCSC's live records on 2026-12-31; see the [desk review](rev-a-review.md). Confirm RAK order code `306041` (no-IPEX, RF on pin 12) on JLCPCB `C18548052` (or DigiKey `4735-RAK3172-9-SM-NICT-ND`) at order time, and note `TPS22917DBVT` (`C2680344`) as the 250-pc reel alternate for `U3`. Through-hole connectors (`J4`, `J6`, `J7`, `J8`, `J9`) are sourced from DigiKey/Mouser.
- **RF performance.** The 51 ohm antenna trace is a formula result. Nothing was simulated or measured.
- **Battery life.** The estimate is 2 to 2.5 mAh a day at 15-minute readings, plus self-discharge, which fits the 4400 mAh pack for more than a year. Nothing was measured.
- **SMA thread.** The KiCad model shows 9.7 mm of the connector outside the floor. How much of that is thread was not checked.
