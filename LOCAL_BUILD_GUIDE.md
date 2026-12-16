# Build a battery-powered bin-fill sensor with a local display

**This is the current build path.** You clarified that functional similarity is enough and selected local display only. Original firmware, radio credentials and exact case dimensions are no longer prerequisites.

The finished assembly is intended to show the air gap in millimeters, calibrated fill percentage, a FULL indication, and battery voltage on the CubeCell's screen. To save the battery the screen is normally off: press the board's USER button to wake it, and live readings update about every two seconds for 30 seconds. Between presses the unit sleeps and takes a reading every ten minutes to keep the FULL status up to date. **While the screen is off you cannot see the FULL status**; the only hint is a 1.5-second screen flash after each background reading that is FULL. No gateway, account or receiver is required. Software compilation and simulated-IO tests pass; an assembled unit has not yet been physically tested.

## 1. Gather the parts

| Quantity | Part | What to get |
|---:|---|---|
| 1 | Heltec CubeCell Dev-Board Plus **HTCC-AB02** | Same board family visible in the photos, including the onboard SH1107 OLED. Do not substitute AB01, AB02S or an ESP32 board without adapting the code. |
| 1 | HC-SR04 | Standard four-pin, 5 V ultrasonic module |
| 1 | Adjustable boost-converter module | A documented MT3608 module supporting 3.3 V input and regulated 5 V output; test its actual output and startup behavior |
| 1 | Protected single-cell rechargeable Li-ion/LiPo battery | 3.7 V nominal, 4.2 V full, approximately 2000 mAh; cell charge rating compatible with the board's charger |
| 1 | Battery lead/connector | Match the AB02 socket mechanically **and verify polarity**; documentation calls it a 1.25 mm two-pin interface |
| 1 each | 10 kohm and 15 kohm resistors | 1% tolerance, for Echo voltage reduction |
| 1 | SN74AHCT125N, 14-pin DIP | Trigger voltage buffer; the **AHCT** family accepts 3.3 V logic with a 5 V supply |
| 1 | 100 nF ceramic capacitor | Buffer supply decoupling |
| 1 | 330 ohm, at least 0.25 W resistor | Temporary 5 V load for converter testing; remove after test |
| 1 | Small perfboard and wire | Assemble and insulate the buffer/divider; headers or connectors help maintenance |
| 1 | Micro USB data cable | Programming, USB operation and charging |
| 1 | Enclosure with a clear lid, or a display window | Choose after laying out your actual components; approximately 100 x 100 x 50 mm is a starting envelope, not a guaranteed fit |
| As needed | Insulated supports, battery strap, mounting tape | Secure every board and the cell; do not stack the converter over the screen |

Tools: soldering iron, multimeter, ruler/calipers, drill, and an adjustable current-limited bench supply for converter setup. Start on the bench before committing to an enclosure.

Manufacturer references: [AB02 board specifications](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/AB02.pdf), [AB02 pin map](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/HTCC-AB02_PinoutDiagram.pdf), [HC-SR04 timing](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf), and [TI buffer pinout/electrical specifications](https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf). Current stock and prices have not been verified.

## 2. Understand the complete circuit

The battery connects only to the AB02 battery connector. The board supplies the boost from its switched **Vext 3.3 V** output. The boost creates the sensor's 5 V supply. Firmware switches Vext off during sleep, which removes power from the screen, boost, sensor and buffer together, and switches it on for each reading and while the screen is in use.

```text
USB --------------------> AB02 charging / power management
protected 1-cell battery -> AB02 battery connector

AB02 Vext (3.3 V) -------> boost VIN+
common ground ----------> boost VIN-
boost VOUT+ (5.0 V) -----> HC-SR04 Vcc + AHCT125 VCC
boost VOUT- ------------> common ground

AB02 GPIO5 --> AHCT125 gate 1 --> HC-SR04 Trig
HC-SR04 Echo --> 10k --> junction --> AB02 GPIO6
                            |
                           15k
                            |
                           GND

AB02 GND / sensor Gnd / buffer GND / converter negatives = common ground
```

This avoids splitting the battery into an uncontrolled external branch. The 5 V/VIN header is not a battery-powered 5 V output, so do not use it instead of the boost. Vext is a power output, not a GPIO signal pad. The MCU's `Vext` constant controls that rail; it is not the terminal to which VIN+ is wired.

