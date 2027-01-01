# Rev A desk review before fabrication (2026-12-31)

**Work in progress. Findings are saved as they are confirmed.** Desk review for issue #2 by an AI agent, from `main` at `3d1d0e7`. Nothing was measured on hardware.

`main` is the current board: `origin/board-rev-a`, `origin/heltec-prototype` and `origin/AvocadoGG1/sensor-pilot` have no commits that `main` lacks (`git rev-list --left-right --count`).

## Confirmed so far

- **C12 is wired to the wrong net.** `design.py` puts C12 between U3 CT (pin 4) and GND. TI SLVSDW8B section 6 (pin table) and section 9.3.2 say the CT capacitor goes from CT to **VIN**. Fix: move C12's GND pin to `+3V3`.
- **Charge timer can expire before a full charge.** R7 = 68.1k gives 9.08 h typical, 6.8 h minimum. At 443 to 494 mA a 4400 mAh pack needs about 9 to 10 h (TI SLUS810N, charge timer equations 6 and 7). Fix under study: lower R6.
- **Reverse-battery block has a delay hole.** R11 x C15 = 0.47 s holds Q1 on if a reversed pack replaces a good one while VBAT is still up.
- KiCad 10.0.6 ERC: 0 violations.
- **BLOCKER: R7's LCSC number buys the wrong resistor.** The BOM says 68.1k (`RC0603FR-0768K1L`) but `C245997` is `RC0603FR-07681RL`, **681 ohm**, on both lcsc.com and jlcpcb.com (read 2026-12-31). Assembly by LCSC number would break the charge timer.
- Withdrawn: the reverse-battery delay hole. Q2's body diode clamps Q1's gate, so Q1 turns off in microseconds.
- KiCad DRC: 0 violations, 0 unconnected, 0 parity issues.
