# Enclosure v3 water-spray test (#13)

[All procedures](README.md) · [Issue #13](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/13)

**Goal:** find out whether the printed box, lid gasket, PG7 gland and SMA bulkhead keep rain out with the box hanging as it will on site. This is not an IP rating test. It is a garden-hose check with a recorded result.

**Use an unpowered box.** No board or battery inside.

**Time:** about 1 hour, plus an optional night outside.

## Equipment

- Box and lid printed in the intended material with the [print settings](../enclosure.md) (the parts from [#1](enclosure-fit.md) are fine if they are PETG or ASA)
- 2 mm O-ring cord for the lid, 4 × M3×16 lid screws
- PG7 gland with the probe cable or a dummy cable of the same diameter, ending inside the box
- The SMA connector (Amphenol 132291-12) with its O-ring (6 × 1.5 mm), M6 washer, lock washer and nut, or a bolt of the same size sealed the same way. A board stand-in can clamp it from inside, as in the [fit check](enclosure-fit.md).
- The mount, and a pole or post to hang it on in its real orientation (floor down, lid up, mount plate on top)
- Dry paper towel cut to cover the floor and a strip along each wall, or a humidity indicator card
- Optional: kitchen scale reading to 0.1 g, to weigh the towel before and after
- Garden hose with a spray nozzle, timer, camera, a dry cloth

## Steps

1. Assemble the box exactly as for use: cord in the lid groove with a butt joint, lid screws tightened evenly, gland tightened on the cable, SMA nut snug on the O-ring. Note the screw torque as "finger-tight plus a quarter turn" or similar.
2. Lay the towel on the floor and along the walls, under the gland and the SMA. Weigh it first if you have a scale. Photograph the inside, then close the lid.
3. Hang the box on its mount in the planned orientation. Fit the antenna if you have one.
4. Spray from about 2 m away, like heavy rain, for 1 minute from each direction: from above, from each of the four sides, and from below at 45° (wind-driven rain and splash from the bins). Then spray the gland, the SMA and the lid seam directly for 30 seconds each. Total about 8 minutes.
5. Wait 10 minutes. Dry the outside with the cloth, especially the lid seam and the screw heads, so no water drips in when you open it.
6. Open the lid with the box still floor-down. Photograph the inside before touching anything. Check for droplets on the walls, under the gland, around the SMA hole and on the lid rim. Weigh the towel.
7. If it is dry, close it up again with a fresh towel and leave it outside overnight, ideally with rain or a sprinkler on a timer. Check it the same way the next morning.
8. If water got in, mark the wet spots on the photo. Then find the path: dry everything, cover all but one opening with tape or putty and spray again. Repeat for each opening (lid seam, gland, SMA, walls). Water through the plastic itself shows as damp patches in the middle of a wall, not at a seam.

## Pass criteria (proposed)

| Check | Pass |
|---|---|
| Spray | No visible water inside. The towel has no wet spots and gains less than 0.2 g. The indicator card has not changed colour. |
| Overnight | The same after a night outside. |
| Parts | No cracks, no lid screws loosened, gasket still seated. |

If the box fails, record each leak point with a photo and a proposed fix, for example a longer screw engagement or more screws on the lid, a thicker cord, sealant on the gland thread, a drip loop in the cable below the gland, more perimeters or a different print orientation for porous walls, or a sealing washer on the SMA. Re-test after any change and link the PR here with "Refs #13".

## Results

```
Date / tester / commit:
Material, perimeters, infill, layer height:
Gland make, cable diameter:     SMA or plug used:     Weather overnight:
```

| Stage | Wet spots (where) | Towel gain (g) | Photo | Pass / fail |
|---|---|---|---|---|
| Top 1 min | | | | |
| Four sides, 1 min each | | | | |
| From below 45°, 1 min | | | | |
| Gland, SMA, lid seam direct | | | | |
| Overnight | | | | |

| Leak point | Isolation test result | Proposed fix |
|---|---|---|
| | | |
