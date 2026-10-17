// RecyKOOL trash-bin fill sensor - enclosure v2
// Sealed case, screw-down gasket lid, RecyKOOL bee engraved on the face.
//
// Inside: CubeCell HTCC-AB02 + 1S LiPo + AHT20 + SW-520D tilt switch + desiccant.
// Outside: A02YYUW waterproof ultrasonic probe (cable enters through a PG7
// cable gland in the floor), SMA antenna on the end wall.
//
// Orientation in use: FLOOR faces DOWN into the bin - it's the face people see
// when they lift the bin lid, so the bee lives there. LID faces UP against the
// underside of the bin lid and carries 4 blind M3 bosses for a swappable mount
// (bracket / tape plate / clip), designed once WM decides how sensors attach.
//
// Render (from this folder):
//   openscad -D 'part="box"'      -o box.stl      trash_sensor_v2.scad
//   openscad -D 'part="lid"'      -o lid.stl      trash_sensor_v2.scad
//   openscad -D 'part="gasket"'   -o gasket.stl   trash_sensor_v2.scad   (TPU, optional)
//   openscad -D 'part="usb_plug"' -o usb_plug.stl trash_sensor_v2.scad   (TPU, optional)
//
// Print (PLA OK for the pilot; PETG/ASA preferred for summer - see README):
//   4+ perimeters, 30%+ infill, no supports.
//   Box floor-down (the bee prints as a recess on the first layers).
//   Lid groove-side down.
// Hardware: 4x M3x16 self-tapping screws, PG7 cable gland, SMA bulkhead with
//   O-ring, 1 g desiccant pack. No TPU? Lay 2 mm O-ring cord or 2 mm foam
//   weatherstrip in the lid groove instead of the printed gasket.

part = "all";   // box | lid | gasket | usb_plug | all

/* [Measured parts, mm - caliper notes 2026-10-17] */
cc_l  = 50;    cc_w  = 26;    cc_h = 14;   // CubeCell AB02 incl. OLED + header pins
bat_l = 53;    bat_w = 34;    bat_h = 10;  // LiPo
desic_h = 6;                               // desiccant pack stacked on the battery

/* [Ports] */
usb_port = true;          // false = charge by opening the lid (fully sealed)
usb_w = 12;  usb_h = 8;   // opening big enough for a micro-USB plug overmold
usb_z_above_floor = 6;    // centre of the board's USB jack above the floor
sma_d = 6.6;              // SMA bulkhead thread 1/4"-36 + clearance
gland_d = 12.7;           // PG7 cable gland thread (12.5 mm)

/* [Box] */
wall  = 3.2;              // 4 perimeters @ 0.4 mm nozzle x2
floor_t = 3.0;
lid_t = 3.0;
cl    = 0.5;              // clearance around each part
in_x  = 82;               // inside length
in_y  = 68;               // inside width
in_z  = max(cc_h + 4, bat_h + desic_h + 2, 20);   // inside depth
corner_r = 6;
chamfer = 1.2;            // bottom edge of box, top edge of lid

/* [Look] */
bee          = true;      // RecyKOOL bee engraved on the floor (outside face)
bee_h        = 62;        // bee height on the face, mm
engrave      = 0.8;       // engraving depth
side_text    = "RecyKOOL";
side_text2   = "FILL SENSOR";

/* [Gasket] */
gk_w = 1.8;               // gasket cord width (groove in lid is gk_w + 0.2)
gk_h = 2.2;               // uncompressed height; groove depth 1.5 -> 0.7 squeeze
gk_groove_d = 1.5;

/* [Screw lobes] */
lobe_r  = 4.5;
lobe_out = 1.5;           // how far the screw lobes sit out past each corner
lobe_fillet = 3;          // blend radius where a lobe meets the body
pilot_d = 2.6;            // M3 self-tapping
screw_d = 3.4;            // clearance hole in the lid

/* [Mount bosses on lid] */
mount_pitch = 40;         // square pattern, M3
mount_boss_h = 6;

