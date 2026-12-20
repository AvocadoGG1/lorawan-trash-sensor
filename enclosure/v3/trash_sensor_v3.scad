// RecyKOOL trash-bin fill sensor - enclosure v3, for the rev A board
// (hardware/kicad). Sealed case with a gasketed screw-down lid.
//
// The hauler does not allow anything in or on the bins, so this box hangs
// from a pole or wall above the bin area:
//   FLOOR faces DOWN toward the bins. The SMA antenna connector is soldered
//     to the underside of the board and passes straight down through the
//     floor; its nut and an O-ring seal it from outside.
//   LID is on top and carries four blind M3 bosses. A mount (pole or wall)
//     screws to them. The mount's plate sits 8 mm above the lid and works as
//     a sun shade for the box and the probe.
//   RIGHT END WALL (+x) has the PG7 cable gland for the ultrasonic probe and
//     a split clamp that holds the probe pointing down.
//
// Inside, seen from above: the board along the front wall (y = 0) on four
// 5 mm standoffs, a wiring bay past its right edge (screw terminal J4 and
// USB-C face it), and the battery pack behind the board.
//
// Render (from this folder):
//   openscad -D "part=\"box\""        -o box.stl        trash_sensor_v3.scad
//   openscad -D "part=\"lid\""        -o lid.stl        trash_sensor_v3.scad
//   openscad -D "part=\"mount_pole\"" -o mount_pole.stl trash_sensor_v3.scad
//   openscad -D "part=\"mount_wall\"" -o mount_wall.stl trash_sensor_v3.scad
// or run export.py, which also writes the 3MF files and the previews.
//
// Print in ASA or PETG, light colour (PLA softens at 55-60 C).
//   4+ perimeters, 30 %+ infill, no supports.
//   Box floor-down. Lid groove-side down. Mounts on their side, as exported
//   (the L profile lies on the bed), with a brim.
// Hardware:
//   4x M3x16 self-tapping screws (lid), 4x M3x6 self-tapping (board),
//   4x M3x10 self-tapping (mount to lid bosses), 1x M3x16 + nut (probe clamp),
//   PG7 cable gland, 2 mm O-ring cord for the lid groove, O-ring 6 x 1.5 mm
//   and an M6 flat washer for the SMA, desiccant pack.
//   Pole mount: two worm-drive hose clamps, band up to 12.7 mm wide.
//   Wall mount: four screws up to 5 mm.

part = "all";   // box | lid | mount_pole | mount_wall | all | assembly | assembly_wall | inside

/* [Board rev A - numbers from hardware/gen/design.py, KiCad coordinates] */
pcb_l = 66;  pcb_w = 40;  pcb_t = 1.6;
pcb_holes = [[3.5, 3.5], [3.5, 36.5], [47.0, 3.5], [36.0, 36.5]];
sma_pos = [6.0, 27.0];      // SMA axis, connector is on the bottom side
sma_base_h = 1.67;          // connector body between board and barrel (from the KiCad 3D model)
usb_y = 33.0;               // USB-C centre on the right edge
standoff_h = 5.0;
standoff_d = 7.0;
board_pilot_d = 2.6;        // M3 self-tapping

/* [Battery - Adafruit 354, 4400 mAh] */
bat_l = 69;  bat_w = 37;  bat_h = 18;

/* [Probe - A02YYUW. NOT MEASURED: check with calipers and set probe_d] */
probe_d = 22.0;             // diameter of the body where the clamp grips
clamp_h = 14;               // clamp height
clamp_t = 4;                // clamp wall
probe_y = 36;               // clamp centre along the end wall

/* [Ports] */
gland_d = 12.7;             // PG7 thread (12.5 mm)
gland_y = 78;               // gland centre along the end wall
gland_wall = 3.2;           // local wall thickness at PG7 via internal locknut recess
gland_recess = 20;          // width of internal PG7 locknut recess (clears 17.3 mm hex nut)
sma_d = 6.6;                // 1/4"-36 thread + clearance
sma_boss_d = 12;
oring_d = 9.6;              // pocket for a 6 x 1.5 mm O-ring under the SMA nut
oring_depth = 1.1;
// USB-C (J1) sits 27 mm inside the right end wall behind the wiring bay, so an
// external cutout is unreachable; charge on the bench with the lid off, or
// wire a solar panel through the PG7 gland to J4.

/* [Box] */
wall = 5.6;                 // >= 1.7 mm wall on both sides of the 2.2 mm gasket groove
floor_t = 3.0;
lid_t = 3.6;                // >= 1.8 mm roof above groove everywhere (incl. top chamfer)
cl = 0.5;
in_x = 94;                  // inside length
in_y = 92;                  // inside width (includes >= 10 mm Qwiic J5 plug clearance)
in_z = 24;                  // inside depth
corner_r = 8.4;             // preserves 2.8 mm inner fillet and concentric gasket walls
chamfer = 1.2;

