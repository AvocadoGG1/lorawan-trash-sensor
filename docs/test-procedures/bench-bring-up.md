# Rev A bench bring-up (#5)

[All procedures](README.md) · [Issue #5](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/5)

**Goal:** one assembled rev A board with a recorded pass or fail for each check below, evidence of a decoded end-to-end uplink, and a list of blockers to field use. Needs a board from [#4](prototype-order.md).

The board's flashing, keys and on-site settings are described in [Rev A board](../rev-a-board.md). Pin use and net names are in [HANDOFF.md](../../HANDOFF.md#design-in-one-page). This runbook only orders the checks and sets the criteria.

**Time:** half a day, plus a few hours for current measurements.

## Equipment

- The assembled board, the [schematic PDF](../../hardware/fab/trash-sensor-node-revA-schematic.pdf) and the [board pictures](../../hardware/fab/trash-sensor-node-revA-top.png)
- Bench supply with a current limit, multimeter
- The battery pack (Adafruit 354) once polarity is checked
- 3.3 V FTDI-style cable for J6 (TTL-232R-3V3 in the BOM), USB-C cable and charger
- The A02YYUW probe, a flat target, a tape measure, a room thermometer
- The 915 MHz antenna. **Never let the board transmit without it.**
- A gateway or network in range, an application set up as in [network setup](../network-setup.md), and the listener with `--db`
- Optional: a low-current meter that survives transmit peaks (Nordic PPK2, Joulescope, µCurrent or similar), and an oscilloscope

## Steps

### 1. Before power

1. Record the board serial or marking, the fab commit and the assembly house.
2. Look over the board under magnification: solder bridges on U1 (VQFN) and U4, part orientation of U1–U5, D1–D6, Q1–Q2, J2 and J9 against the board pictures, and confirm `TH1` is unpopulated (DNP) when `J2` is used.
3. With the meter, check resistance to GND from VBAT, BAT_P, VSYS, VBUS, +3V3 and +3V3_SW. None should be a short (a few ohms or less). Note the values.
4. Check the pack's plug with the meter: J3 expects pin 1 minus and pin 2 plus. Although `Q1`+`Q2`+`R11`+`C15`+`R21` now blocks a reversed pack with or without USB/solar attached (#52), always confirm polarity before plugging in; note that a pack whose internal BMS has tripped open (`0 V`) must be woken externally.

### 2. First power from the bench supply

1. Set the supply to 3.7 V with a 100 mA limit. Connect it to J3 with pin 2 positive. Leave USB unplugged: a bench supply cannot absorb charge current.
2. Record the current, then the voltages on VBAT, VSYS, +3V3 and +3V3_SW.
3. Raise the supply slowly to 4.2 V and drop it to 3.4 V. Check that +3V3 stays in regulation and note where it starts to fall.

### 3. USB and charging (real pack only)

1. Plug the pack-bonded 10 kΩ NTC thermistor lead into `J2` (charging is intentionally held off if `TS` is open). Connect the pack to `J3`, then USB-C. Record VBUS, VIN_CHG, VSYS and VBAT. Check that the amber LED (D6) shows charging and that `VIN_CHG` stays above BQ24074's ~4.5 V VIN-DPM threshold across the upgraded `MBR120VLSFT1G` diode (`D1`).
2. Note the charge current if you can measure it at the pack (expect at most about 475 mA, set by the USB500 input limit, less if `VIN_CHG` sags to ~4.5 V; R6 = 1 kΩ sets a higher 890 mA on purpose; `R7 = 68.1 kΩ` sets ~54.5 min precharge / ~9.08 h max charge timer, slowed while the input limits the current; see the [pilot review](../pilot-review.md#2-pcb-bom-and-prototype-release)).
3. Feel or measure U1 after 10 minutes of charging. Record its temperature.

### 4. Flash and bench sketch

1. Upload [`firmware/BenchTestRAK3172`](../../firmware/BenchTestRAK3172/BenchTestRAK3172.ino) over J6 with the command in [Flashing](../rev-a-board.md#flashing), pointed at that folder. Record whether the upload worked first time and any button presses needed.
2. **Probe mode** (`BENCH_MODE = 1`): wire the probe to J4 as found in [#7](probe-temperature.md). Point it at a target at a measured distance near 1 m. Copy 60 s of output into a file and run `python tools/bench_log.py frames probe.csv`.
3. Compare `board_c` with the room thermometer, and the `# batt_mv=` comment lines with the meter on J3. Plug and unplug USB and watch `ext_power`.
4. **Temperature mode** (`BENCH_MODE = 2`, `LOG_INTERVAL_S` = 10 for this check): measure +3V3_SW with the meter or a scope. It should only rise during each reading.

### 5. LoRaWAN

1. Upload the production firmware (from the `rev-a-firmware` CI artifact or a local compile) and set the keys over J6, as in [Flashing](../rev-a-board.md#flashing). Attach the antenna first.
2. Watch the serial port for `join ok`, then the `dist=… fill=… batt=… temp=… flags=…` line. Record the raw 8-byte port 2 payload from the network console and the decoded fields; they must match the serial line. Also confirm the 11-byte port 7 settings report sent after joining decodes with `last_downlink_result: none` and the active settings.
3. Send each downlink (ports 3–6, including the 4-byte `depths` form on port 4) and check the serial confirmation (`downlink port <N>: accepted`) and the port 7 settings report sent ~30 s later:
   ```sh
   python server/downlink.py interval 5
   python server/downlink.py empty 1000 --full 300
   python server/downlink.py full 300 --empty 1000
   python server/downlink.py lid 600 --empty 1000
   python server/downlink.py depths 1000 300 --lid 600
   ```
   The minimum port 3 interval is 5 minutes. Even when configured to 5 minutes, the firmware clamps the interval in use to the US915 data-rate airtime floor (**20 min at DR0, 10 min at DR1, 6 min at DR2, 5 min at DR3+**); check `interval_in_use_min` in the port 7 report. Downlinks arrive after the next uplink, so wait one interval for each. Port 7 settings reports are rate-limited to a burst of 4 then 1 every 6 hours (reset on reboot), so after four reports the fifth waits until refill or RESET.
4. Press RESET. After the rejoin, check the port 7 settings report and uplink spacing to confirm the 5-minute configured interval (clamped by the DR airtime floor if below DR3) and the lid check still apply (settings live in flash).
5. Send an invalid value by hand: port 3, payload `00 00` (or `00 04`, below the 5-minute minimum). Confirm the serial log prints `downlink port 3: refused, out of range`, the port 7 settings report shows `out_of_range` on port 3, and the interval does not change. (Sending a conflicting geometry value such as `full >= empty` logs `downlink port <N>: refused, conflicts with another setting` and reports `conflict`.)
6. `python server/downlink.py lid off`, then check the serial log for `downlink port 5: accepted` and confirm the lid flag stops appearing.
7. **Battery voltage sweep (#23):** with USB unplugged, power J3 from the bench supply (current-limited, antenna attached) and sweep the supply down from 4.2 V to 3.0 V (for example 4.2, 3.7, 3.4, 3.2 and 3.0 V). At each step compare the serial `batt=` reading (and `VDDA=`) against a multimeter on J3. The reported voltage should stay within ~50 mV of the meter even after the 3.3 V LDO drops out (below ~3.4 V), rather than sticking near 3300 mV.
8. **Lost-session rejoin (#22):** with the interval at 5 minutes (keep the board close to the gateway so ADR stays at DR3+; lower data rates are clamped to 6 min at DR2, 10 min at DR1, or 20 min at DR0), clear the device session (or delete the end device) in the network server. After up to 16 uplinks plus 3 unanswered link checks (up to 19 uplinks: ~95 minutes at DR3+, ~1.9 h at DR2, ~3.2 h at DR1, or ~6.3 h at DR0), confirm the serial log prints `3 link checks unanswered, joining again` and starts retrying with back-off (10 min in the first hour, then hourly, then every 6 h). Restore the device in the network server (if deleted) and confirm the next join attempt succeeds and uplinks resume.

### 6. Readings against known states

With a 5-minute interval (at DR3+; lower data rates enforce the 6/10/20 min airtime floors above), the probe fixed above a box or bin, and the settings from step 5.3, take at least 5 uplinks in each state and label them:

| State | Expected |
|---|---|
| Open, empty | Fill near 0 %, no flags |
| Open, target at the full depth | Fill near 100 %; if configured above 5 min (e.g. 15 min), interval drops to 5 min (clamped by the DR airtime floor) |
| Closed lid at the lid distance | `lid_closed` set, fill unknown |
| Open, trash surface level with the lid distance | Known limitation: reads as closed. Record how often. |
| Pointing at nothing (no echo) | `no_echo` set, distance 0 |

Then `python tools/bench_log.py pilot bench.db --interval 5` (add `--dr <0-4>` if running below DR3) shows the received and missed counts.

### 7. Power

1. With the production firmware joined and the interval back at 15 min, measure the battery current between uplinks: this is the sleep current. Check +3V3_SW is at 0 V while asleep.
2. Capture one full cycle (wake, measure, transmit, receive windows) and integrate the charge, or estimate it from the duration and average current.
3. Daily charge ≈ sleep current × 24 h + 96 × charge per cycle.

## Pass criteria (proposed)

| Check | Pass |
|---|---|
| Power-up | No short. Battery-only current within the limit. +3V3 at 3.3 V ±3 % from 3.5 to 4.2 V in. +3V3_SW off at rest. |
| Charging | D6 lights, the pack charges, U1 stays below 70 °C. |
| Flash | Both sketches upload over J6. |
| Probe | At least 95 % good frames, median within ±10 mm of the measured distance. |
| Temperature | Board reading within ±2 °C of the room thermometer after 10 minutes idle. |
| Battery reading | Within ±100 mV of the meter on the bench sketch; within ~50 mV of the meter from 4.2 V down to 3.0 V on production firmware (including after +3V3 LDO dropout). |
| External power flag | Follows USB in and out. |
| Join and uplink | Join within 3 attempts. Decoded uplink matches the serial line. |
| Lost-session rejoin | Detects 3 unanswered link checks after session removal, backs off join retries, and rejoins once the network accepts the device again. |
| Downlinks | Ports 3–6 and 4-byte `depths` (port 4) log `downlink port <N>: accepted`, report on port 7, survive RESET, and the invalid one logs `refused, …` without changing settings. |
| Known states | Every row behaves as expected, except the documented lid-height case, which is recorded. |
| Sleep | +3V3_SW off. Sleep current ≤ 30 µA. Daily charge ≤ 3 mAh (HANDOFF estimate 2–2.5 mAh). |

## Results

```
Date / tester / commit:
Board serial, fab commit, assembler:
Firmware: bench sketch commit / production binary commit:
Tools (meters, supply, current meter, network):
```

| Check | Measured | Pass / fail / blocked | Evidence |
|---|---|---|---|
| Resistances to GND (VBAT, BAT_P, VSYS, VBUS, +3V3, +3V3_SW) | | | |
| Battery-only current at 3.7 V | | | |
| VBAT / VSYS / +3V3 / +3V3_SW | | | |
| +3V3 drop-out point | | | |
| USB: VBUS / VIN_CHG / VSYS / VBAT | | | |
| Charging LED, current, U1 temperature | | | |
| Upload over J6 | | | |
| Probe frames and median vs true | | | |
| Board temperature vs thermometer | | | |
| Battery reading vs meter | | | |
| Battery sweep 4.2 V -> 3.0 V (VREFINT / LDO dropout) | | | |
| ext_power with and without USB | | | |
| Switched rail only on during readings | | | |
| Join attempts | | | |
| Raw payload / decoded / serial line | | | |
| Downlinks ports 3–6, 4-byte `depths`, and port 7 reports | | | |
| Settings after RESET | | | |
| Invalid downlink refused | | | |
| Lost-session detection, join back-off and rejoin | | | |
| Known-state table | | | |
| Sleep current | | | |
| Charge per cycle, daily estimate | | | |

**Blockers to field use:**
