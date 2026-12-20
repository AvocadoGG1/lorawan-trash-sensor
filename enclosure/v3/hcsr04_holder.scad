// HC-SR04 holder for the kit prototype - fits the v3 enclosure unchanged.
//
// The v3 box has a 22 mm split clamp on its right end wall for the A02YYUW
// probe. This part puts an HC-SR04 there instead: a 22 mm stem slides up into
// the clamp from below until the bottom stop shoulder meets the clamp's lower
// face, and the clamp's M3 pinch screw locks the stem in place. A tray under
// the stem holds the HC-SR04 face down, sliding in from the open +x side with
// its two transducers and crystal nestled in U-slots in the bottom plate. The
// sensor's four pins point away from the box; its wires go into the box
// through the PG7 gland as a 4-core cable (3-6.5 mm).
//
// NOT MEASURED: check the kit's HC-SR04 with calipers and set the four
// sensor values below before printing.
//
// Render:  openscad -o hcsr04_holder.stl hcsr04_holder.scad
// Print the bottom plate on the bed, stem up, no supports (the top plate
// bridges about 46 mm). PETG or ASA. Hold the sensor with a dab of hot glue.

/* [HC-SR04 - NOT MEASURED, typical values] */
sr_l = 45;          // board length
sr_w = 20;          // board width
tx_d = 16;          // transducer diameter
tx_pitch = 26;      // transducer centre to centre

/* [Fit to the v3 clamp - from trash_sensor_v3.scad] */
probe_d = 22.0;     // clamp grips this diameter
clamp_h = 14;

back_clear = 4;     // room for the parts on the back of the sensor board
wall = 2;
plate = 2;
fitc = 0.3;         // clearance around the board
$fn = 64;

in_l = sr_l + 2*fitc;
in_w = sr_w + 2*fitc;
top_z = 1.6 + back_clear;            // underside of the top plate
stem_z = top_z + plate;              // top of the top plate
drop = 2;                            // stop shoulder height between tray and clamp
shoulder_d = probe_d + 2.4;          // positive stop against the 22.4 mm clamp bore
lead_in = 1.0;                       // 45 deg top chamfer for easy insertion

// Ensure the tray top plate and end walls fully support the shoulder and stem
// without any protrusion past the +x edge.
tray_x0 = -in_w/2 - wall;
tray_x1 = max(in_w/2, shoulder_d/2 + 0.1);
tray_w = tray_x1 - tray_x0;

// Height of the board's front face below the clamp's lower face, for the
// assembly pictures.
function hcsr04_face_below_clamp() = stem_z + drop;

module hcsr04_holder() {
  difference() {
    union() {
      // bottom plate (stops at +in_w/2 to clear the right-angle pin header),
      // end walls, wall on the box side, top plate
      translate([tray_x0, -in_l/2 - wall, -plate]) cube([in_w + wall, in_l + 2*wall, plate]);
      for (s = [-1, 1]) translate([tray_x0, s > 0 ? in_l/2 : -in_l/2 - wall, -plate])
        cube([tray_w, wall, stem_z + plate]);
      translate([tray_x0, -in_l/2 - wall, -plate]) cube([wall, in_l + 2*wall, stem_z + plate]);
      translate([tray_x0, -in_l/2 - wall, top_z]) cube([tray_w, in_l + 2*wall, plate]);
      // bottom stop shoulder and plain 22 mm stem with chamfered top lead-in
      translate([0, 0, stem_z - 0.02]) cylinder(d = shoulder_d, h = drop + 0.02);
      translate([0, 0, stem_z + drop - 0.02]) cylinder(d = probe_d, h = clamp_h + 0.02);
      translate([0, 0, stem_z + drop + clamp_h - 0.02])
        cylinder(d1 = probe_d, d2 = probe_d - 2*lead_in, h = lead_in + 0.02);
    }
    // transducer U-slots and crystal U-slot open to +x so the HC-SR04 slides in
    for (s = [-1, 1]) {
      translate([0, s*tx_pitch/2, -plate - 1]) cylinder(d = tx_d + 1, h = plate + 2);
      translate([0, s*tx_pitch/2 - (tx_d + 1)/2, -plate - 1]) cube([in_w/2 + 2, tx_d + 1, plate + 2]);
    }
    translate([-3.5, -6, -plate - 1]) cube([in_w/2 + 5.5, 12, plate + 2]);
  }
}

hcsr04_holder();
