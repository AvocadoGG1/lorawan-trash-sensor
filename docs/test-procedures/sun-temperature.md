# Enclosure temperature in direct sun (#14)

[All procedures](README.md) · [Issue #14](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/14)

**Goal:** a day of matched temperature logs inside a printed v3 box in full sun and in the shade nearby, with the peak inside temperature, the time spent above 50 °C and the inside-minus-air gap.

**Why 50 °C:** the battery charger stops charging above about 50 °C at its thermistor (see the charger notes in [HANDOFF.md](../../HANDOFF.md#design-in-one-page)). The firmware's temperature correction also uses the board temperature inside the box, not the air at the probe. PLA softens at about 55–60 °C.

**Time:** 30 minutes to set up, one full sunny day to log, 15 minutes to analyse.

## Equipment

- A printed v3 box, lid and mount in the material you plan to deploy (colour matters: record it)
- Two temperature loggers that record to a file. Any of these works:
  - two identical standalone USB or Bluetooth loggers that export CSV (best: they match and need no laptop)
  - a rev A board with [`firmware/BenchTestRAK3172`](../../firmware/BenchTestRAK3172/BenchTestRAK3172.ino) set to `BENCH_MODE = 2` inside the box, logging over J6 to a laptop in the shade. The cable has to leave through the gland; seal around it.
  - a rev A sensor already running the production firmware, with the listener saving to `--db` (do not use the kit prototype: it has no temperature sensor and always reports 20.0 °C with the temperature-valid flag clear). The uplinks carry the board temperature every 15 minutes. Export them with `python tools/bench_log.py pilot pilot.db --export inside.csv`.
- A shade shelter for the air logger: a white, vented box or a white plate about 30 cm above it, at least 1 m above the ground and away from walls that get sun
- Tape or a pad to hold the inside logger where the battery pack goes
- A clear, warm day. Check the forecast high.

## Steps

1. **Match the loggers:** put both side by side indoors for 30 minutes, logging every minute. Note the average difference. If it is more than 0.5 °C, subtract it later.
2. Set both to log every 1–5 minutes, with clocks set to the same time. If a logger only counts time since it started (like the bench sketch), write down the exact start time.
3. Put one logger inside the box at the battery position, not touching the wall that faces the sun. Close the lid with the gasket.
4. Hang the box on its mount in full sun, at about the planned height and facing the planned way, with the mount plate on top as it shades the box on site. Record the direction it faces and what is behind it (pole, wall).
5. Put the second logger in the shade shelter within about 10 m.
6. Log from before sunrise to after sunset, at least 24 hours if you can.
7. Take photos of the setup at noon, and note clouds and wind.
8. Analyse:
   ```sh
   python tools/bench_log.py temp inside.csv --ambient shade.csv --plot sun.png
   ```
   Add `--start 2027-07-01T05:30` (and `--ambient-start` if different) for logs that only count time. Add `--time-col` and `--temp-col` if the tool cannot tell which columns are which. The tool prints the peak, minutes at or above 50 °C, the longest stretch, and the largest and average inside-minus-air gap. It warns about gaps in the log.

## What the result means (proposed)

| Inside peak | Meaning |
|---|---|
| Below 45 °C | No action. |
| 45–50 °C | Marginal. Repeat on a hotter day before deciding. |
| 50 °C or more | The charger will not charge during those hours. Daytime solar charging is lost. Check the battery's own limits on its datasheet. |
| 55 °C or more | PLA parts will soften. Use PETG or ASA only, and look at mitigations. |

If the inside-minus-air gap is more than 5 °C at any time, open a follow-up issue about how the firmware uses the internal temperature for the speed of sound, as the issue asks. At 1 m, every 3 °C of error is about 5 mm.

Mitigations to suggest: a lighter filament, a bigger shade plate or a separate sun shield with an air gap, vents above the gasket line, a different mount direction, or charging only at night.

## Results

```
Date / tester / commit:
Location type (not the address), box colour and material, mount, facing:
Loggers (make, interval, matched offset):
Weather (forecast high, clouds, wind):
```

| Quantity | Value |
|---|---|
| Log start / end | |
| Ambient (shade) peak °C | |
| Inside peak °C and time | |
| Minutes at or above 50 °C | |
| Longest stretch at or above 50 °C (min) | |
| Max inside-minus-air gap °C and time | |
| Mean gap °C | |
| Gap at the inside peak °C | |
| Chart attached (`sun.png`) | |
| Follow-up issue opened (gap > 5 °C)? | |

Proposed mitigation:
