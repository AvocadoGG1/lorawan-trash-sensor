# Enclosure v3 first print and fit check (#1)

[All procedures](README.md) · [Issue #1](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/1)

**Goal:** photos and measurements from a first print of [`enclosure/v3/`](../../enclosure/v3/), and a list of fit changes and of checks that must wait for a real board.

**Known before you start:** the clamp is modelled for a 22 mm round probe (`probe_d = 22.0`). The specified DFRobot SEN0311 has a rectangular body with two screw ears, so the clamp is not expected to fit it. See the [fit review](../pilot-review.md#1-enclosure-v3). Measure the probe you actually have before printing anything for it.

**Time:** about 30 minutes of measuring, plus print time. The box and lid are the long prints.

## Equipment

- Printer and filament. PETG or ASA in a light colour for anything that will go outside. PLA is fine for a fit check.
- Calipers, ruler, camera. Put a ruler or scale in every photo.
- The probe in hand, a PG7 gland, 2 mm O-ring cord, M3 screws (lid 4 × M3×16 self-tapping, board 4 × M3×6, mount 4 × M3×10), and the hose clamps or wall screws for the chosen mount. The full list is in [Enclosure v3](../enclosure.md#enclosure-v3).
- A board stand-in: a 66 × 40 × 1.6 mm plate with four 3.2 mm holes at (3.5, 3.5), (3.5, 36.5), (47.0, 3.5) and (36.0, 36.5) mm from the top-left corner. Print it, cut it from scrap PCB or plywood, or print the outline of [the STEP model](../../hardware/fab/trash-sensor-node-revA.step) 1:1 and glue it to card.
- If available: the SMA connector (Amphenol 132291-12) with its nut, a 6 × 1.5 mm O-ring and an M6 washer, and the battery pack or a 69 × 37 × 18 mm block.

## Steps

1. **Measure the probe** and fill in the first results table. For SEN0311 compare it with the drawing values in the fit review: overall width 84.6 mm, body 63.6 mm, ear spacing 72.6 mm, holes 3.2 mm. For a round probe measure the grip diameter and the straight length available for the 14 mm clamp.
2. **Decide what to print.**
   - Round probe within ±0.5 mm of 22 mm: print as is.
   - Round probe of another size: set `probe_d` in [`trash_sensor_v3.scad`](../../enclosure/v3/trash_sensor_v3.scad) and run `python enclosure/v3/export.py`.
   - SEN0311 or anything with ears: print the box anyway for every other check, record that the clamp does not fit, and sketch a two-ear bracket in the issue. Designing that bracket is a follow-up PR.
3. **Print** box, lid and the chosen mount with the [print settings](../enclosure.md): 4+ perimeters, 30 %+ infill, no supports; box floor-down; lid groove-side down; mounts on their side with a brim. Record the printer, material, nozzle, layer height and the slicer's estimate.
4. **Check dimensions** against the model with calipers: outside length and width, inside depth, wall thickness, gland hole, SMA hole, standoff positions. Note warping: lay the box rim on glass and look for gaps.
5. **Board stand-in:** put it on the standoffs and drive the four M3×6 screws. Check that all four holes line up without forcing, that the screws bite, and that nothing on the stand-in is too close to a wall. Mark where J4 (right edge, centre about y = 22), USB-C (right edge, y = 33) and J6/J7 (top-left) sit, and check that a screwdriver and the FTDI cable can reach them with the lid off.
6. **SMA:** if you have the connector, push it through the floor from inside with the stand-in. From outside fit the O-ring, washer, lock washer and nut, and tighten until snug. Record how many threads stand out past the nut. The model predicts about 9.7 mm of connector outside the floor, but how much of that is thread was never checked.
7. **Gland and cable:** screw in the PG7 gland. Check it seats flat, the nut can be turned with the battery bay occupied, and the probe cable (3–6.5 mm for PG7) is gripped when tightened. Record the cable diameter.
8. **Battery bay:** put in the pack or block. Check that the lid closes over it and that it cannot slide into the board.
9. **Lid and gasket:** press 2 mm cord into the groove and join the ends with a butt joint (no overlap). Screw the lid down evenly. Check for a continuous imprint on the cord when you open it again, and look for cracked bosses or a lid that rocks.
10. **Mount:** screw the mount to the lid bosses. Pole mount: check that the V saddle sits on a pole of the planned size and that the hose clamp band passes both slots. Wall mount: check screw access with the box hung. Hang the box for a few minutes and look for creep or cracks at the L joint. Note how you will hold the box while opening the lid for charging.
11. **Probe and beam:** fit the probe in the clamp or a temporary holder. The beam is about 60° wide, so look along the probe axis: no part of the box, mount or shade plate should be inside a 30° cone around the axis. Check that the antenna can be angled away from the beam.
12. **Photos:** outside (all sides), inside with the stand-in and battery, SMA from below, gland, lid imprint, mount on the pole or wall.

## Pass criteria (proposed)

| Check | Pass |
|---|---|
| Print | No warping gap over 0.5 mm on the rim. Wall, floor and lid within ±0.3 mm of the model (5.6, 3.0, 3.6 mm). Measure the wall away from the gland, where a recess thins it to 3.2 mm. |
| Board stand-in | All four screws go in without bending the board. Holes within about 0.3 mm. Service access to J4, J6, J7 and USB-C with the lid off. |
| SMA | The nut engages fully and compresses the O-ring. At least 3 full threads free outside the nut for the antenna. |
| Gland | Seats flat and seals on the measured cable diameter. The nut can be turned in place. |
| Battery | Fits with the lid closed and cannot reach the board. |
| Lid | Continuous cord imprint all the way round. No cracked bosses. |
| Mount | Seats on the pole or wall without rocking. No cracks or visible creep after hanging. |
| Probe | Held without play in its holder. Nothing in the 30° half-angle cone. |

## Results

```
Date / tester / commit:
Printer, material, nozzle, layer height, print time:
Probe: SKU, shape, photo link:
```

| Measurement | Model | Measured | Notes |
|---|---|---|---|
| Probe width / body / ear pitch / hole (rectangular) | 84.6 / 63.6 / 72.6 / 3.2 | | |
| Probe grip diameter / straight length (round) | 22.0 / 14 | | |
| Probe cable outer diameter | 3–6.5 (PG7 range) | | |
| Box outside length × width | | | |
| Wall / floor / lid thickness | 5.6 / 3.0 / 3.6 | | |
| Gland hole | 12.7 | | |
| SMA hole | 6.6 | | |
| Standoff centres: top-left to top-right / top-left to bottom-left / bottom-left to bottom-right | 43.5 / 33.0 / 32.5 | | |
| SMA threads free past the nut | | | |
| Rim warp (max gap) | 0 | | |

| Check | Pass / fail / blocked | Notes and photo |
|---|---|---|
| Board stand-in fit | | |
| Connector and service access | | |
| SMA seal and thread | | |
| Gland | | |
| Battery bay | | |
| Lid and gasket | | |
| Mount | | |
| Probe holder and beam clearance | | |

**Fit changes needed:**

**Still needs the real board:** SMA thread engagement with the real board stack, standoff fit with populated parts, connector access with the cables plugged in, battery lead reach.
