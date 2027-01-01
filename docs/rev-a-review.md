# Rev A desk review before fabrication

Date: 2026-12-31. For [issue #2](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2). Reviewed: `main` at `3d1d0e7`.

**This is a desk review by an AI agent (Claude Code). Nothing was measured, and no PCB engineer has signed the board off.** It re-checks the board from the files and datasheets, and corrects parts of the earlier [automated review](revA-review.md).

## Verdict

**Do not order yet.** A second check on 2026-12-31 went back to the datasheets and board files. All four problems below are real. Fixes for all four are now drafted in the design files on this branch. **A person who designs boards must still check the schematic and layout.**

| # | Problem found | Change |
|---|---|---|
| 1 | The part number for R7 buys a 681 Ω resistor instead of 68.1 kΩ, so the charger would stop within minutes | Parts list only |
| 2 | C12 on the sensor power switch goes to ground; TI says it must go to the switch's input | Schematic and layout |
| 3 | With R6 = 1.8 kΩ, the charger's safety timer can run out before an empty battery is full | One resistor value |
| 4 | The battery thermistor lead is obsolete, and the listed J2 connector has no stock. Without both, the board never charges | Parts list only |

The probe also does not fit the v3 enclosure clamp (finding 5). That does not stop a board order, but do not print final cases.

### Second check: confirmed, corrected, new

| Item | Result |
|---|---|
| 1. R7 | **Confirmed.** LCSC's live record for `C245997` is `RC0603FR-07681RL`. A repository test expected that wrong number, so it protected the mistake; it now expects `C185315` |
| 2. C12 | **Confirmed** in the pin table and section 9.3.2. What the old wiring would have done is still an inference |
| 3. R6 | **Confirmed by a new calculation**, with one correction: the fault is not certain. If USB voltage sags, the input limit slows the timer and the charge may finish |
| 4. Thermistor and J2 | **Partly corrected.** J2's new number is right. The Semitec 103AT-2 is the right value, but it is a bead with bare 17 mm legs, not a ready-made lead. It needs two wires and a plug |
| New: J2 pin length | JST says its 3.4 mm pins suit a 1.6 mm board. J2 has the 2.7 mm pins, and this board is 1.6 mm. See finding 4 |
| New must-fix problems | None found |

Each finding is marked **file** (read from the repository or a datasheet), **estimate** (calculated) or **bench** (needs a real test).

## Which branch is current

`main`. `origin/board-rev-a`, `origin/heltec-prototype` and `origin/AvocadoGG1/sensor-pilot` have no commits that `main` lacks (`git rev-list --left-right --count`: 61/0, 56/0, 59/0).

## Must fix

### 1. R7: the LCSC number is the wrong resistor

- **File.** The BOM asks for 68.1 kΩ, `RC0603FR-0768K1L`, but listed LCSC `C245997`. Both [lcsc.com](https://www.lcsc.com/product-detail/C245997.html) and [jlcpcb.com](https://jlcpcb.com/partdetail/C245997) show `C245997` as `RC0603FR-07681RL`, 681 Ω.
- **Why it matters.** R7 sets the charge timer. The BQ24074 accepts 18 to 72 kΩ ([SLUS810N](https://www.ti.com/lit/ds/symlink/bq24074.pdf) p. 13). By equation 7 (p. 27), 681 Ω gives about 5.4 minutes instead of 9 hours (estimate; it is outside the valid range, so the real behaviour is undefined).
- **Tried to disprove it.** Two sites agree, and the parameter table says 681 Ω. A shop that buys by manufacturer number would get the right part. JLCPCB assembly uses the LCSC number.
- **What R7 affects.** Only the two timers: 41 / 55 / 68 minutes for pre-charge and 6.8 / 9.1 / 11.3 hours for the main charge (min / typical / max). It does not change the charge current, the end-of-charge current or the temperature limits.
- **Done.** The `LCSC` table now has `"RC0603FR-0768K1L": "C185315"`: 68.1 kΩ 1% 0603, 88,300 in stock. The value and footprint did not change.

### 2. C12 on the sensor switch goes to the wrong net

- **File.** `design.py` line 122 connected C12 from `CT` to `GND`. The TPS22917 datasheet says "A capacitor **to VIN** on the CT pin sets the slew rate" ([SLVSDW8B](https://www.ti.com/lit/ds/symlink/tps22917.pdf) section 9.3.2, p. 15). The pin table (p. 4) and the drawing on p. 1 say the same.
- **Why it matters.** The switch is a P-channel MOSFET (p. 1). A capacitor to ground probably holds its gate low when 3.3 V first appears, which would switch the sensor rail on briefly and uncontrolled. That effect is my inference; TI does not describe this wiring.
- **Tried to disprove it.** In steady use the two connections may ramp alike, so the board could well work. But it is outside the datasheet, and it costs nothing to fix now.
- **Done.** C12 now joins `CT` and `+3V3`. It moved from the right of U3 to just below it (46.0, 12.6 mm), and the board was routed again by the generator. The `CT` track is now under 2 mm, and a short track joins C12's other end directly to U3 pin 1. No other part moved.
- **What else moved.** The generator first rebuilt the old board exactly, so every difference comes from this change. The reviewer should look at these tracks:
  - U3's 3.3 V feed now comes from beside the regulator, along the bottom layer, past C12 and between U3's two rows of pins (0.3 mm wide).
  - The 3.3 V line to the debug header J7 takes a new path near the top edge.
  - `SENS_EN` and `UART1_TX` shifted by up to 0.5 mm. Two `VBAT` pieces that feed only the battery-voltage divider went from 0.5 to 0.3 mm, and one sensor-rail piece from 0.3 to 0.5 mm.
  - The antenna line did not change.
- **Do not just leave C12 off.** Estimate: with CT open the rail rises at 44 mV/µs (p. 7, 3.6 V row), which pulls about 480 mA into C7 + C8. That could dip the radio's 3.3 V supply. With 1 nF it is about 21 mA.

### 3. R6: the safety timer can beat the battery

- **File.** R6 = 1.8 kΩ sets 443 / 494 / 542 mA (min / typical / max; K_ISET, p. 13). USB500 mode allows 450 to 500 mA in (p. 12). R7 = 68.1 kΩ gives a timer of 6.8 / 9.1 / 11.3 hours. If the timer ends first, the charger reports a fault and the LED flashes at 2 Hz (p. 28).
- **Estimate**, empty 4400 mAh pack, constant current to 95%, then a taper to 10%:

| R6 | Worst-case chip | Typical chip | Best-case chip |
|---|---|---|---|
| 1.8 kΩ (before) | needs 10.6 h, has 6.8 h: **fault** | needs 9.5 h, has 9.1 h: **fault** | needs 8.7 h, has 11.3 h: ok |
| 1.0 kΩ | needs 6.1 h, has 6.8 h: ok | needs 5.5 h, has 9.1 h: ok | needs 5.0 h, has 11.3 h: ok |

  "Needs" is time as the chip counts it. When the set current is above the input limit, "the charger timers will be proportionately slowed down" (p. 25). Actual charging still takes about 9 to 10 hours.
- **Tried to disprove it.** The earlier review says the slowdown prevents false trips. That holds only when the input limit is clearly below the set current; at 1.8 kΩ they are nearly equal. A pack that is not empty will usually finish, and unplugging resets the timer. So this is a nuisance fault and a part-charged pack, not a danger.
- **Done.** R6 is now `1k`, `RC0603FR-071KL`, `C22548` (already used for R8 and R17).
- **What else R6 changes** (datasheet p. 13; 1 kΩ is inside the allowed 590 Ω to 8.9 kΩ):

| | 1.8 kΩ | 1.0 kΩ |
|---|---|---|
| Set charge current, min / typical / max | 443 / 494 / 542 mA | 797 / 890 / 975 mA |
| Largest real charge current (USB500 input limit) | about 475 mA | the same |
| Pre-charge of a very flat pack, typical | 49 mA | 88 mA |
| Charging ends at, typical | 49 mA | 89 mA |

  The pack allows 4400 mA ([pack specification](https://cdn-shop.adafruit.com/product-files/354/C449_-_ICR18650_4400mAh_3.7V_with_PCM_20140728_APPROVED_8.18.pdf) p. 2). Temperature limits do not change. A weak solar panel cannot end the charge early: the chip ignores the end-of-charge current while the input limits the charge (section 9.3.5).
- **Margin.** The worst-case chip has only about half an hour to spare (estimate), so the full-charge bench test still matters.

### 4. Battery thermistor and its connector

- **File.** TH1 is not fitted, so the charger only runs with a thermistor plugged into J2. An open input reads as "too cold" and stops charging (SLUS810N p. 29).
- The lead in the BOM, Murata `NXFT15XH103FA2B100`, is listed as **obsolete** by [DigiKey](https://www.digikey.hk/en/products/detail/murata-electronics/NXFT15XH103FA2B100/2533821), [Future](https://www.futureelectronics.com/p/4087671) and [Octopart](https://octopart.com/part/murata/NXFT15XH103FA2B100). DigiKey still showed about 15,900 left.
- J2's listing, `C20088552`, had **0** in stock at LCSC and JLCPCB.
- **Done, J2.** Now `C158011`, `B2B-ZR(LF)(SN)`: the same JST part, 4,540 in stock. `(LF)(SN)` is only JST's lead-free label. Same footprint and pin order.
- **Done, thermistor.** The parts list now has the Semitec `103AT-2`, the type TI names (p. 30): 10 kΩ ±1% at 25 °C ([data sheet](https://static.rapidonline.com/pdf/30167_v2.pdf)). A DigiKey search listing showed about 11,300 in stock; DigiKey's page itself could not be opened. The Murata lead is listed as the alternative while stock lasts.
- **It needs assembly.** Solder and sleeve two AWG 28 to 26 wires onto the bare legs, then crimp them into a JST `ZHR-2` plug with two `SZH-002T-P0.5` contacts. [JST's sheet](https://datasheet.lcsc.com/datasheet/pdf/fd137b993201486eaf6de3ca021ec1ce.pdf) (p. 2) shows these with the `B2B-ZR`. Both are now in the parts list. A thermistor works either way round.
- **Temperature limits with the 103AT-2** (estimate from both data sheets): charging stops below about -1 °C (-3 to +2) and above about 51 °C (47 to 56).
- **Decide: J2 pin length.** JST notes that headers with 3.4 mm pins are "suited for the 1.6mm thick PC board". With 2.7 mm pins about 1.1 mm shows below this board. That can be soldered, but `B2B-ZR-3.4(LF)(SN)`, LCSC `C163033` (20,490 in stock), is JST's match. Only the pin length differs. The reviewer should choose.

## Should fix or decide

### 5. The probe does not fit the enclosure clamp

**File.** v3 has a round 22.4 mm clamp (`probe_d = 22.0`, marked NOT MEASURED). [DFRobot's drawing](https://media.digikey.com/pdf/Data%20Sheets/DFRobot%20PDFs/SEN0311_Web.pdf#page=3) (p. 3) shows a rectangular body, 63.6 x 29.6 mm, with two screw ears 72.6 mm apart. Replace the clamp with a flat bracket: two 3.2 mm holes 72.6 mm apart and a clear opening for both transducers. Measure the real probe first (#1).

### 6. The probe runs at, or just under, its minimum voltage

- **File.** The probe needs 3.3 to 5 V (DFRobot p. 4). The MCP1700 output is 3.3 V ±3%, so as low as 3.2 V ([DS20001826F](https://ww1.microchip.com/downloads/en/DeviceDoc/MCP1700-Data-Sheet-20001826F.pdf) p. 3). Below about 3.35 V of battery it drops further (estimate).
- **Bench.** Run the probe at 3.3, 3.2, 3.1 and 3.0 V and compare its readings at a fixed 1 m target. If it fails above 3.1 V, the next revision needs a separate probe supply. Do not simply feed U3 from `VSYS`: that puts up to 4.4 V on the I2C pull-ups and the module's serial input.

### 7. Charging is allowed above the battery's limit

- **File.** The pack may be charged at 0 to 45 °C (specification p. 2). The charger stops at 300 mV on TS (p. 13), which is about 51 °C with this thermistor, and 47 to 56 °C across tolerance (estimate).
- **Tried to fix it with resistors.** TI's two-resistor circuit (p. 30) only widens the range. A single parallel resistor moves the hot limit but defeats the cold limit.
- **Another option.** A 10 kΩ thermistor with a steeper curve moves both limits inwards without changing the board. With a B value near 4250 the limits are about 5 °C and 45.5 °C typical, and 42 to 49 °C for the hot one across the charger's tolerance (estimate). No such part was chosen or checked.
- **Decision for the first batch.** Charge indoors by USB and leave the solar panel off until #14 gives real box temperatures. For later boards, connect U1 pin 4 (CE) to a spare module pin with a pull-down, so firmware can stop charging.

### 8. Smaller points

| Point | Basis | Suggestion |
|---|---|---|
| J1 `C5246813` is `USB4125-GF-A-0190`: 1.9 mm shell legs instead of 1.0 mm. Same land pattern ([GCT drawing](https://gct.co/files/drawings/usb4125.pdf)). LCSC 0, JLCPCB 393 in stock | file | Acceptable, and stronger on a 1.6 mm board. Confirm stock |
| No static protection on USB power or the Qwiic plug. The probe lines have it (D5) and solar has a surge clamp (D3) | file | Acceptable for a prototype. Add a part at J1 next revision |
| The J4 and USB blocks drawn in `trash_sensor_v3.scad` overlap. J4's pads span y = 4.5 to 22 mm, but the preview block sits at y = 11 to 33 mm | file | Preview only; correct it with the probe bracket |
| `PGOOD_N` floats during sleep on battery, because firmware removes its pull-up | file, effect unknown | Measure sleep current. If high, keep the pull-up on |
| SWCLK and NRST run close to the antenna connector's ground pads | file | Acceptable; both are idle in use |

## Checked and found good

| Area | Result | Basis |
|---|---|---|
| ERC and DRC | KiCad 10.0.6, repeated after the fixes: 0 violations, 0 unconnected, 0 schematic mismatches. Eight DRC and four ERC checks are ignored. None covers shorts or spacing, but they include missing courtyards and footprints that differ from the library | file, run today |
| Fabrication files | Regenerated after the fixes and compared with the old set. The only pads that moved are C12's two. Seven vias went and nine were added. Silkscreen changes are the C12, R14 and J2 labels and C12's outline. The board outline and mounting holes are the same. In the placement file only C12 and R6 changed. `check_fab.py` passes | file, run today |
| Reversed battery | Q1, Q2, R11, C15 and R21 block a reversed pack with or without USB. I suspected C15 would hold Q1 on for half a second during a quick swap. It does not: Q2's body diode clamps Q1's gate. Pin orders match [DMG2305UX](https://www.diodes.com/assets/Datasheets/DMG2305UX.pdf) and [BSS138L](https://www.onsemi.com/pdf/datasheet/bss138lt1-d.pdf) (style 21) | file and reasoning; bench test below |
| Reversed solar panel | D2 blocks it and D3 conducts harmlessly | file |
| Charger pins | EN2 low and EN1 high selects USB500 (p. 9). CE low enables charging. ILIM 1.5 kΩ is in range | file |
| Regulator | 250 mA rated, 6 V input maximum, 1 µF minimum output capacitor (p. 1, 3, 13). Radio peak is 87 mA, and the probe is off while the radio sends | file |
| Radio module | All 32 pin functions match [RAK's datasheet](https://docs.rakwireless.com/product-categories/wisduo/rak3172-module/datasheet/) pin table. Pad positions match its mechanical drawing on all four sides | file |
| Boot, reset, programming | BOOT0 has a 10 kΩ pull-down and a button to 3.3 V ("high active"). NRST has 100 nF and a button. J6 matches an FTDI 3.3 V cable and J7 is SWD | file |
| Signal levels and pull-ups | 3.3 V throughout. 4.7 kΩ I2C pull-ups sit on the switched rail, so they draw nothing in sleep | file |
| Decoupling | Module 22 µF + 10 µF + 100 nF; charger 4.7 / 10 / 10 µF; sensor rail 11 µF | file |
| Antenna path | Pin 12 to R19 to J9, 9.4 mm. 1.2 mm track is about 51 Ω and the short 0.7 mm part about 61 Ω. J9's ground pins join solidly, as RAK asks. The antenna is external, so there is no on-board antenna keep-out; copper is kept off the top layer under the module | file and estimate |
| Track widths | Power nets 0.3 to 0.5 mm for at most 0.5 A; signals 0.2 mm | file |
| USB-C footprint | Pads, shell slots and 5.1 kΩ CC resistors match the GCT drawing. The shell ends 0.2 mm inside the edge | file |
| Board against enclosure | Outline, four holes, SMA at (6, 27) and USB at y = 33 agree with v3. The battery pocket (37 mm + 1 mm) takes the 37.5 mm pack | file |

Not independently checked: JST, Omron, Littelfuse, Phoenix and Amphenol footprints against their own drawings, because those downloads were blocked or not attempted. They are stock KiCad footprints for the named parts. **Print the board 1:1 and lay the real connectors on it.**

## Parts list

All 40 lines with an LCSC number were compared with LCSC's live record, and the 39 numbers now in `design.py` were compared again after the fixes. R7 was the only wrong part, and it is corrected. J3 and J5 differ only by a lead-free suffix, and J1 by leg length. LCSC lists all 40 as normal production.

| Risky part | Seen today | Substitute |
|---|---|---|
| U4 `RAK3172-9-SM-NI` | LCSC 221, JLCPCB 295. JLCPCB's page still says "IPEX interface" | RAK or DigiKey, order code **306041**. Get "no IPEX" in writing: 309044 (Japan) has the same part name |
| J9 Amphenol `132291-12` | Not at LCSC. Master Electronics 221, Richardson 0; long lead times | Buy early. No substitute without checking panel thickness |
| J4 Phoenix `1984659` | Active at DigiKey; RS says discontinued | Any 3.5 mm 6-way block with the same pins |
| J1 `USB4125-GF-A` | LCSC 0, JLCPCB 393 | `USB4125-GF-A-0190`, same pads |
| U5 `TMP1075DR` | LCSC 2,312 | Not needed now |
| U3 `TPS22917DBVR` | LCSC 33,180 | `TPS22917DBVT`, 595 |
| U1 `BQ24074RGTR` | LCSC 3,311; active at DigiKey | None with the same pins and 10.5 V input limit was checked |

Search-result stock for J4, J9 and the thermistor may be out of date. Check again on the day of the order.

## Battery life

**Estimate: about 1.4 to 2.4 years on one charge.** Plan on recharging once a year.

- **Sleep, 10.6 µA typical:** module 1.69 (RAK datasheet), regulator 1.6 (p. 3), charger 4.3 (p. 12), battery divider 1.85, reverse-protection resistors 1.2. That is 0.25 mAh a day.
- **One reading:** 8 mA probe + 6 mA processor (assumed) for 1.3 to 1.8 s, plus 87 mA while sending (57 ms at the fastest rate, 371 ms at the slowest), plus listening.
- **Battery:** 80% of the 4180 mAh minimum, to allow for cold and the early cut-off. Self-discharge of 2 to 3% a month is assumed; the pack sheet gives no figure.

| Case | mAh per day | Days at 2% / 3% self-discharge |
|---|---|---|
| Good signal, every 15 min | 0.91 | 871 / 630 |
| Good signal, no echo (probe times out) | 1.47 | 760 / 570 |
| Weak signal (firmware limits it to every 20 min) | 1.43 | 766 / 573 |
| Nearly full, every 5 min, all the time | 2.21 | 650 / 506 |
| Good signal, sleep current 10 times worse | 3.19 | 545 at 2% |

Self-discharge, about 3 to 4 mAh a day, is the largest part. These figures agree with the 2 to 2.5 mAh a day already in the docs, which is slightly cautious.

## Firmware against the board

**No firmware change was needed.** From the files:

- All eight pins in `TrashSensorRAK3172.ino` match the board: PA8, PA9, PA1, PB3, PB6, PB7, PA11 and PA12. PB3 can measure voltage (RAK pin 32, ADC).
- The rail takes about 4 ms to rise and the firmware waits 300 ms. The TMP1075 needs far less.
- Filtered probe readings take 100 to 300 ms each, so five need at most 1.5 s. The firmware allows 2.5 s.
- It releases the serial and I2C pins before switching the rail off, so the probe is not powered through its signal wires.
- It assumes the probe's distances are for 20 °C. That is still unproven (#7).

Tests run today: decoder, measurement, HC-SR04 and link/battery tests pass. After the fixes, all 90 Python tests pass (with `matplotlib`), and so do the two local-display tests. The firmware was not compiled here (RAK core not installed); CI compiled it.

## Issue #8: closed lid, or full to the lid?

The probe sends only a distance, so one reading can never separate the two. Echo strength is not available. The full comparison is in [lid-vs-full.md](lid-vs-full.md). My ranking:

| Rank | Method | Simple test | Pass |
|---|---|---|---|
| 1 | **Use history and the lid's exact distance.** Already written in `server/lid_classifier.py`; no new hardware | Close a real lid 30 times and log the distance. Then make 20 heaps near lid height, including flat cardboard. Replay the log | 95% of closings within ±8 mm, and no heap called "closed" when the bin was already 85% full |
| 2 | **Second sensor that watches where the open lid rests.** A small distance sensor on the Qwiic plug. Works with any lid material | Aim it at the open lid's resting place. Open and close 20 times in sun and shade, and move the bin 10 cm | Correct at least 19 of 20 times in each condition |
| 3 | **Radar through the lid.** Plastic lids only; the one method that sees trash under a closed lid | Put the real lid, dry then wet, over an empty, half-full and full box | Empty and full told apart every time |
| 4 | **Spread between quick readings.** Needs the probe's real-time mode | Log 50 raw readings each from a lid and from heaps | Catches 80% of heaps and mislabels at most 1% of lids |

**Recommendation:** start with 1. It costs nothing, and it should report "possibly full" when unsure. Add 2 if the bins always return to the same place, or 3 if the lids are plastic. Before choosing 2 or 3, check the sensor's peak current against the 250 mA regulator. Tilting the probe looks fragile, and attaching anything to the bin is not allowed.

## What must be tested by hand

1. Battery plug polarity with a meter: J3 pin 1 is minus, pin 2 is plus. The pack drawing (p. 7) says "Reverse the plug", so do not trust the wire position.
2. The probe's size, wire order, and readings from 3.0 to 3.3 V.
3. A 1:1 paper print of the board with the real connectors laid on it.
4. First power-up from a current-limited supply: 3.3 V rail, sensor rail, and no dip when the sensor rail switches on.
5. Reversed-battery test with a current-limited supply instead of a pack, set to 4.2 V and 50 mA, with and without USB.
6. One full charge from empty: the LED must go off, not flash. Warm the thermistor and check that charging stops.
7. Sleep current: expect about 11 µA. Above 30 µA, look for a floating pin.
8. Radio join and range with the real antenna, in the closed box.
9. The lid tests above, and the box temperature in the sun (#14).

## Before placing the order

1. Have a person who designs boards look at the schematic and layout, above all C12 and the tracks around it.
2. Choose J2's pin length (finding 4).
3. Compare every LCSC number and its stock again on the day of the order. `check_fab.py` cannot catch a wrong one.
