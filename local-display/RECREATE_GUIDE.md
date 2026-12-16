# Recreate the photographed trash sensor

**Superseded build path:** you subsequently clarified that functional similarity is enough and selected local display only. Use [LOCAL_BUILD_GUIDE.md](LOCAL_BUILD_GUIDE.md) and `firmware/LocalFillSensor` for the current implementation. This document preserves the earlier original-design investigation; its original-firmware gaps do not block the new local build.

Prepared 2026-09-27. **Goal: reproduce the original as closely as the evidence allows.**

The hardware is substantially identifiable. An exact working clone is **not yet recoverable from the six photographs alone**: the original program, RF configuration, signal-pin destinations, power routing, and measured enclosure geometry are missing. This guide takes the reconstruction to that boundary and supplies a buildable bench reference for testing newly assembled hardware. It does not call that reference the original firmware.

## 1. Understand what you are copying

The likely device measures the gap between a bin lid and its contents using ultrasound, then reports information by LoRa radio. Air gap can be converted to fill height. The photos establish the presence of the sensor and radio hardware; they do not establish the original payload, algorithm, reporting schedule, or use of LoRaWAN.

| Part | Quantity | Match to original | Selection details |
|---|---:|---|---|
| Heltec CubeCell Dev-Board Plus HTCC-AB02 | 1 | Strong visual identification in photo 1158 | ASR6502 family, onboard display and Micro USB. Match revision and radio suffix if they become available. AB01, AB02S (GPS), and ESP32 LoRa boards are not interchangeable replicas. |
| HC-SR04 ultrasonic module | 1 | Model and pin labels visible | Standard 5 V module. Preserve its four signal names, regardless of wire color. |
| Adjustable boost converter | 1 | Visible; likely MT3608 module | IC identity is not legible. Match board layout if possible; measure output before attaching electronics. A similar converter is a substitution until confirmed. |
| MakerFocus single-cell lithium pouch battery | 1 | Label: 3.7 V, 2000 mAh, 7.4 Wh | Actual dimensions, protection, connector and charge rating unknown. Use verified polarity and a suitable protected cell for a new build. |
| Antenna plus internal RF pigtail and bulkhead | 1 set | Visible | Verify the board connector and bulkhead mating pair, center contacts, band and antenna rating. Do not infer band from antenna length. |
| Printed body and removable lid | 1 set | Original shape visible | Existing CAD is a draft, with a different closure. See step 8. |
| Wire, insulation, board retention, hook-and-loop mounting | As needed | Visible construction | Match measured layout when available; prevent the converter underside touching the display or solder joints. |
| Echo level interface | As measured | Unresolved | Not visible well enough to confirm or exclude. The bench reference below adds a resistor divider; that is a documented design change. |

