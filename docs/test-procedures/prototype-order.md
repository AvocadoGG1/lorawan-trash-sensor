# Order a small Rev A prototype batch (#4)

[All procedures](README.md) · [Issue #4](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/4)

**Goal:** a first prototype batch ordered and traceable to its fabrication files and commit.

**Do not order until:**

- [ ] The PCB and BOM review in [#2](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2) is signed off. The [pilot review](../pilot-review.md#2-pcb-bom-and-prototype-release) lists open release blockers: reverse-pack behaviour of Q1 with USB or solar present, the board-mounted thermistor TH1 and its thermal coupling to the pack, and the charge-timer choice (R7).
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
fitted parts: 54, DNP: C13 C14 J8, fiducials: FID1 FID2 FID3
bottom side: J9
zip entries: 12, drill files: trash-sensor-node-NPTH.drl trash-sensor-node-PTH.drl
warning: gerbers/trash-sensor-node-NPTH-drl_map.pdf is not in the zip
warning: gerbers/trash-sensor-node-PTH-drl_map.pdf is not in the zip
OK
```

Findings from checking the package and reading the files:

| Finding | Effect | Action |
|---|---|---|
| `SW1` (`RESET`) and `SW2` (`BOOT`) previously grouped onto one BOM line, and `R7`/`R19` were labelled `0R 1%`. | Fixed in `hardware/gen/export.py` and `hardware/gen/design.py`; `SW1`/`SW2` now have separate lines matching the placement file, `R7`/`R19` are labelled `0R jumper 0603`, and verified LCSC numbers are listed for SMT parts. | None (`check_fab.py` passes with no `SW2` warning). |
| D6 has value `AMBER`, description "LED orange", MPN LTST-C191KFKT (an orange LED). | None. | Accept. |
| The drill map PDFs are in `gerbers/` but not in the zip. | None: fabs read the `.drl` files. | None. |
| The Gerber job file has `"Finish": "None"`. | The order must state the finish. | Choose one when ordering (ENIG suits the 0.5 mm pitch charger and the module pads). |
| The placement file uses negative Y (KiCad's default). | Some assemblers expect positive Y. | Check every part in the assembler's placement preview. |
| Murata TH1 (NCP18XH103F03RB) is not recommended for new designs; TPS22917DBVR showed no stock in the review snapshot (TPS22917DBVT is the 250-pc reel alternate); JLCPCB `C18548052` names `RAK3172-9-SM-NI` but its attribute table says "IPEX interface". | Sourcing / RF path. | Check stock at quote time, approve substitutes listed in the pilot review, and confirm the no-IPEX (pin-12 RF) `RAK3172-9-SM-NI` variant with the supplier before ordering. |

## Step 3: look at the files

Open the zip in the fab's online viewer or KiCad's GerbView and confirm:

- [ ] Outline 66 × 40 mm with 2 mm corner radius, 2 copper layers, 1.6 mm thick (the job file reports 66.1 × 40.1 mm, which appears to include the outline's line width)
- [ ] Plated and non-plated drill files both present. The four M3 mounting holes are non-plated.
- [ ] Top silkscreen readable. 15 references are on the fabrication layer only ([rev-a-board.md](../rev-a-board.md#files)).
- [ ] J9 (SMA) is on the bottom side. Every other part is on the top.
- [ ] Pin 1 and rotation of U1–U5, D1–D6, Q1 and J1 in the assembler's preview match the [top picture](../../hardware/fab/trash-sensor-node-revA-top.png)
- [ ] C13, C14 and J8 are left unfitted (DNP)

## Step 4: decide what the assembler does

| Decision | Options | Notes |
|---|---|---|
| Quantity | 5 bare boards, 2–5 assembled | Small batch first, as the handoff advises |
| Assembly | Bare board and hand assembly / top-side SMT by the assembler, through-hole by hand / full assembly | Through-hole parts: J3, J4, J6, J7, J9 (bottom) and the shell tabs of J1. U1 is a 0.5 mm VQFN with an exposed pad, which is hard to hand-solder. |
| Parts not on the board | Never sent to the assembler | Battery, probe, antenna, gland and programming cable: the off-board table at the bottom of the BOM |
| Finish, mask colour | ENIG or lead-free HASL; any colour | |
| Substitutes | As approved in #2 | TH1, U3 packaging and any out-of-stock passives |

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