/* [Look] */
bee = true;                 // RecyKOOL bee engraved on the floor (outside face)
bee_h = 55;
engrave = 0.8;
side_text = "RecyKOOL";
side_text2 = "FILL SENSOR";

/* [Gasket - 2 mm O-ring cord in a lid groove] */
cord_d = 2.0;
gk_groove_w = cord_d + 0.2;
gk_groove_d = cord_d * 0.75;

/* [Screw lobes] */
lobe_r = 4.5;
lobe_out = 0.8;
lobe_fillet = 3;
pilot_d = 2.6;              // M3 self-tapping
screw_d = 3.4;              // M3 clearance

/* [Mount bosses on the lid] */
mount_px = 60;              // boss pattern along x
mount_py = 56;              // boss pattern along y
mount_boss_h = 8;

/* [Mounts] */
plate_t = 4;                // shade plate thickness
leg_t = 5;                  // vertical leg thickness
leg_h = 56;                 // leg length, measured down from the plate top
leg_gap = 10;               // between the box's back wall and the leg
shade_left = 8;             // plate overhang past the left end
shade_right = 42;           // plate overhang past the right end (covers the probe)
shade_front = 8;            // plate overhang past the front wall
mount_fillet = 8;
band_w = 14;                // hose clamp slot length (12.7 mm band)
band_t = 3.5;               // hose clamp slot width
saddle_d = 12;              // depth of the V saddle
wall_screw_d = 5.2;

$fn = 48;

out_x = in_x + 2*wall;
out_y = in_y + 2*wall;
box_h = floor_t + in_z;

// board position: bottom-left corner of the board, seen from above
pcb_x = wall + 1.0;
pcb_y = wall + 1.0;
// KiCad board coordinates (y down) -> enclosure coordinates (y up)
function bp(p) = [pcb_x + p[0], pcb_y + pcb_w - p[1]];
pcb_z = floor_t + standoff_h;                 // underside of the board
sma_boss_h = standoff_h - sma_base_h;         // boss meets the connector body

bat_x = wall + 1.0;
bat_y = pcb_y + pcb_w + 12.2;                 // >= 10 mm clear ahead of Qwiic J5 (and ribs)
gland_z = floor_t + in_z/2 - 1.0;             // 14 mm: leaves room for 45 deg locknut recess roof

probe_bore = probe_d + 0.4;
probe_x = out_x + probe_bore/2 + 1.0;         // clamp centre

lobes = [[-lobe_out, -lobe_out], [out_x + lobe_out, -lobe_out],
         [-lobe_out, out_y + lobe_out], [out_x + lobe_out, out_y + lobe_out]];

// mount geometry, in the same coordinates as the box
plate_z = box_h + lid_t + mount_boss_h;       // underside of the shade plate
plate_x0 = -shade_left;
plate_x1 = out_x + shade_right;
plate_len = plate_x1 - plate_x0;
leg_y0 = out_y + leg_gap;                     // leg face toward the box
leg_y1 = leg_y0 + leg_t;                      // leg face toward the pole or wall
leg_z0 = plate_z + plate_t - leg_h;
mount_mid = (plate_x0 + plate_x1) / 2;
boss_xy = [for (i = [-1, 1], j = [-1, 1]) [out_x/2 + i*mount_px/2, out_y/2 + j*mount_py/2]];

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
  // mirrored: it is cut into the bottom face and read from below
  mirror([1, 0]) resize([0, bee_h], auto = true) import("../v2/art/bee_lines.svg", center = true);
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

// split clamp on the right end wall; it starts at the floor plane so it
// prints on the bed with the box
module clamp_body() {
  ro = probe_bore/2 + clamp_t;
  // ring and the web that ties it to the wall
  translate([probe_x, probe_y, 0]) cylinder(r = ro, h = clamp_h);
  translate([out_x - 0.5, probe_y - ro*0.85, 0]) cube([probe_x - out_x + 0.5, ro*1.7, clamp_h]);
  // pinch ears
  translate([probe_x + probe_bore/2 + 1.5, probe_y - 6.25, 0]) cube([clamp_t + 7.5, 12.5, clamp_h]);
}

module clamp_cuts() {
  translate([probe_x, probe_y, -1]) cylinder(d = probe_bore, h = clamp_h + 2);
  translate([probe_x, probe_y - 1.25, -1]) cube([probe_bore/2 + clamp_t + 12, 2.5, clamp_h + 2]);
  translate([probe_x + probe_bore/2 + clamp_t + 4.5, probe_y - 10, clamp_h/2])
    rotate([-90, 0, 0]) cylinder(d = screw_d, h = 20);
}

