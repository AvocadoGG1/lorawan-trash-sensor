// HC-SR04 holder for the kit prototype - fits the v3 enclosure unchanged.
//
// The v3 box has a 22 mm split clamp on its right end wall for the A02YYUW
// probe. This part puts an HC-SR04 there instead: a 22 mm stem goes into the
// clamp (the collar rests on top of it), and a tray under the stem holds the
// HC-SR04 face down, its two transducers through the bottom plate. The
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
drop = 2;                            // gap between the tray and the clamp
stem_h = drop + clamp_h;
collar_d = probe_d + 5;

// Height of the board's front face below the clamp's lower face, for the
// assembly pictures.
function hcsr04_face_below_clamp() = stem_z + drop;

module hcsr04_holder() {
  difference() {
    union() {
      // bottom plate, end walls, wall on the box side, top plate
      translate([-in_w/2 - wall, -in_l/2 - wall, -plate]) cube([in_w + wall, in_l + 2*wall, plate]);
      for (s = [-1, 1]) translate([-in_w/2 - wall, s > 0 ? in_l/2 : -in_l/2 - wall, -plate])
        cube([in_w + wall, wall, stem_z + plate]);
      translate([-in_w/2 - wall, -in_l/2 - wall, -plate]) cube([wall, in_l + 2*wall, stem_z + plate]);
      translate([-in_w/2 - wall, -in_l/2 - wall, top_z]) cube([in_w + wall, in_l + 2*wall, plate]);
      // stem into the clamp, collar on top of it
      cylinder(d = probe_d, h = stem_z + stem_h);
      translate([0, 0, stem_z + stem_h]) cylinder(d = collar_d, h = 2);
    }
    // transducer holes and a slot for the crystal between them
    for (s = [-1, 1]) translate([0, s*tx_pitch/2, -plate - 1]) cylinder(d = tx_d + 1, h = plate + 2);
    translate([-3.5, -6, -plate - 1]) cube([7, 12, plate + 2]);
  }
}

hcsr04_holder();
