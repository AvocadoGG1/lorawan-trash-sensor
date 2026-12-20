# Rev A sensor pilot review

This is the working triage for the 14 open issues. The reviewed baseline is `c7f3626daeb2cf536966716731272db6d8f312b2`. Measurements, permissions and hardware outcomes are pending unless evidence is recorded below.

| Priority | Issue | Status and next evidence |
| --- | --- | --- |
| 1 | [#1 Enclosure fit][1] | CAD reviewed. The specified probe and round clamp are incompatible on paper. Confirm the part in hand and prototype a compatible mount. |
| 2 | [#2 PCB and BOM][2] | Desktop review found charge-path and thermal blockers. Resolve these and obtain PCB reviewer sign-off before ordering. |
| 2 | [#4 Prototype batch][4] | Fabrication baseline identified. Owner waits for #1/#2 disposition before requesting quotes or placing an order. |
| 3 | [#3 Site and LoRaWAN][3] | Mount and network decision criteria drafted. Owner supplies location, permitted attachment, power/backhaul options and packet evidence. |
| 4 | [#5 Bench acceptance][5] | Checklist ready. Owner records results on the first assembled board. |
| 4 | [#6 Field acceptance][6] | One-unit plan and proposed thresholds ready. Depends on #1, #3 and #5 and owner authorization. |
| 4 | [#7 Probe and temperature][7] | Vendor protocol reviewed. Actual cable mapping and compensation require UART capture and fixed-target measurements. |
| 4 | [#8 Closed lid ambiguity][8] | Options and decision criteria recorded. Requires labeled trials with real lid and near-height trash. |
| 4 | [#13 Spray ingress][13] | Procedure ready. Requires printed, sealed enclosure in its mounted orientation. |
| 4 | [#14 Solar heating][14] | Procedure ready. Requires a matched pair of temperature logs and pack limits. |
| Software | [#11 Decoder, parser and CI][11] | Repository tests and workflow added. GitHub PR verification remains open. |
| Software | [#12 Calibration tooling][12] | Offline CLI, examples and tests added. Live downlink and persistence checks are part of #5. |
| Software | [#9 Network listener][9] | TTN, ChirpStack v4 and Helium Router-format adapters and offline fixtures added. Verify the selected LNS export on real traffic in #3/#5. |
| Software | [#10 History and alerts][10] | SQLite, local alert state and fill chart added. Owner selects a delivery channel after reviewing replay and pilot thresholds. |

## 1. Enclosure v3

**Probe fit blocker.** V3 assumes a 22 mm cylindrical probe in a 22.4 mm clamp bore. DFRobot's current SEN0311 product photo shows a rectangular twin-transducer housing with screw ears. Its dimensional drawing gives an overall width of 84.6 ± 0.5 mm, body width of 63.6 ± 0.5 mm, ear spacing of 72.6 ± 0.4 mm and holes of Ø3.2 ± 0.1 mm. A bore change alone cannot fit this housing. Confirm the SKU and revision in hand. If it matches the drawing, use a bracket supporting both ears and validate cable exit, beam clearance, sunshade coverage and mounting strength before releasing new prints. [DFRobot product photo](https://www.dfrobot.com/product-1935.html) · [DFRobot dimensional drawing](https://media.digikey.com/pdf/Data%20Sheets/DFRobot%20PDFs/SEN0311_Web.pdf#page=3)

The OpenSCAD board size (66 × 40 × 1.6 mm), four standoff coordinates and SMA axis (6, 27 mm in KiCad coordinates) match the Rev A source. The bottom of the PCB sits 8 mm above the exterior floor. Case interior is 94 × 82 × 24 mm. V3 has a 12.7 mm PG7 opening and a 2 mm lid cord in a nominal 2.2 × 1.5 mm groove. Closing to the rim gives about 25% nominal cord compression before print tolerances. The 69 × 37 × 18 mm battery envelope matches the listed pack dimensions. It has about 1.8 mm nominal clearance to the rear interior wall and 6 mm to the lid, before leads and retention. [Adafruit 354 specifications](https://www.adafruit.com/product/354)

| Interface | Record on the first print |
| --- | --- |
| Probe and mount | Measure housing size, ear pitch and hole size, face protrusion, cable OD and bend radius. For a cylindrical alternate, measure grip diameter and straight length against the 14 mm clamp. Check that the selected mount retains the probe and the beam clears the enclosure, bracket and bin wall. |
| PG7 and wires | Measure actual gland thread, seal, nut and cable OD. Check nut tool access against the battery and wiring bay, cable pull relief, a drip loop, and any route needed for solar leads. A single round gland currently serves the probe only unless a multi-cable seal or separate feedthrough is validated. |
| SMA | Model-derived panel stack from connector shoulder to outer floor is 6.33 mm, versus 7.5 mm max panel in the connector drawing. Measure assembled thread protrusion with the 6 × 1.5 mm O-ring, washer and nut. Verify nut engages, seal compresses, and antenna seats and swivels without lifting or twisting the PCB. [Amphenol drawing](https://www.amphenolrf.com/en-us/assets/file/4065786465/) |
| Board and battery | Confirm all four standoffs, screw lengths, actual J1/J4/J6/J7 access, battery lead reach and insulation. Check charge and debug access with service cables plugged in. Verify positive battery retention in the installed orientation and during service. |
| Lid and mount | Check continuous gasket contact, cord joint, rim flatness and blind boss depth. Verify both hose-clamp slots accept the chosen band and the V saddle seats on the measured pole, or confirm wall fastener and tool access. The mount hangs the box from the lid. Establish how the box is supported while opening it for lid-off charging. Record loaded joint behavior, sunshade clearance and bin lid swing. |

Use a bracket coupon or dimensional case for the first fit check. Use the STEP board or a drill-pattern mock-up and take photos with a scale. Repeat the standoff, SMA, connector access and cable routing checks on the populated PCB. Release geometry depends on the actual probe and fit measurements.

## 2. PCB, BOM and prototype release

| Area | Desktop finding and disposition |
| --- | --- |
| Battery and charging | **Release blocker.** Q1 has source on the charger BAT node, drain on pack positive and a ground-referenced gate. With USB or solar present, BAT can rise and turn Q1 on even with a reversed pack. The released schematic annotation still claims Q1 blocks a reversed plug. Resolve reverse-pack behavior with the charger present, correct the annotation at the next fabrication baseline and confirm the keyed harness and pack polarity before connection. [TI BQ24074 datasheet](https://www.ti.com/lit/ds/symlink/bq24074.pdf) · [Analog Devices charger protection note](https://www.analog.com/en/resources/app-notes/an-171.html) |
| Cell temperature and charge timers | **Release blocker.** TH1 is soldered to the PCB at (48, 38.6) while the pack sits in its own bay. Establish a measured cell-to-thermistor thermal response or change to a pack-coupled NTC. Confirm trip temperatures against the pack's allowed charging range. Fitted R7 grounds TMR and disables the precharge and fast-charge safety timers. Decide whether to leave R7 open for the default timers or choose a programmed interval based on the pack and solar charging profile. [TI BQ24074 datasheet](https://www.ti.com/lit/ds/symlink/bq24074.pdf) |
| Input and rails | EN2 is low and EN1 is fed from VIN_CHG through 100 kΩ/200 kΩ, so the intended operating mode is USB500 for either input. R5's ILIM setting does not set USB500 current. Confirm USB current budget, Schottky drop and VIN-DPM headroom across USB cables and the selected solar I–V curve, and evaluate the charger temperature at worst input voltage. MCP1700's 250 mA rating and dropout require checking at low battery with radio TX, sensor activity and any added Qwiic load. [TI BQ24074 datasheet](https://www.ti.com/lit/ds/symlink/bq24074.pdf) · [Microchip MCP1700](https://www.microchip.com/en-us/product/MCP1700) |
| Probe and connectors | J4 nets go from module UART1 TX through R13 to probe RX, and from probe TX through R14 to UART1 RX. Probe RX is a mode-select input and the probe TX is a 9600 8N1 output. Confirm cable colors on the actual unit, terminal numbering, logic levels, and rail-off leakage. Check J3 pack polarity at the keyed connector against pin 1 GND / pin 2 positive. [DFRobot protocol](https://wiki.dfrobot.com/sen0311/docs/21651) |
| Radio, programming | RF path is U4 RF pin → matching footprint (0 Ω series, shunt C13/C14 DNP) → bottom-side J9. Ask the board reviewer to check SMA return path and transition, RF geometry against the actual fabrication stackup, module variant and antenna choice. Validate J6 UART2 and J7 SWD pin 1 orientation, boot/reset paths and enclosure access. J6 VCC is disconnected. [RAK3172 interfaces](https://docs.rakwireless.com/product-categories/wisduo/rak3172-module/interface-access/) |
| Critical BOM | Confirm availability for the exact U4 high-band variant and U1 RGT exposed-pad package. Cross-check U2 TT, U3 DBV, U5 SOIC and J1 power-only pin assignments, J4 Phoenix 3.5 mm pitch, J9 drawing, and the Adafruit pack. Murata lists TH1 as NRND. The listed replacement NCU18XH103F60RB is a candidate if TH1 stays on the board, subject to checking the full resistance curve and trip thresholds. [Murata candidate specifications](https://ds.murata.com/simsurfing/ntcthermistor.html?partnumbers=NCU18XH103F60RB) |

DigiKey catalog pages list stock for the exact U1 and J1 and a listing for the high-band U4 without an I-PEX connector. The U3 DBVR snapshot showed no stock. Check the DBVT packaging option with the assembler and confirm actual quote-time quantity, lead time and approved substitutions. [U1](https://www.digikey.com/en/products/detail/texas-instruments/BQ24074RGTR/2047269) · [J1](https://www.digikey.com/en/products/detail/gct/USB4125-GF-A/13547388) · [U4](https://www.digikey.com/en/products/detail/rakwireless-technology-limited/RAK3172-9-SM-NI/17138034) · [U3](https://www.digikey.com/en/products/detail/texas-instruments/TPS22917DBVR/8539916)

Fabrication files are under [hardware/fab](../hardware/fab); the copper, silkscreen and schematic outputs were updated in PR #32 (`e805c37`), and the loose Gerber/drill files and BOM (with verified LCSC part numbers for SMT parts) are synced so `python tools/check_fab.py` passes with zero errors in CI. The 12 ZIP entries pass CRC and match the loose files after normalizing line endings. The BOM matches the generator's MPNs, footprints and DNP flags. The placement file covers all 54 fitted references plus three fiducials. J9 is bottom-side. C13, C14 and J8 are DNP.

KiCad 10 ERC and DRC returned zero reported errors or warnings under the project rules, with zero unconnected pads in DRC. The project excludes library footprint mismatch and missing courtyard checks. The probe, battery path and mechanical fit findings still require a release decision.

Review the Gerber profile and PTH/NPTH drills, assembly side and rotations against the board views, and package pin 1 before quoting. Exclude external battery, probe, antenna, gland and programming cable from supplier assembly inputs. Confirm which through-hole parts the shop will place. Record the released commit, order quantity, bare PCB versus assembly split, quoted cost/lead time, and arrival date. If a circuit change is agreed, edit `hardware/gen/design.py`, regenerate KiCad and fab outputs, repeat ERC/DRC, then establish a new fabrication baseline.

## 3. Mount and gateway coverage

- Obtain site location and permitted pole or wall attachment, owner approval and servicing access. Record pole OD or wall substrate, bin opening and lid swing, sensor-to-rim and sensor-to-bottom distances, line of sight from both candidate positions, truck clearance, cable path, and charging access. Keep all hardware off the bins.
- Use the coverage map to shortlist Helium at the site. The repo has no site coordinates or packet logs to establish usable coverage. Compare Helium to an existing, team-operated US915 gateway with a clear RF path and available power/backhaul. Check the candidate LNS, US915 channel alignment (firmware defaults to sub-band 2), join credentials stored separately, and gateway clock/uplink connectivity. [Helium IoT coverage](https://www.helium.com/iot)
- From each candidate position with the planned height and orientation, test with an available compatible device. Record source, antenna, gateway IDs, timestamp, uplink counter, sent/received totals, strongest RSSI/SNR, data rate, and successful downlink. Repeat with bins in typical positions and lid states. The proposed screening criteria are two successful joins, at least 19/20 uplinks, and one verified downlink per viable path, across more than one observation period. Use Helium if it meets the criteria reliably with a supported LNS export. Prefer the team gateway if Helium misses the criteria and the team gateway passes with an approved site and backhaul.

## 4. Bench, environmental and field acceptance

Add date, tester, board/firmware commit, serial log, tooling and **pass / fail / blocked** per row. Keep keys out of the evidence.

| Bench gate | Record and proposed acceptance |
| --- | --- |
| Power and programming | Check connector polarity before power, inspect shorts against schematic, then use a current-limited source for first power. Record VIN/VSYS/VBAT/3V3 and switched rail under USB and battery, including TX transients, charging behavior and thermal stop checks after design review. Flash over J6 and capture boot/AT output. |
| Sensor and UART | Record actual probe pin mapping and raw 9600 8N1 frames with checksum. Record repeatability against measured targets and plausible TMP1075 readings. For #7, fix the target near 1 m, equilibrate the setup at two or more measured air temperatures, collect repeated raw readings and compare raw versus corrected error before selecting a firmware default. |
| Uplink and power | Capture OTAA join and a raw 8-byte port-2 uplink alongside decoded distance, fill, voltage and status flags. Verify rail off during sleep, compare firmware battery voltage with a meter, and record sleep current, active-cycle charge and estimated daily charge from observed cadence. |
| Calibration | Send ports 3–6 using the CLI examples as a format reference. Use the actual measurements, keep full below empty, and account for the currently active counterpart when ordering the commands. Verify downlink delivery in a Class A receive window after an uplink, the next reading, persistence after restart, lid disable, and rejection of an invalid value. |
| Closed lid | Compare open-empty, open-full, closed lid and open trash at lid height. Label the true state independently and record repeated distances, no-echo count and classification. Attach evidence for failures and review unresolved false-closed readings before relying on fill alerts. |
| Spray and heat | For #13 install actual seals and use an unpowered sample with dry indicator paper. Spray from multiple directions in mount orientation, inspect immediately and after a dwell, and photograph result and any ingress path. For #14 log matched timestamps inside the case, at the pack location if possible, and in shaded ambient for at least 24 hours. Record peak, minutes above 50 °C, internal–ambient gap, mount angle and shading. Use measurements and pack limits to review a lighter print, shield or controls. |

For #6, run one approved, bench-tested unit. Proposed initial window is seven days including a collection cycle if the schedule permits. Record the exact mount, firmware, network, calibration, starting/ending battery, `fCnt` gaps, downtime and binned ground truth. Account for the 5-minute near-full and 60-minute low-battery schedules when comparing observed versus expected cadence. Proposed extend criteria are at least 95% of expected uplinks, no unexplained outage past the configured missing-report window, no unsafe temperatures or ingress, and no untriaged false-closed cases in the labeled near-full observations. Record hold/fix/extend, representative frames and which owner approved the next step.

### Closed-lid decision

The current ±40 mm rule can classify trash at lid height as a closed lid. Preserve the raw distance and unknown fill in that condition. Use repeated measurements from the existing overhead mount at both vertical and slightly offset aim first, with labeled empty/partial/full/closed targets and several types of trash. Offset aim might see under the open lid but can hit the bin wall and alter calibration. Distance variance from repeated frames may help distinguish irregular trash at some angles, but a flat target can mimic a lid. The documented probe frame has distance and checksum only, so there is no echo-strength channel to use. A Qwiic ToF or radar adds independent spatial information only if aimed to see a discriminating feature, with additional power, mounting and environmental validation. Temporal trend and pickup schedule can flag questionable readings for review, with uncertainty during lid movements and irregular pickups. Use measured false-closed and false-full counts and report inconclusive runs before adopting a rule.

[1]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/1
[2]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2
[3]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/3
[4]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/4
[5]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/5
[6]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/6
[7]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/7
[8]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/8
[9]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/9
[10]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/10
[11]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/11
[12]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/12
[13]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/13
[14]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/14
