# Closed lid or full to the lid?

[Back to the README](../README.md) · Issue [#8](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/8)

The sensor looks down from above the bins. If a reading is within 40 mm of the stored lid distance (`LID_TOLERANCE_MM` in `firmware/TrashSensorRAK3172/measurement.h`), the firmware sends it as "lid closed", with fill 255 and flag bit 4 set. Trash heaped to lid height gives the same distance, so it gets the same report. The problem is that the bin is reported as "unknown" at the moment it is most full, and a full alert never fires.

This page compares the possible fixes, recommends one and gives bench tests for the two best candidates. **None of it has been tested on hardware.** The issue stays open until the bench tests below have been run and their results recorded.

## What the probe can and cannot tell us

These facts are from DFRobot's documentation for the A02YYUW (SKU SEN0311):

- **Specs:** detecting range "3-450cm" for a **flat object**, 3 cm blind zone, 100 ms response time, 60° reference angle, −15 to 60 °C operating temperature. Source: [SEN0311 datasheet, page 4](https://media.digikey.com/pdf/Data%20Sheets/DFRobot%20PDFs/SEN0311_Web.pdf#page=4).
- **Output modes:** if RX floats or is held high, the module "outputs processed value", which is "more steady" with a 100–300 ms response time. If RX is held low, it "outputs real-time value" with a 100 ms response time. Source: [DFRobot wiki, SEN0311](https://wiki.dfrobot.com/sen0311/docs/21651).
- **Frame:** 0xFF, distance high byte, distance low byte, checksum (the low 8 bits of the sum), at 9600 baud 8N1. Same source.

What this means for the problem:

1. **There is no echo-strength channel.** Each frame holds a distance and a checksum and nothing else. "Use the echo strength" isn't possible with this probe. It would need a different sensor.
2. **The beam is wide.** A 60° cone at 1.1 m covers a circle about 1.27 m across (2 × 1.1 × tan 30°). The probe reports one distance, probably to the nearest strong echo, so it sees the highest point under the cone. It can't trace the outline of the lid.
3. **The probe is rated for flat targets.** A closed lid is a flat target. A heap of bags isn't. Irregular targets may give more misses and more variation between frames, but DFRobot doesn't quantify this. Only a bench test can answer it.
4. **The firmware uses the processed mode** (sensor TX idles high: "sensor sends its filtered value" in `measure()`). The sensor's own filtering may hide the variation between frames that the spread idea depends on.
5. **Temperature moves the lid distance.** The speed of sound changes by about 0.6 m/s per °C (about 0.18 % per °C). A 30 °C swing between night and afternoon changes a 1100 mm reading by about 58 mm if it isn't corrected. Whether the probe corrects for temperature on its own is still open in [#7](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/7). The board's temperature sensor also reads warmer than the air in direct sun. Until #7 is settled, the lid distance may drift by more than the 40 mm window, and any tighter window than that has to be tested across temperature.

## Candidates

| # | Approach | Where it runs | Changes needed | What it can separate | Main weaknesses |
|---|---|---|---|---|---|
| A | **Learned lid signature.** A rigid lid on a fixed mount should read almost the same distance every time it closes. Learn that distance and its spread from past "lid closed" readings, and treat readings well away from it (but still inside ±40 mm) as trash. | Server (the uplink already carries the raw distance) | None | Heaps that are not within a few mm of the lid. If the lid repeats to ±8 mm, about 80 % of the ±40 mm band is outside it. | A heap that happens to sit at the lid's distance. Temperature drift (#7), leaves, snow or water on the lid, a lid that rests on bags and sits high, and a bin returned to a slightly different spot after pickup. |
| B | **Reading history.** Trash rises slowly and never falls without a pickup. A bin that read 40 % an hour ago can't be at the lid now. A bin that was 90 % and still reads 90 % when the lid next opens was probably full the whole time. | Server | None | Most closures of a bin that isn't nearly full, which is the common case. In hindsight, any closure followed by a low open reading. | It can't decide in real time for a bin that was nearly full before the lid closed, which is the case that matters. Bulky items can raise the fill in one go. Compaction and settling lower it slightly. |
| C | **Pickup schedule.** Right after a pickup the bin is nearly empty, so a reading at lid height is the lid. | Server (schedule from the hauler, or entered by hand) | A list of pickup times | Closures in the hours after a pickup. Works as a known 0 % reading for B. | Missed or late pickups. The schedule has to be maintained. It adds nothing in the days before a pickup, when bins are fullest. |
| D | **Spread between frames.** Log every raw frame in a cycle, not just the median, in the sensor's real-time mode. A flat lid should give tight, complete frames. A heap may give more spread and more dropped frames. | Firmware | Drive the sensor's RX low (real-time mode), keep min/max/count. Payload: use free flag bit 6 ("spread high"), or add a 9th byte with frame count and spread. The decoder already accepts longer payloads, so old decoders keep working. | Unknown until measured. Possibly heaps of loose bags vs a flat lid. | A flat piece of cardboard or a full bag lying flat on top looks like a lid. Wind on the lid and rain add spread. Real-time mode is noisier for every reading. Needs a firmware and decoder change. |
| E | **Echo strength** | — | A different probe | — | Not available from the A02YYUW (see above). Not pursued. |
| F | **Angled probe.** Tilt the probe so a flat lid reflects the sound away (specular reflection), while a rough heap still scatters some back. | Mount | New probe clamp angle | Possibly a closed lid (no echo or far echo) vs a heap (near echo). | The 60° cone means the tilt has to exceed about 30° before no part of the lid faces the probe, and then the cone hits the bin walls, the pole or the ground. It changes the empty and full calibration. Bins are not always parked in the same spot. Sloped or ribbed lids behave differently. Probably fragile. |
| G | **60 GHz radar on the Qwiic header.** Pulsed coherent radar sees through many plastics. With a plastic lid, it could measure the trash under the closed lid directly. The SparkFun XM125 (Acconeer A121, Qwiic, I²C 0x52, 3.3 V logic, about $50) lists "level measurement (for example, in tanks or waste containers)" and says it sees through walls "depending on the material". [SparkFun SEN-24540](https://www.sparkfun.com/sparkfun-pulsed-coherent-radar-sensor-acconeer-xm125-qwiic.html) | J5 Qwiic on `+3V3_SW` (already on the board) | Radar module, its mount and window, firmware driver, payload byte(s) | The only option that **measures under a closed lid**, so it solves the problem itself rather than guessing. | Steel lids block it. Current draw isn't on the product page and must be measured. It also needs a radar-transparent window in the enclosure, a weatherproof mount, a firmware driver and about $50 per unit. The lid echo may hide trash that sits right under it. |
| H | **Lid-state sensor.** A second sensor (ToF breakout on Qwiic, or a second ultrasonic on AUX) aimed at the spot where the **open** lid stands or rests (for example, behind a flip-lid dumpster). If it sees the raised lid, the lid is open and the main reading is trash. | Qwiic or AUX, mount | Second sensor, mount, firmware, flag bit | Lid open vs closed, with any lid material | Only works if the bins are always parked in the same place with the same lid geometry. Half-open lids. ToF range outdoors in sunlight needs testing. More power, wiring and cost. |
| I | **Anything on or in the bin** (reflector on the lid, tilt switch, camera inside) | — | — | Would solve it | The hauler doesn't allow anything inside or attached to its containers (2026-11-02). Excluded. A camera on the pole raises privacy and power problems and is out of scope. |

### Notes on combining them

A, B and C cost nothing in hardware, need no firmware or payload change, and fail in different ways, so they combine well. Each one adds a vote, and the hard rules decide alone:

- **Hard rule:** a lid-height reading followed by a clearly lower open reading, with no pickup in between, was the lid.
- **Strong vote for the lid:** when the last open reading was below the nearly-full threshold (or after a pickup), reaching lid height would need an implausible fill rate. Once the bin is already at or above the nearly-full threshold (85 %), short reporting intervals (5–15 min) are not penalized by the fill-rate rule.
- **One vote for full each:** the last open reading was already nearly full, the next open reading is still nearly full, or the distance is outside the learned lid window.
- **One vote for the lid:** the distance matches the learned lid window.

Even all three combined leave one case undecided: a bin that was nearly full before the lid closed, now reading exactly at the lid's own distance. The right output there is "uncertain". For alerts, an uncertain reading after a nearly full one should count as "possibly full". The hauler would rather check an uncertain bin than miss a full one.

D tells us something only if the bench test shows a clear gap between lid and heap. G is the only option that removes the ambiguity rather than guessing around it, but it depends on the lid material at the site.

## Recommendation

1. **Now, in software: combine A, B and C on the server.** [`server/lid_classifier.py`](../server/lid_classifier.py) is a pure function that labels each "lid closed" uplink as `lid_closed`, `full_to_lid` or `uncertain`, with the reasons. It uses earlier readings, optionally later readings (hindsight) and pickup times, and needs no firmware or payload change. Run it standalone against the pilot history:
   ```sh
   python server/lid_classifier.py --db pilot.db --pickup 2026-12-01T07:00 [--hindsight]
   ```
   Or enable live classification in the listener with `--classify-lid` (recommended with `--db` so the learned lid signature persists across restarts):
   ```sh
   python server/ttn_listener.py --db pilot.db --classify-lid
   ```
   When `--classify-lid` is enabled, each `lid_closed` uplink prints its classification and reasons, and `full_to_lid` counts as full for `FULL` alerts. Optional "possibly full" alerting on `uncertain` readings remains a follow-up once bench/pilot thresholds are confirmed.
2. **First, bench-test the lid signature (Test 1 below).** It decides whether vote A is worth anything at the site and sets its window. The frame-spread measurements for D are collected in the same session at almost no extra cost.
3. **If the site's lids are plastic, bench-test the radar (Test 2).** It is the only candidate that can be right in the case software can't decide. If the lids are steel, drop G and consider H once the bin layout is known (#3).
4. Don't pursue E (impossible with this probe), I (not allowed) or F (unless Test 1 shows an angled probe is needed anyway for other reasons).

The thresholds in `Settings` (85 % "nearly full", 25 %/h maximum fill rate, ±8 mm minimum lid window, 10 % settling allowance) are starting guesses. Tests 1 and 2 and the pilot data should replace them.

### Follow-up issues to open after the bench tests

- Listener: classify lid-closed uplinks and alert on `full_to_lid` and "possibly full" (server only).
- Firmware: real-time mode and frame-spread statistics, if Test 1 part C passes. Use flag bit 6 or a 9th payload byte, and update `ttn_decoder.js` and `docs/payloads.md`.
- Hardware and enclosure: XM125 mount, radar window and firmware driver, if Test 2 passes.

## Test 1: lid signature, heaps at lid height, frame spread

**Goal:** measure how tightly a closed lid repeats compared with trash at lid height, and whether the spread between frames separates them.

**Setup**

- A probe on a rigid stand looking straight down, at about the planned height above the lid (1.0–1.5 m). Any reader of the raw UART will do: the rev A board, the CubeCell prototype, or the bare probe on a 3.3 V USB-serial adapter (see #7).
- A mock bin: a real wheeled cart, or a box with a hinged lid of the same material and size as the site's lids. Mark the floor so it goes back to the same spot.
- A thermometer next to the stand.
- Trash: filled bags, flattened cardboard, loose bottles and cans, a bulky item.
- Log every raw frame with a timestamp, not just the median. Then log the median of 5 frames as the firmware does. Record each run both in processed mode (RX high, as the firmware is now) and in real-time mode (RX low).

**Procedure**

| Part | Do this | Record |
|---|---|---|
| A. Lid repeatability | Close the lid 30 times: gently, slammed, after moving the bin away and back, with the lid resting on a bag just under the rim. Take one 5-frame cycle per closure. Repeat 10 closures at a temperature at least 10 °C different (morning vs afternoon, or indoors vs outdoors). | Median distance, all frames, air temperature, how the lid was closed |
| B. Heaps at lid height | Lid open (laid back the way it is on site). Build 20 heaps whose highest point is within ±40 mm of the closed-lid plane: bag pile, loose items, a bulky item, **a flattened cardboard sheet lying flat on top (worst case)**, a full bag lying flat. Measure each heap top by hand against the lid plane. | Hand-measured height relative to the lid, median distance, all frames |
| C. Spread | From A and B: for each cycle, the spread (max − min) and the number of valid frames out of 5, in both modes. | Same as above |
| D. Replay | Make a labeled sequence (empty → 50 % → 90 % → heap at lid → lid closed → pickup → lid closed) from the readings above. Run it through `classify_series()` live and with hindsight. | Label for each reading |

**Pass criteria**

- **A, signature usable:** at least 95 % of closures within ±8 mm of their median, none outside ±15 mm, and the temperature-shifted closures inside the same window once corrected. If not, set `min_window_mm` to the measured value. If the window is wider than ±30 mm, vote A is useless, so set `min_lid_samples` very high to turn it off.
- **B, signature useful:** at least half of the heap configurations fall outside the learned window, and the cardboard-sheet case is reported honestly (expected to fail).
- **C, frame spread worth a firmware change:** there is a threshold on spread or frame count that catches at least 80 % of heaps and flags no more than 1 % of lid closures, in either mode. If not, close D.
- **D, classifier:** no true closures labeled `full_to_lid`, and no heaps at lid height labeled `lid_closed` when the bin read 85 % or more before. Everything else may be `uncertain`. Today's firmware gets every heap wrong.

## Test 2: radar under a closed lid (only if the lids are plastic)

**Goal:** find out whether a 60 GHz radar above the bin can measure trash through the closed lid.

**Setup**

- A SparkFun XM125 (SEN-24540) next to the ultrasonic probe on the same stand, aimed straight down. For the first test, run it over its USB-C port with Acconeer's own evaluation software and distance detector. No firmware work is needed yet.
- The same mock bin, **with a lid of the real material and thickness**. Test with the lid both wet and dry.
- A USB power meter, or a bench supply with current logging, on the module.

**Procedure**

1. Lid open, then closed, with the bin empty, at about 50 %, at 90 % (about 100 mm below the lid) and heaped up to the lid. Take at least 10 measurements each.
2. Record every echo peak the detector reports (distance and amplitude), the ultrasonic distance, and the hand-measured heap height.
3. Repeat with a wet lid and with leaves or a thin layer of debris on the lid.
4. Measure the energy per measurement (current × time from wake to result).

**Pass criteria**

- With the lid closed, the detector reports a separate echo below the lid that is within ±50 mm of the hand-measured trash surface in at least 90 % of trials, for trash at least 100 mm below the lid.
- "Closed lid over an empty or half-full bin" and "closed lid resting on a heap" are told apart in every trial. That case is what this test is for.
- A wet lid doesn't remove the echo below it.
- Energy per measurement at a 15-minute interval adds no more than 20 % to the battery budget (about 2–2.5 mAh a day for the electronics today; see HANDOFF.md).

If it passes, open the hardware and firmware follow-up issues. If it fails, record why here (and in #8) and stay with the server-side classifier.

## Results

None yet. Record the date, setup, raw logs (or a link to them) and pass/fail for each part here, and post a summary in #8.
