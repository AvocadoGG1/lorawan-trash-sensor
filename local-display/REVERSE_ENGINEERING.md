# Trash sensor: preliminary reverse engineering

Status: photo-based assessment, 2026-09-27, updated with controller photo 1158. No electrical measurements, firmware reads, or radio captures have been performed. This is not a verified wiring diagram.

Follow-up: [RECREATE_GUIDE.md](RECREATE_GUIDE.md) now provides the full recovery/build procedure, an explicitly separate bench circuit and compiled reference sketch. The user has confirmed that only photographs are available and requests the closest possible original reproduction. Exact wiring, firmware/radio and case recovery remain blocked by that evidence limit. See [VALIDATION.md](VALIDATION.md).

An estimated enclosure model and USB-C conversion plan are now in [model/README.md](model/README.md). The CAD is a new parametric concept based on the photos, with a screw lid and provisional port locations; it is not a measured reproduction. The USB-C plan retains the AB02 charging and USB serial circuitry.

## Component identification

| Assembly | Identification | Confidence and evidence |
|---|---|---|
| Distance sensor | HC-SR04 ultrasonic module | Confirmed: model name and Vcc, Trig, Echo, Gnd labels visible in 1155/1156. |
| Battery | MakerFocus lithium rechargeable pouch cell, labelled 3.7 V, 2000 mAh, 7.4 Wh | Confirmed label in 1154; actual capacity, condition, and protection circuitry not verified. |
| Power converter | Adjustable boost module, probably MT3608-based | Strong visual match: blue board, six-pin IC, inductor marked 220, diode, trim potentiometer, VIN/VOUT pads. IC marking and output voltage are unreadable. |
| Controller/radio | Heltec CubeCell; strong visual identification as Dev-Board Plus HTCC-AB02 | Photo 1158 reveals CubeCell branding, OLED, Micro USB, USER/RST buttons, RGB LED, top RF connector and long headers matching AB02. V1.0 appears printed near USB. Exact model suffix/radio band remains unverified. This supersedes the initial AB01 hypothesis. |
| Display | Integrated OLED, matching AB02's 0.96-inch 128 x 64 display | Display visible in 1158; specifications from the matching board documentation. No active display content is readable. |
| Antenna assembly | External stub antenna and bulkhead RF connector with internal cable | Visible in 1155 and 1159. Band and exact connector variant unconfirmed. |
| Enclosure | Custom FDM-printed case, removable cover, hook-and-loop mounting, two transducer openings and USB access | Directly visible. LoRa text/logo on side supports the radio hypothesis but does not establish protocol. |

Use Heltec's [HTCC-AB02 pinout](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/HTCC-AB02_PinoutDiagram.pdf), [datasheet](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/AB02.pdf), and [product page](https://heltec.org/project/htcc-ab02/) for the newly exposed board. The earlier AB01 reference is superseded. AB02 documentation specifies an ASR6502 controller with ARM Cortex-M0+ core, SX1262 LoRa radio, CP2102 USB-to-serial bridge, and lithium battery charging circuitry. These are specifications of the identified board model; the chip markings themselves are not exposed in the photo. Current stock availability was not established; check the exact revision and radio variant before acquiring a replacement.

## New evidence from 1158

- The rectangle hidden by the converter was the onboard display, not an exposed radio shield as initially inferred.
- USER and RST buttons and the Micro USB connector are visible at the lower end. The RF cable connects at the upper end and runs toward the external antenna assembly.
- Several soldered wires can now be located along the headers, but the relevant labels and complete routes remain obscured. No exact Trig/Echo GPIO assignment is justified yet.
- The radio band, LoRa versus LoRaWAN firmware, transmission interval and payload remain unknown. The display has no readable output in this still image; that alone does not establish a fault.
- The next useful operational evidence is existing screen output and USB serial output. Capture these before modifying firmware. A CP2102 enumeration would be consistent with AB02 but would not uniquely identify it.