module box() {
  difference() {
    union() {
      difference() {
        chamfered_slab(box_h, false);
        translate([wall, wall, floor_t]) rrect(in_x, in_y, box_h, corner_r - wall);
      }
      // board standoffs
      for (h = pcb_holes) translate(concat(bp(h), [floor_t - 0.02]))
        cylinder(d = standoff_d, h = standoff_h + 0.02);
      // boss that meets the SMA connector body from below
      translate(concat(bp(sma_pos), [floor_t - 0.02])) cylinder(d = sma_boss_d, h = sma_boss_h + 0.02);
      // battery: split rail on the board side (clear of Qwiic J5 at x=22..31 mm
      // from PCB left edge and >= 10.5 mm from PCB edge), stop at wiring-bay end
      translate([bat_x + 3.5, bat_y - cl - 1.2, floor_t - 0.02]) cube([15.0, 1.2, 10.02]);
      translate([bat_x + bat_l*0.62, bat_y - cl - 1.2, floor_t - 0.02]) cube([bat_l*0.3, 1.2, 10.02]);
      translate([bat_x + bat_l + cl, bat_y + bat_w*0.2, floor_t - 0.02]) cube([1.2, bat_w*0.6, 10.02]);
      clamp_body();
    }
    // lid screw pilots
    for (l = lobes) translate([l[0], l[1], box_h - 14]) cylinder(d = pilot_d, h = 15);
    // board screw pilots (blind: they stop 2 mm above the outside face)
    for (h = pcb_holes) translate(concat(bp(h), [floor_t - 1.0])) cylinder(d = board_pilot_d, h = standoff_h + 2);
    // SMA barrel through boss and floor, O-ring pocket outside
    translate(concat(bp(sma_pos), [-1])) cylinder(d = sma_d, h = floor_t + sma_boss_h + 2);
    translate(concat(bp(sma_pos), [-0.01])) cylinder(d = oring_d, h = oring_depth + 0.01);
    // PG7 gland through the right end wall, with an internal locknut recess
    // (45 deg self-supporting roof) so the gland threads onto a 3.2 mm wall
    translate([out_x - wall - 1, gland_y, gland_z]) rotate([0, 90, 0]) cylinder(d = gland_d, h = wall + 2);
    if (wall > gland_wall) {
      recess_d = wall - gland_wall;
      recess_bot = gland_z - 9.5;
      recess_top = gland_z + 9.5;
      translate([0, gland_y + gland_recess/2, 0]) rotate([90, 0, 0])
        linear_extrude(gland_recess)
          polygon([[out_x - wall - 1, recess_bot],
                   [out_x - gland_wall, recess_bot],
                   [out_x - gland_wall, recess_top],
                   [out_x - wall, recess_top + recess_d],
                   [out_x - wall - 1, recess_top + recess_d]]);
    }
    clamp_cuts();
    // RecyKOOL bee on the bottom face
    if (bee)
      translate([out_x/2 + 6, out_y/2, -0.01]) linear_extrude(engrave + 0.01) bee2d();
    // side lettering
    wall_text(side_text, 8, out_x/2, box_h/2 + 0.5, 0);
    wall_text(side_text2, 5, out_x/2, box_h/2 + 0.5, 1);
  }
}

module lid() {
  difference() {
    union() {
      chamfered_slab(lid_t, true);
      // mount bosses (blind - nothing goes through the lid)
      for (b = boss_xy) translate([b[0], b[1], lid_t - 0.01]) cylinder(d1 = 11, d2 = 8.5, h = mount_boss_h);
    }
    // screw clearance through the lobes
    for (l = lobes) translate([l[0], l[1], -1]) cylinder(d = screw_d, h = lid_t + 2);
    // gasket groove on the underside, centred on the box rim
    translate([0, 0, -0.01]) linear_extrude(gk_groove_d) ring2d(wall/2, gk_groove_w);
    // blind M3 pilots in the mount bosses
    for (b = boss_xy) translate([b[0], b[1], lid_t + 1]) cylinder(d = pilot_d, h = mount_boss_h);
  }
}