Obtain the AB02 rather than silently substituting another controller. Availability and price were not established. Manufacturer sources describe both low-band and high-band AB02 variants; the photographs do not distinguish them. [AB02 datasheet](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/AB02.pdf), [product page](https://heltec.org/project/htcc-ab02/).

Tools for a physical build: soldering equipment, multimeter, calipers, USB data cable, regulated/current-limited 5 V supply, and access to a printer or enclosure service. A scope or logic analyzer and a suitable radio receiver become necessary for recovering timing and protocol when the original is available.

## 2. Preserve the evidence

Keep the original six JPEGs unchanged. Their index is in [REVERSE_ENGINEERING.md](REVERSE_ENGINEERING.md). The report [recovery/EVIDENCE_MANIFEST.json](recovery/EVIDENCE_MANIFEST.json) records SHA-256 hashes. Record any new findings in [MEASUREMENT_SHEET.md](recovery/MEASUREMENT_SHEET.md).

If the device becomes available, first capture its existing behavior. Do not upload the supplied sketch to the original: uploading replaces its application and may destroy the only accessible copy of calibration or provisioning. The fact that an Arduino upload tool exists does not establish that firmware readback is supported. The installed ASR650x upload recipe writes a `.cyacd` application; it is not a verified backup procedure. An ESP32 `esptool` recipe does not apply to this ASR6502 board.

A manufacturer's example firmware archive is not evidence of this sensor's original application. Recovery requires the owner's source/binary, supported non-destructive readback, or enough behavioral captures to implement a compatible replacement. A readout protection/unlock operation may erase the device and must not be treated as backup.

The [public-source investigation](recovery/SOURCE_SEARCH.md) found related CubeCell ultrasonic code, but its documented AB01 hardware and inconsistent configuration template do not establish a match to this AB02 device. Do not import its GPIO assignments or network format as recovered facts.

## 3. Recover the wiring before calling it a replica

Disconnect USB and battery before continuity testing. Trace each sensor terminal to a **printed board label** and record resistance and intermediate parts. Then trace all four boost pads and both battery leads. The worksheet provides every required net.

| Connection | Evidence today | What remains unknown |
|---|---|---|
| HC-SR04 Vcc wire | Orange/red wire at the labelled sensor terminal | Converter-to-sensor route is strongly suggested but not fully verified |
| HC-SR04 Trig wire | Orange/red wire at the labelled sensor terminal | Actual AB02 GPIO |
| HC-SR04 Echo wire | Dark wire at the labelled sensor terminal | Actual AB02 GPIO and level interface |
| HC-SR04 Gnd wire | Dark wire at the labelled sensor terminal | Full common-ground route |
| Boost VIN pair | Pad labels and soldered wires visible | Battery, VDD, or Vext source; switching behavior |
| Boost VOUT pair | Pad labels and soldered wires visible | Actual voltage and all loads |
| Battery leads | Cell and leads visible | Exact connection and polarity at the controller |
| RF cable | Board-end connection and bulkhead visible | Band and exact connector variants |

Do not assign GPIOs by counting partially hidden solder joints or by matching wire colors. Two orange wires have different functions. Also distinguish the physical ASR6502 package pin number from the board's GPIO label and Arduino constant.

The manufacturer's [AB02 pin map](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/HTCC-AB02_PinoutDiagram.pdf) and [board schematic](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/HTCC-AB02_SchematicDiagram.pdf) resolve the board itself, not these external wires. VDD is 3.3 V; Vext is switched 3.3 V, enabled by a low control signal. Neither is a 5 V sensor supply. The schematic's small onboard OLED boost circuit is distinct from the large blue add-on converter in the photos.

## 4. Reconstruct and check power

**Original-copy path:** use measured wiring and voltages from step 3; no definitive original power netlist is available yet. Keep Micro USB and onboard charging for closest fidelity. USB-C remains an optional alteration described in [model/README.md](model/README.md).

**Bench substitute while the original is unavailable:** power the new AB02 through Micro USB and the HC-SR04 from a separate regulated 5.0 V supply, with common ground. Initially leave the lithium battery and boost converter out. This separates basic ranging verification from the unresolved battery circuit.

1. With power removed, inspect wiring and check for shorts.
2. Measure the regulated sensor supply before connecting the HC-SR04. Target 5.0 V; use a controlled bench supply rather than an unadjusted boost module.
3. Power the AB02 and confirm VDD is approximately 3.3 V.
4. Join the supply grounds. Do not connect the separate 5 V supply to VDD or Vext.
5. Connect sensor power and the signal interface below. Both systems must be powered during tests; disconnect the signal wires before leaving only the sensor powered, to avoid feeding an unpowered controller through Echo.
6. After basic ranging passes, test the boost separately from a supply simulating the cell. Adjust to 5.0 V with sensor disconnected, then recheck under sensor load. A photographed trim position cannot specify its setting.
7. A **new battery substitute circuit**, if required, can split a verified protected cell output to the AB02 battery input and to a switched boost input, with boost output powering only the sensor. Match connector polarity and charger/cell ratings. This is a different, continuously powered sensor architecture unless a tested power switch is added; it is not evidence of the original route.
8. Test the complete load over the intended cell operating range. A branch wired directly to the cell is not automatically protected by circuitry on the AB02. Verify cell protection and low-voltage behavior before an unattended battery test.

Do not infer months of battery life from the MCU's sleep specification. An always-on sensor, boost, or OLED can dominate consumption. Measure total current at the battery for every operating state. For example, 2000 mAh / 20 mA = 100 hours ideally; conversion loss, usable capacity and cutoff reduce that. Those numbers illustrate the calculation and are not measurements of this device.

## 5. Wire the optional reference measurement circuit

This is a **new, explicit wiring choice for a new AB02**, not recovered original wiring. It is included so the components can be exercised without inventing hidden connections in the photos.

| From | To |
|---|---|
| Regulated 5.0 V | HC-SR04 Vcc |
| Supply ground | HC-SR04 Gnd and AB02 GND |
| AB02 GPIO5 (header label `5`) | HC-SR04 Trig |
| HC-SR04 Echo | 10 kohm, 1% resistor, then divider junction |
| Divider junction | AB02 GPIO6 (header label `6`) |
| Divider junction | 15 kohm, 1% resistor, then GND |

```text
HC-SR04 Echo ---- 10k ----+---- AB02 GPIO6 (input)
                        |
                       15k
                        |
                       GND

AB02 GPIO5 ------------------ HC-SR04 Trig
regulated 5.0 V -------------- HC-SR04 Vcc
common GND ------------------ HC-SR04 Gnd
```

The divider gives nominally 3.0 V for a 5.0 V Echo: `5 * 15 / (10 + 15)`. At 5.25 V with worst-case 1% resistor ratio it is approximately 3.18 V. Verify the actual high level against the controller's specified input limits and threshold. Never connect a standard 5 V Echo directly just because no divider is visible in a photo. [Adafruit's HC-SR04 voltage-interface guidance](https://learn.adafruit.com/ultrasonic-sonar-distance-sensors/pinouts).

The direct 3.3 V trigger is a bench assumption that must be checked on the selected module. If it is not recognized, use a suitable 3.3 V-to-5 V unidirectional logic buffer and record this further departure from the original. GPIO5/GPIO6 are available GPIO choices in the installed AB02 variant; use the named constants in code, not integer literals `5` and `6`.

## 6. Build the supplied reference firmware

Source: [PhotoReference.ino](firmware/PhotoReference/PhotoReference.ino). **This is new diagnostic code, not recovered code.** It displays distance and a calibrated fill-height estimate, prints CSV at 115200 baud, and does not initialize or transmit with the radio. It leaves the display and controller awake; it is not a low-power production implementation.

1. Install Arduino IDE or Arduino CLI and Heltec's CubeCell board package. The installation reference provides the package URL: [Heltec Boards Manager installation](https://docs.heltec.org/en/node/asr650x/asr650x_general_docs/quick_start/cubecell-use-arduino-board-manager.html).
2. Use CubeCell framework **1.5.0**, the version checked here, and select **CubeCell-Board Plus (HTCC-AB02)**. Do not select AB02S.
3. Open `firmware/PhotoReference/PhotoReference.ino`. Set `EMPTY_MM` and `FULL_MM` after calibration; supplied 1000 mm and 100 mm values are examples. Keep the new GPIO5/GPIO6 wiring or change both code and wiring together.
4. Compile first. From this repository root in PowerShell:

```powershell
arduino-cli core update-index --additional-urls https://github.com/HelTecAutomation/CubeCell-Arduino/releases/download/V1.5.0/package_CubeCell_index.json
arduino-cli core install CubeCell:CubeCell@1.5.0 --additional-urls https://github.com/HelTecAutomation/CubeCell-Arduino/releases/download/V1.5.0/package_CubeCell_index.json
arduino-cli compile --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --build-path build/PhotoReference firmware/PhotoReference
```

The first two commands are only needed when setting up the package. The included `DISPLAY` library supplies `HT_SH1107Wire.h`; do not install an unrelated SSD1306 library to fix an AB02 display issue.

Use `--build-path` as shown: this retains the board package's `.cyacd` upload file. A generic `--output-dir` export in the checked CLI version copied ELF/HEX/MAP files but omitted `.cyacd`. Confirm `build/PhotoReference` contains a nonempty `.cyacd` before upload. Its default region-bearing filename is a build setting, not evidence of the original radio region; this reference does not transmit.

5. Connect a **new replacement board** with a data cable. Find its port with `arduino-cli board list`. If needed, use the CP210x driver linked in [Heltec's quick start](https://docs.heltec.org/en/node/asr650x/asr650x_general_docs/quick_start/index.html).
6. Upload only to the replacement board. Replace `COM7` below with its actual port:

```powershell
arduino-cli upload --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --port COM7 --build-path build/PhotoReference firmware/PhotoReference
arduino-cli monitor --port COM7 --config baudrate=115200
```

7. Expect an identification line stating this is the bench reference and CSV columns `sequence,distance_mm,fill_percent,valid_samples,status`. A missing/failed echo is `-1,-1` and `INVALID`, not 100% full.

Implementation choices: five readings per report, at least 70 ms after each reading, a median requiring three valid readings, and a two-second report schedule. All Echo waits have a 30 ms timeout. These are new choices. The sensor's [published timing](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf) supports a trigger of at least 10 microseconds, nominal 2–400 cm range, and greater than 60 ms between measurement cycles.

The local 1.5.0 ASR650x `pulseIn()` implementation changes the pin mode and waits indefinitely for an asserted Echo to end. The reference avoids it and keeps Echo as an input. Source locations and validation scope are in [VALIDATION.md](VALIDATION.md).

## 7. Calibrate and test before enclosing

1. Aim perpendicular to a large flat target. Measure from the sensor face, not the rear of the case.
2. Test 100, 300, 500 and 1000 mm. Record raw results over at least 20 reports at each distance. An initial bench acceptance target is within the larger of 10 mm or 3%; this is our test criterion, not an original-device specification.
3. Point away from a usable target and test obstructed/poor echoes. The display must show unknown when fewer than three valid samples remain. A timeout is not proof that the bin is empty or full.
4. Install in the intended orientation and measure the empty-bin distance. Set `EMPTY_MM` to that value.
5. Put a flat target at the intended maximum fill line and set `FULL_MM` to its distance. Keep it at least 20 mm away, preferably with additional margin based on actual tests. `EMPTY_MM` must exceed `FULL_MM`.
6. Recompile and re-upload to the replacement. Check empty, midway in height, and full targets produce about 0%, 50%, and 100%.
7. Test actual trash shapes and bin walls. A single ultrasonic measurement estimates local fill height, not the volume of irregular contents. The original may use a different filter or calibration.
8. Run an extended fixed-target capture and inspect invalid readings and outliers. A [vendor issue reports occasional backward `micros()` readings](https://github.com/HelTecAutomation/CubeCell-Arduino/issues/287); applicability to this hardware/core remains unverified. Check pulse duration against an independent instrument before relying on the reference firmware's timing accuracy.

```text
fill_percent = clamp(100 * (empty_mm - measured_mm)
                         / (empty_mm - full_mm), 0, 100)
```

With the example calibration: 1000 mm -> 0%; 550 mm -> 50%; 100 mm -> 100%. A valid 50 mm measurement clamps to 100%; an invalid measurement stays unknown.

## 8. Recreate the enclosure and assembly

The photographs show a printed body, removable cover, transducer apertures, internal component retention, side RF bulkhead, Micro USB access and hook-and-loop mounting. The cover retention geometry is not fully exposed or dimensioned.

The supplied [OpenSCAD model](model/trash_sensor_enclosure.scad) is **80 x 86 x 32 mm by design estimate**, with a screw-fastened lid. It is not a reconstruction of the original closure, and no validated electronics mounts are included. Prefer `body_micro_usb.stl` for the connector style shown in the original; the USB-C body is an optional modification.

1. When hardware is available, measure the sensor cans, spacing, PCB, battery, connectors and wiring bend envelopes. Use the worksheet.
2. Download the manufacturer's AB02 CAD reference if needed: [official resource directory with DWG and STL](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/). These describe the board, not the original trash-sensor case.
3. Adjust the SCAD dimensions and port positions. For exact appearance, recover the cover rails/latch dimensions before replacing the provisional screw closure.
4. Print a small sensor/connector fit coupon first. Nominal HC-SR04 dimensions are insufficient to guarantee a particular clone fits.
5. Add measured PCB supports and a retained battery pocket/strap. Support electronics on insulated surfaces; keep the pouch cell away from screw tips, sharp edges and concentrated pressure.
6. Install the sensor with its two faces clear of the case. Do not glue or seal across the acoustic openings.
7. Secure the RF bulkhead, attach the internal cable with strain relief, and install an antenna matched to the final board/band.
8. Secure and insulate the converter. Route wiring clear of the cover closure. Retain the board and USB connector against cable forces.
9. Close the case without forcing it, then repeat ranging and charging checks. Add hook-and-loop mounting as shown, and recalibrate in the final bin position.

The draft mesh has been checked for topology and nominal dimensions, not printed fit. This open-transducer case is not validated for wet, corrosive, or outdoor service. A sealed ultrasonic sensor would be a redesign.

## 9. Recover wireless behavior rather than guessing it

The LoRa marking does not identify LoRaWAN, an app, frequency, spreading factor, payload, or keys. No radio firmware is included as an alleged original, and no RF transmissions were performed.

If original software or the device becomes available:

1. Collect existing source, firmware binaries, installer notes, device identifiers and gateway records first.
2. Capture passive USB output and screen behavior before changing settings. Start with a common baud such as 115200 8N1, but treat it as a trial, not a recovered value. Opening a port can toggle auto-boot/reset lines; document resets. No output does not mean no firmware.
3. Identify radio band from markings or hardware records. Keep the appropriate antenna fitted during normal operation.
4. Capture packet timing and known-distance pairs using existing gateway logs or receive-only equipment. A generic LoRa receiver must have compatible physical-layer settings to decode a packet; it is not a universal packet sniffer.
5. For raw LoRa, recover frequency, bandwidth, spreading factor, coding rate, preamble, sync word, header mode, CRC and IQ settings, plus payload length, byte order, scaling and any counters/checksum.
6. For LoRaWAN, recover region/channel plan, activation method, device identity, owner-controlled provisioning, application port and payload decoder. Re-provision a replacement with its own identity; copying an active identity can cause counter/session conflicts. LoRaWAN application payloads cannot be reconstructed from ciphertext without the relevant owner-controlled keys or server-side decoded records. [LoRa Alliance specifications](https://resources.lora-alliance.org/technical-specifications).
7. Compare original and replica against the same receiver: known targets, missing echoes, boot, battery changes, reporting interval and packet fields. Only then call the wireless behavior compatible.

New firmware can implement a similar product, but it cannot prove the original behavior without observations. Even a decoded sample payload does not reveal every calibration, retry or low-power rule.

## 10. What counts as finished

For an **exact reconstruction**, the following must all have evidence: component variants, complete external netlist, voltages/level interface, firmware or behavioral equivalence, radio/backend compatibility, calibrated ranging, measured power behavior and physical fit. The worksheet records these independently.

Current delivery provides the photo-based identification, manufacturer references, assembly procedure, explicit alternative bench wiring, compilable reference measurement firmware, and draft enclosure. It does **not** provide recovered original firmware, verified original GPIOs, original radio configuration, a measured case, or a physically tested clone.

With photos as the only available evidence, the exact-original path stops at steps 3 and 9. A new build can proceed through the explicitly labeled bench-reference path, but finishing it would demonstrate a functional substitute rather than recover the original design in full.