Before sleeping, firmware holds GPIO5 low and makes GPIO6 high impedance, so neither pin feeds the unpowered buffer or sensor. After every Vext power-up it waits one second (`SENSOR_SETTLE_MS`) before measuring. That delay is conservative, not measured; check that your boost output is stable before it ends.

The AB02 datasheet lists Vext at up to 350 mA. For this small sensor branch, use **less than 100 mA steady input to the boost** as an initial acceptance limit, leaving margin for other board loads and transients. This is our conservative design target, not a measured current. Investigate resets, voltage sag, excessive current or heating before proceeding.

## 3. Set and test the boost before connecting it

1. Leave the AB02, battery and HC-SR04 disconnected.
2. Supply the boost VIN with regulated **3.3 V**, using current limiting. Connect positive to VIN+ and ground to VIN-.
3. Measure VOUT. Adjust the trim potentiometer to **5.00 V**. Many modules require several turns; do not assume the initial setting is safe.
4. Connect the 330 ohm test resistor across VOUT. This loads the output by approximately 15 mA and dissipates about 0.076 W.
5. Recheck output under load. Aim for 4.9–5.1 V, stable across repeated power cycles, without abnormal heating. Check boost input current; it should be well below the 100 mA design target for this load.
6. Turn the bench supply off. Remove the test resistor and disconnect the supply completely before installing the boost in the final circuit.

The multimeter's current range goes **in series**, never across a battery or power output.

## 4. Wire the sensor interface

Make these connections with both USB and battery disconnected. Use the board's printed pin labels, cross-checked against the manufacturer's pin map.

| Connection | Destination |
|---|---|
| AB02 Vext power pin (`VE`/`VEXT`) | Boost VIN+ |
| AB02 GND | Boost VIN-, boost VOUT-, sensor Gnd and buffer GND |
| Boost VOUT+ | HC-SR04 Vcc and SN74AHCT125 pin 14 |
| AB02 GPIO5, header label `5` | SN74AHCT125 pin 2 (1A) |
| SN74AHCT125 pin 1 (active-low 1OE) | GND |
| SN74AHCT125 pin 3 (1Y) | HC-SR04 Trig |
| SN74AHCT125 pin 7 | GND |
| 100 nF capacitor | Between buffer pins 14 and 7, close to the chip |
| HC-SR04 Echo | One end of 10 kohm resistor |
| Other end of 10 kohm resistor | AB02 GPIO6, header label `6`, and one end of 15 kohm resistor |
| Other end of 15 kohm resistor | GND |
| Unused buffer enable pins 4, 10, 13 | 5 V |
| Unused buffer input pins 5, 9, 12 | GND |
| Unused buffer output pins 6, 8, 11 | Leave unconnected |

The buffer pin numbers above apply to the 14-pin DIP viewed from the top. Locate the notch/dot and consult the TI drawing before soldering. A 14-pin socket makes inspection easier.

The buffer removes dependence on whether a particular HC-SR04 clone recognizes a direct 3.3 V trigger. The Echo divider produces about 3.0 V from 5.0 V; it belongs **between Echo and GPIO6**, not in the sensor's power wire. Do not connect 5 V directly to an AB02 GPIO or VDD.

Check for shorts, continuity and resistor placement. Arrange insulation so the boost and perfboard cannot touch the display or other solder joints.

## 5. Install and upload the local firmware

Firmware: [LocalFillSensor.ino](firmware/LocalFillSensor/LocalFillSensor.ino). Settings: [Config.h](firmware/LocalFillSensor/Config.h).