// L-shaped mount in assembly position: shade plate over the lid, leg down
// the back of the box. kind = "pole" or "wall".
module mount(kind) {
  difference() {
    union() {
      // L profile in (y, z), extruded along x
      translate([plate_x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(plate_len) {
        translate([-shade_front, plate_z]) square([leg_y1 + shade_front, plate_t]);
        translate([leg_y0, leg_z0]) square([leg_t, leg_h]);
        // inside corner fillet
        difference() {
          translate([leg_y0 - mount_fillet, plate_z - mount_fillet]) square(mount_fillet + 0.01);
          translate([leg_y0 - mount_fillet, plate_z - mount_fillet]) circle(r = mount_fillet);
        }
      }
      if (kind == "pole") {
        // V saddle (120 deg) that centres on a round pole and sits flat on a
        // square one; the end ramps let it print without supports
        v = (saddle_d - 1) / tan(30);
        translate([mount_mid, leg_y1 - 0.01, leg_z0]) linear_extrude(leg_h)
          polygon([[-v - 7 - saddle_d, 0], [-v - 7, saddle_d], [-v, saddle_d], [0, 1],
                   [v, saddle_d], [v + 7, saddle_d], [v + 7 + saddle_d, 0]]);
      }
    }
    // screws into the lid bosses
    for (b = boss_xy) translate([b[0], b[1], plate_z - 1]) cylinder(d = screw_d, h = plate_t + 2);
    if (kind == "pole") {
      // two hose clamps, each through a pair of slots either side of the saddle
      sx = (saddle_d - 1) / tan(30) + 7 + saddle_d + 6;
      for (i = [-1, 1], zc = [plate_z - mount_fillet - 3 - band_w/2, leg_z0 + 4 + band_w/2])
        translate([mount_mid + i*sx - band_t/2, leg_y0 - 1, zc - band_w/2]) cube([band_t, leg_t + 2, band_w]);
    } else {
      // four wall screws
      for (i = [-1, 1], zc = [plate_z - mount_fillet - 8, leg_z0 + 10])
        translate([mount_mid + i*(plate_len/2 - 14), leg_y0 - 1, zc]) rotate([-90, 0, 0])
          cylinder(d = wall_screw_d, h = leg_t + 2);
    }
  }
}

// mount turned onto its side for printing
module mount_print(kind) translate([0, 0, -plate_x0]) rotate([0, -90, 0]) mount(kind);

// rough stand-ins for the bought parts, for the assembly picture only
module ghosts() {
  color("green") translate([pcb_x, pcb_y, pcb_z]) cube([pcb_l, pcb_w, pcb_t]);
  color("limegreen") translate([pcb_x + 56, pcb_y + pcb_w - 33, pcb_z + pcb_t]) cube([9, 22, 9.2]);  // J4
  color("silver") translate([pcb_x + 58.5, pcb_y + pcb_w - usb_y - 4.5, pcb_z + pcb_t]) cube([7.5, 9, 3.2]);  // USB-C
  color("ivory") translate([pcb_x + 23.3, pcb_y + pcb_w - 4.5, pcb_z + pcb_t]) cube([6.0, 4.5, 3.0]);  // J5 Qwiic
  color("gold") translate(concat(bp(sma_pos), [pcb_z - 17.58])) cylinder(d = 6.2, h = 17.58);
  color("dimgray") translate(concat(bp(sma_pos), [pcb_z - 17.58 - 142])) cylinder(d = 8.2, h = 142 + 8);  // antenna
  color("royalblue") translate([bat_x, bat_y, floor_t]) cube([bat_l, bat_w, bat_h]);
  color("dimgray") translate([out_x, gland_y, gland_z]) rotate([0, 90, 0]) {
    cylinder(d = 17, h = 8, $fn = 6);
    translate([0, 0, 8]) cylinder(d = 15, h = 12, $fn = 6);
  }
  color("dimgray") translate([probe_x, probe_y, -14]) {    // probe (shape assumed)
    cylinder(d = 28, h = 12);
    cylinder(d = probe_d, h = 40);
  }
}

// from_stl = true draws the assembly views from the exported STL files, which
// avoids the see-through patches of OpenSCAD's quick preview (export.py uses it)
from_stl = false;
module show_box() { if (from_stl) import("box.stl"); else box(); }
module show_lid() { if (from_stl) import("lid.stl"); else lid(); }
module show_mount(kind) {
  if (from_stl) rotate([0, 90, 0]) translate([0, 0, plate_x0]) import(str("mount_", kind, ".stl"));
  else mount(kind);
}

if (part == "box") box();
else if (part == "lid") lid();
else if (part == "mount_pole") mount_print("pole");
else if (part == "mount_wall") mount_print("wall");
else if (part == "assembly" || part == "assembly_wall") {
  color("gainsboro") show_box();
  color("whitesmoke") translate([0, 0, box_h]) show_lid();
  color("orange") show_mount(part == "assembly" ? "pole" : "wall");
  ghosts();
}
else if (part == "inside") {      // lid and mount left off
  color("gainsboro") show_box();
  ghosts();
}
else {
  box();
  translate([0, out_y + 30, 0]) lid();
  translate([out_x + 60, 0, 0]) mount_print("pole");
  translate([out_x + 150, 0, 0]) mount_print("wall");
}
