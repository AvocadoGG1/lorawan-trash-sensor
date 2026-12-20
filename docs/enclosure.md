# Enclosure

[Back to the README](../README.md)

- **`enclosure/v3/`: the current design, for the rev A board.** See [Enclosure v3](#enclosure-v3).
- `enclosure/v1/`: the first quick recreation of the original green box. It has an open sliding lid and isn't sealed.
- `enclosure/v2/`: the sealed box for the CubeCell prototype, sized from caliper measurements of the AB02 and the LiPo.
  - **Box:** pockets for the CubeCell and battery, a pad for the AHT20 and tilt switch, a PG7 cable gland in the floor for the A02YYUW probe, an SMA bulkhead hole and a micro-USB opening.
  - **RecyKOOL bee:** engraved on the outside of the floor, which is the face people see when they lift the bin lid. The side walls read "RecyKOOL" and "FILL SENSOR".
  - **Lid:** screw-down with a gasket groove. The 4 screws sit in corner lobes outside the seal. 4 blind M3 bosses carry a mount that can be swapped once WM decides how sensors may be attached.
  - **Size:** about 88 × 74 × 23 mm for the box body (100 × 86 mm across the screw lobes), plus a 3 mm lid.
  - **Bee artwork:** `art/trace_bee.py` traces it from the standalone RecyKOOL bee image (both hands, no lettering) into `art/bee_lines.svg`.

**Printing (v2 and v3):**
- 4+ perimeters, 30%+ infill, no supports.
- Print the box floor-down; the bee prints as a recess in the first layers.
- Print the lid groove-side down.

**PLA is fine for prototypes and the pilot, but it softens at about 55–60 °C.** A closed bin in a Valley summer can get that hot, so for summer deployment:
- print in **PETG or ASA** if possible (a spool is about $20; ask whether the library lets you bring your own filament)
- or use **"PLA+"/high-temperature PLA**, or at least print in a light color and keep the screws only snug

**Gasket:** press **2 mm rubber O-ring cord** or **2 mm foam weatherstrip tape** into the groove on the underside of the lid. No printed gasket is needed.

**USB port (v2):** plug it with a store-bought **silicone micro-USB dust plug**, or set `usb_port = false` and charge by opening the lid. (In v3, USB-C is internal-only—see below.)

**Hardware (v2):**
- 4 × M3×16 self-tapping screws
- a PG7 cable gland
- an SMA bulkhead pigtail with an O-ring
- a 1 g desiccant packet
- optionally, conformal-coat spray for the CubeCell

## Enclosure v3

![Enclosure v3 on its pole mount](../enclosure/v3/preview.png)

The box hangs with its floor facing the bins. Other views: [from below](../enclosure/v3/preview_bottom.png), [inside](../enclosure/v3/preview_inside.png), [wall mount](../enclosure/v3/preview_wall.png). **It has not been printed.** The board's 3D model from KiCad was checked against the box mesh and nothing collides.

- **Box:** about 105 × 103 × 27 mm (116 × 114 mm across the screw lobes, 147 mm long with the probe clamp). Walls are 5.6 mm thick to give a 1.7 mm land on both sides of the lid's 2.2 mm O-ring groove, with an internal 45° self-supporting locknut recess reducing the local wall to 3.2 mm at the PG7 gland. Inside are four 5 mm standoffs for the board, a wiring bay beside the screw terminal, ≥ 10 mm clear space ahead of the Qwiic (`J5`) connector, and a bay for the battery pack.
- **Antenna:** the board's SMA connector passes down through the floor. An O-ring and the connector's own nut seal it from outside, and the nut also clamps that corner of the board.
- **Probe:** a PG7 gland in the end wall takes the cable. The modeled split clamp holds a cylindrical probe 106 mm from the antenna. Fit a two-ear bracket for the listed DFRobot SEN0311 before deployment.
- **Lid:** 3.6 mm thick, screw-down with a 2.2 × 1.5 mm gasket groove (1.7 mm outer wall, ≥ 1.8 mm roof above the groove everywhere including the top chamfer), and four blind M3 bosses for the mount.
- **Mounts:** `mount_pole` has a V saddle and slots for two hose clamps; it fits round and square poles. `mount_wall` has four screw holes. Both are L-shaped, so the box stays level, and their top plate shades the box and the probe.
- **USB-C (`J1`)** is internal-only because the receptacle sits 27 mm inside the right end wall behind the wiring bay, making an external wall cutout unreachable. Charge on the bench with the lid off, or wire a solar panel through the PG7 cable gland to `J4` to keep the case weatherproof.

Print the mounts on their side, as exported, with a brim. They stand 155 mm tall. Use ASA or PETG in a light colour.

Hardware:
- 4 × M3×16 self-tapping screws (lid), 4 × M3×6 (board), 4 × M3×10 (mount to lid)
- 1 × M3×16 machine screw and nut (probe clamp)
- a PG7 cable gland, 2 mm O-ring cord for the lid
- a 6 × 1.5 mm O-ring and an M6 flat washer for the SMA connector
- two hose clamps (pole mount) or four screws up to 5 mm (wall mount)
- a desiccant packet

Assembly:
1. Press the O-ring cord into the lid groove.
2. Lower the board into the box so the SMA connector goes through the floor, and fix it with the four M3×6 screws.
3. From outside, put the O-ring, the washer, the lock washer and the nut on the SMA connector. Tighten until snug.
4. Fit the gland. Feed the probe cable through it and wire it to J4 (see [Wiring](rev-a-board.md#wiring)).
5. Fit the probe facing down in its validated bracket. For a cylindrical alternate, verify fit in the clamp before tightening its screw.
6. Check the battery polarity, plug it into J3 and lay it in its bay with the desiccant.
7. Screw the lid on.
8. Fix the mount to the pole or wall first. Then hang the box under it with the four M3×10 screws, and screw the antenna on from below.

![Animation: the board and battery drop into the box, the antenna and probe go on, the lid and mount follow, and the unit ends up on a pole](overview/assembly.gif)

The animation shows how the parts stack. It does not follow the working order above: on site the mount goes on the pole before the box hangs from it.

Mount the box so the pole is behind the long wall on the battery side (the mount does this). That keeps the antenna about 99 mm from a metal pole. Tilt the antenna away from the probe's 60 degree beam.

To change a dimension, edit `enclosure/v3/trash_sensor_v3.scad` and run `python enclosure/v3/export.py`, which writes the STL, 3MF and picture files. It needs OpenSCAD.
