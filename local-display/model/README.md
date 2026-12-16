# Enclosure concept and USB-C conversion

This is an editable, photo-based **design draft**, not a dimensionally verified replica. It follows the photographed layout: two ultrasonic apertures on the sensing face, side antenna and USB openings, removable rear cover. The cover adds a display window and a USER-button access slot. Electronics, internal mounts and the original latch have not been reverse engineered to manufacturing dimensions.

## Files

- `trash_sensor_enclosure.scad`: parametric OpenSCAD source; all dimensions in millimeters.
- `body_usb_c.stl`: draft body with USB-C opening.
- `body_micro_usb.stl`: same body with a smaller, approximate Micro USB opening.
- `lid.stl`: common cover with display window and button slot, exported in printing orientation.
- `enclosure_preview.png`: rendered USB-C concept with the cover beside it.
- `enclosure_concept.blend`: editable mesh/render scene; use the SCAD source for dimensional changes.
- `validate_model.py` / `mesh_validation.json`: exported mesh checks and results, including that the window and button slot go right through the lid. If you change a lid default in the SCAD, update the expected values in the script too.

STL coordinates are millimeters; select mm when importing. The Blender scene uses meters with metric display units and scales the imported meshes accordingly.

## Draft dimensions and choices

| Feature | Draft value | Status |
|---|---:|---|
| Outside body | 80 x 86 x 32 mm | Estimate, not measured |
| Assembled height including cover | 34.4 mm | Design choice |
| Wall / floor / cover | 2.4 mm; 1.2 mm in front of the pane | Design choice |
| Two transducer holes | 16.6 mm diameter, 26 mm center spacing | Verify on actual HC-SR04 |
| USB-C aperture | 10 x 4.6 mm, rounded | Placeholder; match selected connector |
| Antenna bulkhead hole | 6.5 mm diameter | Verify thread and anti-rotation requirements |
| Cover fit clearance | 0.30 mm per side | Tune to printer/material |
| Display window | 28 x 16 mm opening | Estimated, deliberately oversized |
| Clear pane | 33 x 21 x 2.0 mm, 0.30 mm clearance per side | Design choice; not supplied by the print |
| USER-button slot | 3.0 x 5.5 mm | Estimated position, for a thin non-metallic tool |
| Closure | Four M3 plastic-thread screws, 2.6 mm pilot holes | Revised closure; test screw fit on scrap |

This version uses screw posts and a locating lip instead of guessing the photographed latch. A flat cover surface is available for hook-and-loop tape. There are **no validated PCB, battery, sensor or USB daughterboard mounts**. Do not leave a battery or connector loose in an operating build; the next revision needs supports based on measured hardware.

Before a fit print, measure outside width/length/height, the actual transducer diameter and center spacing, antenna thread, and the intended USB-C board and cable-plug envelope. Also measure the electronics stack, battery dimensions, and wire clearance. Port positions in this draft are placeholders and may need moving. The case is not sealed or rated for outdoor use.

## Display window and USER button

**Both positions are provisional.** The case has no board mounts, so nothing fixes where the CubeCell sits. The defaults assume the display faces the lid, the Micro USB end is 1 mm inside the left wall, and the board is centered on the USB aperture. If a separate USB-C breakout sits between the board and the wall, the board moves and both openings must move with it. Place the real board, measure, then set `board_usb_end_x` and `board_center_y`, or override `window_x`, `window_y`, `button_access_x` and `button_access_y` directly. These are case coordinates from the case center, viewed from outside the closed lid with the USB wall on the left: +X right, +Y up.

| Item | Value used | Source |
|---|---:|---|
| Board outline | 50.93 x 22.86 mm | Heltec AB02.pdf, section 4.1 drawing. The same PDF's specification table says 51.9 x 25 x 8; its CAD STL measures about 51 x 23 without connectors |
| Display module | 32 x 16 mm, 3 mm above the PCB | Same drawing; matches the colored bezel, not the lit area |
| Lit area | About 21.8 x 10.9 mm | **Derived** from Heltec's "0.96-inch" and 128x64, assuming square pixels |
| Display center from USB end | 34.0 mm | **Estimated** by scaling Heltec's pinout photo |
| USER button from USB end | 6.5 mm | **Estimated** by scaling; Heltec's files imply 6.0 to 7.2 mm |
| USER plunger beyond board edge | 1.2 mm | **Estimated** by scaling |

Heltec does not publish the lit area or button position as dimensions, and none of these values were measured on this board.

### Fitting the pane

1. Cut clear acrylic or polycarbonate to 33 x 21 x 2 mm. OpenSCAD prints the current size when it exports the lid. Dry-fit it from the **inside** of the lid, where it rests on a 2.5 mm ledge.
2. Run a thin, continuous bead of plastic-compatible adhesive (neutral-cure silicone or clear epoxy) on the ledge and seat the pane. Keep it off the viewing area. Avoid cyanoacrylate, which can fog or craze clear plastic.
3. Run a second fillet around the back edge of the pane. The rim stands about 1 mm above the pane to give this fillet something to grip. Let it cure fully before closing the case.