$fn = 48;

out_x = in_x + 2*wall;
out_y = in_y + 2*wall;
box_h = floor_t + in_z;

// part positions (inside corner = [wall, wall, floor_t])
cc_x  = wall + 2;                              // USB end against the x=0 wall
cc_y  = wall + 2;
bat_x = wall + 2;
bat_y = cc_y + cc_w + cl*2 + 4;
zone_x = cc_x + max(cc_l, bat_l) + cl*2 + 3;   // free zone: gland, AHT20, tilt switch
gland_x = (zone_x + wall + in_x) / 2;
gland_y = wall + in_y/2;
sma_y = wall + in_y*0.2;
sma_z = floor_t + in_z*0.55;

lobes = [[-lobe_out, -lobe_out], [out_x + lobe_out, -lobe_out],
         [-lobe_out, out_y + lobe_out], [out_x + lobe_out, out_y + lobe_out]];

// ------------------------------------------------------------------ 2D ----
module rrect2d(x, y, r) {
  hull() for (i = [r, x - r], j = [r, y - r]) translate([i, j]) circle(r = r);
}

// rounded body with a screw lobe on each corner, blended in with fillets
module outline2d() {
  offset(r = -lobe_fillet) offset(delta = lobe_fillet) union() {
    rrect2d(out_x, out_y, corner_r);
    for (l = lobes) translate(l) circle(r = lobe_r);
  }
}

module ring2d(inset, width) {            // ring centred 'inset' in from the body edge
  difference() {
    translate([inset - width/2, inset - width/2])
      rrect2d(out_x - 2*inset + width, out_y - 2*inset + width, corner_r - inset + width/2);
    translate([inset + width/2, inset + width/2])
      rrect2d(out_x - 2*inset - width, out_y - 2*inset - width, corner_r - inset - width/2);
  }
}

module bee2d() {
  // mirrored: it's cut into the bottom face and read from below
  mirror([1, 0]) resize([0, bee_h], auto = true) import("art/bee_lines.svg", center = true);
}

// ------------------------------------------------------------------ 3D ----
module rrect(x, y, h, r) linear_extrude(h) rrect2d(x, y, r);

// extruded outline with a 45 deg chamfer on the bottom (or top) edge, built
// from 0.2 mm steps so it works on the non-convex lobed outline
module chamfered_slab(h, top) {
  n = round(chamfer / 0.2);
  for (k = [0 : n - 1]) {
    z = top ? h - (k + 1) * 0.2 : k * 0.2;
    translate([0, 0, z - 0.001]) linear_extrude(0.2 + 0.002)
      offset(delta = -chamfer * (n - k) / n) outline2d();
  }
  translate([0, 0, top ? 0 : chamfer]) linear_extrude(h - chamfer) outline2d();
}

module fence(x, y, l, w, h0) {         // open-cornered pocket fence
  t = 1.2;
  h = h0 + 0.02;
  translate([x - t - cl, y - t - cl, floor_t - 0.02]) cube([l*0.3, t, h]);
  translate([x + l*0.7 + cl, y - t - cl, floor_t - 0.02]) cube([l*0.3, t, h]);
  translate([x - t - cl, y + w + cl, floor_t - 0.02]) cube([l*0.3, t, h]);
  translate([x + l*0.7 + cl, y + w + cl, floor_t - 0.02]) cube([l*0.3, t, h]);
  translate([x + l + cl, y + w*0.2, floor_t - 0.02]) cube([t, w*0.6, h]);
}

module wall_text(txt, size, x, z, side) {   // side 0 = y=0 face, 1 = y=max face
  if (side == 0)
    translate([x, engrave, z]) rotate([90, 0, 0])
      linear_extrude(engrave + 1)
        text(txt, size = size, halign = "center", valign = "center",
             font = "Liberation Sans:style=Bold");
  else
    translate([x, out_y - engrave, z]) rotate([90, 0, 180])
      linear_extrude(engrave + 1)
        text(txt, size = size, halign = "center", valign = "center",
             font = "Liberation Sans:style=Bold", spacing = 1.15);
}

