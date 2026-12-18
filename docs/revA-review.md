# Rev A PCB and BOM review (automated)

This review answers [issue #2](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2). **It is an automated review by an AI coding agent (Claude Code). No PCB designer or RF engineer has reviewed the board.** It checked the generator sources, the KiCad files and the datasheets named below. A person who has built boards still has to review the board and sign it off before anything is ordered.

Baseline: `origin/main` at `ba7f651`. Line numbers refer to this branch.

Severity:

- **blocker**: do not order boards until this is resolved or knowingly accepted.
- **should-fix**: fix before fabrication if it is cheap, or record why it was accepted.
- **note**: checked and acceptable, or something to watch during bring-up.

## Summary

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | Q1 does not block a reversed battery while USB or solar is connected | blocker | open (schematic note corrected) |
| 2 | Charger thermistor TH1 is on the PCB, not on the cells | blocker | open |
| 3 | R7 disables the charger's safety timers | blocker | open |
| 4 | J9 SMA ground pins joined the pours through thermal spokes | should-fix | **fixed in this PR** |
| 5 | J4 had no terminal numbers on the silkscreen; probe pin map was colours from memory | should-fix | **fixed in this PR** |
| 6 | RAK3172 variant: JLCPCB's listing says "IPEX interface", the RF pin needs the no-IPEX part | should-fix | open |
| 7 | USB input diode D1 runs at its full 0.5 A rating and pushes VIN into the charger's VIN-DPM range | should-fix | open |
| 8 | BOM has no LCSC/JLCPCB part numbers | should-fix | open |
| 9 | TH1 part is NRND | should-fix | open (already in pilot review) |
| 10 | RF line impedance and layout | note | checked |
| 11 | SWCLK and NRST run on the top layer right beside the SMA | note | open |
| 12 | Charger configuration pins (ITERM, EN1/EN2, CE, ISET, ILIM, TS) | note | checked |
| 13 | RAK3172 pin map | note | checked |
| 14 | Programming access (J6, J7, buttons) | note | checked |
| 15 | Sensor connector circuit | note | checked |
| 16 | BOM footprints against parts | note | checked |
| 17 | Assembly: J9 is through-hole on the bottom, now soldered into two solid planes | note | open |
| 18 | Smaller points: battery divider, EN1 surge, label check noise, missing `rf_trace.py` | note | open |

**What blocks fabrication:** findings 1, 2 and 3, plus a human review and sign-off. Finding 6 has to be settled when the order is placed.

## Claims in the issue comments

Two people commented on #2. The first comment offers a paid review and makes no technical claims; this review ignores it. The second comment makes concrete claims and ends by promoting a product; the product part is ignored. Each claim was checked against the repository and primary sources:

| Claim | Result |
|---|---|
| Both GND pours use through-hole thermal reliefs, 0.25 mm gap, 0.5 mm spokes | **Confirmed.** `hardware/gen/gen_pcb.py:559-561` (`ZONE_CONNECTION_THT_THERMAL`, gap 0.25, spoke 0.5). |
| J9 has four pad-2 ground pins, 2.25 mm pads, 1.70 mm drills, connected by spokes on both copper layers | **Confirmed.** The KiCad footprint `SMA_Amphenol_132291-12_Vertical` has four pad "2" at (±2.54, ±2.54), 2.25 mm, drill 1.7. In the old copper Gerbers, a ring 0.125 mm outside each pad was covered by copper over only 15–20 of 72 sample points, i.e. spokes. |
| RAK's datasheet says RF return grounds must not use thermal reliefs | **Confirmed.** RAK3172 datasheet, pin definitions: "GND traces used for RF path return must be directly connected to the GND plane and not treated as thermal reliefs." |
| J4 runs 6 down to 1 along the right edge | **Confirmed.** Pads at x = 60.8 mm: pad 6 at y = 4.5, pad 1 at y = 22.0 (`hardware/gen/design.py:132-137`). |
| Probe pin 1 VCC → J4.6, 2 GND → J4.5, 3 RX → J4.4, 4 TX → J4.3 | **Confirmed** against `design.py:132-137` and DFRobot's SEN0311 wiki pin table (1 VCC, 2 GND, 3 RX "Processed Value/Real-time Value Output Selection", 4 TX "UART Output"). R13 joins U4.4 (UART1_TX) to J4.4 and R14 joins J4.3 to U4.5 (UART1_RX) (`design.py:127-128`). |
| J4.2 is solar +, J4.1 is solar ground | **Confirmed** (`design.py:135`). |
| J3.1 is GND, J3.2 is `BAT_P` | **Confirmed** (`design.py:178-181`). Pad 1 is the left pad at x = 42.0, pad 2 the right at x = 44.0. The claim about the Adafruit pack drawing was not checked. |
| JLCPCB C2681320 is TPS22917DBVR; C18548052 is RAK3172-9-SM-NI | **Confirmed** for part number and package (SOT-23-6; SMD 15.5 × 15 mm). Stock, prices, the "extended part" status and the RAK order code 306041 were **not** checked. JLCPCB's attribute table for C18548052 says "IPEX interface"; see finding 6. |

## Findings

### 1. Q1 does not block a reversed battery while USB or solar is connected — blocker, open

Evidence: `hardware/gen/design.py:182-185`, `docs/pilot-review.md:42`.

Q1 (DMG2305UX, P-channel) has gate = `Q1_G` pulled to GND by R11, source = `VBAT` (charger BAT pins), drain = `BAT_P` (J3.2). The pin numbers were checked against KiCad's `DMG2301L`/`TP0610T` symbol (1 = G, 2 = S, 3 = D). With a correctly inserted pack, the body diode conducts and the gate at −VBAT turns the FET fully on. With a reversed pack and **no** input, VBAT sits near 0 V, V_GS ≈ 0 and Q1 stays off. With a reversed pack **and** USB or solar present, the BQ24074 drives `VBAT` positive (it regulates BAT toward 4.2 V and OUT is powered from IN). That gives V_GS ≈ −4 V, Q1 turns on, and the charger drives current into a pack whose negative terminal sits on `BAT_P`. The pack's own protection board is the only thing left in the path.

This is a circuit decision for the designer and was **not changed** here. Options to weigh:

- Accept it: drop the claim, rely on a keyed, pre-wired harness and a polarity check before connecting (the procedure in `docs/rev-a-board.md`), and keep Q1 as protection for the battery-only case.
- Change the protection so its gate drive comes from the pack side only, or use a part designed for reverse-battery protection on a charging path. Any change needs a fresh analysis of the charging direction.

Fixed in this PR: the schematic note said "Q1 blocks a reversed plug." It now says Q1 blocks a reversed plug only with no USB or solar input and points here (`hardware/gen/gen_sch.py:224-226`). `HANDOFF.md` made the same claim and was corrected.

### 2. Charger thermistor TH1 is on the PCB, not on the cells — blocker, open

Evidence: `design.py:174-175` (TH1 at 48.0, 38.6 on the board), `docs/pilot-review.md:43`. The BQ24074 datasheet (SLUS810N, pin TS) says: "Connect the TS input to the NTC thermistor in the battery pack." The board NTC measures PCB temperature, not cell temperature, in a box that can reach 60 °C. Either measure how well TH1 tracks the cells or move to a pack-mounted 10 k NTC (a pack with a thermistor lead, or an NTC bonded to the cells on a flying lead to a connector).

### 3. R7 disables the charger's safety timers — blocker, open

Evidence: `design.py:163`, `docs/pilot-review.md:43`. R7 (0 Ω) ties TMR to GND. Datasheet: "Connect TMR to VSS to disable all safety timers." Decide between leaving R7 unfitted (default timers), a programmed value (18–72 kΩ), or keeping the timers off with the reason written down. Slow solar charging of a 4400 mAh pack at 494 mA (≈ 9 h at full current) matters for that choice.

### 4. J9 SMA ground pins used thermal spokes — should-fix, fixed in this PR

Evidence: `gen_pcb.py:559-561` sets thermal reliefs for every through-hole pad. `gen_pcb.py:565-572` now overrides the four J9 pad-2 pins to `ZONE_CONNECTION_FULL`. J9.1 (`RF_ANT`) is unchanged and keeps its clearance.

Verified after regenerating:

- In the board, the four J9 pad-2 pads have a local zone connection of "full" (2); pad 1 has none.
- In the new copper Gerbers, the ring 0.125 mm outside each ground pad is copper at 72 of 72 sample points on B.Cu. On F.Cu three pads reach 63 of 72 points. The missing 45° on each faces a top-layer SWCLK or NRST track that the pour must clear by 0.2 mm (finding 11), not a thermal gap. Before the change the counts were 15–20 of 72 on both layers.
- Routing is identical to the committed board: all 694 tracks and vias and every footprint position match.

### 5. J4 terminal numbers and probe pin map on the silkscreen — should-fix, fixed in this PR

Evidence: `gen_pcb.py:678-695`. The legend printed J4's functions without pin numbers, and printed probe wire colours that came from memory (`docs/rev-a-board.md` said so). Now:

- Silkscreen numbers "6" and "1" sit just past the top and bottom ends of the J4 body, in line with the pads. The terminal body covers the pads and there is no room beside them (the courtyards of C8, D5 and D3 come within about 0.6 mm of the body outline), so only the end positions are numbered.
- The colour line is replaced with `A02YYUW 1-4 = J4 6-3`, the mapping confirmed above.
- The battery line reads `J3 BAT: 1 - left, 2 + right`.

`docs/rev-a-board.md` (Wiring) now gives the J4 pin, terminal, probe pin and the unverified colour for each wire.

Still to do by hand: confirm the wire colours on the probe in hand, and the pack polarity at J3 with a meter.

### 6. RAK3172 variant at order time — should-fix, open

Evidence: `design.py:56-62`. The RAK3172 datasheet says pin 12 is "RF Port (only available on RAK3172 No-IPEX connector variant)". The board needs the RF pin. JLCPCB's page for C18548052 names `RAK3172-9-SM-NI` but its attribute table says "IPEX interface". Confirm the exact variant and order code with the supplier before ordering. If a module with an IPEX connector arrives, the board has no antenna path.

### 7. USB input diode D1 at its rating, and VIN-DPM — should-fix, open

Evidence: `design.py:146-149`; BQ24074 datasheet. In USB500 mode (EN2 = 0, EN1 = 1) the charger may draw up to 500 mA (max, 475 typ). MBR0520L is rated 0.5 A average, so D1 runs at 100 % of its rating inside an enclosure expected to reach 60 °C. Its forward drop (several hundred mV at 0.5 A) plus cable drop puts VIN close to the BQ24074 VIN-DPM threshold (4.35/4.5/4.63 V min/typ/max). The charger then reduces input current, so USB charging will often run below 494 mA. That is safe but slow. Consider a 1 A or larger, low-V_F Schottky in a package that fits the pads, and measure VIN while charging during bring-up.

### 8. BOM has no LCSC/JLCPCB part numbers — should-fix, open

Evidence: `hardware/gen/export.py:72` (`bom()` writes Reference, Qty, Value, Footprint, Manufacturer, MPN, Description, DNP). A JLCPCB assembly order needs an LCSC number per line. Only two were checked in this review (C2681320 TPS22917DBVR, C18548052 RAK3172-9-SM-NI). The rest were not looked up, so no LCSC column was added. Adding unchecked numbers would be worse than leaving them out.

### 9. TH1 part is NRND — should-fix, open

Already recorded in `docs/pilot-review.md:47`. It is tied to finding 2: if the NTC moves onto the pack, this part leaves the board.

### 10. RF line impedance and layout — note, checked

Evidence: `gen_project.py:39-40` (1.2 mm track, 0.2 mm gap), `gen_pcb.py:40` (0.7 mm neck), `gen_pcb.py:428-438`. A conformal-mapping CPWG calculation (grounded coplanar, copper thickness ignored) gives 50.3–51.7 Ω for εr 4.3–4.6 on 1.6 mm, and about 60 Ω for the 0.7 mm neck. The neck is a few millimetres long, which is short against the wavelength at 915 MHz. No B.Cu track crosses the bottom ground under the RF line (checked in the regenerated board for x 5–18.5 mm, y 25–29 mm). Stitching vias flank the line (`gen_pcb.py:745`). The SMA is about 11 mm from module pin 12; RAK asks for the connector "close to the RF pin". The result depends on the fab's actual dielectric constant and on etching of the 0.2 mm gaps. Ask the fab for its stackup, or measure with a VNA on the first boards. C13/C14 (DNP) leave room for a matching network.

### 11. SWCLK and NRST run on the top layer beside the SMA — note, open

In the regenerated board (routing unchanged from the committed one), SWCLK runs along y = 23.0 from x = 4.7 mm, and NRST runs from (2.0, 21.2) down to (2.0, 25.2) and along y = 31.0. Both pass about 0.2 mm from the pour edge next to J9's ground pads. They are slow signals that sit idle in operation, so this is probably harmless. A reviewer may still want them moved away from the RF connector.

### 12. Charger configuration — note, checked

Evidence: `design.py:154-175`, BQ24074 datasheet SLUS810N tables 7-1 and 7-2:

- Pin 15 on the BQ24074 is ITERM (not TD or SYSOFF). Left open, it sets "the default 10% termination threshold". The KiCad net name `unconnected-(U1-ITERM-Pad15)` agrees.
- CE (pin 4) and EN2 (pin 5) go to GND: charger enabled, USB100/USB500 selection by EN1. EN1 is fed from VIN through R3 100k / R4 200k, in parallel with the internal 285 k pull-down. That gives EN1 ≈ 0.54 × VIN: 2.35 V at 4.35 V (V_IH min 1.4 V) and 5.7 V at the 10.5 V OVP threshold (V_IH max 6 V, absolute maximum 7 V).
- ISET 1.8 k is inside the 590 Ω – 8.9 kΩ range. ILIM 1.5 k is inside 1.1–8 kΩ; the datasheet says that leaving ILIM open "disables all charging".
- OUT regulates at 4.4 V on the BQ24074, below the MCP1700's 6 V input limit.

### 13. RAK3172 pin map — note, checked

Evidence: `design.py:56-60` against the RAK3172 datasheet pin table. Pins 1/2 UART2 RX/TX, 4/5 UART1 TX/RX, 7/8 SWDIO/SWCLK, 9/10 I2C SCL/SDA, 12 RF, 19 PA8, 20 PA9, 21 BOOT0 (high active), 22 RST, 24 VDD, 25 PA10, 31 PB4, 32 PB3. GND on 11, 17, 18, 23 and 28. All match.

### 14. Programming access — note, checked

J6 (`design.py:91-93`): pin 1 GND, pin 4 to module UART2_RX, pin 5 from UART2_TX. That matches the FTDI TTL-232R pinout, where pin 4 is the cable's TXD and pin 5 its RXD. VCC is not connected, so the board must be powered from the battery or USB while flashing (already in `docs/rev-a-board.md`). J7 is in ST-LINK order (3V3, CLK, GND, DIO, RST). SW2 pulls BOOT0 high against R18 10 k to GND, which matches "high active".

### 15. Sensor connector — note, checked

R13/R14 (330 Ω) and the SP0502BAHTG ESD array are on the probe lines. The rail switch is a TPS22917, with R12 holding it off by default. Its pin map in `design.py:115-118` (1 VIN, 2 GND, 3 ON, 4 CT, 5 QOD, 6 VOUT) agrees with the reviewer's knowledge of the DBV package, but the TI datasheet was not re-read in this review. With the rail off, a UART TX left high would back-power the probe through R13. The firmware sets these pins to high impedance before switching off (`HANDOFF.md`); verify rail-off leakage during bring-up. DFRobot's wiki does not state which RX level selects processed or real-time output.

### 16. BOM footprints against parts — note, checked

Every line of `hardware/fab/trash-sensor-node-revA-bom.csv` has a footprint that matches the package of its MPN. This check used the part-number suffixes and the reviewer's knowledge of the parts. Apart from the BQ24074 and RAK3172 (finding 12 and 13), the datasheets were not re-read in this review. The checks covered SOT-23 (MCP1700T…/TT pin order 1 GND, 2 VOUT, 3 VIN; DMG2305UX; SP0502BAHTG), SOT-23-6 (TPS22917DBV), SOIC-8 (TMP1075DR, address pins to GND = 0x48), VQFN-16 RGT (BQ24074RGTR), SOD-123 (MBR0520LT1G), SMA/DO-214AC (SMAJ9.0A), 0603 (LTST-C191 LEDs, NCP18XH103F03RB, passives), 0805 (capacitors), JST PH vertical (B2B-PH-K-S), JST SH side entry (SM04B-SRSS-TB), the Würth 1×n headers, Phoenix 1984659 (listed as looked up in `docs/rev-a-board.md`) and GCT USB4125-GF-A. The BQ24074 footprint is a project copy with 0.3 mm thermal vias.

### 17. Assembly of J9 — note, open

J9 is a through-hole part on the bottom side, so the shop solders it by hand or by selective soldering. After finding 4, its four 1.7 mm ground pins sit in solid pours on both layers with many stitching vias nearby, so they draw much more heat than before. Tell the assembler, or plan to hand-solder J9 with a large tip and preheat. This is the usual trade-off for an RF ground and was accepted here because RAK's guidance is explicit.

### 18. Smaller points — note, open

- The VBAT divider R9/R10 (1 M + 1 M) draws about 2 µA continuously. Its source impedance needs a long ADC sampling time; C10 (100 nF) helps.
- A surge on the solar input, clamped by D3 at up to about 15 V, would put EN1 at about 8 V through 100 kΩ, above the 7 V absolute maximum but current-limited. This only happens on transients.
- `gen_project.py:39` refers to `gen/rf_trace.py`, which does not exist in the repository.
- `gen_pcb.py` logs "label … overlaps another label" for each line of the legend. Its check pads each text box by 0.1 mm, and with a 1.4 mm line pitch the padded boxes touch. The committed board had the same spacing. The rendered silkscreen shows no overlap.

## Regeneration done for this PR

On a machine with KiCad 10.0.6 (the committed outputs were made with 10.0.8):

1. `python gen_project.py && python gen_sch.py`, then KiCad ERC: 0 errors, 0 warnings.
2. `gen_pcb.py` with KiCad's Python: routed on the second attempt, as before. KiCad DRC with zone refill and schematic parity: 0 errors, 0 warnings, 0 unconnected. Tracks, vias and placement match the committed board exactly.
3. `python export.py`: Gerbers, drill files, zip, placement, renders, schematic PDF and BOM. Placement, BOM, drill, edge-cut and bottom-paste outputs were unchanged apart from line endings and timestamps, so they were left as committed. The STEP model's geometry did not change, so it was also left as committed. Some unchanged layers (for example F.Paste) differ in how 10.0.6 and 10.0.8 write apertures. A Gerber viewer comparison against the previous zip is part of the human review.

## Before ordering

- Resolve findings 1–3, and settle finding 6 with the supplier.
- Have a person who designs boards review the schematic PDF, the layout and this list, and record the sign-off on #2.
- Then follow the release steps in `docs/pilot-review.md` section 2.