**The ledge only stops the pane falling outward. A press from outside pushes the pane away from the ledge, and only the adhesive resists it.** Do not press on the window or use the pane without glue. No push-in load has been tested. The rim reaches 2 mm below the lid's inner face, less than the 3 mm locating lip; keep the battery, wires and display clear of it.

### Using the button slot

The USER switch is **side-actuated**: its plunger points out of the board's long edge, so pressing straight down through the lid cannot work it. The slot sits just outside the plunger. Insert a thin non-metallic tool, such as a wooden or plastic pick up to about 2.5 mm thick, then tilt its handle away from the board so the tip swings in and presses the plunger. Do not use a metal paperclip: the power pins are next to the button and the battery is live. This action has not been tried on hardware, and reach depends on the board's depth in the case. The RST button is on the opposite edge and has no opening. The slot lets in dust and moisture; cover it with removable tape when not needed.

Set `window_enabled=false` or `button_access_enabled=false` to omit either opening. The model stops with an assertion if an opening or the pane rim reaches the lip, edges, screw holes, screw posts or each other.

## Printing

The generated solids can be sliced, but mesh validity does not establish fit, latch strength, charging safety, or suitability for use in a bin. Start with a small port/fit coupon after dimensions are known. Suggested orientation: body floor on the bed, lid flat outside face on the bed; the window, ledge and rim need no support in that position. Side port roofs may need local support depending on slicer and printer.

## USB-C conversion preserving charging and programming

Recommended approach: retain the CubeCell AB02 and its existing charger/CP2102 interface. Mount a **USB-C USB 2.0 device/sink breakout** at the enclosure wall, then connect it to the existing Micro USB interface. Mechanically secure the breakout so cable forces do not pull on PCB pads.

The breakout must provide 5 V VBUS, GND, D+ and D-, and **one separate 5.1 kohm pull-down from CC1 to GND and another from CC2 to GND**. Check whether these resistors are already fitted. Choose a USB 2.0 receptacle breakout that correctly joins the duplicated D+ and D- contacts for both plug orientations. Do not tie CC1 and CC2 together. These resistors establish sink attachment; they do not increase the existing charger's current or enable fast charging.

An example of this type of interface is [Adafruit's USB-C breakout, product 4090](https://www.adafruit.com/product/4090). Its published board dimensions are 20.4 x 14.2 x 5.0 mm; verify the selected variant's drawing before adding mounts. This is an electrical reference, not a claim that its body or plug fits the current case.

| USB-C breakout | Existing Micro USB interface |
|---|---|
| VBUS (5 V) | USB VBUS / Micro-B pin 1 |
| D- | USB D- / Micro-B pin 2 |
| D+ | USB D+ / Micro-B pin 3 |
| GND | USB GND / Micro-B pin 5 |
| CC1, CC2 | Their individual 5.1 kohm resistors to GND; no connection to Micro USB |
| — | Micro-B ID pin 4 stays unconnected |

These are logical USB pin assignments, not a physical pad-order diagram. Verify the connector drawing/continuity before soldering. D+/D- connect to the USB interface, not the controller's serial TX/RX pins. Keep the data pair short, together and with minimal untwisted length.

Two practical implementations:

1. **Retain the original socket.** Wire the USB-C breakout to a short Micro-B male data pigtail, then plug it into the CubeCell. This avoids desoldering the board's tiny USB pads, but needs space for the plug and cable bend. Verify complete C-to-C behavior; generic passive adapters may omit the CC resistors.
2. **Permanent soldered conversion.** Have the breakout wired to the existing connector's verified USB pads, removing the Micro USB socket if appropriate. This needs fine soldering, strain relief and careful pad inspection. The USB-C receptacle is not a footprint-compatible replacement for the Micro USB part.

If both sockets remain electrically connected, make the old socket inaccessible or otherwise prevent simultaneous connection to two hosts/supplies. The conversion remains a **5 V USB 2.0 interface**. No USB-PD voltage negotiation is needed. Do not use a PD trigger configured for 9/12/20 V. Do not route USB VBUS directly to the lithium cell. Preserve the original charging circuit.

No firmware change should be necessary for a correctly wired connector-only conversion. USB-C does not by itself improve measurement, radio range, transfer speed or charging rate.

## Verification after hardware work

With the battery and USB disconnected, inspect for shorts and verify pin mapping and both CC resistors. After inspection, test from a suitable 5 V source; confirm correct board supply before reconnecting the battery. Verify USB serial enumeration, existing firmware behavior and battery charging. Test a C-to-C cable in both orientations and an A-to-C cable. Inspect connector retention and clearance with the cover installed. These hardware checks have **not** been performed on this device.

References: [Heltec AB02 hardware documentation](https://resource.heltec.cn/download/CubeCell/HTCC-AB02/AB02.pdf), [Adafruit USB-C device breakout](https://www.adafruit.com/product/4090), and [USB-IF Type-C specification](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf).