module box() union() {
  difference() {
    // body with a chamfered bottom edge
    chamfered_slab(box_h, false);
    // cavity
    translate([wall, wall, floor_t]) rrect(in_x, in_y, box_h, corner_r - wall);
    // screw pilots
    for (l = lobes) translate([l[0], l[1], box_h - 14]) cylinder(d = pilot_d, h = 15);
    // PG7 gland through the floor
    translate([gland_x, gland_y, -1]) cylinder(d = gland_d, h = floor_t + 2);
    // SMA bulkhead through the x=max wall
    translate([out_x - wall - 1, sma_y, sma_z]) rotate([0, 90, 0]) cylinder(d = sma_d, h = wall + 2);
    // micro-USB opening in the x=0 wall
    if (usb_port)
      translate([-1, cc_y + cc_w/2 - usb_w/2, floor_t + usb_z_above_floor - usb_h/2])
        cube([wall + 2, usb_w, usb_h]);
    // RecyKOOL bee on the bottom face, centred in the area beside the gland
    if (bee)
      translate([(wall + zone_x)/2, out_y/2, -0.01])
        linear_extrude(engrave + 0.01) bee2d();
    // side lettering
    wall_text(side_text, 8, out_x/2, box_h/2 + 0.5, 0);
    wall_text(side_text2, 5, out_x/2, box_h/2 + 0.5, 1);
  }
  // CubeCell: two 3 mm ribs lift it over the header solder joints + fences
  for (dy = [3, cc_w - 5]) translate([cc_x + 4, cc_y + dy, floor_t - 0.02]) cube([cc_l - 8, 2, 3.02]);
  fence(cc_x, cc_y, cc_l, cc_w, 8);
  // battery pocket
  fence(bat_x, bat_y, bat_l, bat_w, bat_h);
  // pad for the AHT20 / tilt switch (double-sided tape)
  translate([zone_x, wall + 4, floor_t - 0.02]) cube([12, 16, 2.02]);
}

module lid() {
  difference() {
    union() {
      // plate with a chamfered top edge
      chamfered_slab(lid_t, true);
      // swappable-mount bosses (blind - nothing goes through the lid)
      for (i = [-1, 1], j = [-1, 1])
        translate([out_x/2 + i*mount_pitch/2, out_y/2 + j*mount_pitch/2, lid_t - 0.01])
          cylinder(d1 = 10, d2 = 8, h = mount_boss_h);
    }
    // screw clearance through the lobes
    for (l = lobes) translate([l[0], l[1], -1]) cylinder(d = screw_d, h = lid_t + 2);
    // gasket groove on the underside, centred on the box rim
    translate([0, 0, -0.01]) linear_extrude(gk_groove_d) ring2d(wall/2, gk_w + 0.2);
    // blind M3 pilots in the mount bosses
    for (i = [-1, 1], j = [-1, 1])
      translate([out_x/2 + i*mount_pitch/2, out_y/2 + j*mount_pitch/2, lid_t + 1])
        cylinder(d = pilot_d, h = mount_boss_h);
  }
}

module gasket() {
  linear_extrude(gk_h) ring2d(wall/2, gk_w);
}

module usb_plug() {           // TPU press-fit plug with a pull tab
  rrect(usb_w + 4, usb_h + 4, 1.2, 1.5);
  translate([2 + 0.15, 2 + 0.15, 1.2]) rrect(usb_w - 0.3, usb_h - 0.3, wall - 0.4, 1);
  translate([usb_w + 3, (usb_h + 4)/2 - 2, 0]) cube([8, 4, 1.2]);
}

if (part == "box") box();
else if (part == "lid") lid();
else if (part == "gasket") gasket();
else if (part == "usb_plug") usb_plug();
else {
  box();
  translate([0, out_y + 25, 0]) lid();
  translate([out_x + 30, 0, 0]) gasket();
  translate([out_x + 30, out_y + 25, 0]) usb_plug();
}
