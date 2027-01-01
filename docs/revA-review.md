# Rev A PCB and BOM review (automated)

> **Partly out of date.** The [2026-12-31 desk review](rev-a-review.md) found four problems to fix before ordering. It corrects findings 3 and 8 (R7's LCSC number `C245997` is a 681 Ω part, and the charge timer can still expire early), 2 and 9 (the pack thermistor lead is obsolete) and 15 (C12 on U3's CT pin goes to the wrong net).

This review answers [issue #2](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2). **It is an automated review by an AI coding agent (Claude Code). No PCB designer or RF engineer has reviewed the board.** It checked the generator sources, the KiCad files and the datasheets named below. A person who has built boards still has to review the board and sign it off before anything is ordered.

Baseline: `origin/main` at `ba7f651`. Line numbers refer to this branch.

Severity:

- **blocker**: do not order boards until this is resolved or knowingly accepted.
- **should-fix**: fix before fabrication if it is cheap, or record why it was accepted.
- **note**: checked and acceptable, or something to watch during bring-up.

## Summary

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | Q1 did not block a reversed battery while USB or solar is connected | blocker | **fixed (#52)** |
| 2 | Charger thermistor TH1 was on the PCB, not on the cells | blocker | **fixed (#52)** |
| 3 | R7 disabled the charger's safety timers | blocker | **fixed (#52)** |
| 4 | J9 SMA ground pins joined the pours through thermal spokes | should-fix | **fixed in PR #32** |
| 5 | J4 had no terminal numbers on the silkscreen; probe pin map was colours from memory | should-fix | **fixed in PR #32** |
| 6 | RAK3172 variant: JLCPCB's listing says "IPEX interface", the RF pin needs the no-IPEX part | should-fix | **verified (#53)** (confirm `306041` at order) |
| 7 | USB input diode D1 ran at its full 0.5 A rating and pushed VIN into the charger's VIN-DPM range | should-fix | **fixed (#52)** |
| 8 | BOM had no LCSC/JLCPCB part numbers | should-fix | **fixed (#53)** |
| 9 | TH1 part was NRND | should-fix | **fixed (#52)** |
| 10 | RF line impedance and layout | note | checked |
| 11 | SWCLK and NRST run on the top layer right beside the SMA | note | open |
| 12 | Charger configuration pins (ITERM, EN1/EN2, CE, ISET, ILIM, TS) | note | checked |
| 13 | RAK3172 pin map | note | checked |
| 14 | Programming access (J6, J7, buttons) | note | checked |
| 15 | Sensor connector circuit | note | checked |
| 16 | BOM footprints against parts | note | checked |
| 17 | Assembly: J9 is through-hole on the bottom, now soldered into two solid planes | note | open |
| 18 | Smaller points: battery divider, EN1 surge, label check noise, missing `rf_trace.py` | note | open |

**What blocks fabrication:** automated electrical blockers 1–3, 7, 8, and 9 are now resolved in the generator (#52, #53); **a human PCB designer review and sign-off is still required before ordering**, and finding 6 (`RAK3172-9-SM-NI` order code `306041`, no-IPEX) must be confirmed with the assembler/supplier when the order is placed.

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

### 1. Q1 reverse-battery protection with USB/solar connected — blocker, fixed (#52)

Original finding: with Q1's gate pulled to GND by R11 (10 kΩ), connecting USB or solar drove `VBAT` toward 4.2 V, producing `V_GS ≈ -4 V` on `Q1` (`DMG2305UX`) and conducting into a reversed pack.

**Fixed in #52 (`hardware/gen/design.py`, `hardware/gen/gen_sch.py`, `hardware/gen/gen_pcb.py`):** Replaced the ground pull-down with a pack-referenced N-FET gate switch (`Q2`, onsemi `BSS138LT1G` / `C82045`), a gate-to-source pull-up (`R11 = 4.7 MΩ` between `VBAT` and `Q1_G`), a Miller clamp (`C15 = 100 nF` between `VBAT` and `Q1_G` to prevent hot-plug reversed-battery turn-on), and `R21 = 10 MΩ` pulling `BAT_P` to `GND`. `Q2`'s gate is driven exclusively by `BAT_P`:
- Normal pack (with or without USB/solar): `Q2` pulls `Q1_G` to `GND`, turning `Q1` hard ON (added quiescent current ~1.16 µA at 3.7 V).
- Reversed pack (with or without USB/solar): `Q2` stays OFF (`V_GS < 0`), `R11` and `C15` hold `V_GS(Q1) = 0 V`, and `Q1`'s body diode is reverse-biased up to 8.4 V (`V_DS(max) = -20 V`), blocking reverse conduction.
- Caveat documented in the schematic and docs: a deeply over-discharged pack whose internal BMS has opened (`BAT_P = 0 V`) cannot turn `Q2` on from USB/solar alone and must be woken externally.

### 2. Charger thermistor TH1 on PCB — blocker, fixed (#52)

**Fixed in #52 (`hardware/gen/design.py`):** Added keyed 2-pin JST-ZH vertical header `J2` (`B2B-ZR`, LCSC `C20088552`, 1.50 mm pitch — physically distinct from JST-PH `J3` and low enough to clear the v3 enclosure lid by 9.8 mm) on `TS`/`GND` for a pack-bonded `Murata NXFT15XH103FA2B100` (10 kΩ B3380 103AT-2 curve, 100 mm insulated flying lead, listed in `OFF_BOARD`). Replaced NRND on-board `TH1` with active `TDK NTCG163JF103FT1` (`C76589`, alt `Murata NCU18XH103F60RB` `C440252`) marked **DNP** by default. Do not populate `TH1` when `J2` is used; leaving `J2` unplugged with `TH1` DNP fails safe (charging disabled).

### 3. R7 disabled charger safety timers — blocker, fixed (#52)

**Fixed in #52 (`hardware/gen/design.py`):** Replaced `R7` (0 Ω) with **`68.1 kΩ` 1% 0603** (`Yageo RC0603FR-0768K1L`, LCSC `C245997`), inside BQ24074's 18–72 kΩ valid range even at +1 % tolerance (68.78 kΩ). From SLUS810N (`K_TMR = 48 s/kΩ` typ): `t_PRECHG ≈ 54.5 min` typ (40.9–68.1 min) and `t_MAXCHG ≈ 9.08 h` typ (6.81–11.35 h). BQ24074 dynamically slows the safety timer during VIN-DPM/thermal regulation so slow solar charging does not false-trip.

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

### 6. RAK3172 variant at order time — should-fix, verified (#53)

**Verified in #53:** The official US915/AU915 **no-IPEX** (RF pin 12) variant is `RAK3172-9-SM-NI`, RAK order code **`306041`** (do not confuse with `309044` for AS923-1 Japan or `306042` / `RAK3172-9-SM-I` with IPEX). On JLCPCB/LCSC, `C18548052` is `RAK3172-9-SM-NI` (while the IPEX variant is listed separately as `C19723905`), so the "IPEX interface" line in JLCPCB's attribute table is a catalog template artifact. Still confirm order code `306041` / no-IPEX in writing with JLCPCB before assembly, or supply from DigiKey (`4735-RAK3172-9-SM-NICT-ND`) / RAK Store (`306041`).

### 7. USB/solar input diodes D1/D2 rating and VIN-DPM — should-fix, fixed (#52)

**Fixed in #52 (`hardware/gen/design.py`):** Upgraded `D1` and `D2` from 0.5 A `MBR0520LT1G` to **1.0 A, 20 V low-`V_F` `onsemi MBR120VLSFT1G`** (LCSC `C223608`, drop-in SOD-123FL matching `D_SOD-123` within 0.04 mm; `V_F ≤ 0.315 V` max at 0.5 A / 25 °C and `≤ 0.270 V` max at 85 °C). This provides 2× current margin over USB500 and keeps `VIN_CHG` above BQ24074's 4.35–4.63 V VIN-DPM band on a 5 V USB supply.

### 8. BOM LCSC/JLCPCB part numbers — should-fix, fixed (#53)

**Fixed in #53 (`hardware/gen/design.py`, `hardware/gen/export.py`):** `export.py` now writes a 9-column BOM including `LCSC` for every SMT part (plus `J2`/`J3`) and splits distinct values (`SW1`/`SW2`) cleanly. `U3` (`TPS22917DBVR`, `C2681320`) also documents its pin-identical 250-pc reel alternate `TPS22917DBVT` (`C2680344`). Through-hole connectors not carried under exact MPN on LCSC (`J4`, `J6`, `J7`, `J8`, `J9`) remain blank and are sourced via DigiKey/Mouser.

### 9. TH1 part NRND — should-fix, fixed (#52)

**Fixed in #52:** Replaced NRND `Murata NCP18XH103F03RB` with pack-coupled `J2` (`B2B-ZR`, `C20088552`) + off-board `Murata NXFT15XH103FA2B100`, and changed on-board `TH1` (DNP fallback) to active `TDK NTCG163JF103FT1` (`C76589`; alt `Murata NCU18XH103F60RB`, `C440252`).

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

Every line of `hardware/fab/trash-sensor-node-revA-bom.csv` has a footprint that matches the package of its MPN. This check used the part-number suffixes and datasheets. The checks covered SOT-23 (MCP1700T…/TT pin order 1 GND, 2 VOUT, 3 VIN; DMG2305UX; BSS138LT1G pin order 1 G, 2 S, 3 D; SP0502BAHTG), SOT-23-6 (TPS22917DBV), SOIC-8 (TMP1075DR, address pins to GND = 0x48), VQFN-16 RGT (BQ24074RGTR), SOD-123 / SOD-123FL (MBR120VLSFT1G, drop-in on `D_SOD-123`), SMA/DO-214AC (SMAJ9.0A), 0603 (LTST-C191 LEDs, NTCG163JF103FT1 DNP fallback, passives), 0805 (capacitors), JST ZH vertical (B2B-ZR), JST PH vertical (B2B-PH-K-S), JST SH side entry (SM04B-SRSS-TB), the Würth 1×n headers, Phoenix 1984659 (listed as looked up in `docs/rev-a-board.md`) and GCT USB4125-GF-A. The BQ24074 footprint is a project copy with 0.3 mm thermal vias.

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

- Automated blockers 1–3 and should-fix items 7–9 are resolved (#52, #53); confirm `RAK3172-9-SM-NI` order code `306041` (no-IPEX, pin-12 RF) with JLCPCB/supplier when placing the order (finding 6).
- Have a person who designs boards review the regenerated schematic PDF, the layout and this list, and record the sign-off on #2.
- Then follow the release steps in `docs/pilot-review.md` section 2.
