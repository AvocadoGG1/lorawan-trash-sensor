# Order a small Rev A prototype batch (#4)

[All procedures](README.md) · [Issue #4](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/4)

**Goal:** a first prototype batch ordered and traceable to its fabrication files and commit.

**Do not order until:**

- [ ] The four must-fix items in the [2026-12-31 desk review](../rev-a-review.md) are done and the fabrication files regenerated.
- [ ] The PCB and BOM review in [#2](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2) is signed off by a human PCB reviewer. (The automated electrical blockers from #52 — Q1/Q2 reverse-pack protection, pack-coupled NTC header J2 / DNP active TH1, 68.1 kΩ TMR resistor R7, and 1 A low-Vf diodes D1/D2 — and BOM/SKU checks from #53 are now resolved in the generator.)
- [ ] Any design change from #2 is made in `hardware/gen/design.py`, the KiCad files and `hardware/fab/` are regenerated, and ERC and DRC are clean again. That creates a new fabrication commit; use it below.
- [ ] Fit findings from [#1](enclosure-fit.md) that affect the board (standoffs, SMA, connector positions) are resolved or accepted.
- [ ] The project owner has approved the quote. Nobody orders before that.

## Step 1: pin the fabrication commit

```sh
git fetch origin
git log -1 --format="%H %ad %s" --date=short origin/main -- hardware/fab hardware/gen
```

Use that commit for everything below, and quote it in the order notes and the issue. After PR #32 (`e805c37`, solid J9 ground pads and J4 silkscreen numbers) and the fab-package sync/BOM update, use the latest commit returned by the command above. It will change again if #2 leads to a new board.

## Step 2: check the package

```sh
git checkout <commit>
python tools/check_fab.py
```

[`tools/check_fab.py`](../../tools/check_fab.py) checks that the Gerber and drill zip is intact and matches `hardware/fab/gerbers/`, that the job file's layers are all in the zip, that the BOM quantities match their references, and that the placement file holds every fitted part, no DNP part and nothing extra. It must print `OK`.

Expected result on the current fabrication package (also enforced in CI):

```
fitted parts: 57, DNP: C13 C14 J8 TH1, fiducials: FID1 FID2 FID3
bottom side: J9
zip entries: 12, drill files: trash-sensor-node-NPTH.drl trash-sensor-node-PTH.drl
warning: gerbers/trash-sensor-node-NPTH-drl_map.pdf is not in the zip
warning: gerbers/trash-sensor-node-PTH-drl_map.pdf is not in the zip
OK
```

Findings from checking the package and reading the files:

| Finding | Effect | Action |
|---|---|---|
| `SW1` (`RESET`) and `SW2` (`BOOT`) previously grouped onto one BOM line, and `R19` (`0R`) was labelled `0R 1%`. | Fixed in `hardware/gen/export.py` and `hardware/gen/design.py`; `SW1`/`SW2` now have separate lines matching the placement file, `R19` is labelled `0R jumper 0603` (`R7` is now `68k1` 1% for the charger safety timer), and verified LCSC numbers are listed for SMT parts plus `J2`/`J3`. | None (`check_fab.py` passes with no `SW2` warning). |
| D6 has value `AMBER`, description "LED orange", MPN LTST-C191KFKT (an orange LED). | None. | Accept. |
| The drill map PDFs are in `gerbers/` but not in the zip. | None: fabs read the `.drl` files. | None. |
| The Gerber job file has `"Finish": "None"`. | The order must state the finish. | Choose one when ordering (ENIG suits the 0.5 mm pitch charger and the module pads). |
| The placement file uses negative Y (KiCad's default). | Some assemblers expect positive Y. | Check every part in the assembler's placement preview. |
| `TPS22917DBVR` (`C2681320`) has small-reel alternate `TPS22917DBVT` (`C2680344`); JLCPCB `C18548052` names `RAK3172-9-SM-NI` (RAK order code `306041`, no-IPEX) while its attribute table erroneously says "IPEX interface" (the IPEX part is `C19723905` `-SM-I`). | Sourcing / RF path. | Confirm RAK order code `306041` / no-IPEX (pin-12 RF) on `C18548052` in writing with JLCPCB (or supply from DigiKey `4735-RAK3172-9-SM-NICT-ND`), and allow `TPS22917DBVT` (`C2680344`) if `DBVR` is OOS. |

## Step 3: look at the files

Open the zip in the fab's online viewer or KiCad's GerbView and confirm:

- [ ] Outline 66 × 40 mm with 2 mm corner radius, 2 copper layers, 1.6 mm thick (the job file reports 66.1 × 40.1 mm, which appears to include the outline's line width)
- [ ] Plated and non-plated drill files both present. The four M3 mounting holes are non-plated.
- [ ] Top silkscreen readable. 15 references are on the fabrication layer only ([rev-a-board.md](../rev-a-board.md#files)).
- [ ] J9 (SMA) is on the bottom side. Every other part is on the top.
- [ ] Pin 1 and rotation of U1–U5, D1–D6, Q1–Q2, J1–J2 in the assembler's preview match the [top picture](../../hardware/fab/trash-sensor-node-revA-top.png)
- [ ] C13, C14, J8 and TH1 are left unfitted (DNP)

## Step 4: decide what the assembler does

| Decision | Options | Notes |
|---|---|---|
| Quantity | 5 bare boards, 2–5 assembled | Small batch first, as the handoff advises |
| Assembly | Bare board and hand assembly / top-side SMT by the assembler, through-hole by hand / full assembly | Through-hole parts: J2, J3, J4, J6, J7, J9 (bottom) and the shell tabs of J1. U1 is a 0.5 mm VQFN with an exposed pad, which is hard to hand-solder. |
| Parts not on the board | Never sent to the assembler | Battery, pack thermistor (`103AT-2`) with its `ZHR-2` plug and contacts, probe, antenna, gland and programming cable: the off-board table at the bottom of the BOM |
| Finish, mask colour | ENIG or lead-free HASL; any colour | |
| Substitutes | As approved in #2 | `U3` (`TPS22917DBVT` / `C2680344`), `Q2` (`BSS138-7-F` / `C40912`), and any out-of-stock passives |

Get at least one quote. Record the price per board, assembly cost, tooling or setup fees, shipping, and the lead time for each option, and post them in the issue for the owner.

## Step 5: after approval

Record the order in the issue. Keep order numbers and payment details private.

## Results

```
Date / person / fabrication commit:
#2 sign-off link:                Owner approval (date):
```

| Check | Result |
|---|---|
| `check_fab.py` output | |
| Gerber viewer checks (step 3) | |
| Assembler placement preview reviewed | |

| Quote | Boards | Assembled | Finish | Cost per board | Total with shipping | Lead time | Notes |
|---|---|---|---|---|---|---|---|
| A | | | | | | | |
| B | | | | | | | |

| Ordered | Value |
|---|---|
| Vendor | |
| Fabrication commit | |
| Quantity (bare / assembled) | |
| Substitutions | |
| Order date | |
| Expected arrival | |