The converter resembles the module in this [supplier's MT3608 documentation](https://shillehtek.com/blogs/shillehtek-product-manuals/mt3608-dc-dc-step-up-boost-converter-2a-adjustable-power-module-manual). Resemblance does not establish the installed IC or its voltage setting.

## Likely function

The probable application is a battery-powered bin fill monitor. Mounted with the transducers facing the contents, it measures an air gap. Firmware could send raw distance, calculated fill level, battery voltage, or some combination. None of those payload fields, the measurement schedule, or sleep behavior can be established from photographs.

The [HC-SR04 datasheet](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf) specifies a 5 V supply, a trigger pulse of at least 10 microseconds, and distance encoded as the duration of an Echo pulse. Its nominal range is 2–400 cm. It recommends more than 60 ms between measurement cycles. These are module specifications, not measurements of this unit.

An approximate distance conversion is:

    distance_cm = echo_duration_us / 58

A possible replacement algorithm, not recovered original firmware, is:

    fill_percent = clamp(100 * (empty_distance - measured_distance)
                         / (empty_distance - full_distance), 0, 100)

Here empty_distance and full_distance are calibrated from the sensor face with the lid in its operating position; empty_distance must exceed full_distance. Reject missing/out-of-range echoes before applying the formula. A single distance is a fill-height proxy, not an accurate measurement of trash volume when the surface is uneven.

## Provisional circuit architecture

Arrows below express functional hypotheses. They do not establish actual connections.

```text
3.7 V battery --> controller power circuitry --> MCU + LoRa radio --> antenna
                        |
                        +--> boost converter --> HC-SR04 Vcc (likely 5 V)

Controller GPIO, unknown ---------------------> HC-SR04 Trig
Controller GPIO, unknown <-- level interface? -- HC-SR04 Echo
Common ground -------------------------------- HC-SR04 Gnd

USB --> controller USB interface / possible charging circuitry
```

The boost input may come directly from the battery or from a switched/regulator output on the controller. Whether the sensor supply is switched is especially important for battery life. USB charging is plausible for the suspected board, but its routing in this assembly remains unverified.

The HC-SR04 end of each wire is labelled. Photo 1158 exposes some controller landing locations, but not enough labels and continuous wire routes to assign the nets. Wire colors cannot establish their destinations.

| Net | Known endpoint | What remains to establish |
|---|---|---|
| Sensor supply | HC-SR04 Vcc | Connection to boost output; actual operating voltage |
| Trigger | HC-SR04 Trig | Controller pad/GPIO |
| Echo | HC-SR04 Echo | Controller pad/GPIO; any divider or level shifter |
| Ground | HC-SR04 Gnd | Continuity to controller, converter and battery return |
| Boost input | VIN+ / VIN- pads | Battery vs controller supply; any switching |
| Boost output | VOUT+ / VOUT- pads | Loads and voltage |
| Battery | Two cell leads | Connector polarity and controller input |

The standard HC-SR04 Echo output uses 5 V logic. [Adafruit's sensor guide](https://learn.adafruit.com/ultrasonic-sonar-distance-sensors/pinouts) documents voltage reduction for a 3 V controller. The photos do not resolve whether this build includes it. Trace the Echo path and verify the controller's input limits before copying the wiring. A divider for a replacement must satisfy both maximum input voltage and the receiving GPIO's high-level threshold.

## Next inspection and measurements

1. **Controller identification substantially completed by 1158.** The visual match is HTCC-AB02. If further disassembly is needed for wiring, disconnect battery and USB first; obtain close-ups of the occupied header pads and any underside model/band marking. Keep the pouch cell clear of solder joints and tools.
2. **Trace connections with power disconnected.** Use continuity/resistance measurements to fill the table above. Record actual PCB labels, not assumed Arduino pin numbers. Check for resistors or a small level shifter in the Echo path. Do not use continuity mode on a powered unit.
3. **Measure the power rails.** With components secured and the unit powered normally, measure battery, converter VIN/VOUT, sensor Vcc, and controller supply relative to their grounds. Record readings without adjusting the trim potentiometer. A sleeping unit may briefly power the sensor; a meter may miss this.
4. **Observe existing USB behavior.** Record device identity and any serial output before changing firmware. After confirming the USB interface, passively capture boot/ranging/radio logs if available. Do not send configuration commands or upload a test sketch yet; the original application may contain calibration and network credentials. Opening a serial port may reset some boards.
5. **Observe distance timing.** If an appropriately rated oscilloscope or logic analyzer is available, observe Trig and Echo with a flat target at known distances. This establishes sample interval, pulse behavior, and whether supply power is switched. Verify signal voltage before attaching a logic analyzer.
6. **Identify the radio system.** Use existing gateway/network records if available, otherwise obtain a receive-only radio capture with suitable equipment. Determine band, LoRa settings, packet timing, and packet format. The enclosure logo cannot distinguish raw LoRa from LoRaWAN or identify a network provider. Keep the antenna attached when operating the transmitter.
7. **Decide recovery vs replacement.** Once the board is identified, investigate its supported non-destructive flash read/debug path. Firmware readout may be protected or unavailable; do not erase/unlock the device to obtain a backup. A binary backup, if possible, is not the original source code. A functional replacement can be written independently, but compatibility with an existing network needs its protocol and provisioning details.

## Evidence still needed

- Any underside model/band marking and close-ups of occupied controller pads; 1158 already provides a strong AB02 identification.
- GPIO destinations of Trig and Echo, and measured converter output.
- Whether it currently works and where readings previously appeared.
- Any firmware files, gateway information, or serial logs already available to the owner.
- Case dimensions, hole spacing and mounting details if reproducing the enclosure.
- Desired outcome: equivalent new sensor, compatibility with the existing backend, repair, or firmware/protocol recovery.

## Supplied photo index

The six supplied photos are in [`recovery/photos/`](recovery/photos/). EXIF data was stripped; the image data is unchanged.

- [`cover-and-mount.jpg`](recovery/photos/cover-and-mount.jpg): cover, hook-and-loop mounting, antenna stub.
- [`battery-label-and-converter.jpg`](recovery/photos/battery-label-and-converter.jpg): battery label and converter above obscured controller.
- [`hc-sr04-rear-and-wiring.jpg`](recovery/photos/hc-sr04-rear-and-wiring.jpg): rear of HC-SR04, wiring, RF connector and partially exposed controller.
- [`sensor-face-and-header.jpg`](recovery/photos/sensor-face-and-header.jpg): sensor face and labelled header.
- [`lora-marking-and-usb.jpg`](recovery/photos/lora-marking-and-usb.jpg): LoRa marking, antenna and USB opening.
- [`controller-and-display.jpg`](recovery/photos/controller-and-display.jpg): exposed CubeCell controller and display, supporting HTCC-AB02 identification.
