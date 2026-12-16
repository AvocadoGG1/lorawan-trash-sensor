# Original-device recovery worksheet

Status: every blank below is UNKNOWN. Photos only were available on 2026-09-27.
Do not substitute the reference sketch's chosen pins for measurements.

## Identification

- Controller exact model / revision / radio suffix:
- Antenna marking, connector type, and band:
- Converter IC top marking:
- Battery size, part number, connector pitch and measured polarity:
- Original app, gateway, installer, firmware filename or source repository:

## Unpowered net tracing

Disconnect battery and USB. Record resistance and intermediate parts, not just a beep.

| From | To: exact PCB label | Resistance | Intermediate component | Evidence/photo |
|---|---|---|---|---|
| HC-SR04 Vcc | | | | |
| HC-SR04 Trig | | | | |
| HC-SR04 Echo | | | | |
| HC-SR04 Gnd | | | | |
| Boost VIN+ | | | | |
| Boost VIN- | | | | |
| Boost VOUT+ | | | | |
| Boost VOUT- | | | | |
| Battery + | | | | |
| Battery - | | | | |

## Powered observations

No trim adjustment or firmware upload before recording original behavior.

| Quantity | Idle | Measuring | Transmitting | Instrument / notes |
|---|---|---|---|---|
| Battery voltage | | | | |
| Controller VDD | | | | |
| Controller Vext | | | | |
| Boost VIN | | | | |
| Boost VOUT / HC-SR04 Vcc | | | | |
| Echo high at sensor | | | | |
| Echo high at MCU | | | | |
| Complete-device battery current | | | | |

For current, use a suitable meter in SERIES with the load; never place its current input across the cell. A scope or logger may be needed for short peaks.

## Behavioral capture

- USB VID/PID and COM port:
- Serial baud / framing / timestamped raw log path:
- Display text at boot / idle / measurement / error:
- Trig high duration / spacing / burst count:
- Echo duration at 100 / 300 / 500 / 1000 mm:
- Sampling interval / transmit interval:
- Sensor supply switched? Which control net?
- Radio: raw LoRa or LoRaWAN, evidence:
- Frequency / bandwidth / SF / coding rate / sync word / IQ / CRC:
- Packet bytes and corresponding known target distances:
- Credentials / session parameters: store privately, not in a public report.

## Mechanical dimensions (mm)

- Case outside width / length / height; wall / floor thickness:
- Sensor can OD / spacing / front projection / PCB hole centers:
- PCB dimensions, mounting method and coordinates:
- Battery dimensions and free clearance:
- Antenna hole diameter / center / connector flat / nut envelope:
- Micro USB opening width / height / center / cable bend space:
- Lid thickness / overlap / rails / latch geometry / clearances:
- Orientation and distance from sensor face to empty / full surfaces:

## Replica acceptance record

Record original and replica side by side; a blank is not a pass.

| Check | Original | Replica | Pass / evidence |
|---|---|---|---|
| BOM and wiring match | | | |
| Rail voltages and logic levels | | | |
| 100 / 300 / 500 / 1000 mm target readings | | | |
| No echo / blocked face behavior | | | |
| Empty / half / full calibration | | | |
| Radio payload / interval / receiver acceptance | | | |
| Current: sleep / measure / TX | | | |
| Mechanical closure and retention | | | |
| Charging behavior and temperature | | | |
