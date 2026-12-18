# A02YYUW wiring and temperature compensation (#7)

[All procedures](README.md) · [Issue #7](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/7)

**Goal:** confirm the probe's wire colours and frame format, and find out whether the probe already corrects for air temperature. The rev A firmware assumes it does not: it treats the reading as correct at 20 °C and rescales it (`TEMP_CORRECTION` and `SENSOR_ASSUMED_TEMP_C` in [`TrashSensorRAK3172.ino`](../../firmware/TrashSensorRAK3172/TrashSensorRAK3172.ino)).

**Why it matters:** sound is about 3.5 % faster at 40 °C than at 20 °C. At 1 m an uncompensated probe reads about 34 mm short at 40 °C. If the probe already compensates and the firmware corrects again, the error is just as large in the other direction.

**Time:** about 1 hour for wiring and frames, plus soak time at each temperature.

## Equipment

- A02YYUW probe (DFRobot SEN0311), with its plug still on
- One of these to read it:
  - a 3.3 V USB-serial adapter and [`tools/a02_capture.py`](../../tools/a02_capture.py) (`python -m pip install pyserial`), or
  - a rev A board with [`firmware/BenchTestRAK3172`](../../firmware/BenchTestRAK3172/BenchTestRAK3172.ino) (probe mode)
- 3.3 V supply for the probe. The TTL-232R-3V3 cable in the BOM has 3.3 V signals but a **5 V** VCC pin; if you power the probe from 5 V, measure its TX idle level before connecting it to a 3.3 V input.
- Multimeter with continuity beeper
- Thermometer, ±0.5 °C or better, readable without moving it
- Tape measure or laser distance meter, ±2 mm
- A flat, rigid target at least 30 × 30 cm (a wall or a board), and a clamp or stand that holds the probe square to it
- Two places at least 15 °C apart, both still air: for example indoors and a closed garage, car or shaded patio on a hot afternoon. Keep the probe out of direct sun.

## Part A: wiring and frames

1. Find the connector pinout on [DFRobot's wiki](https://wiki.dfrobot.com/sen0311/docs/21651) (VCC, GND, RX, TX). Photograph the plug and the wiki drawing side by side.
2. With the plug still on, check continuity from each connector pin to the wire colours at the cable. Write the colour for each pin in the results table. **Do not cut the plug until this is recorded.**
3. Wire the probe: VCC to 3.3 V, GND to ground, probe TX to the adapter's RX. Leave probe RX unconnected or tie it to the adapter's TX, which idles high. Both select the processed output that the production firmware uses.
4. Point the probe at the target about 1 m away. Capture 30 s:
   ```sh
   python tools/a02_capture.py COM5 --seconds 30 --out probe-raw.csv
   python tools/bench_log.py frames probe-raw.csv
   ```
   With the rev A board, upload the bench sketch (`BENCH_MODE = 1`), copy 30 s of the serial monitor into `probe-raw.csv`, and run the same `frames` command.
5. Check that frames start with `FF`, that the checksum is the low byte of the sum of the first three bytes, and that the distance is in millimetres. Note the frame rate (frames ÷ seconds).
6. Optional: tie probe RX to ground and capture 10 s again to see the real-time output mode. Record the difference.

| A | Pass (proposed) |
|---|---|
| Wire colours | Each connector pin maps to one colour, recorded with a photo. Compare with the silkscreen and the [wiring table](../rev-a-board.md#wiring) (red V+, black GND, yellow RX, white TX, from memory). A mismatch is a finding, not a failure: report it so the silkscreen and docs get fixed. |
| Frame format | Every frame is `FF hi lo sum`, and at least 95 % of frames have a good checksum. |
| Distance | The median is within ±10 mm of the measured distance at room temperature. |

## Part B: temperature

1. Mount the probe square to the target at about 1 m. Measure the true distance from the probe face to the target to ±2 mm. Do not move the probe or target between runs. If you have to move them, measure again.
2. Put the thermometer near the middle of the beam path, out of the beam.
3. Let everything soak for at least 30 minutes at the first temperature, so the probe body reaches the air temperature. If the probe compensates, it uses its own internal temperature.
4. Capture 60 s and note the air temperature at the start and end. Use the median from `bench_log.py frames` as the reported distance.
5. Repeat steps 3–4 at a second temperature at least 15 °C away, and a third if you can. Moving the whole rig (probe, target, stand) together is fine if you measure the true distance again.
6. Write `runs.csv` and analyse it:
   ```csv
   label,true_mm,air_c,reported_mm
   indoor,1003,21.5,1001
   garage,1003,38.0,975
   ```
   ```sh
   python tools/bench_log.py tempcomp runs.csv
   ```
   The tool prints the error with and without the firmware's correction and a verdict. For each run it works out which temperature the probe would have to assume for its reading to be exact. If that stays put while the air changes, the probe does not compensate. If it follows the air, it does.

| B | Pass (proposed) |
|---|---|
| Spread | Air temperatures span at least 15 °C (the tool needs 10 °C). |
| Verdict | `tempcomp` says **not compensated** or **compensated**. If it says **inconclusive**, repeat with a wider spread or a better true distance. |
| Result | With the chosen setting, every run is within ±10 mm of the true distance. |

## Part C: close the loop

- **Not compensated:** keep `TEMP_CORRECTION 1`. Change `SENSOR_ASSUMED_TEMP_C` only if the tool suggests a value more than 3 °C from 20.
- **Compensated:** set `TEMP_CORRECTION 0`.
- Open a PR that updates the default, the [wiring table](../rev-a-board.md#wiring), the "Not yet verified" list in [rev-a-board.md](../rev-a-board.md#not-yet-verified) and, if the colours differ, the silkscreen through `hardware/gen/design.py`. Write "Refs #7" in it, and attach the captures and `runs.csv` to the issue.

The firmware corrects with the board temperature inside the box, which in sun is hotter than the air at the probe. [#14](sun-temperature.md) measures how big that gap is.

## Results

```
Date / tester / commit:
Probe SKU and label:              Reader (adapter / board + sketch):
```

| Check | Value | Pass / fail |
|---|---|---|
| VCC wire colour | | |
| GND wire colour | | |
| RX wire colour | | |
| TX wire colour | | |
| Frames, checksum failures, frame rate | | |
| Room-temperature median vs true (mm) | | |
| Real-time mode (RX low) behaviour | | |

| Run | True mm | Air °C | Reported median mm | Stdev mm | Corrected mm |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

`tempcomp` verdict and slope: ________  Chosen `TEMP_CORRECTION` / `SENSOR_ASSUMED_TEMP_C`: ________