1. Install Arduino IDE or Arduino CLI, then CubeCell framework **1.5.0**. Use [Heltec's package installation instructions](https://docs.heltec.org/en/node/asr650x/asr650x_general_docs/quick_start/cubecell-use-arduino-board-manager.html).
2. Select **CubeCell-Board Plus (HTCC-AB02)**. The display library comes with the package.
3. Initially leave `BIN_CALIBRATED = false`. That allows distance testing without presenting an invented fill percentage. For bench work, set `ALWAYS_ON = true` in `Config.h`: the screen, boost and sensor then stay on and a reading is taken every two seconds. Set it back to `false` and upload again for battery use.
4. In Arduino IDE, open the sketch folder and select Verify, then Upload to your new board. Alternatively, from this project's root in PowerShell:

```powershell
# These first two commands are only needed for initial package setup.
arduino-cli core update-index --additional-urls https://github.com/HelTecAutomation/CubeCell-Arduino/releases/download/V1.5.0/package_CubeCell_index.json
arduino-cli core install CubeCell:CubeCell@1.5.0 --additional-urls https://github.com/HelTecAutomation/CubeCell-Arduino/releases/download/V1.5.0/package_CubeCell_index.json

arduino-cli compile --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --build-path build/LocalFillSensor firmware/LocalFillSensor
arduino-cli board list
```

5. Connect USB initially with the battery disconnected. Replace `COM7` with the actual board port:

```powershell
arduino-cli upload --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --port COM7 --build-path build/LocalFillSensor firmware/LocalFillSensor
arduino-cli monitor --port COM7 --config baudrate=115200
```

`--build-path` retains the `.cyacd` file needed by Heltec's uploader. Region text in that file's name is an unused build default here; this sketch does not send radio packets.

6. After upload, the sketch turns Vext on. Measure the installed boost output and AB02 VDD again. The sensor should receive about 5 V and the board's VDD about 3.3 V without resets.
7. Aim at a flat target. The screen should show its gap, `--%`, and `CALIBRATE`. Move the target and confirm the distance changes. `NO ECHO` on screen (`NO_ECHO` on serial) means too few of the five samples were usable; it does not mean the bin is full. `<2 cm` (`TOO_CLOSE` on serial) means something is nearer than the sensor can measure: the bin is full or the sensor is blocked. No percentage is shown for it.

Serial output is optional; the screen works without a connected computer. CSV columns are `sequence,distance_mm,fill_percent,battery_mv,valid_samples,status`. A missing/uncalibrated fill is `-1`. Distance is `-1` for no echo and `-2` for too close. Status is `OK`, `FULL`, `CALIBRATE`, `NO_ECHO` or `TOO_CLOSE`. Lines starting with `#` are messages. Background readings are also printed; the USB connection shows nothing while the unit sleeps.

The USER button:

| Screen | Press | Result |
|---|---|---|
| Off | Short | Screen on with live readings for 30 seconds |
| On | Short | Restarts the 30 seconds |
| On | Hold 2 seconds | Starts calibration (section 6) |
| Off | Hold | Wakes the screen, then starts calibration |

Main settings in `Config.h`; out-of-range values stop compilation:

| Setting | Default | Meaning |
|---|---:|---|
| `ALWAYS_ON` | `false` | `true`: never sleep |
| `BACKGROUND_INTERVAL_MS` | 600000 | Time between readings with the screen off (10 s to 24 h) |
| `DISPLAY_ON_MS` | 30000 | Screen time after the last press |
| `REPORT_INTERVAL_MS` | 2000 | Time between live readings |
| `SENSOR_SETTLE_MS` | 1000 | Wait after each Vext power-up |
| `FULL_FLASH_MS` | 1500 | Screen flash after a FULL background reading; 0 turns it off |
| `FULL_ALERT_HOLD_CYCLES` | 3 | Consecutive no-echo readings for which FULL is kept |
| `USE_SAVED_CALIBRATION` | `true` | `false`: ignore the button calibration in flash |

## 6. Calibrate to your bin

Calibrate with the USER button; no computer or upload is needed. You must be able to reach the button and see the screen.

1. Position the sensor where it will be mounted, facing down with the lid in its normal position. The transducer faces must be unobstructed.
2. Press USER to wake the screen, then hold it for 2 seconds. The screen shows `1/2 EMPTY BIN` and the live gap.
3. Empty the bin, check that the gap is plausible and steady, and press briefly. Move your hand away; the reading is taken 2 seconds later.
4. At `2/2 FULL LINE`, hold a broad flat target at the chosen full line and press briefly again. Keep it at least 20 mm from the sensor; 50–100 mm margin is easier to use in practice if your bin permits it.
5. Check both distances at `SAVE CALIBRATION?` and press briefly to save. Wait for `SAVED` / `Verified in flash`, which appears only after the stored data has been read back.
6. Verify approximately 0% with the empty target, 50% midway between the two heights, and 100% at the full target. For 1000/100 mm, the halfway gap is 550 mm.

Hold the button for 2 seconds at any prompt to cancel. A minute without a press also cancels. Either way the previous calibration stays in use. A capture is refused, with a message, if there is no echo, the target is too close, fewer than four of five samples agree within 20 mm, or the empty and full gaps differ by less than 100 mm.

The calibration is kept in the chip's user flash and survives resets and power loss. Two copies are written alternately, each with a checksum, so if power fails during a save the previous calibration is used; with none saved yet, the `Config.h` values are used. Uploading new firmware is not expected to erase it. **A saved calibration takes priority over `EMPTY_DISTANCE_MM`, `FULL_DISTANCE_MM` and `BIN_CALIBRATED`.** To calibrate in `Config.h` instead, measure both gaps, enter them, set `BIN_CALIBRATED = true` and `USE_SAVED_CALIBRATION = false`, and upload.

The computation is `100 * (empty_gap - measured_gap) / (empty_gap - full_gap)`, clamped to 0–100%. It estimates local fill height; an irregular pile is not a volume measurement.

The FULL indicator turns on at 85% and clears at 80% to reduce flicker. Change these thresholds in `Config.h` if desired. Invalid measurements display an unknown value rather than retaining a stale percentage. The FULL status alone is kept through three consecutive readings without an echo, shown as `was FULL`, and then dropped. These are readings, not minutes: about 6 seconds with the screen on, but 30 minutes in the background. `<2 cm` turns FULL on once the unit is calibrated.

## 7. Add the battery

1. Disconnect USB. Verify the cell is a protected, healthy single-cell 3.7 V lithium pack, with a charge rating compatible with the AB02 charger.
2. Confirm connector fit and polarity with a meter and the board's battery markings/schematic. Matching wire colors alone is insufficient.
3. Connect it to the AB02 battery socket. Confirm the display and sensor work without USB, and that the screen turns off after 30 seconds and wakes with USER.
4. Compare displayed `VBAT` with a meter at the cell. It is an approximate voltage, **not charge percentage**. Without a cell connected, or during charging, do not interpret it as remaining capacity.
5. Below 3.50 V the title shows `CHARGE`. This is an advisory; the protected battery provides the hardware discharge protection. The firmware does not disconnect the load.
6. Reconnect USB to charge through the onboard charger. Check charging behavior and temperatures before enclosing the assembly. Do not connect USB 5 V directly to the cell.

No battery life has been measured. Estimate it from currents you measure at the battery:

```text
average mA = I_sleep
           + I_read * t_read / T_background
           + I_view * t_view_per_day / 86400
runtime in hours = usable capacity in mAh / average mA
```

| Term | Meaning | Example value (assumption, not a measurement) |
|---|---|---|
| `I_sleep` | Current with the screen off, between readings | 0.05 mA |
| `I_read`, `t_read` | Current and duration of one background reading | 40 mA, 1.6 s |
| `T_background` | `BACKGROUND_INTERVAL_MS` in seconds | 600 s |
| `I_view`, `t_view_per_day` | Current with the screen on, and seconds of use per day | 40 mA, 300 s |
| Usable capacity | Cell rating after derating | 1600 mAh of 2000 mAh |

Those example values give about 0.30 mA and 5400 hours (about 7 months). A sleep current of 1 mA instead would cut that to about 1300 hours, so measure sleep current before relying on any figure. While the bin is FULL, add the 1.5-second screen flash to `t_read`. With `ALWAYS_ON = true`, the average is simply `I_view`: 1600 mAh at 40 mA is 40 hours. Self-discharge and cold weather reduce all of these.

## 8. Mount it where you can see the screen

Use a clear-lid enclosure for this first local version. Lay out the battery, AB02, boost and small interface board before drilling. Keep the OLED facing the clear lid and uncovered by the battery or converter. Mount the sensor on the opposite face, looking down into the bin.

Measure the actual transducer diameter and spacing before cutting the two apertures. Support the HC-SR04 by its PCB; do not glue across the transducer mesh. Retain the battery with a strap or broad insulated support, away from screw tips. Secure the USB connector/board against cable loads. Close the lid without compressing the cell or wires.

The existing [printed enclosure draft](model/README.md) is optional. Its lid now has a display window, with an inside ledge for a glued 33 x 21 x 2 mm clear pane, and a small slot for reaching the USER button. Both positions are provisional: the case has no board mounts, and the display and button locations are estimates, not measurements of your board. Place your AB02 in the case, measure, and adjust the parameters before printing the lid. The pane is held against a push from outside only by its adhesive, so do not press on it. The USER button faces sideways: insert a thin wooden or plastic tool through the slot and tilt it to press the button; never use a metal paperclip near the powered board. This has not been tested on hardware. A new clear-lid box is still the simpler choice and avoids depending on the estimated case dimensions, but it also needs a way to reach the USER button.

Mount under a dry bin lid with the acoustic path clear of walls, hinges and bags. Plan screen visibility: with an under-lid installation you may need to lift the lid to read it, which changes the measurement angle. Read and calibrate with the sensor back in its operating position, or choose a mounting position visible through the bin lid. The standard HC-SR04 and drilled enclosure are not a sealed outdoor system.

## 9. Run the acceptance checks

| Check | Expected result |
|---|---|
| New firmware before calibration | Live gap; `--%` and `CALIBRATE` (on a board with no saved calibration) |
| Flat targets at 100, 300, 500 and 1000 mm | Within the larger of 10 mm or 3% as an initial bench criterion |
| Target removed or unreliable echo | `NO ECHO` (or `was FULL` while the alert is held), unknown fill; no hang |
| Target or hand nearer than 2 cm | `<2 cm`, no percentage. Many HC-SR04 modules give no echo or a false one this close; record what yours does |
| Empty / middle / full targets after calibration | About 0 / 50 / 100% |
| Fill around threshold | FULL enters at 85%, clears at 80% |
| Battery operation with USB removed | Screen and ranging work; screen turns off after 30 seconds |
| Sleep current, in series with the battery, USB removed, `ALWAYS_ON = false` | Wait until the screen has been off for 10 seconds and record it. Investigate if it is above 0.1 mA (our design target, not a specification). Use a meter range that also passes the wake-up current; a µA range can drop enough voltage to reset the board |
| Vext and boost output during sleep | Both fall to about 0 V; about 0 V on buffer pin 2 and GPIO6 |
| Boost output during a background reading | Stable near 5 V before the first trigger pulse, about 1 second after power-up |
| Button wake | 20 short presses from sleep each wake the screen; no wake-ups without a press over at least an hour |
| Background readings | With a meter or scope on Vext, one short power-up per interval (shorten `BACKGROUND_INTERVAL_MS` to test) |
| Battery measurement and button share a pin | No unexpected screen wake or calibration during an hour with `ALWAYS_ON = true` |
| Calibration survives power loss | Save, remove USB and battery for a minute, reconnect: same fill percentages, and serial prints `# calibrated=1` with your distances |
| Interrupted calibration | Cancel, time out, and disconnect power before the save prompt: the previous calibration is still used |
| Installed power rails | Stable VDD near 3.3 V, sensor supply near 5 V, no repeated resets |
| 30-minute fixed-target capture (`ALWAYS_ON = true`) | Check drift, invalid readings and outliers; investigate repeated failures |
| Enclosed and mounted | Screen readable, sensor unobstructed, wiring retained, no hot components |

Sensor timing depends on the physical board's clock, interrupts and echoes. The [reported CubeCell timer issue](https://github.com/HelTecAutomation/CubeCell-Arduino/issues/287) has not been reproduced here. Simulated time-wrap and timeout tests are useful but do not replace a fixed-target bench test; compare with a scope if readings show unexplained outliers.

## Troubleshooting

| Symptom | First checks |
|---|---|
| No screen | Press USER: the screen is normally off. Then AB02 selected, SH1107 library from CubeCell package, Vext enabled, power stable |
| `NO_ECHO` | Sensor has 5 V, common ground, buffer pinout, Echo divider, GPIO5/GPIO6 labels, flat target beyond 20 mm |
| Constant or implausible range | Wall/edge reflections, acoustic blockage, solder bridges, timing outliers |
| Good range but `--%` | Not calibrated: hold USER for 2 seconds with the screen on and follow section 6 |
| `<2 cm` / `BLOCKED?` | Bin full to the sensor, or something on or against the transducers |
| Calibration shows `Not steady` | Flat target square to the sensor, keep still, 2 cm to 4 m away |
| Changed distances in `Config.h` have no effect | A saved button calibration takes priority; recalibrate or set `USE_SAVED_CALIBRATION = false` |
| `SAVE FAILED` | Flash did not read back correctly; the previous values stay in use. Check supply voltage and try again |
| High sleep current | `ALWAYS_ON` is `false`; Vext really is 0 V; USER is not held down by the case; disconnect the boost to find the source |
| Serial output stops | Normal during sleep; set `ALWAYS_ON = true` for continuous output |
| Upload fails while asleep | Press RST on the board, then upload again |
| Works on USB but not battery | Battery polarity/voltage, connector engagement, boost wired to Vext rather than USB-only VIN |
| Reboots during measurement | Check converter startup/current, rail droop, loose wires and cell condition |
| Percentage rises as the bin empties | Verify empty gap is larger than full gap; do not reverse the calibration values |

The design and software are ready for a physical prototype. Keep the acceptance results with your build; no original firmware recovery is required to proceed.
