# One-sensor field pilot (#6)

[All procedures](README.md) · [Issue #6](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/6)

**Goal:** enough field evidence to decide whether to extend the pilot or fix specific problems first.

**Start only when all of these are done:**

- [ ] [#1](enclosure-fit.md): the box, probe holder and mount fit, and [#13](spray-test.md) has passed or its leaks are fixed
- [ ] [#3](site-and-coverage.md): a mount position and a network that passed the coverage criteria
- [ ] [#5](bench-bring-up.md): this unit passed bench bring-up
- [ ] Written permission from the property to install, recorded privately

## Equipment

- The bench-tested unit, charged, with keys set, in its sealed box with desiccant
- Mount, hose clamps or wall screws, antenna, tools
- Laser distance meter or tape, camera
- A laptop or server running `python server/ttn_listener.py --source <network> --db pilot.db` for the whole pilot ([Seeing the data](../data-listener.md))
- A shared log sheet (paper or a private spreadsheet) for observations of the bins

## Steps

1. **Install** as in the [enclosure assembly](../enclosure.md#enclosure-v3), mount first, then the box. Photograph the installed unit and the view along the probe.
2. **Calibrate** as in [Setting it up on site](../rev-a-board.md#setting-it-up-on-site). For each setting, read the distance from an uplink in that state, then send the downlink:
   - lid closed → `python server/downlink.py lid <mm>`
   - empty bin, lid open (just after a collection) → `python server/downlink.py empty <mm> --full <current full>`
   - full point, for example the rim → `python server/downlink.py full <mm> --empty <current empty>`

   Check the next uplink uses each value. Record the three distances.
3. **Observe for seven days** (proposed), including at least one collection. At least twice a day, and whenever you pass, write down the time, lid state and a fill estimate (0, 25, 50, 75, 100 %) and take a photo. Note collections and anything unusual (bins moved, lid propped open, rain).
4. **Watch the alerts** from the listener (full, low battery, missing reports) and write down any you receive.
5. **At the end**, summarize the uplinks:
   ```sh
   python tools/bench_log.py pilot pilot.db --device <deveui> --interval 15 --since <install time> --export pilot.csv
   ```
   The missed count allows for the 5-minute interval near full and the 60-minute interval on low battery. `pilot.csv` can go straight into `bench_log.py temp` to compare the board temperature with [#14](sun-temperature.md).
6. **Compare** each observation with the uplink nearest in time. Classify each pair as correct, wrong fill (off by more than 25 %), false "lid closed" or missed "lid closed".
7. Open the box at the end. Check for water, condensation, the desiccant and any loose parts.

## Pass criteria to extend the pilot (proposed in the pilot review)

| Check | Pass |
|---|---|
| Delivery | At least 95 % of expected uplinks |
| Outages | No gap longer than the listener's missing-report window (150 min by default) that is not explained |
| Accuracy | Every observation with the lid open matches within 25 % fill |
| Closed lid | Every false "lid closed" during near-full observations is understood and recorded |
| Enclosure | No water inside, no unsafe temperature, no damage |
| Battery | Voltage drop over the week is consistent with more than a year of life. Report the start and end voltage. |

The decision is **extend**, **fix then extend**, or **stop**. Record who approved it.

## Results

```
Install date and time / tester / commit:
Board serial and fab commit:            Firmware binary commit:
Network and LNS:                         Mount (pole/wall, height, facing):
Calibration: lid ___ mm, empty ___ mm, full ___ mm
```

| Quantity | Value |
|---|---|
| Uplinks received / estimated missed / delivery % | |
| Longest gap (min) and when | |
| Battery start / end / lowest (V) | |
| Board temperature min / max (°C) | |
| Lid closed / no echo / low battery counts | |
| Alerts received | |
| Water or condensation at the end | |

| Observation time | Lid | Fill seen | Uplink time | Reported fill / flags | Correct? |
|---|---|---|---|---|---|
| | | | | | |

| Problem found | Evidence | Change needed (mount, calibration, firmware, network) | Follow-up issue |
|---|---|---|---|
| | | | |

**Decision:** extend / fix then extend / stop. Approved by: ______
