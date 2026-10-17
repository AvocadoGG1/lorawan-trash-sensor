// Trash-bin sensor enclosure v2 - sealed, screw-down gasket lid
//
// Inside: CubeCell HTCC-AB02 + 1S LiPo + AHT20 + SW-520D tilt switch + desiccant.
// Outside: A02YYUW waterproof ultrasonic probe (cable enters through a PG7
// cable gland in the floor), SMA antenna on the side wall.
//
// Orientation in use: FLOOR faces DOWN into the bin (sensor side),
// LID faces UP against the underside of the bin lid (mount side).
// The lid carries 4 blind M3 bosses for a swappable mount (bracket / tape
// plate / clip) - designed once WM decides how sensors may be attached.
//
// Render:
//   openscad -D 'part="box"'    -o box.stl    trash_sensor_v2.scad
//   openscad -D 'part="lid"'    -o lid.stl    trash_sensor_v2.scad
//   openscad -D 'part="gasket"' -o gasket.stl trash_sensor_v2.scad   (print in TPU)
//   openscad -D 'part="usb_plug"' -o usb_plug.stl trash_sensor_v2.scad (TPU)
//
// Print: PETG or ASA, 4+ perimeters, 30%+ infill, no supports
//        (box floor-down, lid groove-side down, gasket + plug flat in TPU 95A).
// Hardware: 4x M3x16 self-tapping (or M3 screws + heat-set inserts),
//           PG7 cable gland, SMA bulkhead with O-ring, 1 g desiccant pack.

part = "all";   // box | lid | gasket | usb_plug | all

/* [Measured parts, mm - from caliper notes 2026-10-17] */
cc_l  = 50;    cc_w  = 26;    cc_h = 14;   // CubeCell AB02 (h = with OLED + parts, ESTIMATE)
bat_l = 53;    bat_w = 34;    bat_h = 10;  // LiPo (thickness is an ESTIMATE - measure!)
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
corner_r = 4;

/* [Gasket] */
gk_w = 1.8;               // gasket cord width (groove in lid is gk_w + 0.2)
gk_h = 2.2;               // uncompressed height; groove depth 1.5 -> 0.7 squeeze
gk_groove_d = 1.5;

/* [Screw ears] */
ear_d   = 10;
pilot_d = 2.6;            // M3 self-tapping into PETG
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

ears = [[-ear_d/2+1, -ear_d/2+1], [out_x+ear_d/2-1, -ear_d/2+1],
        [-ear_d/2+1, out_y+ear_d/2-1], [out_x+ear_d/2-1, out_y+ear_d/2-1]];

module rrect(x, y, h, r) {
  hull() for (i = [r, x-r], j = [r, y-r]) translate([i, j, 0]) cylinder(r = r, h = h);
}

module ring(x, y, h, inset, width) {   // rectangular ring centred on 'inset'
  difference() {
    translate([inset - width/2, inset - width/2, 0])
      rrect(x - 2*inset + width, y - 2*inset + width, h, max(corner_r - inset + width/2, 0.5));
    translate([inset + width/2, inset + width/2, -1])
      rrect(x - 2*inset - width, y - 2*inset - width, h + 2, max(corner_r - inset - width/2, 0.5));
  }
}

module ear_column(h) {
  for (e = ears) hull() {
    translate([e[0], e[1], 0]) cylinder(d = ear_d, h = h);
    translate([min(max(e[0], 2), out_x-2), min(max(e[1], 2), out_y-2), 0]) cylinder(d = 4, h = h);
  }
}

module fence(x, y, l, w, h) {          // open-cornered pocket fence
  t = 1.2;
  translate([x - t - cl, y - t - cl, floor_t]) cube([l*0.3, t, h]);
  translate([x + l*0.7 + cl, y - t - cl, floor_t]) cube([l*0.3, t, h]);
  translate([x - t - cl, y + w + cl, floor_t]) cube([l*0.3, t, h]);
  translate([x + l*0.7 + cl, y + w + cl, floor_t]) cube([l*0.3, t, h]);
  translate([x + l + cl, y + w*0.2, floor_t]) cube([t, w*0.6, h]);
}

module box() {
  difference() {
    union() {
      rrect(out_x, out_y, box_h, corner_r);
      ear_column(box_h);
    }
    // cavity
    translate([wall, wall, floor_t]) rrect(in_x, in_y, box_h, max(corner_r - wall, 0.5));
    // screw pilots
    for (e = ears) translate([e[0], e[1], box_h - 14]) cylinder(d = pilot_d, h = 15);
    // PG7 gland through the floor
    translate([gland_x, gland_y, -1]) cylinder(d = gland_d, h = floor_t + 2);
    // SMA bulkhead through the x=max wall, with a flat spot-face for the O-ring
    translate([out_x - wall - 1, sma_y, sma_z]) rotate([0, 90, 0]) cylinder(d = sma_d, h = wall + 2);
    // micro-USB opening in the x=0 wall
    if (usb_port)
      translate([-1, cc_y + cc_w/2 - usb_w/2, floor_t + usb_z_above_floor - usb_h/2])
        cube([wall + 2, usb_w, usb_h]);
  }
  // CubeCell: two 3 mm ribs lift it over the header solder joints + fences
  for (dy = [3, cc_w - 5]) translate([cc_x + 4, cc_y + dy, floor_t]) cube([cc_l - 8, 2, 3]);
  fence(cc_x, cc_y, cc_l, cc_w, 8);
  // battery pocket
  fence(bat_x, bat_y, bat_l, bat_w, bat_h);
  // little standoff for the AHT20 / tilt switch board (double-sided tape)
  translate([zone_x, wall + 4, floor_t]) cube([12, 16, 2]);
}

module lid() {
  difference() {
    union() {
      rrect(out_x, out_y, lid_t, corner_r);
      ear_column(lid_t);
      // swappable-mount bosses (blind - nothing goes through the lid)
      for (i = [-1, 1], j = [-1, 1])
        translate([out_x/2 + i*mount_pitch/2, out_y/2 + j*mount_pitch/2, lid_t - 0.01])
          cylinder(d = 8, h = mount_boss_h);
    }
    // screw clearance through the ears
    for (e = ears) translate([e[0], e[1], -1]) cylinder(d = screw_d, h = lid_t + 2);
    // gasket groove on the underside, centred on the box rim
    translate([0, 0, -0.01]) ring(out_x, out_y, gk_groove_d, wall/2, gk_w + 0.2);
    // blind M3 pilots in the mount bosses
    for (i = [-1, 1], j = [-1, 1])
      translate([out_x/2 + i*mount_pitch/2, out_y/2 + j*mount_pitch/2, lid_t + 1])
        cylinder(d = pilot_d, h = mount_boss_h);
  }
}

module gasket() {
  ring(out_x, out_y, gk_h, wall/2, gk_w);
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
  translate([0, out_y + 20, 0]) lid();
  translate([out_x + 25, 0, 0]) gasket();
  translate([out_x + 25, out_y + 20, 0]) usb_plug();
}
