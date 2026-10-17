// Trash-can fill-level sensor enclosure
// CubeCell HTCC-AB01 + HC-SR04 + SMA antenna + MT3608 + 1S LiPo
//
// The floor of the box is the FRONT face: the HC-SR04 transducers poke
// through it and point down into the can. The lid is the back; it slides
// in along X and carries the velcro that sticks the unit under the can lid.
//
// Render:  openscad -D 'part="box"' -o box.stl trash_sensor_case.scad
//          openscad -D 'part="lid"' -o lid.stl trash_sensor_case.scad
// Print:   PETG (outdoor/sun) or PLA, 0.2 mm layers, 3 walls, no supports
//          (print the box floor-down, the lid flat).

part = "both";     // "box", "lid", or "both"

/* [Board sizes - measure yours] */
cc_l   = 41.5;     // CubeCell AB01 length (USB end to antenna end)
cc_w   = 24.5;     // CubeCell AB01 width
hc_l   = 45.5;     // HC-SR04 board length
hc_w   = 20.5;     // HC-SR04 board width
tx_d   = 16.8;     // transducer can diameter + clearance
tx_pitch = 26.0;   // transducer centre-to-centre
sma_d  = 6.8;      // SMA bulkhead thread (1/4"-36) + clearance
usb_w  = 9.0;      // micro-USB opening
usb_h  = 4.0;

/* [Box] */
wall   = 2.4;
floor_t = 2.0;
in_x   = 66;       // inside size across the boards
in_y   = 62;       // inside size along the boards
in_z   = 30;       // inside depth (HC-SR04 + battery/boost stacked on top)
lid_t  = 2.0;
groove = 1.4;      // how far the lid slides into each side wall
clear  = 0.3;      // print clearance for the sliding lid
emboss = true;     // raised "LoRa" text on the antenna wall

$fn = 64;

out_x = in_x + 2*wall;
out_y = in_y + 2*wall;
out_z = floor_t + in_z + lid_t + 1.2;   // 1.2 mm lip above the lid
lid_z = floor_t + in_z;                 // bottom of the lid groove

// component positions (inside-corner origin at [wall, wall, floor_t])
cc_x  = wall + 2;                       // CubeCell, USB end against y=0 wall
hc_x  = wall + in_x - 2 - hc_w;         // HC-SR04 against the far side
hc_y  = wall + (in_y - hc_l)/2;
sma_x = (cc_x + cc_w + hc_x)/2;         // SMA between the two boards
sma_z = floor_t + 12;
usb_z = floor_t + 4.5;                  // centre of USB on AB01 (board on 3 mm ribs)

module box() {
  difference() {
    union() {
      cube([out_x, out_y, out_z]);
      if (emboss)
        translate([cc_x + cc_w/2 - 2, 0.01, floor_t + in_z/2 + 3])
          rotate([90, 0, 0])
            linear_extrude(0.8)
              text("LoRa", size = 7, halign = "center", valign = "center",
                   font = "Liberation Sans:style=Bold");
    }

    // cavity
    translate([wall, wall, floor_t]) cube([in_x, in_y, out_z]);

    // lid grooves in the two long walls + open slot in the x=max end wall
    translate([wall - groove, wall - groove, lid_z])
      cube([in_x + groove + wall + 1, in_y + 2*groove, lid_t + clear]);
    translate([wall + in_x - 0.01, wall, lid_z])
      cube([wall + 1, in_y, out_z]);

    // transducer holes through the floor
    for (s = [-1, 1])
      translate([hc_x + hc_w/2, hc_y + hc_l/2 + s*tx_pitch/2, -1])
        cylinder(d = tx_d, h = floor_t + 2);

    // SMA bulkhead through the y=0 wall
    translate([sma_x, -1, sma_z]) rotate([-90, 0, 0]) cylinder(d = sma_d, h = wall + 2);

    // micro-USB through the y=0 wall, lined up with the CubeCell
    translate([cc_x + cc_w/2 - usb_w/2, -1, usb_z - usb_h/2])
      cube([usb_w, wall + 2, usb_h]);
  }

  // CubeCell cradle: two ribs to lift it off the floor + side fences
  for (dx = [3, cc_w - 5])
    translate([cc_x + dx, wall + 1, floor_t]) cube([2, cc_l - 2, 3]);
  translate([cc_x - 1.2, wall, floor_t]) cube([1.2, cc_l + 2, 8]);
  translate([cc_x + cc_w + 0.3, wall, floor_t]) cube([1.2, cc_l + 2, 8]);
  translate([cc_x - 1.2, wall + cc_l + 0.5, floor_t]) cube([cc_w + 2.7, 1.2, 8]);

  // HC-SR04 fences (the transducer cans in the floor holes locate it)
  for (y = [hc_y - 1.5, hc_y + hc_l + 0.3])
    translate([hc_x, y, floor_t]) cube([hc_w, 1.2, 14]);
}

module lid() {
  lx = in_x + groove + wall - clear;    // slides flush with the open end
  ly = in_y + 2*groove - 2*clear;
  difference() {
    union() {
      cube([lx, ly, lid_t]);
      // pull tabs at the open end
      for (y = [ly*0.2, ly*0.5 - 6, ly*0.8 - 12])
        translate([lx - 1, y, 0]) cube([5, 12, lid_t]);
    }
    // shallow recess for a 50 x 50 mm velcro square
    translate([(lx - 50)/2, (ly - 50)/2, lid_t - 0.4]) cube([50, 50, 1]);
  }
}

if (part == "box") box();
else if (part == "lid") lid();
else {
  box();
  translate([out_x + 10, 0, 0]) lid();
}
